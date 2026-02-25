import os
import chromadb
from dotenv import load_dotenv
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter

# Load the Google Gemini API Key from the local .env
load_dotenv()

class GeminiPipeline:
    def __init__(self):
        print("[Gemini] Initializing Google GenAI Embeddings (gemini-embedding-001)...")
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise ValueError("GEMINI_API_KEY not found in .env")
            
        self.embeddings = GoogleGenerativeAIEmbeddings(
            model="models/gemini-embedding-001", 
            google_api_key=api_key
        )
        
        print("[ChromaDB] Initializing local vector store...")
        self.chroma_client = chromadb.PersistentClient(path="./chroma_db")
        self.collection = self.chroma_client.get_or_create_collection(
            name="compliance_library_phase1",
            metadata={"hnsw:space": "cosine"}
        )

    def chunk_document(self, markdown_text: str):
        """Splits the massive markdown compliance doc into semantic header-based chunks."""
        headers_to_split_on = [("#", "Header_1"), ("##", "Header_2"), ("###", "Header_3")]
        
        md_splitter = MarkdownHeaderTextSplitter(headers_to_split_on=headers_to_split_on)
        splits = md_splitter.split_text(markdown_text)
        
        text_splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=150)
        final_splits = text_splitter.split_documents(splits)
        
        print(f"[Chunking] Generated {len(final_splits)} chunks.")
        return final_splits

    def ingest_to_local_db(self, documents, source_url: str):
        """Generates vectors via Gemini API and saves to local ChromaDB ($0 Azure Cost)."""
        texts = [doc.page_content for doc in documents]
        
        # Inject the source URL into the metadata for RAG citations later
        metadatas = []
        for doc in documents:
            meta = doc.metadata.copy()
            meta["source"] = source_url
            metadatas.append(meta)
            
        ids = [f"chunk_{source_url.split('/')[-1]}_{i}" for i in range(len(documents))]
        
        print(f"[Gemini] Embedding {len(texts)} chunks and saving to ChromaDB...")
        
        # Gemini Free Tier limit: 15 Requests Per Minute (RPM)
        # We process in batches of 10 chunks to be safe, with a 5-second delay between batches
        batch_size = 10
        delay_seconds = 5
        
        for i in range(0, len(texts), batch_size):
            batch_texts = texts[i:i+batch_size]
            batch_meta = metadatas[i:i+batch_size]
            batch_ids = ids[i:i+batch_size]
            
            print(f"  -> Processing batch {i//batch_size + 1}/{(len(texts) + batch_size - 1)//batch_size}...")
            
            try:
                # This could fail if we still hit the quota
                embeds = self.embeddings.embed_documents(batch_texts)
                
                self.collection.add(
                    embeddings=embeds,
                    documents=batch_texts,
                    metadatas=batch_meta,
                    ids=batch_ids
                )
                
                # Sleep to prevent 429 Too Many Requests
                if i + batch_size < len(texts):
                    # We only need to import time if we haven't already.
                    # It's cleaner to just use synchronous time.sleep here since this logic is sync anyway
                    import time
                    time.sleep(delay_seconds)
                    
            except Exception as e:
                print(f"  ❌ Failed to embed batch {i//batch_size + 1} due to Gemini API Error: {e}")
                print(f"  ⚠️ We will skip this batch and continue.")
                
        print("[ChromaDB] Ingestion complete.")
