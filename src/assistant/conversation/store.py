import json
import sqlite3
import uuid
from datetime import datetime
from pathlib import Path

from assistant.models import Answer

SCHEMA = """
CREATE TABLE IF NOT EXISTS conversations (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    created_at TEXT NOT NULL,
    active_products TEXT NOT NULL DEFAULT '[]',  -- liste JSON
    contract_date TEXT                           -- "2021" ou "2024-08"
);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id TEXT NOT NULL REFERENCES conversations(id),
    role TEXT NOT NULL,                          -- "user" ou "assistant"
    content TEXT NOT NULL,
    status TEXT,                                 -- statut de la réponse (assistant seulement)
    sources TEXT,                                -- liste JSON des sources citées
    extra TEXT,                                  -- JSON : notes, avertissements, temps de réponse
    created_at TEXT NOT NULL
);
"""


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


class ConversationStore:
    """Conversations, messages et « mémoire » (produits actifs, date du contrat) dans SQLite."""

    def __init__(self, path: str | Path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._db.executescript(SCHEMA)
        # Base créée avec une version précédente : on ajoute la colonne manquante
        columns = [row["name"] for row in self._db.execute("PRAGMA table_info(messages)")]
        if "extra" not in columns:
            self._db.execute("ALTER TABLE messages ADD COLUMN extra TEXT")
            self._db.commit()

    def create(self, user_id: str = "local") -> str:
        conv_id = uuid.uuid4().hex[:12]
        self._db.execute(
            "INSERT INTO conversations (id, user_id, created_at) VALUES (?, ?, ?)",
            (conv_id, user_id, _now()),
        )
        self._db.commit()
        return conv_id

    def get_state(self, conv_id: str) -> tuple[list[str], str | None]:
        row = self._db.execute(
            "SELECT active_products, contract_date FROM conversations WHERE id = ?", (conv_id,)
        ).fetchone()
        if row is None:
            raise KeyError(f"Conversation inconnue : {conv_id}")
        return json.loads(row["active_products"]), row["contract_date"]

    def set_state(self, conv_id: str, products: list[str], contract_date: str | None) -> None:
        self._db.execute(
            "UPDATE conversations SET active_products = ?, contract_date = ? WHERE id = ?",
            (json.dumps(products, ensure_ascii=False), contract_date, conv_id),
        )
        self._db.commit()

    def add_message(self, conv_id: str, role: str, content: str, answer: Answer | None = None) -> None:
        sources = extra = None
        if answer is not None:
            extra = json.dumps(
                {"notes": answer.notes, "warnings": answer.warnings, "latency_ms": answer.latency_ms},
                ensure_ascii=False,
            )
            sources = json.dumps(
                [
                    {"id": p.source_id, "product": p.chunk.product, "section": p.chunk.section,
                     "page": p.chunk.page, "file": p.chunk.source_file, "valid_from": p.chunk.valid_from}
                    for p in answer.citations
                ],
                ensure_ascii=False,
            )
        self._db.execute(
            "INSERT INTO messages (conversation_id, role, content, status, sources, extra, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (conv_id, role, content, answer.status if answer else None, sources, extra, _now()),
        )
        self._db.commit()

    def messages(self, conv_id: str) -> list[dict]:
        rows = self._db.execute(
            "SELECT role, content, status, sources, extra, created_at FROM messages "
            "WHERE conversation_id = ? ORDER BY id", (conv_id,)
        ).fetchall()
        return [
            dict(r)
            | {"sources": json.loads(r["sources"]) if r["sources"] else []}
            | {"extra": json.loads(r["extra"]) if r["extra"] else {}}
            for r in rows
        ]

    def list_for_user(self, user_id: str = "local") -> list[dict]:
        rows = self._db.execute(
            "SELECT c.id, c.created_at, "
            "(SELECT content FROM messages m WHERE m.conversation_id = c.id AND m.role = 'user' "
            " ORDER BY m.id LIMIT 1) AS first_question "
            "FROM conversations c WHERE c.user_id = ? ORDER BY c.created_at DESC", (user_id,)
        ).fetchall()
        return [dict(r) for r in rows]
