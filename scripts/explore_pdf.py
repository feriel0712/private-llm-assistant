import sys

import pdfplumber

path = sys.argv[1]

with pdfplumber.open(path) as pdf:
    print(f"{len(pdf.pages)} page(s)")

    # En-tête : les premières lignes de texte de la page 1 (titre, produit, dates)
    first_text = pdf.pages[0].extract_text() or ""
    print("\nEn-tête (5 premières lignes) :")
    for line in first_text.splitlines()[:5]:
        print(f"  | {line}")

    for page_number, page in enumerate(pdf.pages, start=1):
        text = page.extract_text() or ""
        tables = page.extract_tables()
        print(f"\n--- Page {page_number} : {len(text)} caractères de texte, {len(tables)} tableau(x)")
        for table_number, table in enumerate(tables, start=1):
            n_cols = max((len(row) for row in table), default=0)
            print(f"  Tableau {table_number} : {len(table)} lignes x {n_cols} colonnes")
            for row in table:
                left = (row[0] or "").replace("\n", " ").strip()
                right = " ".join(cell or "" for cell in row[1:])
                print(f"    [{left[:40]}]  -> {len(right)} caractères à droite")