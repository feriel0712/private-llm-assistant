from assistant.retrieval.product_catalog import ProductCatalog

catalog = ProductCatalog(
    {
        "Alpha": ["Alpha Santé"],
        "Beta": [],
        "Gamma Plus": ["Gamma"],
    }
)

questions = [
    "Quel est l'âge limite d'Alpha ?",
    "Quelle différence entre Alpha et Beta ?",
    "Et pour BETA, la durée ?",
    "Quel est l'âge limite d'Alpah ?",  # faute de frappe
    "Quelle est la garantie de Gama Plus ?",  # faute de frappe
    "Quel produit couvre l'hospitalisation ?",  # aucun produit
    "ما هو الحد الأقصى للسن في Alpha ؟",  # arabe
    "Compare Beta avec Alpha",  # ordre d'apparition : Beta puis Alpha
]

print(f"Produits connus : {catalog.names}\n")
for q in questions:
    print(f"{q}\n  -> {catalog.detect(q)}")