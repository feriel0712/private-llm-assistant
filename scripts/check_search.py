from assistant.config import get_settings
from assistant.retrieval.embedder import Embedder
from assistant.retrieval.vector_store import VectorStore

store = VectorStore(path=str(get_settings().data_dir / "chroma"))
embedder = Embedder()

# La version de Delta en vigueur depuis mars 2025
delta = store.list_versions()["DELTA PRÉVOYANCE"]
doc_id = [v["doc_id"] for v in delta if v["valid_from"] == "2025-03"][0]

for question in [
    "Quelle est la carence pour un contrat de 2026 ?",
    "Quelle est la carence ?",
]:
    vector = embedder.embed([question])[0]
    print(f"=== {question}")
    for chunk, score in store.query(vector, k=13, doc_ids=[doc_id]):
        flag = "  <-- contient la carence" if "carence" in chunk.text.lower() else ""
        print(f"  {score:.3f}  {chunk.section}{flag}")
    print()