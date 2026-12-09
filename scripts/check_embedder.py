from assistant.models import Document, Section
from assistant.retrieval.chunker import chunk_document
from assistant.retrieval.embedder import Embedder

doc = Document(
    doc_id="abc123",
    source_file="fiche_alpha.pdf",
    doc_type="product_sheet",
    product="Alpha",
    updated_on=None,
    language="fr",
    sections=[
        Section(title="Partenaire", text="Banque Exemple", page=1),
        Section(title="Risque couvert", text="Décès et invalidité.", page=1),
        Section(
            title="Caractéristiques du produit",
            text="- Âge limite : 65 ans\n- Durée : 1 an renouvelable",
            page=2,
        ),
        Section(
            title="Formalités médicales",
            text="Aucun questionnaire médical jusqu'à 100 000 DA de capital.",
            page=2,
        ),
    ],
    issues=[],
)

chunks = chunk_document(doc)
embedder = Embedder()

vectors = embedder.embed([c.embed_text for c in chunks])
print(f"{len(chunks)} chunks -> {len(vectors)} vecteurs de dimension {len(vectors[0])}\n")


def cosine(a, b):
    dot = sum(x * y for x, y in zip(a, b))
    return dot / (sum(x * x for x in a) ** 0.5 * sum(y * y for y in b) ** 0.5)


questions = [
    "Quel est l'âge maximum pour souscrire ?",
    "Faut-il un questionnaire médical ?",
    "Qui est le partenaire ?",
    "Quelle est la capitale de la France ?",  # hors sujet : doit scorer bas
]

for q in questions:
    q_vec = embedder.embed([q])[0]
    ranked = sorted(
        ((cosine(q_vec, v), c) for v, c in zip(vectors, chunks)),
        key=lambda pair: pair[0],
        reverse=True,
    )
    print(f"Question : {q}")
    for score, c in ranked:
        print(f"  {score:.3f}  {c.section}")
    print()