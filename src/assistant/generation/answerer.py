import time

from assistant.generation.guardrails import check_output, find_citations
from assistant.generation.prompts import build_prompt, clean_answer, is_full_refusal
from assistant.models import Answer
from assistant.retrieval.retriever import RetrievalResult

NOT_IN_DOCS_MESSAGE = "Cette information ne figure pas dans les fiches produits disponibles."


class Answerer:
    """Transforme des passages retrouvés en réponse vérifiée."""

    def __init__(self, llm):
        self.llm = llm  # tout objet qui a une méthode generate(prompt, system_prompt)

    def answer(self, question: str, retrieval: RetrievalResult) -> Answer:
        start = time.perf_counter()

        def elapsed_ms() -> int:
            return int((time.perf_counter() - start) * 1000)

        # Barrière 1 : rien d'assez proche dans les fiches -> on n'appelle pas le LLM
        if not retrieval.found:
            return Answer(status="not_in_docs", text=NOT_IN_DOCS_MESSAGE,
                          latency_ms=elapsed_ms(), notes=retrieval.notes)

        system, user = build_prompt(question, retrieval.passages, retrieval.mode, retrieval.periods)
        raw = self.llm.generate(prompt=user, system_prompt=system)

        # Barrière 2 : le LLM dit lui-même que l'information n'est pas dans les sources
        if is_full_refusal(raw):
            return Answer(status="not_in_docs", text=NOT_IN_DOCS_MESSAGE,
                          latency_ms=elapsed_ms(), notes=retrieval.notes)

        text = clean_answer(raw)

        # Barrière 3 : contrôle des citations et des chiffres par le code
        # Les chiffres de la question et des périodes de validité sont autorisés
        context = " ".join([question, *retrieval.periods.values()])
        verdict = check_output(text, retrieval.passages, context)
        cited_ids = find_citations(text)
        citations = [p for p in retrieval.passages if p.source_id in cited_ids]

        return Answer(
            status="answered" if verdict.ok else "unverified",
            text=text,
            citations=citations,
            warnings=verdict.warnings,
            latency_ms=elapsed_ms(),
            notes=retrieval.notes,
        )
