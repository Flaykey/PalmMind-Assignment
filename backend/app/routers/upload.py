from fastapi import APIRouter , UploadFile , File, Form , Depends, HTTPException
from sqlalchemy.orm import Session
from services.document_preprocessor import extract_chunks, chunk_size , overlap
from services.embedding import create_embeddings
from services.vector_store import store_points , COLLECTION_NAME
from database import getdb
from pathlib import Path
from model import Document
router = APIRouter()

@router.post("/upload")
async def upload_file(file : UploadFile = File(...) , strategy : str = Form(...), db: Session = Depends(getdb)):
    chunks , filesize = await extract_chunks(file=file,strategy=strategy)
    if not chunks:
        raise HTTPException(
        status_code=400,
        detail="Document contains no text"
    )
    extension =  Path(file.filename).suffix.lower()
    texts = [chunk["text"] for chunk in chunks]
    embeddings = create_embeddings(texts=texts)
    document_id = store_points(COLLECTION_NAME, chunks, embeddings, file.filename , strategy)
    
    document = Document(
        document_id = document_id,
        filename = file.filename,
        file_extension = extension,
        total_chunks = len(chunks),
        chunk_size = chunk_size,
        chunk_overlap = overlap,
        chunking_strategy = strategy,
        file_size = filesize,
    )
    db.add(document)
    db.commit()

    return {
    "document_id" : document_id,
    "filename" : file.filename,
    "total_chunks": len(chunks),
    "status": "stored"
    }

        