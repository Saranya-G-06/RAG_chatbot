import os
from typing import List, Dict
import chromadb
from chromadb.config import Settings
import numpy as np
import hashlib
import shutil

class FastVectorStore:
    def __init__(self, persist_directory: str = "./chroma_db", collection_name: str = None):
        self.persist_directory = persist_directory
        self.collection_name = collection_name or f"documents_{hashlib.md5(str(os.urandom(16)).encode()).hexdigest()[:10]}"
        
        # Clear previous data to avoid mixing documents
        if os.path.exists(persist_directory):
            try:
                shutil.rmtree(persist_directory)
                print("🔄 Cleared previous vector store data")
            except Exception as e:
                print(f"⚠️ Could not clear vector store: {e}")
        
        self.client = chromadb.PersistentClient(
            path=persist_directory,
            settings=Settings(anonymized_telemetry=False)
        )
        
        # Create a unique collection for this session
        self.collection = self.client.get_or_create_collection(
            name=self.collection_name,
            metadata={"description": "Temporary document embeddings for current session"}
        )
        
        print(f"✅ Created new vector store: {self.collection_name}")
    
    def add_documents(self, documents: List[Dict[str, str]]):
        """Add documents to vector store with SIMPLE embeddings"""
        if not documents:
            return
        
        print(f"🔄 Creating embeddings for {len(documents)} documents...")
        
        texts = [doc["content"] for doc in documents]
        metadatas = [doc["metadata"] for doc in documents]
        
        # Generate SIMPLE embeddings (no model download)
        embeddings = []
        for i, text in enumerate(texts):
            # Use simple hash-based embeddings for instant processing
            embedding = self._text_to_embedding(text)
            embeddings.append(embedding)
        
        # Generate unique IDs based on content and timestamp
        current_time = str(hashlib.md5(str(time.time()).encode()).hexdigest()[:8])
        ids = [f"doc_{current_time}_{i}" for i in range(len(texts))]
        
        # Add to collection
        self.collection.add(
            embeddings=embeddings,
            documents=texts,
            metadatas=metadatas,
            ids=ids
        )
        
        print(f"✅ Added {len(documents)} documents to vector store")
    
    def _text_to_embedding(self, text: str) -> List[float]:
        """Convert text to simple embedding without model download"""
        # Simple character frequency-based embedding
        embedding = [0] * 256  # Fixed size embedding
        
        # Use character frequencies as simple embedding
        for char in text[:1000]:  # Use first 1000 chars for speed
            if ord(char) < 256:
                embedding[ord(char)] += 0.01
        
        # Normalize
        norm = np.linalg.norm(embedding)
        if norm > 0:
            embedding = [x / norm for x in embedding]
        
        return embedding
    
    def search(self, query: str, n_results: int = 3) -> List[Dict]:
        """Search for similar documents"""
        # Generate query embedding using same method
        query_embedding = self._text_to_embedding(query)
        
        # Search in collection
        try:
            results = self.collection.query(
                query_embeddings=[query_embedding],
                n_results=n_results
            )
            
            # Format results
            similar_docs = []
            if results['documents'] and len(results['documents']) > 0:
                for i, doc in enumerate(results['documents'][0]):
                    similar_docs.append({
                        "content": doc,
                        "metadata": results['metadatas'][0][i] if results['metadatas'] else {},
                        "distance": results['distances'][0][i] if results['distances'] else 0
                    })
            
            return similar_docs
            
        except Exception as e:
            print(f"❌ Search error: {e}")
            return []
    
    def get_document_count(self) -> int:
        """Get number of documents in the collection"""
        try:
            return self.collection.count()
        except:
            return 0
    
    def clear_collection(self):
        """Clear all documents from the collection"""
        try:
            self.collection.delete(where={})
            print("✅ Cleared all documents from vector store")
        except Exception as e:
            print(f"⚠️ Could not clear collection: {e}")

def create_vector_store(documents: List[Dict[str, str]]) -> FastVectorStore:
    """Create and populate vector store with documents - CLEARS PREVIOUS DATA"""
    vector_store = FastVectorStore()
    
    if documents:
        vector_store.add_documents(documents)
        print(f"📊 Vector store now contains {vector_store.get_document_count()} documents")
    else:
        print("⚠️ No documents to add to vector store")
    
    return vector_store

def search_similar_documents(vector_store: FastVectorStore, query: str, n_results: int = 3) -> List[Dict]:
    """Search for documents similar to the query"""
    return vector_store.search(query, n_results)

# Import time for unique IDs
import time