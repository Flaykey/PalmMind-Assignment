from fastapi import FastAPI,UploadFile,File,Form,HTTPException,Depends
from pathlib import Path
from langchain_text_splitters import RecursiveCharacterTextSplitter
from sentence_transformers import SentenceTransformer
import torch
from qdrant_client import QdrantClient , models
from uuid import uuid4

from sqlalchemy.orm import Session
from database import engine , Base , getdb
import model
from model import Document
device = "cuda" if torch.cuda.is_available() else "cpu"



app = FastAPI()
embedding_model = SentenceTransformer("all-MiniLM-L6-v2", device=device)
qdrant = QdrantClient(url="http://localhost:6333")

collection_name = "documents"

Base.metadata.create_all(bind=engine)

if not qdrant.collection_exists(collection_name):
    qdrant.create_collection(collection_name,
                             vectors_config=models.VectorParams(
                                 size=384,
                                 distance=models.Distance.COSINE
                             ))



@app.get("/")
def home():
    return "hello world"


@app.post("/upload")
async def upload_file(file : UploadFile = File(...) , strategy : str = Form(...), db: Session = Depends(getdb)):
    extension = Path(file.filename).suffix.lower()
    print("Upload endpoint reached", flush=True)
    if extension == ".txt":
        contents = await file.read()
        text = contents.decode('utf-8')

        chunk_size = 128
        overlap = 32
        step_size = chunk_size - overlap
        chunks = []
        if strategy == "fixed":
            for i in range(0 , len(text), step_size):
                chunks.append(text[i:chunk_size+i])
        elif strategy == "recursive":
            text_splitter = RecursiveCharacterTextSplitter(
                chunk_size = chunk_size,
                chunk_overlap = overlap,
                separators=["\n\n", "\n", ".", "?", "!", " ",""]
            )

            chunks = text_splitter.split_text(text)
        else:
            raise HTTPException(400,"INVALID STRATEGY")
        if not chunks:
            raise HTTPException(
            status_code=400,
            detail="Document contains no text"
        )
        embeddings = embedding_model.encode(
                        chunks,
                        batch_size=32,
                        show_progress_bar=True,
                        convert_to_numpy=True,
                        normalize_embeddings=True
                    )
        


        points = []
        document_id = str(uuid4())
        for i , (chunk, embedding) in enumerate(zip(chunks,embeddings)):
            points.append(
                models.PointStruct(
                    id=str(uuid4()),
                    vector=embedding.tolist(),
                    payload={
                        "document_id" : document_id,
                        "filename" : file.filename,
                        "chunk_index" : i,
                        "text" : chunk,
                        "strategy" : strategy
                    }
               )
            )
                

        qdrant.upsert(
        collection_name=collection_name,
        points=points
        
        )

        document = Document(
            document_id = document_id,
            filename = file.filename,
            file_extension = extension,
            total_chunks = len(chunks),
            chunk_size = chunk_size,
            chunk_overlap = overlap,
            chunking_strategy = strategy,
            file_size = len(contents),
        )
        db.add(document)
        db.commit()

        return {
            "document_id" : document_id,
            "filename" : file.filename,
            "total_chunks": len(chunks),
            "status": "stored"
        }

    return {"error": "File type not suppoerted"}
