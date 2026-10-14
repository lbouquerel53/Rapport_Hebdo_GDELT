import json
from pathlib import Path
from typing import Optional

from gwenflow import FunctionTool

from projet_gdelt.config import DATA_DIR
from projet_gdelt.database.duckdb_manager import GeopoliticsDatabase


def search_geopolitical_history(
    country_code: str,
    start_date: str = "",
    end_date: str = "",
) -> str:
    """
    Interroge la base de données DuckDB pour récupérer l'historique des événements
    géopolitiques impliquant un pays spécifique (code ISO à 3 lettres, ex: 'FRA', 'USA', 'UKR', 'RUS', 'ISR', 'CHN').
    
    Args:
        country_code: Code pays à 3 lettres (ex: USA, UKR, RUS, ISR, FRA, DEU, GBR).
        start_date: Date de début facultative au format YYYYMMDD (ex: '20261001').
        end_date: Date de fin facultative au format YYYYMMDD (ex: '20261008').
        
    Returns:
        Chaîne JSON résumant les événements, le niveau moyen de tension et les acteurs clés.
    """
    clean_country = country_code.strip().upper()
    db = GeopoliticsDatabase()

    where_clauses = [
        "(Actor1CountryCode = ? OR Actor2CountryCode = ? OR ActionGeo_CountryCode = ?)"
    ]
    params: list = [clean_country, clean_country, clean_country]

    if start_date and start_date.isdigit():
        where_clauses.append("SQLDATE >= ?")
        params.append(int(start_date))

    if end_date and end_date.isdigit():
        where_clauses.append("SQLDATE <= ?")
        params.append(int(end_date))

    where_sql = " AND ".join(where_clauses)

    query = f"""
    SELECT 
        SQLDATE,
        Actor1Name,
        Actor1CountryCode,
        Actor2Name,
        Actor2CountryCode,
        EventCode,
        GoldsteinScale,
        NumMentions,
        NumSources,
        AvgTone,
        ActionGeo_FullName,
        SOURCEURL
    FROM events
    WHERE {where_sql}
    ORDER BY NumMentions DESC
    LIMIT 15;
    """

    df = db.query_df(query, params)

    if df.empty:
        return json.dumps({
            "status": "not_found",
            "message": f"Aucun événement trouvé pour le pays '{clean_country}' sur la période demandée.",
            "country_code": clean_country,
        }, ensure_ascii=False)

    # Statistiques agrégées
    stats_query = f"""
    SELECT 
        COUNT(*) as total_events,
        ROUND(AVG(GoldsteinScale), 2) as avg_goldstein,
        ROUND(AVG(AvgTone), 2) as avg_tone,
        MIN(SQLDATE) as min_date,
        MAX(SQLDATE) as max_date
    FROM events
    WHERE {where_sql};
    """
    stats_df = db.query_df(stats_query, params)
    stats = stats_df.to_dict(orient="records")[0] if not stats_df.empty else {}

    results = {
        "status": "success",
        "country_code": clean_country,
        "aggregate_stats": stats,
        "sample_top_events": df.to_dict(orient="records"),
    }
    return json.dumps(results, ensure_ascii=False, default=str)


def get_latest_weekly_report_summary() -> str:
    """
    Récupère le dernier mémo géopolitique hebdomadaire généré pour résumer
    les 5 crises mondiales majeures des 7 derniers jours.
    """
    report_file = DATA_DIR / "reports" / "weekly_report_latest.md"
    if not report_file.exists():
        return "Aucun rapport hebdomadaire n'a encore été généré. Veuillez lancer uv run report.py."

    with open(report_file, "r", encoding="utf-8") as f:
        content = f.read()
    return content[:3500]  # Limite pour le contexte LLM


def get_agent_tools() -> list[FunctionTool]:
    """Retourne la liste des outils configurés pour l'agent Gwenflow."""
    return [
        FunctionTool.from_function(search_geopolitical_history),
        FunctionTool.from_function(get_latest_weekly_report_summary),
    ]

