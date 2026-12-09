import shutil
from assistant.retrieval.product_catalog import ProductCatalog

from assistant.models import Document, Section
from assistant.retrieval.chunker import chunk_document
from assistant.retrieval.embedder import Embedder
from assistant.retrieval.retriever import Retriever
from assistant.retrieval.vector_store import VectorStore

TEST_PATH = "data/chroma_test"
shutil.rmtree(TEST_PATH, ignore_errors=True)


def make_doc(doc_id: str, product: str, age: int, partner: str) -> Document:
    return Document(
        doc_id=doc_id,
        source_file=f"fiche_{product.lower()}.pdf",
        doc_type="product_sheet",
        product=product,
        updated_on=None,
        language="fr",
        sections=[
            Section(title="Partenaire", text=partner, page=1),
            Section(title="Risque couvert", text="Décès et invalidité.", page=1),
            Section(
                title="Caractéristiques du produit",
                text=f"- Âge limite : {age} ans\n- Durée : 1 an renouvelable",
                page=2,
            ),
        ],
        issues=[],
    )


embedder = Embedder()
store = VectorStore(path=TEST_PATH)
for doc in (
    make_doc("doc-alpha", "Alpha", 65, "Banque Exemple"),
    make_doc("doc-beta", "Beta", 70, "Banque Test"),
):
    chunks = chunk_document(doc)
    store.upsert(chunks, embedder.embed([c.embed_text for c in chunks]))

catalog = ProductCatalog({"Alpha": [], "Beta": []})
retriever = Retriever(embedder, store, catalog, top_k=5, min_score=0.35)


def show(title: str, question: str, active_products=None):
    result = retriever.retrieve(question, active_products)
    print(f"=== {title} ===")
    print(f"Question : {question} | produits actifs : {active_products}")
    print(
        f"mode={result.mode} | produits={result.products} | "
        f"meilleur score={result.best_score:.3f} | trouvé={result.found}"
    )
    for p in result.passages:
        print(f"  {p.source_id}  {p.score:.3f}  {p.chunk.product} / {p.chunk.section}")
    print()


show("1. Produit cité", "Quel est l'âge limite d'Alpha ?")
show("2. Deux produits cités", "Quelle différence entre Alpha et Beta ?")
show("3. Question de suite", "Et l'âge limite ?", active_products=["Beta"])
show("4. Sans produit ni historique", "Et l'âge limite ?")
show("5. Produit cité prioritaire", "Quel est l'âge limite de Beta ?", active_products=["Alpha"])
show("6. Hors sujet", "Quelle est la capitale de la France ?")