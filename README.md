# GDELT Geopolitics Intelligence Agent

Projet réalisé dans le cadre du **Master 2 — NLP & IA Générative**.

## Objectif du projet

Chaque jour, la base ouverte **GDELT 2.0** (*Global Database of Events, Language, and Tone*) recense des centaines de milliers d'événements issus de la presse mondiale. Exploiter directement ce flux est complexe : un même article génère plusieurs lignes (triplets *Acteur 1 → Action → Acteur 2*) et les faits divers locaux noient souvent les grandes crises internationales.

L'objectif de ce projet est de construire une chaîne complète et autonome permettant de :
1. **Collecter et filtrer** les événements géopolitiques des **7 derniers jours** ;
2. **Identifier les 5 crises majeures** de la semaine sans doublons ni bruit ;
3. **Enrichir** ces événements par analyse NLP (extraction du texte, entités nommées, tonalité) ;
4. **Rédiger un mémo géopolitique hebdomadaire** de qualité permettant d'obtenir régulièrement une information sur la situation géopolitique internationale aux utilisateurs ;
5. **Interroger les données en langage naturel** via un agent conversationnel intégré à une interface Streamlit.

---



## Les grandes étapes du projet

### 1. Ingestion et stockage des données
- **Téléchargement incrémental** (`src/projet_gdelt/ingestion/downloader.py`) : les archives quotidiennes GDELT sont lues en mémoire avec **Polars**, filtrées dès l'entrée (`NumMentions >= 5`) pour éliminer le bruit, puis sauvegardées au format **Parquet** partitionné par année et par mois (`data/parquet/year=YYYY/month=MM/`).
- **Indexation analytique** (`src/projet_gdelt/database/duckdb_manager.py`) : une base **DuckDB** expose une vue SQL unifiée (`events`) directement sur les fichiers Parquet.

### 2. Sélection des 5 événements majeurs de la semaine
- Le module `src/projet_gdelt/analysis/impact_scorer.py` isole les sujets réellement marquants des **7 derniers jours**.
- Il combine un score d'impact basé sur le volume de mentions et de sources, un filtrage des faits divers/divertissements, une valorisation des grands médias internationaux (Reuters, AP, BBC, Le Monde, Al Jazeera…) et un dédoublonnage par sujet afin d'obtenir **5 dossiers distincts et récents**.

### 3. Enrichissement NLP (Scraping, NER & Sentiment)
- **Extraction d'articles** (`src/projet_gdelt/nlp/scraper.py`) : récupération du texte intégral des articles sources via **trafilatura**, avec mise en cache locale (MD5) pour éviter les requêtes redondantes.
- **Reconnaissance d'entités nommées** (`src/projet_gdelt/nlp/analyzer.py`) : utilisation de **GLiNER** (`urchade/gliner_small-v2.1`, modèle *zero-shot*) pour distinguer automatiquement les **entreprises privées** des **institutions publiques**, ainsi que les dirigeants et zones géographiques — avec repli automatique sur **spaCy** si besoin.
- **Analyse de tonalité** : **TextBlob** évalue la polarité et la subjectivité des articles, qui sont ensuite converties en **descriptions qualitatives naturelles** (aucun score technique brut n'est affiché dans le rapport final).

### 4. Orchestration agentique et génération du rapport
- **Rédaction et validation du mémo hebdomadaire** (`src/projet_gdelt/analysis/report_generator.py`) : un premier agent **Gwenflow** rédige le rapport en Markdown (`data/reports/weekly_report_latest.md`) en tentant d'abord **Gemini Hydrogen** (`gemini-4-hydrogen`), puis en basculant automatiquement sur **Gemini Flash Lite** (`gemini-3.5-flash-lite`) en cas d'erreur API. Un second agent **valideur** (`gemini-3.5-flash-lite`) relit ensuite le brouillon pour corriger d'éventuels codes pays GDELT hors-contexte ou phrases issues d'un mauvais regroupement.
- **Agent conversationnel** (`src/projet_gdelt/agents/`) : un second agent Gwenflow dispose d'outils dédiés (`search_geopolitical_history` en SQL sur DuckDB et `get_latest_weekly_report_summary`) pour répondre à des questions ciblées sur un pays ou une période.

### 5. Restitution et interface utilisateur
- **Application web Streamlit** (`app.py`) : permet de consulter et télécharger le dernier mémo hebdomadaire, de suivre l'état de la base DuckDB, de relancer la génération d'un rapport et de discuter en direct avec l'agent géopolitique.
- **Scripts** : `download.py`, `report.py`, `agent.py` et `reset.py` permettent de piloter chaque étape en ligne de commande.

---

## Structure du projet

```text
Projet_GDELT/
├── app.py                     # Interface web Streamlit (rapport + chat agent)
├── download.py                # Synchronisation des 7 derniers jours GDELT
├── report.py                  # Génération du mémo hebdomadaire
├── agent.py                   # Interface CLI pour l'agent conversationnel
├── reset.py                   # Réinitialisation du dossier data/
├── presentation.html          # Support de présentation HTML autonome
├── .env.example               # Modèle de configuration de la clé API
├── data/
│   ├── geopolitics.duckdb     # Base DuckDB (vue sur les fichiers Parquet)
│   ├── parquet/               # Archives GDELT filtrées et partitionnées
│   └── reports/               # Rapports Markdown générés (weekly_report_latest.md)
└── src/projet_gdelt/
    ├── config.py              # Paramètres globaux et modèles LLM
    ├── ingestion/             # Téléchargement GDELT et schéma de colonnes
    ├── database/              # Gestionnaire DuckDB
    ├── analysis/              # Scoring d'impact et génération de rapport
    ├── nlp/                   # Scraping trafilatura, GLiNER et TextBlob
    └── agents/                # Agent Gwenflow et outils SQL
```

---

## Installation et utilisation

### Prérequis
- Python 3.12+ et [uv]
- Une clé API Google Gemini

### Mise en place

```bash
# 1. Installer les dépendances
uv sync

# 2. Configurer la clé API Gemini
cp .env.example .env
# Renseigner GEMINI_API_KEY dans le fichier .env
```

### Commandes principales

```bash
# Mettre à jour les données GDELT (7 derniers jours)
uv run download.py

# Générer le rapport géopolitique hebdomadaire (Top 5)
uv run report.py

# Lancer l'interface Streamlit
uv run streamlit run app.py

# Ou utiliser l'agent conversationnel en ligne de commande
uv run agent.py
```
