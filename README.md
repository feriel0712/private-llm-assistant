# Assistant produits — LLM privé pour les commerciaux

Chatbot interne qui répond aux questions des commerciaux sur les fiches produits
(garanties, conditions, âges, carences, formalités…) **en citant ses sources**.
Tout tourne en local : aucune donnée ne quitte le poste.

> Les fiches de `data/raw/` sont **fictives** (voir `data/raw/LISEZMOI_versions.md`).

## Fonctionnement

```mermaid
flowchart LR
    subgraph IDX["Indexation · scripts/ingest.py"]
        direction LR
        PDF[("Fiches PDF<br/>data/raw")] --> DEC["Découpage<br/>par rubrique"]
        DEC --> VEC["Vecteurs<br/>bge-m3 (Ollama)"]
        VEC --> CHR[("ChromaDB<br/>index vectoriel")]
    end

    subgraph Q["Question · service.ask()"]
        direction LR
        UI["Interface<br/>Streamlit, chat.py"] --> GIN["Garde-fous entrée<br/>injection, longueur"]
        GIN --> RET["Recherche<br/>produit + version"]
        RET --> LLM["Qwen3 4B<br/>génération (Ollama)"]
        LLM --> GOUT["Garde-fous sortie<br/>citations, chiffres"]
        GOUT --> REP["Réponse<br/>avec sources [S1]"]
        REP --> MEM[("Mémoire SQLite<br/>produit, date contrat")]
        MEM -. question suivante .-> RET
    end

    CHR --> RET

    classDef data fill:#E1F5EE,stroke:#0F6E56,color:#085041
    classDef proc fill:#EEEDFE,stroke:#534AB7,color:#3C3489
    class PDF,CHR,REP,MEM data
    class DEC,VEC,UI,GIN,RET,LLM,GOUT proc
```

En vert : données et stockage ; en violet : traitement. Tout tourne en local via Ollama.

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
| Bon type de réponse (répondu / refusé / non trouvé) | 49 / 49 |
| Bon produit repéré | 44 / 44 |
| Bonne(s) version(s) de fiche | 42 / 42 |
| Faits attendus présents | 43 / 43 |
| Temps de réponse (Qwen3 4B en local) | médiane ≈ 14 s ; comparaisons de produits ≈ 3 à 4 min |
