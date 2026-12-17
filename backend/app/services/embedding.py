from sentence_transformers import SentenceTransformer
import numpy as np
import torch
device = "cuda" if torch.cuda.is_available() else "cpu"
embedding_model = SentenceTransformer("all-MiniLM-L6-v2", device=device)


def create_embeddings(texts:list[str]) -> np.ndarray:
    """
    Generates an embedding for the given list of texts
    """
    embeddings = embedding_model.encode(
                            texts,
                            batch_size=32,
                            show_progress_bar=True,
                            convert_to_numpy=True,
                            normalize_embeddings=True)
    return embeddings