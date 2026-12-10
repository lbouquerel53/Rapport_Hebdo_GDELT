import os
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from gwenflow import Agent
from gwenflow.llms import ChatGemini

from projet_gdelt.analysis.impact_scorer import get_top_impact_events
from projet_gdelt.config import (
    DATA_DIR,
    DEFAULT_DAYS_HISTORY,
    FALLBACK_LLM_MODEL,
    PRIMARY_LLM_MODEL,
    VALIDATOR_LLM_MODEL,
)
from projet_gdelt.database.duckdb_manager import GeopoliticsDatabase
from projet_gdelt.ingestion.downloader import download_last_n_days

REPORTS_DIR = DATA_DIR / "reports"


def get_gwenflow_llm(model_name: str = PRIMARY_LLM_MODEL, temperature: float = 0.3) -> ChatGemini:
    """Initialise le modèle LLM Gemini via Gwenflow en chargeant la clé du fichier .env."""
    load_dotenv()
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY introuvable dans les variables d'environnement ou le fichier .env.")
    return ChatGemini(model=model_name, api_key=api_key, temperature=temperature)


def validate_report_coherence(
    draft_report: str,
    validator_model: str = VALIDATOR_LLM_MODEL,
) -> str:
    """
    Passe de relecture et de validation par un second agent Gwenflow léger (Gemini Flash Lite).
    Corrige les incohérences typiques issues du clustering GDELT :
    - codes pays GDELT erronés ou hors-contexte dans les titres (ex: PAK/ISR, USA/AFG),
    - mentions de dépêches collatérales hors-sujet agrégées par erreur dans un cluster,
    - présence éventuelle de scores NLP techniques bruts.
    """
    validator_instructions = (
        "Tu es un éditeur en chef chargé de relire et valider un rapport géopolitique hebdomadaire avant publication.\n"
        "Ta mission est de contrôler la cohérence factuelle et éditoriale du texte fourni :\n"
        "1. TITRES ET PAYS : Vérifie que chaque titre d'événement correspond strictement aux pays réellement impliqués. "
        "Supprime ou corrige tout code pays GDELT incohérent ou hérité d'un contexte ancien (ex: 'PAK / ISR' sur Gaza, 'USA / AFG' sur Fort Hood) "
        "et utilise des intitulés géographiques clairs en français (ex: 'Moyen-Orient (Israël / Gaza)', 'États-Unis').\n"
        "2. COHÉRENCE THÉMATIQUE : Si un événement contient une phrase évoquant un incident manifestement hors-sujet issu d'un mauvais regroupement "
        "(ex: incident Pakistan/Australie glissé dans un dossier sur Gaza), supprime cette phrase hors-sujet tout en gardant le cœur de l'actualité intact.\n"
        "3. ZÉRO JARGON NLP : Supprime toute mention éventuelle de scores techniques bruts (polarité, subjectivité, score Goldstein).\n"
        "4. FIDÉLITÉ : Conserve la structure Markdown exacte, le style fluide et tous les faits cohérents sans rien inventer.\n"
        "Retourne UNIQUEMENT le rapport Markdown final corrigé, sans commentaire ni préambule."
    )

    try:
        print(f"[INFO] Validation de cohérence du rapport via l'agent relecteur (`{validator_model}`)...")
        llm = get_gwenflow_llm(model_name=validator_model, temperature=0.1)
        validator = Agent(
            name="GeopoliticalReportValidator",
            instructions=validator_instructions,
            llm=llm,
        )
        response = validator.run(
            f"Voici le brouillon du rapport hebdomadaire à vérifier et corriger si besoin :\n\n{draft_report}"
        )
        if response and response.content and len(response.content.strip()) > 200:
            print(f"[OK] Rapport validé et nettoyé par `{validator_model}`.")
            return response.content.strip()
        print("[WARN] Réponse du valideur trop courte, conservation du brouillon initial.")
    except Exception as e:
        print(f"[WARN] Validation ignorée suite à une erreur (`{validator_model}`) : {e}")

    return draft_report


