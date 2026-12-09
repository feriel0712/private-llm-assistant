from assistant.models import Chunk, Document

DEFAULT_MAX_CHARS = 800


def split_text(text: str, max_chars: int) -> list[str]:
    """Coupe un texte long en morceaux, ligne par ligne (une puce = une ligne).

    Une ligne n'est jamais coupée en deux : si une seule ligne dépasse
    max_chars, elle reste seule dans son morceau.
    """
    if len(text) <= max_chars:
        return [text]

    parts = []
    current: list[str] = []
    current_len = 0
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        added = len(line) + 1  # +1 pour le retour à la ligne
        if current and current_len + added > max_chars:
            parts.append("\n".join(current))
            current, current_len = [], 0
        current.append(line)
        current_len += added
    if current:
        parts.append("\n".join(current))
    return parts


def chunk_document(document: Document, max_chars: int = DEFAULT_MAX_CHARS) -> list[Chunk]:
    """Découpe un document en chunks : une rubrique = un chunk,
    sauf si elle dépasse max_chars (alors un chunk par groupe de puces)."""
    chunks = []
    for section_index, section in enumerate(document.sections):
        text = section.text.strip()
        if not text:
            continue
        for part_index, part in enumerate(split_text(text, max_chars)):
            chunks.append(
                Chunk(
                    chunk_id=f"{document.doc_id}-{section_index}-{part_index}",
                    doc_id=document.doc_id,
                    product=document.product,
                    section=section.title,
                    page=section.page,
                    text=part,
                    embed_text=(
                        f"Produit : {document.product or 'Non précisé'}\n"
                        f"Rubrique : {section.title}\n"
                        f"{part}"
                    ),
                    source_file=document.source_file,
                    valid_from=document.valid_from,
                )
            )
    return chunks