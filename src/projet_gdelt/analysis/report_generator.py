import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from gwenflow import Agent
from gwenflow.llms import ChatGemini

from projet_gdelt.analysis.impact_scorer import get_top_impact_events
from projet_gdelt.config import DATA_DIR, DEFAULT_LLM_MODEL
from projet_gdelt.database.duckdb_manager import GeopoliticsDatabase

REPORTS_DIR = DATA_DIR / "reports"


def get_gwenflow_llm(model_name: str = DEFAULT_LLM_MODEL) -> ChatGemini:
    """Initialise le modèle LLM Gemini via Gwenflow en chargeant la clé du fichier .env."""
    load_dotenv()
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY introuvable dans les variables d'environnement ou le fichier .env.")
    return ChatGemini(model=model_name, api_key=api_key, temperature=0.3)


def format_events_prompt(events: list[dict]) -> str:
    """Formate les événements et leurs attributs NLP pour le prompt Gwenflow en langage analytique qualitatif."""
    blocks = []
    for i, ev in enumerate(events, 1):
        entities = ev.get("nlp_entities", {})
        sentiment = ev.get("nlp_sentiment", {})
        
        # Qualification de l'écho médiatique
        sources_count = ev.get("num_sources", 0)
        if sources_count > 300:
            echo_mediatique = "Couverture médiatique mondiale massive"
        elif sources_count > 100:
            echo_mediatique = "Large écho médiatique international"
        else:
            echo_mediatique = "Couverture médiatique ciblée"

        block = f"""
### Événement #{i} : {ev.get('actor1')} ({ev.get('actor1_country')}) <---> {ev.get('actor2')} ({ev.get('actor2_country')})
- **Titre de presse** : {ev.get('article_title') or 'Non disponible'}
- **Date** : {ev.get('sqldate')}
- **Localisation** : {ev.get('location')}
- **Écho et diffusion** : {echo_mediatique}
- **Acteurs et entités identifiés (NLP)** :
  * Personnalités / Dirigeants : {', '.join(entities.get('persons', [])) or 'Non spécifié'}
  * Organisations & Institutions : {', '.join(entities.get('organizations', [])) or 'Non spécifié'}
  * Entreprises privées (GLiNER) : {', '.join(entities.get('companies', [])) or 'Aucune entreprise directement citée'}
  * Lieux / Frontières : {', '.join(entities.get('locations', [])) or 'Non spécifié'}
- **Perception médiatique (NLP)** : {sentiment.get('narrative', 'Traitement sobre et factuel.')}
- **Source** : {ev.get('source_url')}
"""
        blocks.append(block.strip())

    return "\n\n".join(blocks)


def generate_weekly_report(top_n: int = 5) -> tuple[str, Path]:
    """
    Extrait le Top N d'impact des 7 derniers jours et rédige un rapport géopolitique
    professionnel via un Agent Gwenflow.
    
    Sauvegarde le rapport dans data/reports/weekly_report_latest.md.
    """
    db = GeopoliticsDatabase()
    events = get_top_impact_events(db, top_n=top_n, enrich_nlp=True)

    if not events:
        raise RuntimeError("Aucun événement trouvé dans la base de données pour la période demandée.")

    # Contexte pour l'agent
    formatted_data = format_events_prompt(events)
    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    system_instructions = (
        "Tu es un analyste géopolitique senior pour un cabinet de conseil en stratégie internationale.\n"
        "Ton objectif est de rédiger un MÉMO GÉOPOLITIQUE HEBDOMADAIRE de haute volée à partir des 5 événements "
        "majeurs de la semaine, enrichis par une analyse approfondie du traitement de l'information et des entités.\n\n"
        "DIRECTIVES DE RÉDACTION IMPÉRATIVES :\n"
        "1. PROSCRIS TOTALEMENT LES CHIFFRES TECHNIQUES BRUTS : N'inclus JAMAIS de scores chiffrés d'analyse NLP "
        "(interdiction d'écrire 'score de polarité : -0.017', 'subjectivité : 0.3', 'score Goldstein : -10.0', etc.).\n"
        "2. EXPRIME TOUT EN LANGAGE NATUREL ET STRATÉGIQUE : Rédige des phrases fluides telles que :\n"
        "   - 'L'analyse des articles concernant cette actualité indique une vive inquiétude et un climat de forte hostilité...'\n"
        "   - 'La presse internationale fait écho d'une excellente nouvelle et d'un apaisement diplomatique notable...'\n"
        "   - 'Le traitement médiatique reste mesuré et concentré sur les faits institutionnels...'\n"
        "   - 'Cet événement suscite un retentissement médiatique mondial massif...'\n"
        "3. Structure le rapport avec les sections suivantes :\n"
        "   - # 🌍 Mémo Géopolitique Hebdomadaire - Semaine du " + today_str + "\n"
        "   - ## 📌 Synthèse Exécutive (Vue d'ensemble stratégique des 7 derniers jours)\n"
        "   - ## ⚡ Top 5 des Événements Mondiaux Majeurs (Décortiquer chaque événement : faits, acteurs, dynamique diplomatique ou militaire, impact direct)\n"
        "   - ## 🏢 Focus Économique & Entreprises (Rôle et vulnérabilités des entreprises privées et multinationales identifiées)\n"
        "   - ## 📊 Tonalité Médiatique & Climat International (Analyse narrative du climat psychologique et de la perception de chaque crise par la presse)\n"
        "   - ## 🔮 Perspectives & Risques à surveiller (Anticipations pour la semaine suivante)\n"
        "4. Ton de haute direction : élégant, diplomatique, précis et percutant."
    )

    llm = get_gwenflow_llm()
    agent = Agent(
        name="GeopoliticalReportWriter",
        instructions=system_instructions,
        llm=llm,
    )

    prompt = f"Voici les données consolidées des {top_n} événements géopolitiques majeurs de la semaine :\n\n{formatted_data}\n\nRédige le rapport complet en français au format Markdown."
    
    response = agent.run(prompt)
    report_content = response.content

    # Sauvegarde des rapports
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    report_filename = f"weekly_report_{datetime.now(timezone.utc).strftime('%Y%m%d')}.md"
    report_path = REPORTS_DIR / report_filename
    latest_path = REPORTS_DIR / "weekly_report_latest.md"

    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report_content)
    with open(latest_path, "w", encoding="utf-8") as f:
        f.write(report_content)

    return report_content, report_path

