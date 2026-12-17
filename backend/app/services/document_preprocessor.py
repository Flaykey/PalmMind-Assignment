from fastapi import UploadFile ,File ,Form, HTTPException
from langchain_text_splitters import CharacterTextSplitter , RecursiveCharacterTextSplitter
from pathlib import Path
import pymupdf


chunk_size = 400
overlap = 80
async def extract_chunks(file : UploadFile = File(...) , strategy : str = Form(...)) -> tuple[list , int]:
    """
    Chunking based on the given strategy and file type
    """
    extension = Path(file.filename).suffix.lower()
    chunks = []
    if strategy == "fixed":
        text_splitter = CharacterTextSplitter(
            separator="",
            chunk_size = chunk_size,
            chunk_overlap = overlap,
            length_function = len,
            is_separator_regex=False
        )
    elif strategy == "recursive":
        text_splitter = RecursiveCharacterTextSplitter(
                chunk_size = chunk_size,
                chunk_overlap = overlap,
                separators=["\n\n", "\n", ". ", "? ", "! ", " ",""]
        )
    else:
        raise HTTPException(400,"INVALID STRATEGY")

    if extension == ".txt":
        contents = await file.read()
        text = contents.decode('utf-8')

        for chunk in text_splitter.split_text(text):
            chunks.append({
                "text": chunk,
                "page": None
            })
                  
    elif extension == ".pdf":
        contents = await file.read()
        doc = pymupdf.open(stream=contents,filetype="pdf")

        for page_number, page in enumerate(doc,start=1):
            text = page.get_text()
            page_chunks = text_splitter.split_text(text)
            for chunk in page_chunks:
                chunks.append({
                    "text" : chunk,
                    "page" : page_number
                })
        doc.close()
    else:
    
        raise HTTPException(400,"INVALID FILE FORMAT")
    
    chunks = [
        chunk for chunk in chunks
        if chunk["text"].strip()
    ]

    return (chunks , len(contents))