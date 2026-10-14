# GDELT Geopolitics Agent 🌍 (NLP & GenAI Project)

Projet d'analyse géopolitique mondiale utilisant les données de flux continus **GDELT 2.0**, couplé à une base analytique **DuckDB / Parquet**, un pipeline de **NLP Avancé (Reconnaissance d'Entités Nommées GLiNER & Analyse de sentiment)**, un **agent conversationnel Gwenflow**, et une interface **Streamlit**.

---

## 🛠 Stack Technique
- **Gestionnaire d'environnement & paquets** : [`uv`](https://github.com/astral-sh/uv)
- **Langage** : Python 3.12+
- **Moteur de données & Stockage** : `DuckDB` + Fichiers `Parquet` partitionnés au format Hive (`year=YYYY/month=MM/`)
- **Traitement de flux** : `Polars` & `Requests`
- **Traitement NLP** : 
  - Scraping avec cache disque (`trafilatura`)
  - Reconnaissance d'Entités Nommées Zero-Shot par Deep Learning (`GLiNER` : détection contextuelle des entreprises, institutions, personnes et lieux sans listes en dur)
  - Analyse de tonalité & polarité (`TextBlob`)
- **Orchestration Agentique** : `Gwenflow` avec `ChatGemini` (`gemini-3.5-flash-lite`)
- **Interface Utilisateur** : `Streamlit`

---

## 📁 Architecture du Projet

```text
Projet_GDELT/
├── data/
│   ├── geopolitics.duckdb          # Base analytique DuckDB
│   ├── parquet/                    # Partitionnement Hive (year=YYYY/month=MM/)
│   ├── reports/                    # Mémos géopolitiques hebdomadaires générés
│   └── cache/articles/             # Cache des articles scrapés
├── src/
│   └── projet_gdelt/
│       ├── config.py               # Paramètres globaux, seuils & modèle LLM
│       ├── ingestion/
│       │   ├── schema.py           # Schéma officiel GDELT (58 et 61 colonnes)
│       │   └── downloader.py       # Téléchargement streaming, filtrage & Parquet
│       ├── database/
│       │   └── duckdb_manager.py   # Connexion DuckDB & vues analytiques
│       ├── nlp/
│       │   ├── scraper.py          # Scraping propre avec mise en cache
│       │   └── analyzer.py         # Pipeline NLP (GLiNER + TextBlob)
│       ├── analysis/
│       │   ├── impact_scorer.py    # Formule logarithmique de score d'impact & Top 5
│       │   └── report_generator.py # Agent Gwenflow pour rédaction du mémo
│       └── agents/
│           ├── tools.py            # Outils DuckDB / historique pour Gwenflow
│           └── agent.py            # Factory de l'Agent conversationnel
├── download.py                     # 📥 Téléchargement et synchronisation hebdo
├── report.py                       # 📄 Génération du rapport géopolitique (Gwenflow)
├── agent.py                        # 💬 Chat interactif en ligne de commande (Gwenflow)
├── app.py                          # 🖥️ Interface Web complète Streamlit
├── reset.py                        # 🧹 Remise à zéro de la base de données
├── pyproject.toml
└── README.md
```

---

## 🚀 Démarrage Rapide

### 1. Installation de l'environnement
```bash
uv sync
```
*(Assurez-vous que votre clé `GEMINI_API_KEY` est présente dans le fichier `.env`)*

### 2. Téléchargement des 7 derniers jours (GDELT)
Pour synchroniser automatiquement la base DuckDB avec les 7 derniers jours :
```bash
uv run download.py
```
*(Filtre par défaut : événements avec $\ge 5$ mentions. Idempotence garantie : les jours déjà téléchargés sont ignorés).*

### 3. Génération du Rapport Hebdomadaire (Gwenflow & Gemini)
Pour analyser le Top 5 des crises mondiales et générer le mémo géopolitique stratégique :
```bash
uv run report.py
```
Le rapport Markdown est automatiquement rédigé par l'agent Gwenflow et enregistré dans `data/reports/weekly_report_latest.md`.

### 4. Chat avec l'Agent en Ligne de Commande (CLI)
Pour interroger interactivement l'agent Gwenflow avec tool-calling sur DuckDB :
```bash
uv run agent.py
```
Ou poser une question directe :
```bash
uv run agent.py "Quels sont les événements récents impliquant l'Ukraine ?"
```

### 5. Lancement de l'Interface Web (Streamlit)
Pour ouvrir le tableau de bord complet avec le visualiseur de rapport et le chat interactif :
```bash
uv run streamlit run app.py
```

### 6. Remise à zéro de la base
Pour purger la base DuckDB et les fichiers Parquet :
```bash
uv run reset.py
```
