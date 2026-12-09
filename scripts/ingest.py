from assistant.config import get_settings
from assistant.ingestion.pdf_reader import read_product_sheet
from assistant.retrieval.chunker import chunk_document
from assistant.retrieval.embedder import Embedder
from assistant.retrieval.vector_store import VectorStore

settings = get_settings()
raw_dir = settings.data_dir / "raw"
store = VectorStore(path=str(settings.data_dir / "chroma"))
embedder = Embedder()

pdfs = sorted(raw_dir.glob("*.pdf"))
print(f"{len(pdfs)} PDF trouvés dans {raw_dir}\n")

skipped = []
for pdf in pdfs:
    doc = read_product_sheet(pdf)
    if doc.issues:
        skipped.append(pdf.name)
        print(f"⏭️  {pdf.name} ignorée : {doc.issues}")
        continue
    chunks = chunk_document(doc)
    store.delete_source(doc.source_file)  # retire l'ancienne version de ce fichier
    store.upsert(chunks, embedder.embed([c.embed_text for c in chunks]))
    print(f"✅ {pdf.name:<35} {doc.product} (en vigueur depuis {doc.valid_from}) : {len(chunks)} chunks")

print(f"\nIndex : {store.count()} chunks | fiches ignorées : {len(skipped)}\n")
print("Versions par produit :")
for product, versions in store.list_versions().items():
    dates = ", ".join(v["valid_from"] or "?" for v in versions)
    print(f"  {product:<22} {len(versions)} version(s) : {dates}")