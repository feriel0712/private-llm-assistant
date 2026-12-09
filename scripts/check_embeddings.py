import math

import ollama

MODEL = "bge-m3"

texts = {
    "chunk_age": (
        "Produit : Alpha\nRubrique : Caractéristiques du produit\n"
        "- Âge limite : 65 ans\n- Durée : 1 an renouvelable"
    ),
    "chunk_partenaire": "Produit : Alpha\nRubrique : Partenaire\nBanque Exemple",
    "q_fr": "Quel est l'âge maximum pour souscrire ?",
    "q_en": "What is the maximum age to subscribe?",
    "q_ar": "ما هو الحد الأقصى للسن للاشتراك؟",
}


def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    return dot / (norm_a * norm_b)


response = ollama.embed(model=MODEL, input=list(texts.values()))
vectors = dict(zip(texts.keys(), response["embeddings"]))

print(f"Dimension des vecteurs : {len(vectors['q_fr'])}\n")

for q in ("q_fr", "q_en", "q_ar"):
    print(f"Question {q} :")
    print(f"  vs chunk_age        : {cosine(vectors[q], vectors['chunk_age']):.3f}")
    print(f"  vs chunk_partenaire : {cosine(vectors[q], vectors['chunk_partenaire']):.3f}")