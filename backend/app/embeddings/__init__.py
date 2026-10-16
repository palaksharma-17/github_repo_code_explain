"""Embeddings package containing interfaces and model implementations."""

from app.embeddings.base import BaseEmbeddingModel
from app.embeddings.feature_embedder import LocalFeatureEmbedder
from app.embeddings.sentence_transformer import SentenceTransformerEmbedder

__all__ = [
    "BaseEmbeddingModel",
    "LocalFeatureEmbedder",
    "SentenceTransformerEmbedder",
]
