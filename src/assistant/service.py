import re

from assistant.config import get_settings
from assistant.conversation.store import ConversationStore
from assistant.generation.answerer import Answerer
from assistant.generation.guardrails import check_input
from assistant.llm.client import OllamaLLM
from assistant.models import Answer
from assistant.retrieval.embedder import Embedder
from assistant.retrieval.product_catalog import ProductCatalog
from assistant.retrieval.retriever import Retriever
from assistant.retrieval.vector_store import VectorStore
from assistant.retrieval.versions import VersionRegistry, extract_contract_date


# Politesse et questions sur l'assistant : réponse fixe, sans recherche ni LLM
SMALL_TALK_RE = re.compile(
    r"^\s*(bonjour|bonsoir|salut|hello|hi|merci|qui es[- ]tu|tu es (qui|quoi)|t'es (qui|quoi)"
    r"|c'est quoi ce (bot|chatbot|chat)|que (peux|sais)[- ]tu faire|tu (peux|sais) faire quoi|aide|help)\b",
    re.IGNORECASE,
)
PRESENTATION = (
    "Je suis l'assistant interne des commerciaux. Je réponds aux questions sur les fiches produits "
    "(garanties, conditions, âges, carences, formalités…) en citant mes sources, et je peux comparer "
    "des produits. Indiquez le produit concerné et, s'il existe en plusieurs versions, "
    "l'année de signature du contrat."
)


class ChatService:
    """Point d'entrée unique : une question entre, une réponse vérifiée et mémorisée sort."""

    def __init__(self, retriever: Retriever, answerer: Answerer, store: ConversationStore):
        self.retriever = retriever
        self.answerer = answerer
        self.store = store
        self.last_retrieval = None  # résultat de la dernière recherche (utile pour l'évaluation)

    def new_conversation(self, user_id: str = "local") -> str:
        return self.store.create(user_id)

    def ask(self, conv_id: str, question: str) -> Answer:
        self.last_retrieval = None
        # Barrière 0 : question vide, trop longue ou tentative de manipulation
        verdict = check_input(question)
        if not verdict.ok:
            answer = Answer(status="rejected", text=verdict.warnings[0])
            self._save(conv_id, question, answer)
            return answer

        # Politesse ou question sur l'assistant (phrase courte, aucun produit cité)
        if (SMALL_TALK_RE.match(question) and len(question.split()) <= 5
                and not self.retriever.catalog.detect(question)):
            answer = Answer(status="answered", text=PRESENTATION)
            self._save(conv_id, question, answer)
            return answer

        products, contract_date = self.store.get_state(conv_id)

        # Si la question change de produit sans donner de date, l'ancienne date ne s'applique plus :
        # c'est sans doute le contrat d'un autre produit.
        cited = self.retriever.catalog.detect(question)
        if cited and cited != products and not extract_contract_date(question):
            contract_date = None

        result = self.retriever.retrieve(question, products, contract_date)
        self.last_retrieval = result
        answer = self.answerer.answer(question, result)

        # Mémoire pour la prochaine question
        self.store.set_state(conv_id, result.products or products, result.contract_date)
        self._save(conv_id, question, answer)
        return answer

    def _save(self, conv_id: str, question: str, answer: Answer) -> None:
        self.store.add_message(conv_id, "user", question)
        self.store.add_message(conv_id, "assistant", answer.text, answer)


def build_service(db_name: str = "app.db") -> ChatService:
    """Assemble tous les composants à partir de la configuration (.env).
    db_name : base SQLite des conversations (l'évaluation utilise sa propre base)."""
    settings = get_settings()
    vector_store = VectorStore(path=str(settings.data_dir / "chroma"))
    versions = vector_store.list_versions()
    retriever = Retriever(
        Embedder(),
        vector_store,
        ProductCatalog.from_names(list(versions)),
        VersionRegistry(versions),
    )
    answerer = Answerer(OllamaLLM())
    store = ConversationStore(settings.data_dir / db_name)
    return ChatService(retriever, answerer, store)
