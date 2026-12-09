from dataclasses import dataclass, field

from assistant.models import Chunk, Passage
from assistant.retrieval.embedder import Embedder
from assistant.retrieval.product_catalog import ProductCatalog
from assistant.retrieval.vector_store import VectorStore
from assistant.retrieval.versions import VersionRegistry, extract_contract_date


@dataclass
class RetrievalResult:
    passages: list[Passage]  # numérotés S1, S2, ... (vide si rien de pertinent)
    mode: str  # "open" | "single" | "dated" | "versions" | "compare"
    products: list[str]  # produits réellement utilisés pour la recherche
    best_score: float  # meilleur score trouvé, utile pour calibrer le seuil
    found: bool  # False = aucun passage au-dessus du seuil
    contract_date: str | None = None  # "2024" ou "2024-03" si connue
    periods: dict[str, str] = field(default_factory=dict)  # doc_id -> "de janvier 2022 à mai 2024"
    notes: list[str] = field(default_factory=list)  # informations à afficher au commercial


class Retriever:
    def __init__(
        self,
        embedder: Embedder,
        store: VectorStore,
        catalog: ProductCatalog,
        registry: VersionRegistry,
        top_k: int = 5,
        min_score: float = 0.35,
        max_gap: float = 0.15,
        min_score_open: float = 0.48,
    ):
        self.embedder = embedder
        self.store = store
        self.catalog = catalog
        self.registry = registry
        self.top_k = top_k
        self.min_score = min_score
        self.max_gap = max_gap
        self.min_score_open = min_score_open  # seuil plus strict pour les questions sans produit cité

    def retrieve(
        self,
        question: str,
        active_products: list[str] | None = None,
        contract_date: str | None = None,
    ) -> RetrievalResult:
        # Produits et date cités dans la question, sinon ceux de la conversation
        products = self.catalog.detect(question) or (active_products or [])
        contract_date = extract_contract_date(question) or contract_date

        if len(products) >= 2:
            return self._compare(products, contract_date)

        if len(products) == 1:
            product = products[0]
            versions = self._versions_for(product, contract_date)
            if not versions:
                return RetrievalResult([], "single", products, 0.0, False, contract_date,
                                       notes=[f"Aucune version de {product} n'était en vigueur à cette date ({contract_date})."])
            doc_ids = [v["doc_id"] for v in versions]
            periods = {v["doc_id"]: self.registry.period_label(product, v) for v in versions}
            notes = []
            if len(self.registry.versions_of(product)) > 1 and not contract_date:
                notes.append("Plusieurs versions de cette fiche existent : réponse donnée pour chacune. "
                             "Précisez l'année de signature du contrat pour une réponse unique.")
            elif len(versions) > 1:
                notes.append("La fiche a changé pendant cette année : précisez le mois de signature du contrat.")

            if len(versions) > 1:
                mode = "versions"  # plusieurs versions possibles : une réponse par version
            elif len(self.registry.versions_of(product)) > 1:
                mode = "dated"  # une version choisie parmi plusieurs, selon la date du contrat
                notes.append(f"Réponse selon la version de la fiche en vigueur {periods[doc_ids[0]]}.")
            else:
                mode = "single"
            return self._search(question, doc_ids, mode, products, contract_date, periods, notes)

        # Aucun produit : recherche dans tout l'index
        return self._search(question, None, "open", [], contract_date, {}, [])

    def _versions_for(self, product: str, contract_date: str | None) -> list[dict]:
        if contract_date:
            return self.registry.select(product, contract_date)
        return self.registry.versions_of(product)

    def _search(self, question, doc_ids, mode, products, contract_date, periods, notes) -> RetrievalResult:
        vector = self.embedder.embed([question])[0]
        threshold = self.min_score_open if mode == "open" else self.min_score
        if doc_ids and len(doc_ids) > 1:
            # Une recherche par version, pour que chaque version ait ses passages
            results = []
            for doc_id in doc_ids:
                results += self._filter(self.store.query(vector, k=self.top_k, doc_ids=[doc_id]), threshold)
        else:
            results = self._filter(self.store.query(vector, k=self.top_k, doc_ids=doc_ids), threshold)
        best_score = max((score for _, score in results), default=0.0)
        passages = self._number(results)
        return RetrievalResult(passages, mode, products, best_score, bool(passages),
                               contract_date, periods, notes)

    def _filter(self, results: list[tuple[Chunk, float]], threshold: float) -> list[tuple[Chunk, float]]:
        if not results:
            return []
        best = max(score for _, score in results)
        return [(c, s) for c, s in results if s >= threshold and s >= best - self.max_gap]

    def _compare(self, products: list[str], contract_date: str | None) -> RetrievalResult:
        doc_ids, periods, notes = [], {}, []
        for product in products:
            versions = self.registry.select(product, contract_date) if contract_date else self.registry.latest(product)
            for v in versions:
                doc_ids.append(v["doc_id"])
                periods[v["doc_id"]] = self.registry.period_label(product, v)
        if not contract_date and any(len(self.registry.versions_of(p)) > 1 for p in products):
            notes.append("Comparaison faite sur les versions les plus récentes des fiches.")
        chunks = self.store.get_by_doc_ids(doc_ids) if doc_ids else []
        chunks.sort(key=lambda c: (c.product or "", c.valid_from or "", c.page or 0, c.chunk_id))
        passages = self._number([(c, 1.0) for c in chunks])
        return RetrievalResult(passages, "compare", products, 1.0 if passages else 0.0,
                               bool(passages), contract_date, periods, notes)

    @staticmethod
    def _number(results: list[tuple[Chunk, float]]) -> list[Passage]:
        return [Passage(source_id=f"S{i}", chunk=c, score=s) for i, (c, s) in enumerate(results, start=1)]