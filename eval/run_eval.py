"""Évaluation automatique du chatbot sur eval/questions.json.

    python eval/run_eval.py                    # évaluation complète (avec Qwen3, plusieurs minutes)
    python eval/run_eval.py --recherche-seule  # seulement la recherche, sans LLM (rapide)
    python eval/run_eval.py --filtre alpha     # seulement les questions dont l'id commence par "alpha"
    python eval/run_eval.py --exclure compare  # toutes les questions sauf les comparaisons
"""
import argparse
import csv
import json
import re
import statistics
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from assistant.service import build_service

EVAL_DIR = Path(__file__).resolve().parent


def normalize(text: str) -> str:
    """Minuscules, sans espaces, virgule décimale -> point : "1 450 DZD" -> "1450dzd"."""
    return re.sub(r"\s+", "", text.lower()).replace(",", ".")


def check_facts(text: str, facts: list[str], forbidden: list[str]) -> tuple[bool, list[str]]:
    """Tous les faits attendus présents, aucun fait interdit. Renvoie (ok, problèmes).
    Un fait peut proposer plusieurs formulations séparées par « | » : "aucune|pas de"."""
    answer = normalize(text)
    problems = [f"manque « {f} »" for f in facts
                if not any(normalize(alt) in answer for alt in f.split("|"))]
    problems += [f"contient « {f} » (interdit)" for f in forbidden if normalize(f) in answer]
    return not problems, problems


def evaluate_case(service, case: dict, retrieval_only: bool) -> dict:
    conv_id = service.new_conversation(user_id="eval")
    context = case.get("contexte", {})
    if context:
        service.store.set_state(conv_id, context.get("produits", []), context.get("date"))

    row = {"id": case["id"], "categorie": case["categorie"], "question": case["question"]}

    if retrieval_only:
        if case["statut"] == "rejected" or case["categorie"] == "politesse":
            return {}  # rien à rechercher pour ces cas
        result = service.retriever.retrieve(case["question"], context.get("produits"), context.get("date"))
        row["statut"] = "trouvé" if result.found else "rien trouvé"
        # Produit connu mais information absente de sa fiche (ex. la prime de Beta) : la recherche
        # trouve forcément des passages du produit ; c'est le LLM (barrière 2) qui doit refuser.
        # Ce cas ne se juge donc qu'en évaluation complète.
        if not (case["statut"] == "not_in_docs" and case.get("produits") and result.found):
            row["statut_ok"] = result.found == (case["statut"] == "answered")
        latency, text = 0, ""
    else:
        answer = service.ask(conv_id, case["question"])
        result = service.last_retrieval
        row["statut"] = answer.status
        row["statut_ok"] = answer.status == case["statut"]
        latency, text = answer.latency_ms, answer.text
        row["avertissements"] = " ; ".join(answer.warnings)

    if result is not None:
        row["meilleur_score"] = round(result.best_score, 3)
        row["rubriques"] = " | ".join(
            f"{p.source_id} {p.chunk.section} ({p.chunk.valid_from})" for p in result.passages
        )

    # Produits et versions utilisés par la recherche
    if "produits" in case and result is not None:
        row["produits_ok"] = result.products == case["produits"]
    if "versions" in case and result is not None:
        used = sorted({p.chunk.valid_from for p in result.passages})
        row["versions_ok"] = used == sorted(case["versions"])
        row["versions_utilisees"] = ", ".join(v or "?" for v in used)

    # Faits attendus dans la réponse (seulement si une réponse était attendue)
    if not retrieval_only and case["statut"] == "answered":
        row["faits_ok"], problems = check_facts(text, case.get("faits", []), case.get("interdits", []))
        row["problemes"] = " ; ".join(problems)

    row["latence_ms"] = latency
    row["reponse"] = text.replace("\n", " ")
    return row


def percent(rows: list[dict], key: str) -> str:
    values = [r[key] for r in rows if key in r]
    if not values:
        return "—"
    return f"{sum(values)}/{len(values)} ({100 * sum(values) / len(values):.0f} %)"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--recherche-seule", action="store_true", help="évalue la recherche sans appeler le LLM")
    parser.add_argument("--filtre", default="", help="ne garde que les questions dont l'id commence par ce texte")
    parser.add_argument("--exclure", default="", help="ignore les questions dont l'id commence par ce texte")
    args = parser.parse_args()

    cases = json.loads((EVAL_DIR / "questions.json").read_text(encoding="utf-8"))
    cases = [c for c in cases if c["id"].startswith(args.filtre)
             and not (args.exclure and c["id"].startswith(args.exclure))]
    service = build_service(db_name="eval.db")  # base séparée : l'historique de l'interface reste propre

    # Le fichier de résultats est écrit au fur et à mesure : un Ctrl+C ne fait rien perdre
    suffix = "recherche" if args.recherche_seule else "complet"
    out = EVAL_DIR / f"resultats_{datetime.now():%Y%m%d_%H%M}_{suffix}.csv"
    fields = ["id", "categorie", "question", "statut", "statut_ok", "meilleur_score", "produits_ok",
              "versions_ok", "versions_utilisees", "faits_ok", "problemes", "avertissements",
              "rubriques", "latence_ms", "reponse"]
    csv_file = out.open("w", newline="", encoding="utf-8-sig")
    writer = csv.DictWriter(csv_file, fieldnames=fields, delimiter=";", extrasaction="ignore")
    writer.writeheader()

    rows = []
    for i, case in enumerate(cases, start=1):
        row = evaluate_case(service, case, args.recherche_seule)
        if not row:
            continue
        rows.append(row)
        writer.writerow(row)
        csv_file.flush()
        checks = [k for k in ("statut_ok", "produits_ok", "versions_ok", "faits_ok") if k in row]
        ok = all(row[k] for k in checks)
        failed = [k.removesuffix("_ok") for k in checks if not row[k]]
        detail = "" if ok else f"  ← échec : {', '.join(failed)} {row.get('problemes', '')}"
        score = f"score {row['meilleur_score']:.3f}" if "meilleur_score" in row else " " * 11
        print(f"[{i:>2}/{len(cases)}] {'✅' if ok else '❌'} {case['id']:<12} {row['statut']:<12} "
              f"{score}  {row['latence_ms'] / 1000:>5.1f} s{detail}")

    # ---------- Résumé ----------
    print("\n========== RÉSUMÉ ==========")
    for key, label in [("statut_ok", "Bon statut (réponse / refus)"), ("produits_ok", "Bon produit repéré"),
                       ("versions_ok", "Bonne(s) version(s)"), ("faits_ok", "Faits attendus corrects")]:
        print(f"  {label:<30} {percent(rows, key)}")

    print("\n  Par catégorie (tous les contrôles réussis) :")
    by_category = defaultdict(list)
    for r in rows:
        checks = [k for k in ("statut_ok", "produits_ok", "versions_ok", "faits_ok") if k in r]
        by_category[r["categorie"]].append(all(r[k] for k in checks))
    for category, results in sorted(by_category.items()):
        print(f"    {category:<20} {sum(results)}/{len(results)}")

    latencies = [r["latence_ms"] / 1000 for r in rows if r["latence_ms"] > 0]
    if latencies:
        print(f"\n  Temps de réponse : moyenne {statistics.mean(latencies):.1f} s | "
              f"médiane {statistics.median(latencies):.1f} s | max {max(latencies):.1f} s")

    csv_file.close()
    print(f"\nDétail enregistré dans {out}")


if __name__ == "__main__":
    main()
