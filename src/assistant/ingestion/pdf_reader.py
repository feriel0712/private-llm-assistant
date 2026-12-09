import hashlib
import re
import unicodedata
from pathlib import Path

import pdfplumber

from assistant.models import Document, Section

# Lignes d'en-tête qui ne sont pas le nom du produit (à compléter pour les vraies fiches)
HEADER_IGNORE = ["fiche produit", "assureur fictif"]

MONTHS = {
    "janvier": 1, "fevrier": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6, "juillet": 7,
    "aout": 8, "septembre": 9, "octobre": 10, "novembre": 11, "decembre": 12,
}
DATE = r"(?:\d{1,2}\s+)?([a-zA-Zéûè]+)\s+(\d{4})"  # "mars 2018", "3 mars 2013"
LAUNCH_RE = re.compile(r"lancement\s+" + DATE, re.IGNORECASE)
UPDATE_RE = re.compile(r"mis\s+[àa]\s+jours?\s+" + DATE, re.IGNORECASE)

BULLET_RE = re.compile(r"^(\(cid:\d+\)|[•▪●■\uf0b7])\s*")
WRAP_MARGIN = 50  # une ligne qui finit à moins de 50 pt du bord droit continue à la ligne suivante


def _plain(text: str) -> str:
    """Minuscules sans accents : 'Février' -> 'fevrier'."""
    text = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in text if not unicodedata.combining(c))


def _to_year_month(month_word: str, year: str) -> str | None:
    month = MONTHS.get(_plain(month_word))
    return f"{year}-{month:02d}" if month else None


def _cell_lines(page, bbox) -> list[str]:
    """Lignes de texte d'une zone, en recollant les lignes coupées par le retour automatique."""
    x0, top, x1, bottom = bbox
    if bottom - top < 1:
        return []
    lines = page.crop(bbox).extract_text_lines()
    result: list[str] = []
    previous_wrapped = False
    for line in lines:
        text = BULLET_RE.sub("- ", line["text"].strip())
        if not text:
            continue
        if previous_wrapped and result:
            result[-1] += " " + text
        else:
            result.append(text)
        previous_wrapped = line["x1"] >= x1 - WRAP_MARGIN
    return result


def _inside(inner, outer) -> bool:
    return (inner[0] >= outer[0] - 1 and inner[1] >= outer[1] - 1
            and inner[2] <= outer[2] + 1 and inner[3] <= outer[3] + 1)


def _cell_text(page, cell_bbox, nested_tables) -> str:
    """Texte d'une case de droite ; un tableau imbriqué devient des lignes 'colonne : valeur'."""
    inner = sorted((t for t in nested_tables if _inside(t.bbox, cell_bbox)), key=lambda t: t.bbox[1])
    lines, cursor = [], cell_bbox[1]
    for table in inner:
        lines += _cell_lines(page, (cell_bbox[0], cursor, cell_bbox[2], table.bbox[1]))
        for row in table.extract():
            cells = [(c or "").replace("\n", " ").strip() for c in row]
            lines.append(" : ".join(c for c in cells if c))
        cursor = table.bbox[3]
    lines += _cell_lines(page, (cell_bbox[0], cursor, cell_bbox[2], cell_bbox[3]))
    return "\n".join(lines)


def _parse_header(header_text: str) -> tuple[str | None, str | None, str | None]:
    """Renvoie (produit, lancement 'AAAA-MM', mise à jour 'AAAA-MM')."""
    launch = update = None
    if m := LAUNCH_RE.search(header_text):
        launch = _to_year_month(*m.groups())
    if m := UPDATE_RE.search(header_text):
        update = _to_year_month(*m.groups())
    product = None
    for line in header_text.splitlines():
        clean = UPDATE_RE.sub("", LAUNCH_RE.sub("", line)).strip()
        if clean and _plain(clean) not in HEADER_IGNORE:
            product = clean
            break
    return product, launch, update


def read_product_sheet(path: str | Path) -> Document:
    """Lit une fiche produit PDF : en-tête (produit, dates) + rubriques du tableau."""
    path = Path(path)
    doc_id = hashlib.sha256(path.read_bytes()).hexdigest()[:12]
    sections: list[Section] = []
    issues: list[str] = []
    header_text = ""

    with pdfplumber.open(path) as pdf:
        for page_number, page in enumerate(pdf.pages, start=1):
            if not (page.extract_text() or "").strip():
                issues.append(f"Page {page_number} sans texte (scan ?)")
                continue
            tables = page.find_tables()
            main = [t for t in tables if not any(o is not t and _inside(t.bbox, o.bbox) for o in tables)]
            nested = [t for t in tables if t not in main]

            if page_number == 1:
                top = min((t.bbox[1] for t in main), default=page.height)
                header_text = page.crop((0, 0, page.width, top)).extract_text() or ""

            for table in main:
                for row in table.rows:
                    if len(row.cells) < 2 or row.cells[1] is None:
                        continue
                    left = row.cells[0]
                    title = ""
                    if left is not None:
                        title = " ".join(page.crop(left).extract_text().split()) if left[3] > left[1] else ""
                    text = _cell_text(page, row.cells[1], nested)
                    if title:
                        sections.append(Section(title=title, text=text, page=page_number))
                    elif sections:  # ligne sans titre : suite de la rubrique précédente
                        sections[-1].text += "\n" + text

    product, launch, update = _parse_header(header_text)
    if not product:
        issues.append("Nom du produit non trouvé dans l'en-tête")
    if not (launch or update):
        issues.append("Aucune date (lancement / mise à jour) trouvée dans l'en-tête")
    if not sections:
        issues.append("Aucune rubrique trouvée")

    return Document(
        doc_id=doc_id,
        source_file=path.name,
        doc_type="product_sheet",
        product=product,
        updated_on=update,
        language="fr",
        sections=sections,
        issues=issues,
        valid_from=update or launch,
    )