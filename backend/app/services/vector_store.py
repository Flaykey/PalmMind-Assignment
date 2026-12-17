from qdrant_client import QdrantClient , models
from uuid import uuid4

qdrant = QdrantClient(url="http://localhost:6333")
COLLECTION_NAME = "documents"
if not qdrant.collection_exists(COLLECTION_NAME):
    qdrant.create_collection(COLLECTION_NAME,
                             vectors_config=models.VectorParams(
                                 size=384,
                                 distance=models.Distance.COSINE
                             ))

def store_points(collection_name: str , chunks , embeddings , file_name, strategy):
    points = []
    document_id = str(uuid4())
    for i , (chunk, embedding) in enumerate(zip(chunks,embeddings)):
        points.append(
            models.PointStruct(
                id=str(uuid4()),
                vector=embedding.tolist(),
                payload={
                    "document_id" : document_id,
                    "filename" : file_name,
                    "chunk_index" : i,
                    "text" : chunk["text"],
                    "page" :chunk["page"],
                    "strategy" : strategy
                }
           )
        )  

    
    qdrant.upsert(
        collection_name=COLLECTION_NAME,
        points=points
    )
    return document_id