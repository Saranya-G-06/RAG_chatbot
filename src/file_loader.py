import os
import tempfile
from typing import List, Dict
import fitz  # PyMuPDF
from docx import Document
import pytesseract
from PIL import Image, ImageEnhance, ImageFilter
import io
import google.generativeai as genai
import re

class EnhancedFileProcessor:
    def __init__(self, api_key: str):
        self.api_key = api_key
        genai.configure(api_key=api_key)
    
    def _get_working_model(self):
        """Get a working Gemini model for vision"""
        try:
            # Try available models
            model_names = [
                'gemini-2.0-flash',    # Latest model
                'gemini-1.5-flash',    # Stable model
                'gemini-1.5-pro',      # Pro model
            ]
            
            for model_name in model_names:
                try:
                    model = genai.GenerativeModel(model_name)
                    # Test the model
                    test_response = model.generate_content("test")
                    if test_response.text:
                        print(f"✅ Using model: {model_name}")
                        return model
                except Exception as e:
                    print(f"❌ Model {model_name} failed: {e}")
                    continue
            
            # If no model works, use OCR only
            print("⚠️ No Gemini models available, using OCR only")
            return None
                    
        except Exception as e:
            print(f"❌ No Gemini models available: {e}")
            return None
    
    def _clean_extracted_text(self, text: str) -> str:
        """Aggressively clean extracted text by removing ALL page numbers and separators"""
        if not text:
            return ""
        
        # Remove ALL page number patterns
        patterns_to_remove = [
            r'---\s*Page\s*\d+\s*---',  # --- Page X ---
            r'Page\s*\d+\s*of\s*\d+',   # Page X of Y
            r'\bPage\s*\d+\b',          # Page X
            r'\bpage\s*\d+\b',          # page X (lowercase)
            r'\d+\s*/\s*\d+',           # X/Y
            r'\b\d+\s*of\s*\d+\b',      # X of Y
            r'-\s*\d+\s*-',             # - X -
            r'•\s*\d+\s*•',             # • X •
            r'▶\s*\d+\s*▶',             # ▶ X ▶
            r'→\s*\d+\s*→',             # → X →
            r'§\s*\d+\s*§',             # § X §
        ]
        
        for pattern in patterns_to_remove:
            text = re.sub(pattern, '', text, flags=re.IGNORECASE)
        
        # Remove standalone numbers that are likely page numbers (1-3 digits)
        text = re.sub(r'\b\d{1,3}\b', '', text)
        
        # Remove lines that contain only numbers or very short content
        lines = text.split('\n')
        cleaned_lines = []
        
        for line in lines:
            line = line.strip()
            # Skip empty lines
            if not line:
                continue
            # Skip lines that are just numbers
            if line.isdigit() and len(line) <= 3:
                continue
            # Skip lines that are mostly special characters
            if len(re.findall(r'[a-zA-Z]', line)) < 2 and len(line) > 10:
                continue
            # Skip very short lines that don't contain meaningful words
            if len(line) < 10 and not any(word in line.lower() for word in ['the', 'and', 'for', 'with', 'this', 'that']):
                continue
            cleaned_lines.append(line)
        
        cleaned_text = '\n'.join(cleaned_lines)
        
        # Remove excessive whitespace
        cleaned_text = re.sub(r'\n\s*\n', '\n\n', cleaned_text)
        cleaned_text = re.sub(r'[ \t]+', ' ', cleaned_text)
        cleaned_text = cleaned_text.strip()
        
        return cleaned_text
    
    def _extract_clean_pdf_text(self, file) -> str:
        """Extract text from PDF with aggressive page number removal"""
        try:
            with tempfile.NamedTemporaryFile(delete=False, suffix='.pdf') as tmp_file:
                tmp_file.write(file.getvalue())
                temp_path = tmp_file.name
            
            doc = fitz.open(temp_path)
            full_text = ""
            
            for page_num in range(len(doc)):
                page = doc.load_page(page_num)
                text = page.get_text()
                
                if text.strip():
                    # Clean each page's text individually
                    page_text = self._clean_extracted_text(text.strip())
                    if page_text:
                        full_text += page_text + "\n\n"
            
            doc.close()
            os.unlink(temp_path)
            
            return full_text.strip()
            
        except Exception as e:
            print(f"❌ PDF text extraction failed: {str(e)}")
            return ""
    
    def process_uploaded_files(self, uploaded_files) -> List[Dict[str, str]]:
        """Process all uploaded files using enhanced processing"""
        all_documents = []
        
        for file in uploaded_files:
            file_extension = file.name.split('.')[-1].lower()
            
            try:
                print(f"Processing file: {file.name}, Type: {file_extension}")
                
                if file_extension == 'pdf':
                    documents = self._process_pdf(file)
                elif file_extension in ['docx']:
                    documents = self._process_docx(file)
                elif file_extension == 'txt':
                    documents = self._process_txt(file)
                elif file_extension in ['png', 'jpg', 'jpeg']:
                    documents = self._process_image(file)
                else:
                    print(f"Unsupported file type: {file_extension}")
                    continue
                
                all_documents.extend(documents)
                print(f"✅ Processed {file.name}: extracted {len(documents)} text chunks")
                
            except Exception as e:
                print(f"❌ Error processing {file.name}: {str(e)}")
                continue
        
        return all_documents
    
    def _process_image(self, file) -> List[Dict[str, str]]:
        """Process images with Gemini Vision first, then OCR fallback"""
        print(f"🖼️ Processing image: {file.name}")
        
        # First try Gemini Vision with 2.5 models
        gemini_result = self._process_with_gemini_vision(file)
        if gemini_result and gemini_result[0]["content"].strip():
            print("✅ Successfully processed with Gemini Vision")
            return gemini_result
        
        # Fallback to enhanced OCR
        print("🔄 Using enhanced OCR fallback...")
        ocr_result = self._process_with_enhanced_ocr(file)
        if ocr_result and ocr_result[0]["content"].strip():
            print("✅ Successfully processed with enhanced OCR")
            return ocr_result
        
        print("❌ Both Gemini Vision and OCR failed")
        return []
    
    def _process_with_gemini_vision(self, file) -> List[Dict[str, str]]:
        """Process images using Gemini's vision capabilities"""
        try:
            model = self._get_working_model()
            if not model:
                return []
            
            # Reset file pointer
            file.seek(0)
            
            # Read the image file
            image_data = file.getvalue()
            
            # Create image part
            image_part = {
                "mime_type": f"image/{file.name.split('.')[-1].lower()}",
                "data": image_data
            }
            
            prompt = """Extract ALL text content from this image accurately. 
            Include:
            - UI text, buttons, labels
            - Window titles and menu text  
            - Error messages and notifications
            - Any visible text in the interface
            - Text in dialog boxes and tooltips
            
            Return the text exactly as it appears, preserving line breaks and formatting."""
            
            response = model.generate_content([image_part, prompt])
            
            if response.text and response.text.strip():
                # Clean the Gemini vision output too
                cleaned_text = self._clean_extracted_text(response.text.strip())
                return [{
                    "content": cleaned_text,
                    "metadata": {
                        "source": file.name, 
                        "type": "image", 
                        "method": "gemini_vision",
                        "file_size": len(image_data)
                    }
                }]
            else:
                return []
                
        except Exception as e:
            print(f"❌ Gemini Vision error: {str(e)}")
            return []
    
    def _process_with_enhanced_ocr(self, file) -> List[Dict[str, str]]:
        """Enhanced OCR specifically optimized for images"""
        try:
            # Open and preprocess the image
            image = Image.open(io.BytesIO(file.getvalue()))
            
            print(f"📐 Original image size: {image.size}, Mode: {image.mode}")
            
            # Enhanced preprocessing pipeline
            processed_image = self._preprocess_image(image)
            
            # Try multiple OCR configurations
            texts = []
            
            # Approach 1: Standard OCR
            text1 = pytesseract.image_to_string(processed_image, config='--oem 3 --psm 6')
            texts.append(text1)
            
            # Approach 2: Different PSM mode for sparse text
            text2 = pytesseract.image_to_string(processed_image, config='--oem 3 --psm 11')
            texts.append(text2)
            
            # Approach 3: Single text line mode
            text3 = pytesseract.image_to_string(processed_image, config='--oem 3 --psm 7')
            texts.append(text3)
            
            # Choose the best result
            best_text = ""
            for text in texts:
                clean_text = text.strip()
                if len(clean_text) > len(best_text):
                    best_text = clean_text
            
            if best_text:
                # Clean the OCR text aggressively
                cleaned_text = self._clean_extracted_text(best_text)
                print(f"📝 OCR extracted {len(cleaned_text)} characters")
                return [{
                    "content": cleaned_text,
                    "metadata": {
                        "source": file.name, 
                        "type": "image", 
                        "method": "enhanced_ocr",
                        "text_length": len(cleaned_text)
                    }
                }]
            else:
                return []
                
        except Exception as e:
            print(f"❌ Enhanced OCR error: {str(e)}")
            return []
    
    def _preprocess_image(self, image: Image.Image) -> Image.Image:
        """Enhanced preprocessing for images"""
        # Convert to RGB if necessary
        if image.mode != 'RGB':
            image = image.convert('RGB')
        
        # Resize if too small
        width, height = image.size
        if width < 800 or height < 600:
            scale_factor = max(800/width, 600/height)
            new_width = int(width * scale_factor)
            new_height = int(height * scale_factor)
            image = image.resize((new_width, new_height), Image.Resampling.LANCZOS)
            print(f"🔄 Resized image from {width}x{height} to {new_width}x{new_height}")
        
        # Enhance contrast
        enhancer = ImageEnhance.Contrast(image)
        image = enhancer.enhance(2.0)
        
        # Enhance sharpness
        enhancer = ImageEnhance.Sharpness(image)
        image = enhancer.enhance(2.0)
        
        # Convert to grayscale for better OCR
        image = image.convert('L')
        
        # Apply slight blur to reduce noise
        image = image.filter(ImageFilter.MedianFilter(3))
        
        # Enhance brightness
        enhancer = ImageEnhance.Brightness(image)
        image = enhancer.enhance(1.1)
        
        return image
    
    def _process_pdf(self, file) -> List[Dict[str, str]]:
        """Process PDF with clean text extraction"""
        try:
            # Extract clean text
            clean_text = self._extract_clean_pdf_text(file)
            
            if clean_text:
                return [{
                    "content": clean_text,
                    "metadata": {"source": file.name, "type": "pdf", "method": "clean_extraction"}
                }]
            else:
                # Fallback to OCR if direct extraction fails
                return self._process_pdf_with_ocr(file)
                
        except Exception as e:
            print(f"❌ PDF processing failed: {str(e)}")
            return self._process_pdf_with_ocr(file)
    
    def _process_pdf_with_ocr(self, file) -> List[Dict[str, str]]:
        """Fallback PDF processing using OCR"""
        documents = []
        full_text = ""
        
        try:
            with tempfile.NamedTemporaryFile(delete=False, suffix='.pdf') as tmp_file:
                tmp_file.write(file.getvalue())
                temp_path = tmp_file.name
            
            doc = fitz.open(temp_path)
            zoom = 2.0  # Higher zoom for better quality
            mat = fitz.Matrix(zoom, zoom)
            
            # Only process first 5 pages for speed
            max_pages = min(5, len(doc))
            for page_num in range(max_pages):
                page = doc.load_page(page_num)
                pix = page.getpixmap(matrix=mat)
                
                img_data = pix.tobytes("ppm")
                img = Image.open(io.BytesIO(img_data))
                
                # Preprocess the image
                processed_img = self._preprocess_image(img)
                text = pytesseract.image_to_string(processed_img)
                
                if text.strip():
                    # Clean OCR text
                    cleaned_text = self._clean_extracted_text(text.strip())
                    if cleaned_text:
                        full_text += cleaned_text + "\n\n"
            
            doc.close()
            os.unlink(temp_path)
            
            if full_text.strip():
                # Final cleanup
                final_text = self._clean_extracted_text(full_text.strip())
                documents.append({
                    "content": final_text,
                    "metadata": {"source": file.name, "type": "pdf", "method": "ocr_fallback"}
                })
                
        except Exception as e:
            print(f"❌ OCR PDF processing failed: {str(e)}")
        
        return documents
    
    def _process_docx(self, file) -> List[Dict[str, str]]:
        """Process DOCX files"""
        documents = []
        try:
            doc = Document(io.BytesIO(file.getvalue()))
            full_text = []
            
            for paragraph in doc.paragraphs:
                if paragraph.text.strip():
                    full_text.append(paragraph.text.strip())
            
            if full_text:
                content = "\n".join(full_text)
                # Clean DOCX text
                cleaned_content = self._clean_extracted_text(content)
                documents.append({
                    "content": cleaned_content,
                    "metadata": {"source": file.name, "type": "docx"}
                })
                
        except Exception as e:
            print(f"❌ Error processing DOCX {file.name}: {str(e)}")
        
        return documents
    
    def _process_txt(self, file) -> List[Dict[str, str]]:
        """Process TXT files"""
        documents = []
        try:
            text = file.getvalue().decode('utf-8')
            if text.strip():
                # Clean TXT text
                cleaned_text = self._clean_extracted_text(text.strip())
                documents.append({
                    "content": cleaned_text,
                    "metadata": {"source": file.name, "type": "txt"}
                })
        except Exception as e:
            print(f"❌ Error processing TXT {file.name}: {str(e)}")
        
        return documents