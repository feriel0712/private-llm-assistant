import shutil

from assistant.models import Document, Section
from assistant.retrieval.chunker import chunk_document
from assistant.retrieval.embedder import Embedder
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


alpha = make_doc("doc-alpha", "Alpha", age=65, partner="Banque Exemple")
beta = make_doc("doc-beta", "Beta", age=70, partner="Banque Test")

embedder = Embedder()
store = VectorStore(path=TEST_PATH)

for doc in (alpha, beta):
    chunks = chunk_document(doc)
    store.upsert(chunks, embedder.embed([c.embed_text for c in chunks]))

print(f"Après indexation : {store.count()} chunks (attendu : 6)")

# Idempotence : réindexer Alpha ne doit pas créer de doublons
chunks = chunk_document(alpha)
store.upsert(chunks, embedder.embed([c.embed_text for c in chunks]))
print(f"Après réindexation d'Alpha : {store.count()} chunks (attendu : 6)\n")

q_vec = embedder.embed(["Quel est l'âge limite ?"])[0]


def show(title, results):
    print(title)
    for chunk, score in results:
        print(f"  {score:.3f}  {chunk.product} / {chunk.section} / page {chunk.page}")
    print()


show("Sans filtre (top 3) :", store.query(q_vec, k=3))
show("Filtre Beta (top 3) :", store.query(q_vec, k=3, products=["Beta"]))
print("Tous les chunks d'Alpha :")
for c in store.get_by_products(["Alpha"]):
    print(f"  {c.chunk_id} : {c.section}")

store.delete_document("doc-alpha")
print(f"\nAprès suppression d'Alpha : {store.count()} chunks (attendu : 3)")

# Persistance : on rouvre la base comme si le programme avait redémarré
store2 = VectorStore(path=TEST_PATH)
print(f"Après réouverture : {store2.count()} chunks (attendu : 3)")