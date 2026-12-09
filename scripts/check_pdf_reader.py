import json
import re
import sys
from difflib import SequenceMatcher
from pathlib import Path

from assistant.ingestion.pdf_reader import read_product_sheet

RAW = Path(sys.argv[1] if len(sys.argv) > 1 else "data/raw")
truth = {t["file"]: t for t in json.loads((RAW / "verite_terrain.json").read_text(encoding="utf-8"))}


def words(text: str) -> list[str]:
    return re.findall(r"\w+", text.lower())


for pdf in sorted(RAW.glob("*.pdf")):
    doc = read_product_sheet(pdf)
    print(f"=== {pdf.name}")
    print(f"  produit={doc.product} | en vigueur depuis {doc.valid_from} | {len(doc.sections)} rubriques | anomalies={doc.issues}")
    expected = truth.get(pdf.name)
    if not expected:
        continue
    got = {s.title: s for s in doc.sections}
    for exp in expected["sections"]:
        s = got.get(exp["title"])
        if s is None:
            print(f"  ❌ rubrique manquante : {exp['title']}")
            continue
        ratio = SequenceMatcher(None, words(s.text), words(exp["text"])).ratio()
        flag = "✅" if ratio >= 0.95 else "⚠️"
        print(f"  {flag} {exp['title']:<30} page {s.page}  similarité {ratio:.2f}")