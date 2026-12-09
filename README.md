# Assistant produits — LLM privé pour les commerciaux

Chatbot interne qui répond aux questions des commerciaux sur les fiches produits
(garanties, conditions, âges, carences, formalités…) **en citant ses sources**.
Tout tourne en local : aucune donnée ne quitte le poste.

> Les fiches de `data/raw/` sont **fictives** (voir `data/raw/LISEZMOI_versions.md`).

## Fonctionnement

```
PDF  →  lecture (pdfplumber)  →  découpage par rubrique  →  vecteurs (bge-m3)  →  ChromaDB
                                                                                    │
Question → garde-fous d'entrée → détection produit / date du contrat → recherche ──┘
         → Qwen3 (Ollama) → contrôle des citations et des chiffres → réponse + sources
```

- **Versions de fiches** : la version applicable est choisie selon la date de signature du
  contrat. Sans date, l'assistant répond pour chaque version ; si l'année est ambiguë, il demande le mois.
- **Comparaison** de plusieurs produits dans une même question.
- **Garde-fous** : refus des injections de prompt, « non trouvé » si l'information n'est pas
  dans les fiches, vérification que chaque chiffre de la réponse figure dans les sources citées.
- **Mémoire de conversation** (produit et date du contrat retenus) dans SQLite.

## Arborescence

| Dossier | Contenu |
|---|---|
| `src/assistant/ingestion` | Lecture des fiches PDF |
| `src/assistant/retrieval` | Découpage, vecteurs, index ChromaDB, catalogue produits, versions, recherche |
| `src/assistant/generation` | Prompts, appel au LLM, garde-fous |
| `src/assistant/conversation` | Conversations et mémoire (SQLite) |
| `src/assistant/service.py` | Point d'entrée : `build_service()` puis `ask()` |
| `ui/app.py` | Interface Streamlit |
| `scripts/` | Indexation (`ingest.py`), chat en terminal (`chat.py`), scripts de vérification `check_*.py` |
| `eval/` | Jeu de questions (`questions.json`) et évaluation automatique |
| `data/` | Fiches PDF, index et bases SQLite (non versionné) |

## Installation

Prérequis : Python 3.11+ et [Ollama](https://ollama.com).

```powershell
ollama pull qwen3:4b-instruct-2507-q4_K_M
ollama pull bge-m3

python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
copy .env.example .env
```

Les réglages (URL d'Ollama, modèles, température, taille du contexte) sont dans `.env`.

## Utilisation

1. **Indexer les fiches** (à relancer après ajout ou modification d'un PDF dans `data/raw/`) :

   ```powershell
   python scripts/ingest.py
   ```

2. **Lancer l'interface** (accessible uniquement depuis ce poste, sur http://localhost:8501) :

   ```powershell
   streamlit run ui/app.py
   ```

   Ou bien discuter dans le terminal : `python scripts/chat.py`.

3. **Évaluer** :

   ```powershell
   python eval/run_eval.py                    # complète, avec le LLM (plusieurs minutes)
   python eval/run_eval.py --recherche-seule  # recherche seule, rapide
   python eval/run_eval.py --filtre alpha     # questions dont l'id commence par « alpha »
   ```

   Les résultats sont écrits dans `eval/resultats_<date>_<mode>.csv`.

## Résultats (évaluation du 09/12/2026)

| Indicateur | Résultat |
|---|---|
| Bon type de réponse (répondu / refusé / non trouvé) | 47 / 47 |
| Chiffres attendus présents | 40 / 41 |
| Temps de réponse moyen | ≈ 12,5 s (Qwen3 4B en local) |

Erreur connue : `alpha-08` (âge maximal de souscription, contrat de 2018), où le modèle
répond « non précisé » alors que la rubrique est retrouvée.
