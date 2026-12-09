from assistant.config import get_settings
from assistant.generation.answerer import Answerer
from assistant.llm.client import OllamaLLM
from assistant.retrieval.embedder import Embedder
from assistant.retrieval.product_catalog import ProductCatalog
from assistant.retrieval.retriever import Retriever
from assistant.retrieval.vector_store import VectorStore
from assistant.retrieval.versions import VersionRegistry

settings = get_settings()
store = VectorStore(path=str(settings.data_dir / "chroma"))
versions = store.list_versions()  # lu depuis l'index : rien à écrire à la main

retriever = Retriever(Embedder(), store, ProductCatalog.from_names(list(versions)), VersionRegistry(versions))
answerer = Answerer(OllamaLLM())

cases = [
    # (titre, question, produits actifs, date de contrat mémorisée)
    ("1. Sans année : une réponse par version",
     "Quel est l'âge limite de couverture d'Alpha Santé ?", None, None),
    ("2. Contrat de 2021 : version de mars 2018",
     "Quel est l'âge limite de couverture d'Alpha Santé pour un contrat signé en 2021 ?", None, None),
    ("3. Contrat de 2024 : deux versions possibles",
     "Quelle est la carence d'Alpha Santé pour un contrat de 2024 ?", None, None),
    ("4. Août 2024 : version de juin 2024",
     "Quelle est la carence d'Alpha Santé pour un contrat signé en août 2024 ?", None, None),
    ("5. Question de suite : produit et année mémorisés (2019)",
     "Et la franchise ?", ["ALPHA SANTÉ"], "2019"),
    ("6. Delta, contrat de 2021",
     "Quel est le capital de la formule Confort de Delta pour un contrat de 2021 ?", None, None),
    ("7. Contrat antérieur au lancement",
     "Quelle est la carence d'Alpha Santé pour un contrat de 2016 ?", None, None),
]

for title, question, active_products, contract_date in cases:
    result = retriever.retrieve(question, active_products, contract_date)
    answer = answerer.answer(question, result)
    print(f"=== {title} ===")
    print(f"Q : {question}")
    print(f"recherche : mode={result.mode} | date={result.contract_date} | "
          f"versions={sorted(set(result.periods.values()))}")
    print(f"statut : {answer.status} | {answer.latency_ms} ms")
    print(f"R : {answer.text}")
    for p in answer.citations:
        c = p.chunk
        print(f"  {p.source_id} : {c.product} / {c.section} / page {c.page} / {result.periods.get(c.doc_id)}")
    for note in answer.notes:
        print(f"  ℹ️ {note}")
    if answer.warnings:
        print(f"  ⚠️ {answer.warnings}")
    print()
