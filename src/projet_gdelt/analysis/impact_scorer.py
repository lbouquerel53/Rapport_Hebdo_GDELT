from typing import Any

import pandas as pd

from projet_gdelt.database.duckdb_manager import GeopoliticsDatabase
from projet_gdelt.nlp.analyzer import analyze_article_nlp
from projet_gdelt.nlp.scraper import fetch_and_extract_article


def get_top_impact_events(
    db: GeopoliticsDatabase,
    top_n: int = 5,
    enrich_nlp: bool = True,
) -> list[dict[str, Any]]:
    """
    Extrait les événements à plus fort impact des 7 derniers jours depuis DuckDB.
    Formule d'impact : LN(1 + NumMentions) * LN(1 + NumSources) * (1 + ABS(GoldsteinScale))
    
    Effectue un dédoublonnage intelligent par pays/acteurs pour éviter les doublons.
    Enrichit chaque événement majeur avec l'analyse NLP (titre, NER, polarité).
    """
    # Requête DuckDB avec calcul de score d'impact
    query = """
    WITH scored_events AS (
        SELECT 
            GlobalEventID,
            SQLDATE,
            COALESCE(Actor1Name, 'Non spécifié') as Actor1Name,
            COALESCE(Actor1CountryCode, 'INC') as Actor1CountryCode,
            COALESCE(Actor2Name, 'Non spécifié') as Actor2Name,
            COALESCE(Actor2CountryCode, 'INC') as Actor2CountryCode,
            EventCode,
            GoldsteinScale,
            NumMentions,
            NumSources,
            AvgTone,
            ActionGeo_FullName,
            SOURCEURL,
            -- Formule d'impact logarithmique robuste
            (LN(1 + NumMentions) * LN(1 + NumSources) * (1 + ABS(GoldsteinScale))) as impact_score
        FROM events
        WHERE SOURCEURL IS NOT NULL 
          AND SOURCEURL != ''
          AND (Actor1CountryCode IS NOT NULL OR Actor2CountryCode IS NOT NULL)
    ),
    ranked_events AS (
        SELECT 
            *,
            -- Numérotation pour dédoublonner par paire d'acteurs
            ROW_NUMBER() OVER(
                PARTITION BY Actor1CountryCode, Actor2CountryCode 
                ORDER BY impact_score DESC
            ) as rank_in_pair
        FROM scored_events
    )
    SELECT * 
    FROM ranked_events
    WHERE rank_in_pair = 1
    ORDER BY impact_score DESC
    LIMIT ?;
    """

    df = db.query_df(query, [top_n * 2])  # On prend une marge pour le scraping
    events = []

    count = 0
    for _, row in df.iterrows():
        if count >= top_n:
            break

        event_data = {
            "event_id": row["GlobalEventID"],
            "sqldate": str(row["SQLDATE"]),
            "actor1": row["Actor1Name"],
            "actor1_country": row["Actor1CountryCode"],
            "actor2": row["Actor2Name"],
            "actor2_country": row["Actor2CountryCode"],
            "event_code": str(row["EventCode"]),
            "goldstein": float(row["GoldsteinScale"]) if row["GoldsteinScale"] is not None else 0.0,
            "num_mentions": int(row["NumMentions"]) if row["NumMentions"] is not None else 0,
            "num_sources": int(row["NumSources"]) if row["NumSources"] is not None else 0,
            "impact_score": round(float(row["impact_score"]), 2),
            "location": row["ActionGeo_FullName"],
            "source_url": row["SOURCEURL"],
            "article_title": None,
            "nlp_entities": {"persons": [], "organizations": [], "companies": [], "locations": []},
            "nlp_sentiment": {"polarity": 0.0, "subjectivity": 0.0, "label": "Non analysé"},
        }

        # Enrichissement NLP
        if enrich_nlp and row["SOURCEURL"]:
            article = fetch_and_extract_article(row["SOURCEURL"])
            if article and article.get("text"):
                event_data["article_title"] = article.get("title")
                nlp_res = analyze_article_nlp(article.get("title", ""), article.get("text", ""))
                event_data["nlp_entities"] = nlp_res["entities"]
                event_data["nlp_sentiment"] = nlp_res["sentiment"]

        events.append(event_data)
        count += 1

    return events

