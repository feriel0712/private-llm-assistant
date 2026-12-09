from assistant.models import Document, Section
from assistant.retrieval.chunker import chunk_document

doc = Document(
    doc_id="abc123",
    source_file="fiche_alpha.pdf",
    doc_type="product_sheet",
    product="Alpha",
    updated_on="2026-01-15",
    language="fr",
    sections=[
        Section(title="Partenaire", text="  Banque Exemple  ", page=1),
        Section(title="Risque couvert", text="Décès et invalidité.", page=1),
        Section(title="Assurés", text="   ", page=1),  # vide : doit être ignorée
        Section(
            title="Caractéristiques du produit",
            text="- Âge limite : 65 ans\n- Durée : 1 an renouvelable",
            page=2,
        ),
    ],
    issues=[],
)

chunks = chunk_document(doc)

print(f"{len(chunks)} chunks (attendu : 3)\n")
for c in chunks:
    print(f"[{c.chunk_id}] {c.product} / {c.section} / page {c.page}")
    print(c.embed_text)
    print("-" * 40)

print("\n=== Test rubrique longue (max_chars=100) ===\n")

long_doc = Document(
    doc_id="xyz789",
    source_file="fiche_beta.pdf",
    doc_type="product_sheet",
    product="Beta",
    updated_on=None,
    language="fr",
    sections=[
        Section(
            title="Caractéristiques du produit",
            text=(
                "- Âge limite : 65 ans\n"
                "- Durée : 1 an renouvelable\n"
                "- Franchise : 30 jours\n"
                "- Formule individuelle : un seul assuré\n"
                "- Formule familiale : conjoint et enfants"
            ),
            page=2,
        )
    ],
    issues=[],
)

for c in chunk_document(long_doc, max_chars=100):
    print(f"[{c.chunk_id}] {len(c.text)} caractères")
    print(c.embed_text)
    print("-" * 40)