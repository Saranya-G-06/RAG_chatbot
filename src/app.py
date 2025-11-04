import streamlit as st
import os
import sys
import time
from dotenv import load_dotenv

# Set page config FIRST - before any other Streamlit commands
st.set_page_config(
    page_title="Gemini Document AI Assistant",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Add the src directory to Python path
sys.path.append(os.path.dirname(__file__))

# Load environment variables
load_dotenv()

try:
    from file_loader import EnhancedFileProcessor
    from embed_store import create_vector_store, search_similar_documents
    from llm_chat import get_gemini_response, initialize_gemini
except ImportError as e:
    st.error(f"❌ Import Error: {e}")
    st.error("Please make sure all required files are in the src directory.")
    st.stop()

def initialize_session_state():
    """Initialize session state variables"""
    if 'processed' not in st.session_state:
        st.session_state.processed = False
    if 'vector_store' not in st.session_state:
        st.session_state.vector_store = None
    if 'chat_history' not in st.session_state:
        st.session_state.chat_history = []
    if 'uploaded_files' not in st.session_state:
        st.session_state.uploaded_files = []
    if 'processing' not in st.session_state:
        st.session_state.processing = False
    if 'current_files_hash' not in st.session_state:
        st.session_state.current_files_hash = ""
    if 'file_processor' not in st.session_state:
        api_key = os.getenv('GEMINI_API_KEY')
        if not api_key:
            st.error("🔑 GEMINI_API_KEY not found in .env file.")
            st.stop()
        try:
            initialize_gemini()
            st.session_state.file_processor = EnhancedFileProcessor(api_key=api_key)
        except Exception as e:
            st.error(f"🚫 Failed to initialize Gemini client: {e}")
            st.stop()

def get_files_hash(uploaded_files):
    """Generate a unique hash for the current set of files"""
    import hashlib
    file_info = ""
    for file in uploaded_files:
        file_info += f"{file.name}_{len(file.getvalue())}"
    return hashlib.md5(file_info.encode()).hexdigest()

def main():
    # Custom CSS for professional colorful design
    st.markdown("""
    <style>
    .main-header {
        font-size: 2.5rem;
        font-weight: 700;
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        text-align: center;
        margin-bottom: 1rem;
    }
    .sub-header {
        font-size: 1.2rem;
        color: #4B5563;
        text-align: center;
        margin-bottom: 2rem;
    }
    .file-card {
        background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%);
        padding: 1rem;
        border-radius: 10px;
        color: white;
        margin: 0.5rem 0;
    }
    .status-card {
        background: linear-gradient(135deg, #4facfe 0%, #00f2fe 100%);
        padding: 1rem;
        border-radius: 10px;
        color: white;
        margin: 0.5rem 0;
    }
    .success-card {
        background: linear-gradient(135deg, #43e97b 0%, #38f9d7 100%);
        padding: 1rem;
        border-radius: 10px;
        color: white;
        margin: 0.5rem 0;
    }
    .warning-card {
        background: linear-gradient(135deg, #fa709a 0%, #fee140 100%);
        padding: 1rem;
        border-radius: 10px;
        color: white;
        margin: 0.5rem 0;
    }
    .sidebar-header {
        font-size: 1.5rem;
        font-weight: 600;
        color: #1F2937;
        margin-bottom: 1rem;
    }
    .chat-user {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white;
        padding: 1rem;
        border-radius: 15px 15px 5px 15px;
        margin: 0.5rem 0;
        max-width: 80%;
        margin-left: auto;
    }
    .chat-assistant {
        background: linear-gradient(135deg, #4facfe 0%, #00f2fe 100%);
        color: white;
        padding: 1rem;
        border-radius: 15px 15px 15px 5px;
        margin: 0.5rem 0;
        max-width: 80%;
        margin-right: auto;
    }
    .process-button {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%) !important;
        color: white !important;
        border: none !important;
        border-radius: 10px !important;
        padding: 0.5rem 1rem !important;
        font-weight: 600 !important;
    }
    .clear-button {
        background: linear-gradient(135deg, #fa709a 0%, #fee140 100%) !important;
        color: white !important;
        border: none !important;
        border-radius: 10px !important;
        padding: 0.5rem 1rem !important;
        font-weight: 600 !important;
    }
    .info-box {
        background: linear-gradient(135deg, #a8edea 0%, #fed6e3 100%);
        padding: 1rem;
        border-radius: 10px;
        border-left: 4px solid #667eea;
        margin: 0.5rem 0;
    }
    .stButton button {
        width: 100%;
    }
    </style>
    """, unsafe_allow_html=True)
    
    # Main header with gradient
    st.markdown('<h1 class="main-header">🤖 Gemini Document AI Assistant</h1>', unsafe_allow_html=True)
    st.markdown('<p class="sub-header">Transform your documents into conversational insights with AI-powered analysis</p>', unsafe_allow_html=True)
    
    initialize_session_state()
    
    # Sidebar with colorful design
    with st.sidebar:
        st.markdown('<div class="sidebar-header">📁 Document Management</div>', unsafe_allow_html=True)
        
        uploaded_files = st.file_uploader(
            "**Upload Your Documents**",
            type=['pdf', 'docx', 'txt', 'png', 'jpg', 'jpeg'],
            accept_multiple_files=True,
            help="Supported formats: PDF, Word, Text, Images"
        )
        
        # Check if files have changed
        current_files_hash = get_files_hash(uploaded_files) if uploaded_files else ""
        files_changed = current_files_hash != st.session_state.current_files_hash
        
        if uploaded_files and not st.session_state.processing:
            st.session_state.uploaded_files = uploaded_files
            
            # Show file info in colorful cards
            st.markdown("### 📄 Uploaded Documents")
            total_size = 0
            for file in uploaded_files:
                file_size = len(file.getvalue()) / 1024
                total_size += file_size
                file_type = file.name.split('.')[-1].upper()
                
                st.markdown(f"""
                <div class="file-card">
                    <strong>📄 {file.name}</strong><br>
                    <small>Size: {file_size:.1f} KB • Type: {file_type}</small>
                </div>
                """, unsafe_allow_html=True)
            
            # Total files info
            st.markdown(f"""
            <div class="info-box">
                <strong>📊 Summary</strong><br>
                Total Files: {len(uploaded_files)}<br>
                Total Size: {total_size:.1f} KB
            </div>
            """, unsafe_allow_html=True)
            
            # Show warning if files changed
            if files_changed and st.session_state.processed:
                st.markdown("""
                <div class="warning-card">
                    <strong>🔄 Files Updated</strong><br>
                    Please re-process to analyze the new documents
                </div>
                """, unsafe_allow_html=True)
            
            # Process button with custom styling
            if st.button("🚀 **Process & Analyze Documents**", use_container_width=True, type="primary"):
                st.session_state.processing = True
                st.session_state.current_files_hash = current_files_hash
                
                try:
                    # Create progress container
                    progress_bar = st.progress(0, text="🔄 Initializing document processing...")
                    
                    # Step 1: File processing
                    progress_bar.progress(25, text="📄 Extracting text from documents...")
                    documents = st.session_state.file_processor.process_uploaded_files(uploaded_files)
                    
                    if documents:
                        # Step 2: Create new vector store
                        progress_bar.progress(75, text="🔍 Building intelligent search index...")
                        
                        # Clear previous state
                        st.session_state.vector_store = None
                        st.session_state.chat_history = []
                        
                        # Create new vector store
                        vector_store = create_vector_store(documents)
                        st.session_state.vector_store = vector_store
                        st.session_state.processed = True
                        
                        # Complete progress
                        progress_bar.progress(100, text="✅ Analysis Complete!")
                        time.sleep(0.5)
                        
                        st.markdown(f"""
                        <div class="success-card">
                            <strong>✅ Analysis Complete!</strong><br>
                            Processed {len(documents)} content chunks<br>
                            Ready for intelligent queries
                        </div>
                        """, unsafe_allow_html=True)
                        
                        # Show processing summary
                        with st.expander("📊 **Processing Analytics**", expanded=True):
                            methods = {}
                            file_sources = {}
                            for doc in documents:
                                method = doc["metadata"].get("method", "unknown")
                                source = doc["metadata"].get("source", "unknown")
                                methods[method] = methods.get(method, 0) + 1
                                file_sources[source] = file_sources.get(source, 0) + 1
                            
                            st.write("**📈 Processing Methods:**")
                            for method, count in methods.items():
                                st.write(f"• {method}: {count} chunks")
                            
                            st.write("**📂 Document Sources:**")
                            for source, count in file_sources.items():
                                st.write(f"• {source}: {count} chunks")
                    else:
                        st.error("❌ No extractable content found in the uploaded documents.")
                        
                except Exception as e:
                    st.error(f"🚫 Processing error: {str(e)}")
                finally:
                    st.session_state.processing = False
        
        # Action buttons
        st.markdown("---")
        st.markdown("### ⚡ Quick Actions")
        col1, col2 = st.columns(2)
        with col1:
            if st.button("🗑️ **Clear Chat**", use_container_width=True):
                st.session_state.chat_history = []
                st.rerun()
        
        with col2:
            if st.button("🔄 **New Session**", use_container_width=True):
                for key in list(st.session_state.keys()):
                    del st.session_state[key]
                st.rerun()
        
        # Status panel
        st.markdown("---")
        st.markdown("### 📈 System Status")
        
        if st.session_state.processed:
            st.markdown("""
            <div class="success-card">
                <strong>✅ System Ready</strong><br>
                AI Assistant is online and ready
            </div>
            """, unsafe_allow_html=True)
            
            st.markdown(f"""
            <div class="info-box">
                <strong>📊 Current Session</strong><br>
                • Loaded Files: {len(st.session_state.uploaded_files)}<br>
                • Questions Asked: {len([m for m in st.session_state.chat_history if m['role'] == 'user'])}<br>
                • Search Index: Ready
            </div>
            """, unsafe_allow_html=True)
            
            # Show current files
            current_files = [file.name for file in st.session_state.uploaded_files]
            st.markdown("**📂 Active Documents:**")
            for file in current_files:
                st.write(f"• {file}")
                
        elif st.session_state.processing:
            st.markdown("""
            <div class="warning-card">
                <strong>🔄 Processing</strong><br>
                Analyzing your documents...
            </div>
            """, unsafe_allow_html=True)
        else:
            st.markdown("""
            <div class="status-card">
                <strong>📤 Awaiting Documents</strong><br>
                Upload files to begin analysis
            </div>
            """, unsafe_allow_html=True)
        
        # Features panel
        with st.expander("🌟 **AI Capabilities**", expanded=True):
            st.markdown("""
            <div style="background: linear-gradient(135deg, #e0c3fc 0%, #8ec5fc 100%); padding: 1rem; border-radius: 10px; color: #1F2937;">
            <strong>🤖 Powered by Gemini 2.5</strong><br><br>
            
            **📄 Document Intelligence:**
            • Multi-format support (PDF, DOCX, TXT, Images)<br>
            • Advanced text extraction<br>
            • Intelligent OCR capabilities<br><br>
            
            **🔍 Smart Features:**
            • Semantic search<br>
            • Context-aware responses<br>
            • Real-time analysis<br><br>
            
            **🎯 Professional Use:**
            • Document summarization<br>
            • Content analysis<br>
            • Knowledge extraction
            </div>
            """, unsafe_allow_html=True)
    
    # Main chat area
    st.markdown("### 💬 Intelligent Document Assistant")
    
    # Display current files info
    if st.session_state.processed and st.session_state.uploaded_files:
        current_files = [file.name for file in st.session_state.uploaded_files]
        st.markdown(f"""
        <div class="info-box">
            <strong>📋 Analyzing:</strong> {', '.join(current_files)}
        </div>
        """, unsafe_allow_html=True)
    
    # Chat history with styled messages - using Streamlit's native chat for better handling
    for message in st.session_state.chat_history:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
    
    # Chat input with context - SIMPLIFIED to prevent duplicates
    if prompt := st.chat_input("💭 Ask anything about your documents..."):
        if not st.session_state.processed:
            st.warning("📤 Please upload and process documents first!")
            st.stop()
        
        # Add user message to chat
        st.session_state.chat_history.append({"role": "user", "content": prompt})
        
        # Display user message immediately
        with st.chat_message("user"):
            st.markdown(prompt)
        
        # Get AI response - WITHOUT automatic rerun
        with st.chat_message("assistant"):
            with st.spinner("🔍 **Analyzing documents...**"):
                try:
                    # Search for relevant documents
                    relevant_docs = search_similar_documents(
                        st.session_state.vector_store, 
                        prompt, 
                        n_results=3
                    )
                    
                    # Show context info in expander
                    if relevant_docs:
                        with st.expander("📚 **Document Sources Used**", expanded=False):
                            for i, doc in enumerate(relevant_docs):
                                source = doc['metadata'].get('source', 'Unknown Document')
                                method = doc['metadata'].get('method', 'analysis')
                                preview = doc['content'][:120] + "..." if len(doc['content']) > 120 else doc['content']
                                
                                st.markdown(f"""
                                <div style="background: #f8f9fa; padding: 0.8rem; border-radius: 8px; margin: 0.5rem 0; border-left: 4px solid #667eea;">
                                    <strong>Source {i+1}: {source}</strong><br>
                                    <small>Method: {method}</small><br>
                                    <em>{preview}</em>
                                </div>
                                """, unsafe_allow_html=True)
                    
                    # Get response from Gemini
                    response = get_gemini_response(prompt, relevant_docs)
                    
                    # Display AI response
                    st.markdown(response)
                    
                    # Add AI response to chat history
                    st.session_state.chat_history.append({"role": "assistant", "content": response})
                    
                except Exception as e:
                    error_msg = f"🚫 Error generating response: {str(e)}"
                    st.markdown(error_msg)
                    st.session_state.chat_history.append({"role": "assistant", "content": error_msg})

    # Professional footer
    st.markdown("---")
    st.markdown("""
    <div style="text-align: center; color: #6B7280; padding: 1rem;">
        <strong>🚀 Powered by Gemini AI • Professional Document Analysis • Secure & Efficient</strong><br>
        <small>Transform your documents into actionable insights with cutting-edge AI technology</small>
    </div>
    """, unsafe_allow_html=True)

if __name__ == "__main__":
    main()