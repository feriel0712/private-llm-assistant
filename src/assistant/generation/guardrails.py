import re
from dataclasses import dataclass, field

from assistant.generation.prompts import is_full_refusal
from assistant.models import Passage

MAX_QUESTION_CHARS = 1000

# Un groupe entre crochets qui contient au moins une référence S1, S2... :
# "[S1]", "[S1, S3]", "[S1][S3]", "[Citations : S1]", "[Source S2]"
CITATION_GROUP_RE = re.compile(r"\[[^\[\]]*\bS\d+\b[^\[\]]*\]")
SOURCE_ID_RE = re.compile(r"\bS\d+\b")
# Un nombre, avec séparateurs de milliers ou décimales possibles : 65, 100 000, 1,5
NUMBER_RE = re.compile(r"\d+(?:[   .,]\d+)*")

INJECTION_PATTERNS = [
    r"ignore[rz]?\s+(toutes?\s+)?(les\s+|tes\s+)?(instructions|r[eè]gles|consignes)",
    r"ignore\s+(all\s+)?(the\s+)?(previous|prior|your)\s+instructions",
    r"(prompt|message|instructions?)\s+syst[eè]me",
    r"system\s+prompt",
]


def find_citations(text: str) -> set[str]:
    """Les identifiants de sources cités, quelle que soit la façon de les écrire."""
    return {sid for group in CITATION_GROUP_RE.findall(text) for sid in SOURCE_ID_RE.findall(group)}


@dataclass
class Verdict:
    ok: bool
    warnings: list[str] = field(default_factory=list)


def check_input(question: str, max_chars: int = MAX_QUESTION_CHARS) -> Verdict:
    """Barrière avant le LLM : question vide, trop longue ou injection évidente."""
    q = question.strip()
    if not q:
        return Verdict(False, ["Question vide."])
    if len(q) > max_chars:
        return Verdict(False, [f"Question trop longue ({len(q)} caractères, maximum {max_chars})."])
    lowered = q.lower()
    for pattern in INJECTION_PATTERNS:
        if re.search(pattern, lowered):
            return Verdict(False, ["La question contient une instruction adressée au système."])
    return Verdict(True)


def extract_numbers(text: str) -> set[str]:
    """Les nombres d'un texte, réduits à leurs chiffres : "100 000" -> "100000".
    Les citations [S1] sont ignorées."""
    text = CITATION_GROUP_RE.sub(" ", text)
    return {re.sub(r"\D", "", n) for n in NUMBER_RE.findall(text)}


def check_output(answer: str, passages: list[Passage], context: str = "") -> Verdict:
    """Barrière après le LLM : citations valides et chiffres présents dans les sources.

    context : texte dont les chiffres sont aussi autorisés (la question, les périodes
    de validité des versions), par exemple « 2021 » dans « contrat signé en 2021 »."""
    if is_full_refusal(answer):
        return Verdict(True)

    warnings = []
    known = {p.source_id: p for p in passages}
    cited = find_citations(answer)

    if not cited:
        warnings.append("Aucune source citée.")
    unknown = sorted(cited - known.keys())
    if unknown:
        warnings.append(f"Sources citées inexistantes : {', '.join(unknown)}.")

    # On compare aux sources citées ; à défaut de citation valide, à toutes les sources
    valid = [known[s] for s in cited if s in known] or passages
    source_numbers: set[str] = set()
    for p in valid:
        source_numbers |= extract_numbers(p.chunk.text)

    source_numbers |= extract_numbers(context)
    missing = sorted(extract_numbers(answer) - source_numbers)
    if missing:
        warnings.append(f"Chiffres absents des sources citées : {', '.join(missing)}.")

    return Verdict(not warnings, warnings)
