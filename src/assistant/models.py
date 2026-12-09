
from dataclasses import dataclass, field
from typing import Literal

AnswerStatus = Literal["answered", "not_in_docs", "unverified", "rejected"]


@dataclass
class Section:
    """Une rubrique d'une fiche produit."""
    title: str
    text: str
    page: int | None


@dataclass
class Document:
    """Une fiche produit structurée."""
    doc_id: str
    source_file: str
    doc_type: str
    product: str | None
    updated_on: str | None
    language: str
    sections: list[Section]
    issues: list[str] = field(default_factory=list)
    valid_from: str | None = None  # "2024-06" : date d'entrée en vigueur de cette version


@dataclass
class Chunk:
    """Un morceau de texte indexé."""
    chunk_id: str
    doc_id: str
    product: str | None
    section: str
    page: int | None
    text: str
    embed_text: str
    source_file: str = ""
    valid_from: str | None = None  # version de la fiche d'origine, ex. "2024-06"


@dataclass
class Passage:
    """Un passage retrouvé pour répondre à une question."""
    source_id: str
    chunk: Chunk
    score: float


@dataclass
class Answer:
    """La réponse finale destinée au commercial."""
    status: AnswerStatus
    text: str
    citations: list[Passage] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    latency_ms: int = 0
    notes: list[str] = field(default_factory=list)  # infos pour le commercial (versions, date...)
