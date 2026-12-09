
from assistant.models import Answer, Chunk, Passage

chunk = Chunk(
    chunk_id="demo-1",
    doc_id="demo",
    product="Alpha",
    section="Clientèle cible",
    page=1,
    text="Texte fictif.",
    embed_text="Produit : Alpha | Rubrique : Clientèle cible\nTexte fictif.",
)

passage = Passage(
    source_id="S1",
    chunk=chunk,
    score=0.82,
)

answer = Answer(
    status="answered",
    text="Réponse fictive [S1]",
    citations=[passage],
)

print(answer)
print("Sources citées :", [p.source_id for p in answer.citations])
print("Avertissements :", answer.warnings)
