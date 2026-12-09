import re
import unicodedata
from difflib import SequenceMatcher


def normalize(text: str) -> list[str]:
    """Minuscules, sans accents ni ponctuation, découpé en mots.

    "L'âge d'Alpha ?" -> ["l", "age", "d", "alpha"]
    """
    text = unicodedata.normalize("NFKD", text.lower())
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return re.sub(r"[\W_]+", " ", text).split()


class ProductCatalog:
    """Repère les produits cités dans une question."""

    FUZZY_MIN_LENGTH = 5  # pas de tolérance aux fautes pour les noms très courts
    FUZZY_RATIO = 0.8

    def __init__(self, products: dict[str, list[str]]):
        """products : {"nom canonique": ["alias 1", "alias 2"]}"""
        self._aliases: list[tuple[str, list[str]]] = []
        for canonical, aliases in products.items():
            for name in [canonical, *aliases]:
                tokens = normalize(name)
                if tokens:
                    self._aliases.append((canonical, tokens))

    @classmethod
    def from_names(cls, names: list[str]) -> "ProductCatalog":
        """Catalogue à partir des noms indexés, avec le premier mot comme alias
        quand il est assez long et propre à un seul produit ("ALPHA SANTÉ" -> "Alpha")."""
        first_words = [normalize(n)[0] for n in names if normalize(n)]
        products = {}
        for name in names:
            tokens = normalize(name)
            aliases = []
            if len(tokens) > 1 and len(tokens[0]) >= 4 and first_words.count(tokens[0]) == 1:
                aliases.append(tokens[0])
            products[name] = aliases
        return cls(products)

    @property
    def names(self) -> list[str]:
        return sorted({canonical for canonical, _ in self._aliases})

    def detect(self, text: str) -> list[str]:
        """Noms canoniques des produits cités, dans l'ordre d'apparition."""
        words = normalize(text)
        found: dict[str, int] = {}  # produit -> position de la première mention

        for canonical, alias_tokens in self._aliases:
            size = len(alias_tokens)
            alias = " ".join(alias_tokens)
            for start in range(len(words) - size + 1):
                window = " ".join(words[start : start + size])
                if self._matches(window, alias):
                    if canonical not in found or start < found[canonical]:
                        found[canonical] = start
                    break

        return sorted(found, key=found.get)

    def _matches(self, window: str, alias: str) -> bool:
        if window == alias:
            return True
        if len(alias) < self.FUZZY_MIN_LENGTH:
            return False
        return SequenceMatcher(None, window, alias).ratio() >= self.FUZZY_RATIO