import ollama

from assistant.config import get_settings


class Embedder:
    """Transforme des textes en vecteurs via Ollama (modèle et URL lus dans .env par défaut)."""

    def __init__(
        self,
        model: str | None = None,
        base_url: str | None = None,
        batch_size: int = 32,
    ):
        settings = get_settings()
        self.model = model or settings.embed_model
        self.batch_size = batch_size
        self._client = ollama.Client(host=base_url or settings.ollama_base_url)

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Un vecteur par texte, dans le même ordre."""
        vectors: list[list[float]] = []
        for start in range(0, len(texts), self.batch_size):
            batch = texts[start : start + self.batch_size]
            response = self._client.embed(model=self.model, input=batch)
            vectors.extend(response["embeddings"])
        if len(vectors) != len(texts):
            raise RuntimeError(
                f"{len(texts)} textes envoyés, {len(vectors)} vecteurs reçus"
            )
        return vectors
