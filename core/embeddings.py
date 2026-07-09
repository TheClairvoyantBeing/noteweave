"""Embeddings and Vector Database manager module."""

import json
from pathlib import Path
from typing import Any, Dict, List, Tuple

import chromadb
from core.utils import get_app_data_dir
from sentence_transformers import SentenceTransformer


class EmbeddingManager:
    """Manages sentence embedding calculations using SentenceTransformer."""

    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        """Initializes the EmbeddingManager.

        Args:
            model_name (str): SentenceTransformer model name. Defaults to 'all-MiniLM-L6-v2'.
        """
        assert isinstance(model_name, str), "Model name must be a string"
        assert len(model_name) > 0, "Model name cannot be empty"
        self.model_name = model_name
        self._model = None

    def _get_model(self) -> SentenceTransformer:
        """Lazily loads and returns the SentenceTransformer model instance.

        Returns:
            SentenceTransformer: The loaded embedding model.
        """
        if self._model is None:
            model_dir = get_app_data_dir() / "models"
            assert isinstance(model_dir, Path), "Model directory must be a Path"
            model_dir.mkdir(parents=True, exist_ok=True)
            # Downloads/caches model directly inside the user's NoteWeave AppData directory
            self._model = SentenceTransformer(
                self.model_name, cache_folder=str(model_dir)
            )
            assert self._model is not None, "SentenceTransformer initialization failed"
        return self._model

    def get_embedding(self, text: str) -> List[float]:
        """Generates a 384-dimensional dense vector embedding for the target text.

        Args:
            text (str): Input text content.

        Returns:
            List[float]: 384-dimensional float vector.
        """
        assert isinstance(text, str), "Input text parameter must be a string"
        assert len(text) > 0, "Input text parameter cannot be empty"
        model = self._get_model()
        embedding = model.encode(text)
        assert embedding is not None, "Encoding output failed"
        if hasattr(embedding, "tolist"):
            return embedding.tolist()
        return list(embedding)


class VectorStore:
    """Manages Chroma vector database collections and search matching."""

    def __init__(self, collection_name: str = "notes"):
        """Initializes the VectorStore with a persistent on-disk backend.

        Args:
            collection_name (str): The Chroma collection name. Defaults to 'notes'.
        """
        assert isinstance(collection_name, str), "Collection name must be a string"
        assert len(collection_name) > 0, "Collection name cannot be empty"
        self.collection_name = collection_name
        self._client = None
        self._collection = None

    def _get_client_and_collection(self) -> Tuple[chromadb.PersistentClient, Any]:
        """Lazily creates and returns the Chroma client and targets the notes collection.

        Returns:
            Tuple[PersistentClient, Collection]: Chroma client and targets collection.
        """
        if self._client is None:
            chroma_dir = get_app_data_dir() / "vectors" / "chroma"
            assert isinstance(chroma_dir, Path), "Chroma persistent path must be a Path"
            chroma_dir.parent.mkdir(parents=True, exist_ok=True)
            self._client = chromadb.PersistentClient(path=str(chroma_dir))
            assert (
                self._client is not None
            ), "Chroma PersistentClient initialization failed"

            # Configure collection to utilize Cosine Similarity space
            self._collection = self._client.get_or_create_collection(
                name=self.collection_name, metadata={"hnsw:space": "cosine"}
            )
            assert (
                self._collection is not None
            ), "Failed to get or create Chroma collection"
        return self._client, self._collection

    def upsert_note_vector(
        self,
        note_id: str,
        embedding: List[float],
        text: str,
        created_at: int,
        tags: List[str],
    ) -> None:
        """Adds or updates a note's text embedding and metadata in Chroma.

        Args:
            note_id (str): The unique notes SQLite UUID.
            embedding (List[float]): Calculated dense vector.
            text (str): Markdown text content.
            created_at (int): Unix timestamp.
            tags (List[str]): Note tags list.
        """
        assert isinstance(note_id, str), "Note ID must be a string"
        assert isinstance(embedding, list), "Embedding must be a list of floats"
        assert isinstance(text, str), "Text content must be a string"

        _, collection = self._get_client_and_collection()
        collection.upsert(
            ids=[note_id],
            embeddings=[embedding],
            metadatas=[{"created_at": created_at, "tags": json.dumps(tags)}],
            documents=[text],
        )

    def update_note_metadata(self, note_id: str, tags: List[str]) -> None:
        """Updates only the metadata (tags) of an existing note vector.

        Args:
            note_id (str): Notes SQLite UUID.
            tags (List[str]): Updated note tags list.
        """
        assert isinstance(note_id, str), "Note ID must be a string"
        assert isinstance(tags, list), "Tags must be a list of strings"

        _, collection = self._get_client_and_collection()
        try:
            collection.update(
                ids=[note_id],
                metadatas=[{"tags": json.dumps(tags)}],
            )
        except Exception:
            pass

    def delete_note_vector(self, note_id: str) -> None:
        """Removes a note vector from Chroma.

        Args:
            note_id (str): Notes SQLite UUID.
        """
        assert isinstance(note_id, str), "Note ID must be a string"
        assert len(note_id) > 0, "Note ID cannot be empty"

        _, collection = self._get_client_and_collection()
        # Chroma will raise an error if ID doesn't exist, wrap to avoid crashing
        try:
            collection.delete(ids=[note_id])
        except Exception:
            pass

    def get_all_embeddings(self) -> Dict[str, List[float]]:
        """Retrieves all note embeddings currently indexed in ChromaDB.

        Returns:
            Dict[str, List[float]]: Dictionary mapping note IDs to their embedding vectors.
        """
        assert self.collection_name is not None, "Collection name is required"

        _, collection = self._get_client_and_collection()
        try:
            results = collection.get(include=["embeddings"])
            if (
                results
                and "ids" in results
                and "embeddings" in results
                and results["embeddings"] is not None
                and len(results["embeddings"]) > 0
            ):
                MAX_EMBEDDINGS = 10000
                assert (
                    len(results["ids"]) < MAX_EMBEDDINGS
                ), "Exceeded maximum embeddings buffer limit"
                return {
                    results["ids"][i]: results["embeddings"][i]
                    for i in range(len(results["ids"]))
                }
        except Exception:
            pass
        return {}

    def query_similar_notes(
        self, query_embedding: List[float], limit: int = 5
    ) -> List[Dict[str, Any]]:
        """Queries Chroma for top-k similar notes.

        Args:
            query_embedding (List[float]): Embedded dense vector of the question.
            limit (int): Top-k results limit. Defaults to 5.

        Returns:
            List[Dict[str, Any]]: List of matching dict items:
                [{"id": "...", "distance": 0.12, "content": "..."}]
        """
        assert isinstance(
            query_embedding, list
        ), "Query embedding must be a list of floats"
        assert limit > 0, "Limit must be a positive integer"

        _, collection = self._get_client_and_collection()
        results = collection.query(
            query_embeddings=[query_embedding],
            n_results=limit,
        )

        matches = []
        if not results or "ids" not in results or not results["ids"]:
            return matches

        ids = results["ids"][0]
        distances = (
            results["distances"][0]
            if "distances" in results and results["distances"]
            else [0.0] * len(ids)
        )
        documents = (
            results["documents"][0]
            if "documents" in results and results["documents"]
            else [""] * len(ids)
        )

        MAX_RESULTS = 100
        assert len(ids) < MAX_RESULTS, "Matches result count exceeded limit"
        for idx in range(len(ids)):
            matches.append(
                {
                    "id": ids[idx],
                    "distance": distances[idx],
                    "content": documents[idx],
                }
            )
        return matches
