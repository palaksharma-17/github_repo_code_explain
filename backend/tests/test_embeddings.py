"""Tests for SentenceTransformerEmbedder implementation."""

from unittest.mock import MagicMock

import numpy as np
import pytest

from app.embeddings.sentence_transformer import SentenceTransformerEmbedder


class TestSentenceTransformerEmbedder:
    """Unit tests for SentenceTransformer embedding wrapper."""

    def test_embed_texts_with_mock_model(self) -> None:
        mock_model = MagicMock()
        mock_model.get_sentence_embedding_dimension.return_value = 384
        # Simulate numpy array return from model.encode
        mock_model.encode.return_value = np.array(
            [
                [0.1] * 384,
                [0.2] * 384,
            ]
        )

        embedder = SentenceTransformerEmbedder(
            model_name="all-MiniLM-L6-v2",
            model_instance=mock_model,
        )

        assert embedder.dimension == 384
        assert embedder.model_name == "all-MiniLM-L6-v2"

        embeddings = embedder.embed_texts(["code chunk 1", "code chunk 2"])
        assert len(embeddings) == 2
        assert len(embeddings[0]) == 384
        assert len(embeddings[1]) == 384
        mock_model.encode.assert_called_once_with(
            ["code chunk 1", "code chunk 2"],
            normalize_embeddings=True,
            show_progress_bar=False,
        )

    def test_embed_empty_texts_returns_empty_list(self) -> None:
        mock_model = MagicMock()
        embedder = SentenceTransformerEmbedder(model_instance=mock_model)
        assert embedder.embed_texts([]) == []
        mock_model.encode.assert_not_called()

    def test_embed_query(self) -> None:
        mock_model = MagicMock()
        mock_model.encode.return_value = np.array([[0.5] * 384])
        embedder = SentenceTransformerEmbedder(model_instance=mock_model)

        vector = embedder.embed_query("how does authentication work?")
        assert len(vector) == 384
        assert vector[0] == pytest.approx(0.5)

    def test_embed_empty_query_raises(self) -> None:
        mock_model = MagicMock()
        embedder = SentenceTransformerEmbedder(model_instance=mock_model)
        with pytest.raises(ValueError, match="cannot be empty"):
            embedder.embed_query("   ")