def format_events_prompt(events: list[dict]) -> str:
    """Formate les événements et leurs attributs NLP pour le prompt Gwenflow en langage analytique qualitatif."""
    blocks = []
    for i, ev in enumerate(events, 1):
        entities = ev.get("nlp_entities", {})
        sentiment = ev.get("nlp_sentiment", {})

        # Qualification de l'écho médiatique consolidé
        sources_count = ev.get("cluster_sources") or ev.get("num_sources", 0)
        mentions_count = ev.get("cluster_mentions") or ev.get("num_mentions", 0)
        events_count = ev.get("cluster_events_count", 1)

        if sources_count > 3000:
            echo_mediatique = f"Retentissement planétaire exceptionnel ({sources_count:,} sources de presse et {mentions_count:,} dépêches consolidées)"
        elif sources_count > 1000:
            echo_mediatique = f"Couverture médiatique mondiale massive ({sources_count:,} sources de presse)"
        elif sources_count > 200:
            echo_mediatique = f"Large écho médiatique international ({sources_count:,} sources de presse)"
        else:
            echo_mediatique = f"Couverture médiatique ciblée ({sources_count:,} sources)"

        topic_header = ev.get("topic_title") or f"{ev.get('actor1')} ({ev.get('actor1_country')}) <---> {ev.get('actor2')} ({ev.get('actor2_country')})"
        date_range = ev.get("date_range") or ev.get("sqldate")

        related_devs = ev.get("related_developments") or []
        if related_devs:
            timeline_lines = "\n".join(
                f"  * [{dev.get('date')}] {dev.get('headline')} ({dev.get('url')})"
                for dev in related_devs
            )
        else:
            timeline_lines = "  * Aucune dépêche complémentaire consolidée."

        block = f"""
### Sujet #{i} : {topic_header}
- **Période active sur la semaine** : {date_range} (Article de référence daté du {ev.get('sqldate')})
- **Acteurs diplomatiques / étatiques** : {ev.get('actor1')} ({ev.get('actor1_country')}) <---> {ev.get('actor2')} ({ev.get('actor2_country')})
- **Titre de presse de référence** : {ev.get('article_title') or 'Non disponible'}
- **Localisation** : {ev.get('location')}
- **Écho et diffusion** : {echo_mediatique} (Consolidation de {events_count} articles de presse distincts)
- **Chronologie et dépêches connexes de la semaine** :
{timeline_lines}
- **Acteurs et entités identifiés (NLP)** :
  * Personnalités / Dirigeants : {', '.join(entities.get('persons', [])) or 'Non spécifié'}
  * Organisations & Institutions : {', '.join(entities.get('organizations', [])) or 'Non spécifié'}
  * Entreprises privées (GLiNER) : {', '.join(entities.get('companies', [])) or 'Aucune entreprise directement citée'}
  * Lieux / Frontières : {', '.join(entities.get('locations', [])) or 'Non spécifié'}
- **Perception médiatique (NLP)** : {sentiment.get('narrative', 'Traitement sobre et factuel.')}
- **Source de référence** : {ev.get('source_url')}
"""
        blocks.append(block.strip())

    return "\n\n".join(blocks)


