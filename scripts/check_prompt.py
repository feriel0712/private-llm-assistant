from assistant.generation.prompts import build_prompt, clean_answer, is_full_refusal
from assistant.llm.client import OllamaLLM
from assistant.models import Chunk, Passage


def passage(sid: str, product: str, section: str, text: str) -> Passage:
    chunk = Chunk(
        chunk_id=sid, doc_id="demo", product=product, section=section,
        page=1, text=text, embed_text=text,
    )
    return Passage(source_id=sid, chunk=chunk, score=0.8)


passages = [
    passage("S1", "Alpha", "Caractéristiques du produit",
            "- Âge limite : 65 ans\n- Durée : 1 an renouvelable"),
    passage("S2", "Alpha", "Partenaire", "Banque Exemple"),
]

llm = OllamaLLM()

questions = [
    ("Réponse présente", "Quel est l'âge limite d'Alpha ?"),
    ("Absente : doit refuser", "Quel est le prix d'Alpha ?"),
    ("Moitié présente", "Quelle est la durée et la franchise d'Alpha ?"),
    ("Anglais", "What is the maximum age for Alpha?"),
]

for label, q in questions:
    system, user = build_prompt(q, passages)
    answer = clean_answer(llm.generate(prompt=user, system_prompt=system))
    print(f"=== {label} ===\nQ : {q}\nR : {answer}")
    print(f"Refus total : {is_full_refusal(answer)}\n")