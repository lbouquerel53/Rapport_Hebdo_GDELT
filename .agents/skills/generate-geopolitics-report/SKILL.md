---
name: generate-geopolitics-report
description: >-
  Génère, actualise et synthétise le rapport géopolitique hebdomadaire à partir des données GDELT,
  de l'analyse NLP (GLiNER et sentiment) et de l'orchestration Gwenflow / Gemini.
---

# Skill : Génération de Rapport Géopolitique Hebdomadaire

Ce skill guide la production automatisée du mémo géopolitique hebdomadaire de référence pour le projet GDELT.

## Quand activer ce skill ?
Activez ce skill dès que l'utilisateur demande :
- "Génère le rapport hebdomadaire"
- "Mets à jour le mémo géopolitique"
- "Quels sont les 5 événements majeurs de la semaine ?"
- "Crée le rapport de synthèse GDELT"

---

## Procédure d'exécution standard

### Étape 1 : Vérification de la base locale
Vérifier si des données récentes sont présentes dans `data/parquet/` ou `data/geopolitics.duckdb`.
Si la base est vide ou si l'utilisateur demande une actualisation des données, exécuter :
```bash
uv run download.py
```

### Étape 2 : Lancement de la rédaction du mémo via Gwenflow
Exécuter le script de génération :
```bash
uv run report.py
```
Cette commande effectue automatiquement :
1. L'extraction du Top 5 des crises mondiales (score d'impact logarithmique dédoublonné).
2. Le scraping et le traitement NLP (entités et entreprises privées extraites par **GLiNER**, climat médiatique qualifié).
3. La rédaction du mémo de niveau diplomatique par l'agent **Gwenflow** avec le modèle **Gemini 4 Hydrogen** (avec bascule automatique vers **Gemini 3.5 Flash Lite** en cas d'indisponibilité).
4. La sauvegarde dans `data/reports/weekly_report_latest.md`.

### Étape 3 : Restitution à l'utilisateur
- Confirmer que le rapport est disponible dans `data/reports/weekly_report_latest.md`.
- Présenter à l'utilisateur les points saillants de la **Synthèse Exécutive** et du **Top 5**.
- **Important** : Veiller à ce que la restitution traduise les indicateurs en prose fluide et naturelle (ex: *"l'analyse des articles indique une vive inquiétude"* plutôt que des chiffres de polarité).

