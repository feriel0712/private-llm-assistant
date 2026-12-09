import re
import unicodedata

MONTHS = {
    "janvier": 1, "fevrier": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6, "juillet": 7,
    "aout": 8, "septembre": 9, "octobre": 10, "novembre": 11, "decembre": 12,
}
MONTH_NAMES = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
               "août", "septembre", "octobre", "novembre", "décembre"]

# Une année plausible de contrat, qui n'est pas un montant (2000 DZD, 2000 EUR...)
YEAR_RE = re.compile(r"\b(19[89]\d|20[0-4]\d)\b(?!\s*(?:dzd|da\b|eur|€|%|\d))", re.IGNORECASE)
MONTH_YEAR_RE = re.compile(r"\b([a-zéû]+)\s+(19[89]\d|20[0-4]\d)\b", re.IGNORECASE)
NUMERIC_RE = re.compile(r"\b(0?[1-9]|1[0-2])[/.-](19[89]\d|20[0-4]\d)\b")


def _plain(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in text if not unicodedata.combining(c))


def extract_contract_date(text: str) -> str | None:
    """Date de contrat citée dans un texte : "AAAA-MM" si le mois est donné, sinon "AAAA".

    "contrat signé en mars 2024" -> "2024-03" ; "contrat de 2021" -> "2021" ; "03/2024" -> "2024-03"
    """
    if m := NUMERIC_RE.search(text):
        return f"{m.group(2)}-{int(m.group(1)):02d}"
    for m in MONTH_YEAR_RE.finditer(text):
        month = MONTHS.get(_plain(m.group(1)))
        if month:
            return f"{m.group(2)}-{month:02d}"
    if m := YEAR_RE.search(text):
        return m.group(1)
    return None


def month_label(year_month: str) -> str:
    """ "2024-06" -> "juin 2024" """
    year, month = year_month.split("-")
    return f"{MONTH_NAMES[int(month) - 1]} {year}"


def _previous_month(year_month: str) -> str:
    year, month = map(int, year_month.split("-"))
    return f"{year - 1}-12" if month == 1 else f"{year}-{month - 1:02d}"


class VersionRegistry:
    """Sait quelles versions existent pour chaque produit et laquelle s'applique à une date."""

    def __init__(self, versions: dict[str, list[dict]]):
        """versions : résultat de VectorStore.list_versions(), triées de la plus ancienne à la plus récente."""
        self._versions = versions

    def versions_of(self, product: str) -> list[dict]:
        return self._versions.get(product, [])

    def latest(self, product: str) -> list[dict]:
        return self.versions_of(product)[-1:]

    def select(self, product: str, contract_date: str) -> list[dict]:
        """Versions applicables à un contrat signé à cette date.

        Date "AAAA-MM" : la version la plus récente entrée en vigueur avant ou à cette date.
        Année seule "AAAA" : celle en vigueur en janvier, plus celles entrées en vigueur
        pendant l'année (on ne peut pas trancher sans le mois).
        """
        versions = [v for v in self.versions_of(product) if v["valid_from"]]
        if len(contract_date) == 7:  # AAAA-MM
            applicable = [v for v in versions if v["valid_from"] <= contract_date]
            return applicable[-1:]
        start, end = f"{contract_date}-01", f"{contract_date}-12"
        in_force_january = [v for v in versions if v["valid_from"] <= start][-1:]
        started_during_year = [v for v in versions if start < v["valid_from"] <= end]
        return in_force_january + started_during_year

    def period_label(self, product: str, version: dict) -> str:
        """ "de janvier 2022 à mai 2024" ou "depuis juin 2024" pour la dernière version."""
        versions = self.versions_of(product)
        start = version["valid_from"]
        if not start:
            return "date inconnue"
        later = [v["valid_from"] for v in versions if v["valid_from"] and v["valid_from"] > start]
        if not later:
            return f"depuis {month_label(start)}"
        return f"de {month_label(start)} à {month_label(_previous_month(min(later)))}"
