import chromadb

from assistant.models import Chunk


class VectorStore:
    """Encapsule ChromaDB : stockage persistant des chunks et de leurs vecteurs."""

    def __init__(
        self,
        path: str = "data/chroma",
        collection_name: str = "product_sheets",
        embedding_model: str = "bge-m3",
    ):
        self._client = chromadb.PersistentClient(path=path)
        self._collection = self._client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine", "embedding_model": embedding_model},
        )
        stored_model = (self._collection.metadata or {}).get("embedding_model")
        if stored_model != embedding_model:
            raise RuntimeError(
                f"L'index a été créé avec '{stored_model}', "
                f"mais le modèle demandé est '{embedding_model}'. "
                "Réindexez ou changez de modèle."
            )

    def count(self) -> int:
        return self._collection.count()

    def upsert(self, chunks: list[Chunk], vectors: list[list[float]]) -> None:
        """Ajoute ou met à jour les chunks (même chunk_id = pas de doublon)."""
        if not chunks:
            return
        self._collection.upsert(
            ids=[c.chunk_id for c in chunks],
            embeddings=vectors,
            documents=[c.text for c in chunks],
            metadatas=[
                {
                    "doc_id": c.doc_id,
                    "product": c.product or "",  # Chroma n'accepte pas None
                    "section": c.section,
                    "page": c.page,
                    "embed_text": c.embed_text,
                    "source_file": c.source_file,
                    "valid_from": c.valid_from or "",
                }
                for c in chunks
            ],
        )

    def query(
        self,
        vector: list[float],
        k: int = 5,
        products: list[str] | None = None,
        doc_ids: list[str] | None = None,
    ) -> list[tuple[Chunk, float]]:
        """Les k chunks les plus proches, avec un score de similarité (1 = identique).
        Filtre possible par produits, ou par versions précises (doc_ids)."""
        total = self.count()
        if total == 0:
            return []
        if doc_ids:
            where = {"doc_id": {"$in": doc_ids}}
        elif products:
            where = {"product": {"$in": products}}
        else:
            where = None
        result = self._collection.query(
            query_embeddings=[vector],
            n_results=min(k, total),
            where=where,
        )
        chunks = self._to_chunks(
            result["ids"][0], result["documents"][0], result["metadatas"][0]
        )
        # Distance cosinus de Chroma -> similarité
        scores = [1.0 - d for d in result["distances"][0]]
        return list(zip(chunks, scores))

    def get_by_products(self, products: list[str]) -> list[Chunk]:
        """Tous les chunks des produits donnés (pour les comparaisons)."""
        result = self._collection.get(where={"product": {"$in": products}})
        return self._to_chunks(result["ids"], result["documents"], result["metadatas"])

    def get_by_doc_ids(self, doc_ids: list[str]) -> list[Chunk]:
        """Tous les chunks de versions précises (pour les comparaisons)."""
        result = self._collection.get(where={"doc_id": {"$in": doc_ids}})
        return self._to_chunks(result["ids"], result["documents"], result["metadatas"])

    def delete_document(self, doc_id: str) -> None:
        """Supprime tous les chunks d'une fiche (avant de réindexer une nouvelle version)."""
        self._collection.delete(where={"doc_id": doc_id})

    def delete_source(self, source_file: str) -> None:
        """Supprime tous les chunks venant d'un fichier (avant de le réindexer)."""
        self._collection.delete(where={"source_file": source_file})

    def list_versions(self) -> dict[str, list[dict]]:
        """{produit: [{"valid_from", "doc_id", "source_file"}, ...]} trié de la plus ancienne à la plus récente."""
        result = self._collection.get(include=["metadatas"])
        versions: dict[str, dict[str, dict]] = {}
        for meta in result["metadatas"]:
            product = meta["product"] or "Non précisé"
            versions.setdefault(product, {})[meta["doc_id"]] = {
                "valid_from": meta.get("valid_from") or None,
                "doc_id": meta["doc_id"],
                "source_file": meta.get("source_file", ""),
            }
        return {
            product: sorted(docs.values(), key=lambda v: v["valid_from"] or "")
            for product, docs in sorted(versions.items())
        }

    @staticmethod
    def _to_chunks(ids, documents, metadatas) -> list[Chunk]:
        return [
            Chunk(
                chunk_id=chunk_id,
                doc_id=meta["doc_id"],
                product=meta["product"] or None,
                section=meta["section"],
                page=meta["page"],
                text=text,
                embed_text=meta["embed_text"],
                source_file=meta.get("source_file", ""),
                valid_from=meta.get("valid_from") or None,
            )
            for chunk_id, text, meta in zip(ids, documents, metadatas)
        ]