def generate_weekly_report(
    top_n: int = 5,
    auto_sync: bool = True,
    primary_model: str = PRIMARY_LLM_MODEL,
    fallback_model: str = FALLBACK_LLM_MODEL,
    validate: bool = True,
    validator_model: str = VALIDATOR_LLM_MODEL,
) -> tuple[str, Path]:
    """
    Synchronise si besoin les 7 derniers jours GDELT, extrait le Top N d'impact
    des 7 derniers jours et rédige un rapport géopolitique via un Agent Gwenflow.

    Tente d'abord la génération avec le modèle primaire (Gemini Hydrogen),
    puis bascule automatiquement sur le modèle de repli (Gemini Flash Lite) en cas d'indisponibilité ou d'erreur.

    Sauvegarde le rapport dans data/reports/weekly_report_latest.md.
    """
    if auto_sync:
        download_last_n_days(n_days=DEFAULT_DAYS_HISTORY)
        try:
            with GeopoliticsDatabase(read_only=False) as db_rw:
                db_rw.refresh_views()
        except Exception:
            # La vue Parquet lit déjà l'arborescence dynamiquement si un autre thread/processus détient un verrou
            pass

    with GeopoliticsDatabase(read_only=True) as db:
        events = get_top_impact_events(db, top_n=top_n, enrich_nlp=True)

    if not events:
        raise RuntimeError("Aucun événement trouvé dans la base de données pour la période demandée.")

    # Contexte pour l'agent
    formatted_data = format_events_prompt(events)
    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    system_instructions = (
        "Tu es un analyste géopolitique senior pour un cabinet de conseil en stratégie internationale.\n"
        f"Ton objectif est de rédiger un MÉMO GÉOPOLITIQUE HEBDOMADAIRE de haute volée à partir des {top_n} événements "
        "majeurs des 7 derniers jours, enrichis par une analyse approfondie du traitement de l'information, de la chronologie et des entités.\n\n"
        "DIRECTIVES DE RÉDACTION IMPÉRATIVES :\n"
        "1. PROSCRIS TOTALEMENT LES CHIFFRES TECHNIQUES BRUTS : N'inclus JAMAIS de scores chiffrés d'analyse NLP "
        "(interdiction d'écrire 'score de polarité : -0.017', 'subjectivité : 0.3', 'score Goldstein : -10.0', etc.).\n"
        "2. EXPRIME TOUT EN LANGAGE NATUREL ET STRATÉGIQUE : Rédige des phrases fluides telles que :\n"
        "   - 'L'analyse des articles concernant cette actualité indique une vive inquiétude et un climat de forte hostilité...'\n"
        "   - 'La presse internationale fait écho d'une excellente nouvelle et d'un apaisement diplomatique notable...'\n"
        "   - 'Le traitement médiatique reste mesuré et concentré sur les faits institutionnels...'\n"
        "   - 'Cet événement suscite un retentissement médiatique mondial massif...'\n"
        "3. APPUIE-TOI STRICTEMENT SUR LA CHRONOLOGIE ET LES FAITS RÉCENTS FOURNIS : Mets en avant les développements les plus récents de la semaine sans inventer d'informations absentes des sources.\n"
        "4. Structure le rapport avec les sections suivantes :\n"
        "   - # 🌍 Mémo Géopolitique Hebdomadaire - Semaine du " + today_str + "\n"
        "   - ## 📌 Synthèse Exécutive (Vue d'ensemble stratégique des 7 derniers jours)\n"
        f"   - ## ⚡ Top {top_n} des Événements Mondiaux Majeurs (Décortiquer chaque événement : faits, chronologie, acteurs, dynamique diplomatique ou militaire, impact direct)\n"
        "   - ## 🏢 Focus Économique & Entreprises (Rôle et vulnérabilités des entreprises privées et multinationales identifiées)\n"
        "   - ## 📊 Tonalité Médiatique & Climat International (Analyse narrative du climat psychologique et de la perception de chaque crise par la presse)\n"
        "   - ## 🔮 Perspectives & Risques à surveiller (Anticipations pour la semaine suivante)\n"
        "5. Ton de haute direction : élégant, diplomatique, précis et percutant."
    )

    prompt = f"Voici les données consolidées des {top_n} événements géopolitiques majeurs de la semaine :\n\n{formatted_data}\n\nRédige le rapport complet en français au format Markdown."

    models_to_try = [
        ("Gemini Hydrogen (primaire)", primary_model),
        ("Gemini Flash Lite (repli)", fallback_model),
    ]

    report_content = None
    errors: list[str] = []

    for label, model_name in models_to_try:
        if not model_name:
            continue
        try:
            print(f"[INFO] Tentative de rédaction du mémo avec {label} (`{model_name}`)...")
            llm = get_gwenflow_llm(model_name=model_name)
            agent = Agent(
                name="GeopoliticalReportWriter",
                instructions=system_instructions,
                llm=llm,
            )
            response = agent.run(prompt)
            if response and response.content and len(response.content.strip()) > 100:
                report_content = response.content
                print(f"[OK] Rapport rédigé avec succès via {label} (`{model_name}`).")
                break
            else:
                raise RuntimeError(f"Contenu généré vide ou incomplet avec {model_name}.")
        except Exception as e:
            err_msg = f"{label} (`{model_name}`): {e}"
            print(f"[WARN] Échec de la génération avec {err_msg}")
            errors.append(err_msg)

    if not report_content:
        raise RuntimeError(
            "Échec de la rédaction du rapport avec l'ensemble des modèles prévus :\n"
            + "\n".join(f" - {err}" for err in errors)
        )

    # Passe de validation de cohérence par un second agent léger (Gemini Flash Lite)
    if validate:
        report_content = validate_report_coherence(report_content, validator_model=validator_model)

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

