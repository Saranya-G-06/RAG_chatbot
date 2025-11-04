# Gemini File Chatbot

A powerful chatbot that uses Google's Gemini 1.5 Pro to answer questions based on your uploaded files (PDF, DOCX, TXT, PNG, JPG).

## 🚀 Features

- Upload multiple file types (PDF, DOCX, TXT, PNG, JPG)
- Automatic text extraction with OCR for images
- Vector-based semantic search
- Contextual answers using Gemini 1.5 Pro
- Simple web interface

## 📋 Prerequisites

1. **Python 3.10+** installed
2. **Tesseract OCR** installed:
   - Download from: https://github.com/UB-Mannheim/tesseract/wiki
   - Add install path (e.g., `C:\Program Files\Tesseract-OCR\`) to Windows PATH
   - Verify installation: `tesseract --version`

## ⚡ Quick Start

### Method 1: Using Batch File (Recommended)
1. Double-click `run_app.bat`
2. Wait for installation and automatic launch

### Method 2: Manual Setup
```cmd
# Create virtual environment
python -m venv venv

# Activate virtual environment
venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Set your Gemini API key in .env file
echo GEMINI_API_KEY=AIzaSyCbMV3R3pzfsKEC0YAZNUPzh4OVsZPgsgg > .env

# Run the application
streamlit run src/app.py