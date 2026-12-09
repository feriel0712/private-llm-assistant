import shutil

from assistant.generation.answerer import Answerer
from assistant.llm.client import OllamaLLM
from assistant.models import Chunk, Document, Passage, Section
from assistant.retrieval.chunker import chunk_document
from assistant.retrieval.embedder import Embedder
from assistant.retrieval.product_catalog import ProductCatalog
from assistant.retrieval.retriever import RetrievalResult, Retriever
from assistant.retrieval.vector_store import VectorStore


def show(label: str, answer) -> None:
    print(f"=== {label} ===")
    print(f"statut : {answer.status} | {answer.latency_ms} ms")
    print(f"réponse : {answer.text}")
    for p in answer.citations:
        c = p.chunk
        print(f"  source {p.source_id} : {c.product} / {c.section} / page {c.page}")
    if answer.warnings:
        print(f"  ⚠️ {answer.warnings}")
    print()


# ---------- A. Faux LLM : les 4 chemins, instantanément ----------
print("########## A. FAUX LLM ##########\n")


class FakeLLM:
    def __init__(self, reply: str):
        self.reply = reply

    def generate(self, prompt: str, system_prompt: str | None = None) -> str:
        return self.reply


chunk = Chunk("c1", "doc-alpha", "Alpha", "Caractéristiques du produit", 2,
              "- Âge limite : 65 ans", "...")
found = RetrievalResult([Passage("S1", chunk, 0.63)], "single", ["Alpha"], 0.63, True)
nothing = RetrievalResult([], "open", [], 0.25, False)

show("A1. Bonne réponse", Answerer(FakeLLM("L'âge limite est de 65 ans [S1].")).answer("q", found))
show("A2. Chiffre inventé", Answerer(FakeLLM("L'âge limite est de 70 ans [S1].")).answer("q", found))
show("A3. Refus du LLM", Answerer(FakeLLM("INFORMATION_NON_DISPONIBLE")).answer("q", found))
show("A4. Rien trouvé", Answerer(FakeLLM("jamais appelé")).answer("q", nothing))


# ---------- B. Vraie chaîne : recherche + Qwen3 + contrôles ----------
print("########## B. VRAIE CHAÎNE ##########\n")

TEST_PATH = "data/chroma_test"
shutil.rmtree(TEST_PATH, ignore_errors=True)


def make_doc(doc_id: str, product: str, age: int, partner: str) -> Document:
    return Document(
        doc_id=doc_id, source_file=f"fiche_{product.lower()}.pdf",
        doc_type="product_sheet", product=product, updated_on=None, language="fr",
        sections=[
            Section(title="Partenaire", text=partner, page=1),
            Section(title="Risque couvert", text="Décès et invalidité.", page=1),
            Section(title="Caractéristiques du produit",
                    text=f"- Âge limite : {age} ans\n- Durée : 1 an renouvelable", page=2),
        ],
        issues=[],
    )


embedder = Embedder()
store = VectorStore(path=TEST_PATH)
for doc in (make_doc("doc-alpha", "Alpha", 65, "Banque Exemple"),
            make_doc("doc-beta", "Beta", 70, "Banque Test")):
    chunks = chunk_document(doc)
    store.upsert(chunks, embedder.embed([c.embed_text for c in chunks]))

retriever = Retriever(embedder, store, ProductCatalog({"Alpha": [], "Beta": []}))
answerer = Answerer(OllamaLLM())

for label, question in [
    ("B1. Question simple", "Quel est l'âge limite d'Alpha ?"),
    ("B2. Info absente", "Quel est le prix de Beta ?"),
    ("B3. Hors sujet", "Quelle est la capitale de la France ?"),
    ("B4. Comparaison", "Quelle différence entre Alpha et Beta ?"),
]:
    result = retriever.retrieve(question)
    show(f"{label} : {question}", answerer.answer(question, result))