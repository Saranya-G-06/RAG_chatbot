import os
import google.generativeai as genai
from dotenv import load_dotenv
from typing import List, Dict

# Load environment variables
load_dotenv()

def initialize_gemini():
    """Initialize Gemini client with API key"""
    api_key = os.getenv('GEMINI_API_KEY')
    if not api_key:
        raise ValueError("GEMINI_API_KEY not found in environment variables")
    
    genai.configure(api_key=api_key)
    
    # List available models to see what's actually available
    try:
        models = genai.list_models()
        available_models = [model.name for model in models if 'generateContent' in model.supported_generation_methods]
        print("🔍 Available models for generateContent:")
        for model in available_models:
            print(f"  - {model}")
    except Exception as e:
        print(f"⚠️ Could not list models: {e}")
    
    return genai

def get_available_model():
    """Get the first available Gemini 2.5 model that works"""
    try:
        # Try Gemini 2.5 models first (latest)
        model_names = [
            'gemini-2.0-flash',        # Latest Flash model
            'gemini-1.5-flash',        # Stable Flash model
            'gemini-1.5-pro',          # Pro model
            'gemini-1.0-pro',          # Legacy pro
        ]
        
        for model_name in model_names:
            try:
                print(f"🔄 Trying model: {model_name}")
                model = genai.GenerativeModel(model_name)
                # Test with a simple prompt to see if it works
                test_response = model.generate_content("Hello")
                if test_response.text:
                    print(f"✅ Model {model_name} is working!")
                    return model
            except Exception as e:
                print(f"❌ Model {model_name} failed: {e}")
                continue
        
        # If no model works, raise error
        raise Exception("No working Gemini models found. Please check your API key and model availability.")
        
    except Exception as e:
        print(f"❌ All models failed: {e}")
        raise

def get_gemini_response(question: str, context_docs: List[Dict]) -> str:
    """Get response from Gemini based on context documents"""
    try:
        # Prepare context from similar documents
        context_text = "\n\n".join([doc["content"] for doc in context_docs])
        
        # Create prompt with context
        prompt = f"""
        Based strictly on the following context from uploaded documents, please answer the user's question.
        If the context doesn't contain relevant information to answer the question, clearly state that the answer cannot be found in the provided documents.
        
        Context from documents:
        {context_text}
        
        User question: {question}
        
        Please provide a helpful and accurate answer based only on the context provided.
        If referring to specific parts of documents, mention which document or page the information came from when possible.
        """
        
        # Get available model
        model = get_available_model()
        
        # Generate response
        response = model.generate_content(prompt)
        
        return response.text
        
    except Exception as e:
        return f"Error generating response: {str(e)}. Please check your API key and model availability."