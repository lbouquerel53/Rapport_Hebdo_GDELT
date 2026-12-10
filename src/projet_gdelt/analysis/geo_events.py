"""
Extraction et géolocalisation des actualités GDELT pour le Globe 3D interactif.
Utilise les colonnes ActionGeo_Lat / ActionGeo_Long lorsqu'elles sont présentes,
avec repli automatique sur un résolveur de villes, codes FIPS (GDELT) et ISO-3.
"""

from datetime import date, datetime, timedelta
import json
import math
import os
from typing import Any, Optional
from urllib.parse import urlparse

from dotenv import load_dotenv
from gwenflow import Agent
from gwenflow.llms import ChatGemini
import pandas as pd

from projet_gdelt.analysis.impact_scorer import (
    get_date_window,
    has_stale_url_date,
    is_domestic_noise,
    url_to_readable_headline,
)
from projet_gdelt.config import DATA_DIR, FALLBACK_LLM_MODEL
from projet_gdelt.database.duckdb_manager import GeopoliticsDatabase
from projet_gdelt.nlp.scraper import CACHE_DIR, get_url_hash

TRANSLATIONS_CACHE_FILE = DATA_DIR / "cache" / "globe_translations_fr.json"

# Coordonnées (lat, lon) des grandes villes et zones géopolitiques fréquentes
CITY_COORDS: dict[str, tuple[float, float]] = {
    "gaza": (31.5017, 34.4668),
    "jerusalem": (31.7683, 35.2137),
    "tel aviv": (32.0853, 34.7818),
    "west bank": (31.9466, 35.3027),
    "beirut": (33.8938, 35.5018),
    "damascus": (33.5138, 36.2765),
    "tehran": (35.6892, 51.3890),
    "baghdad": (33.3152, 44.3661),
    "riyadh": (24.7136, 46.6753),
    "abu dhabi": (24.4539, 54.3773),
    "dubai": (25.2048, 55.2708),
    "doha": (25.2854, 51.5310),
    "sanaa": (15.3694, 44.1910),
    "kyiv": (50.4501, 30.5234),
    "kiev": (50.4501, 30.5234),
    "crimea": (45.3453, 34.4997),
    "moscow": (55.7558, 37.6173),
    "sarov": (54.9358, 43.3235),
    "kaliningrad": (54.7104, 20.4522),
    "st. petersburg": (59.9343, 30.3351),
    "washington": (38.9072, -77.0369),
    "new york": (40.7128, -74.0060),
    "texas": (31.9686, -99.9018),
    "fort hood": (31.1349, -97.7756),
    "california": (36.7783, -119.4179),
    "silicon valley": (37.3875, -122.0575),
    "chicago": (41.8781, -87.6298),
    "miami": (25.7617, -80.1918),
    "london": (51.5074, -0.1278),
    "paris": (48.8566, 2.3522),
    "berlin": (52.5200, 13.4050),
    "brussels": (50.8503, 4.3517),
    "geneva": (46.2044, 6.1432),
    "rome": (41.9028, 12.4964),
    "madrid": (40.4168, -3.7038),
    "warsaw": (52.2297, 21.0122),
    "ankara": (39.9334, 32.8597),
    "istanbul": (41.0082, 28.9784),
    "cairo": (30.0444, 31.2357),
    "beijing": (39.9042, 116.4074),
    "shanghai": (31.2304, 121.4737),
    "hong kong": (22.3193, 114.1694),
    "taipei": (25.0330, 121.5654),
    "tokyo": (35.6762, 139.6503),
    "seoul": (37.5665, 126.9780),
    "pyongyang": (39.0392, 125.7625),
    "new delhi": (28.6139, 77.2090),
    "delhi": (28.6139, 77.2090),
    "mumbai": (19.0760, 72.8777),
    "islamabad": (33.6844, 73.0479),
    "kabul": (34.5553, 69.2075),
    "manila": (14.5995, 120.9842),
    "singapore": (1.3521, 103.8198),
    "bangkok": (13.7563, 100.5018),
    "jakarta": (-6.2088, 106.8456),
    "hanoi": (21.0285, 105.8542),
    "sydney": (-33.8688, 151.2093),
    "canberra": (-35.2809, 149.1300),
    "melbourne": (-37.8136, 144.9631),
    "ottawa": (45.4215, -75.6972),
    "toronto": (43.6532, -79.3832),
    "mexico city": (19.4326, -99.1332),
    "brasilia": (-15.8267, -47.9218),
    "sao paulo": (-23.5505, -46.6333),
    "buenos aires": (-34.6037, -58.3816),
    "caracas": (10.4806, -66.9036),
    "bogota": (4.7110, -74.0721),
    "johannesburg": (-26.2041, 28.0473),
    "nairobi": (-1.2921, 36.8219),
    "khartoum": (15.5007, 32.5599),
    "lagos": (6.5244, 3.3792),
    "addis ababa": (9.0320, 38.7469),
    "tripoli": (32.8872, 13.1913),
    "rabat": (34.0209, -6.8416),
    "algiers": (36.7538, 3.0588),
    "tunis": (36.8065, 10.1815),
    "stockholm": (59.3293, 18.0686),
    "oslo": (59.9139, 10.7522),
    "helsinki": (60.1699, 24.9384),
    "vienna": (48.2082, 16.3738),
    "amsterdam": (52.3676, 4.9041),
    "athens": (37.9838, 23.7275),
    "minsk": (53.9006, 27.5590),
    "tbilisi": (41.7151, 44.8271),
}

# Codes FIPS 10-4 (utilisés par GDELT dans ActionGeo_CountryCode) -> (lat, lon)
FIPS_COORDS: dict[str, tuple[float, float]] = {
    "US": (38.9072, -77.0369),
    "UK": (51.5074, -0.1278),
    "FR": (48.8566, 2.3522),
    "GM": (52.5200, 13.4050),
    "IT": (41.9028, 12.4964),
    "SP": (40.4168, -3.7038),
    "PL": (52.2297, 21.0122),
    "NL": (52.3676, 4.9041),
    "BE": (50.8503, 4.3517),
    "SZ": (46.9480, 7.4474),
    "SW": (59.3293, 18.0686),
    "NO": (59.9139, 10.7522),
    "FI": (60.1699, 24.9384),
    "DA": (55.6761, 12.5683),
    "AU": (48.2082, 16.3738),
    "GR": (37.9838, 23.7275),
    "PO": (38.7223, -9.1393),
    "EI": (53.3498, -6.2603),
    "RO": (44.4268, 26.1025),
    "HU": (47.4979, 19.0402),
    "EZ": (50.0755, 14.4378),
    "RS": (55.7558, 37.6173),
    "UP": (50.4501, 30.5234),
    "BO": (53.9006, 27.5590),
    "TU": (39.9334, 32.8597),
    "IS": (31.7683, 35.2137),
    "GZ": (31.5017, 34.4668),
    "WE": (31.9466, 35.3027),
    "LE": (33.8938, 35.5018),
    "SY": (33.5138, 36.2765),
    "IR": (35.6892, 51.3890),
    "IZ": (33.3152, 44.3661),
    "SA": (24.7136, 46.6753),
    "AE": (24.4539, 54.3773),
    "QA": (25.2854, 51.5310),
    "JO": (31.9454, 35.9284),
    "YM": (15.3694, 44.1910),
    "EG": (30.0444, 31.2357),
    "CH": (39.9042, 116.4074),
    "TW": (25.0330, 121.5654),
    "JA": (35.6762, 139.6503),
    "KS": (37.5665, 126.9780),
    "KN": (39.0392, 125.7625),
    "IN": (28.6139, 77.2090),
    "PK": (33.6844, 73.0479),
    "AF": (34.5553, 69.2075),
    "BG": (23.8103, 90.4125),
    "BM": (19.7633, 96.0785),
    "TH": (13.7563, 100.5018),
    "VM": (21.0285, 105.8542),
    "RP": (14.5995, 120.9842),
    "ID": (-6.2088, 106.8456),
    "MY": (3.1390, 101.6869),
    "SN": (1.3521, 103.8198),
    "AS": (-33.8688, 151.2093),
    "NZ": (-41.2865, 174.7762),
    "CA": (45.4215, -75.6972),
    "MX": (19.4326, -99.1332),
    "CU": (23.1136, -82.3666),
    "HA": (18.5944, -72.3074),
    "CO": (4.7110, -74.0721),
    "VE": (10.4806, -66.9036),
    "BR": (-15.8267, -47.9218),
    "AR": (-34.6037, -58.3816),
    "CI": (-33.4489, -70.6693),
    "PE": (-12.0464, -77.0428),
    "SF": (-25.7479, 28.2293),
    "NI": (9.0765, 7.3986),
    "KE": (-1.2921, 36.8219),
    "ET": (9.0320, 38.7469),
    "SU": (15.5007, 32.5599),
    "LY": (32.8872, 13.1913),
    "AG": (36.7538, 3.0588),
    "MO": (34.0209, -6.8416),
    "TS": (36.8065, 10.1815),
    "CG": (-4.4419, 15.2663),
    "SO": (2.0469, 45.3182),
    "ML": (12.6392, -8.0029),
    "KZ": (51.1605, 71.4704),
    "GG": (41.7151, 44.8271),
    "AM": (40.1792, 44.4991),
    "AJ": (40.4093, 49.8671),
}

# Codes ISO-3 (utilisés par GDELT dans Actor1CountryCode / Actor2CountryCode) -> (lat, lon)
ISO3_COORDS: dict[str, tuple[float, float]] = {
    "USA": (38.9072, -77.0369),
    "GBR": (51.5074, -0.1278),
    "FRA": (48.8566, 2.3522),
    "DEU": (52.5200, 13.4050),
    "ITA": (41.9028, 12.4964),
    "ESP": (40.4168, -3.7038),
    "POL": (52.2297, 21.0122),
    "NLD": (52.3676, 4.9041),
    "BEL": (50.8503, 4.3517),
    "CHE": (46.9480, 7.4474),
    "SWE": (59.3293, 18.0686),
    "NOR": (59.9139, 10.7522),
    "FIN": (60.1699, 24.9384),
    "DNK": (55.6761, 12.5683),
    "AUT": (48.2082, 16.3738),
    "GRC": (37.9838, 23.7275),
    "PRT": (38.7223, -9.1393),
    "IRL": (53.3498, -6.2603),
    "ROU": (44.4268, 26.1025),
    "HUN": (47.4979, 19.0402),
    "CZE": (50.0755, 14.4378),
    "RUS": (55.7558, 37.6173),
    "UKR": (50.4501, 30.5234),
    "BLR": (53.9006, 27.5590),
    "TUR": (39.9334, 32.8597),
    "ISR": (31.7683, 35.2137),
    "PSE": (31.5017, 34.4668),
    "LBN": (33.8938, 35.5018),
    "SYR": (33.5138, 36.2765),
    "IRN": (35.6892, 51.3890),
    "IRQ": (33.3152, 44.3661),
    "SAU": (24.7136, 46.6753),
    "ARE": (24.4539, 54.3773),
    "QAT": (25.2854, 51.5310),
    "JOR": (31.9454, 35.9284),
    "YEM": (15.3694, 44.1910),
    "EGY": (30.0444, 31.2357),
    "CHN": (39.9042, 116.4074),
    "TWN": (25.0330, 121.5654),
    "JPN": (35.6762, 139.6503),
    "KOR": (37.5665, 126.9780),
    "PRK": (39.0392, 125.7625),
    "IND": (28.6139, 77.2090),
    "PAK": (33.6844, 73.0479),
    "AFG": (34.5553, 69.2075),
    "BGD": (23.8103, 90.4125),
    "MMR": (19.7633, 96.0785),
    "THA": (13.7563, 100.5018),
    "VNM": (21.0285, 105.8542),
    "PHL": (14.5995, 120.9842),
    "IDN": (-6.2088, 106.8456),
    "MYS": (3.1390, 101.6869),
    "SGP": (1.3521, 103.8198),
    "AUS": (-33.8688, 151.2093),
    "NZL": (-41.2865, 174.7762),
    "CAN": (45.4215, -75.6972),
    "MEX": (19.4326, -99.1332),
    "CUB": (23.1136, -82.3666),
    "HTI": (18.5944, -72.3074),
    "COL": (4.7110, -74.0721),
    "VEN": (10.4806, -66.9036),
    "BRA": (-15.8267, -47.9218),
    "ARG": (-34.6037, -58.3816),
    "CHL": (-33.4489, -70.6693),
    "PER": (-12.0464, -77.0428),
    "ZAF": (-25.7479, 28.2293),
    "NGA": (9.0765, 7.3986),
    "KEN": (-1.2921, 36.8219),
    "ETH": (9.0320, 38.7469),
    "SDN": (15.5007, 32.5599),
    "LBY": (32.8872, 13.1913),
    "DZA": (36.7538, 3.0588),
    "MAR": (34.0209, -6.8416),
    "TUN": (36.8065, 10.1815),
    "COD": (-4.4419, 15.2663),
    "SOM": (2.0469, 45.3182),
    "MLI": (12.6392, -8.0029),
    "KAZ": (51.1605, 71.4704),
    "GEO": (41.7151, 44.8271),
    "ARM": (40.1792, 44.4991),
    "AZE": (40.4093, 49.8671),
    "EUR": (50.8503, 4.3517),
}


def resolve_coordinates(
    location_name: str,
    fips_code: str,
    actor1_iso: str,
    actor2_iso: str,
    raw_lat: Optional[float] = None,
    raw_lon: Optional[float] = None,
) -> Optional[tuple[float, float]]:
    """Résout (lat, lon) par ordre de précision : natif > ville/région > FIPS > ISO-3."""
    if raw_lat is not None and raw_lon is not None:
        if not (math.isnan(raw_lat) or math.isnan(raw_lon)):
            if -90 <= raw_lat <= 90 and -180 <= raw_lon <= 180 and not (raw_lat == 0 and raw_lon == 0):
                return float(raw_lat), float(raw_lon)

    loc_lower = (location_name or "").lower()
    for city, coords in CITY_COORDS.items():
        if city in loc_lower:
            return coords

    fips = (fips_code or "").strip().upper()
    if fips in FIPS_COORDS:
        return FIPS_COORDS[fips]

    for iso in (actor1_iso, actor2_iso):
        iso_clean = (iso or "").strip().upper()
        if iso_clean in ISO3_COORDS:
            return ISO3_COORDS[iso_clean]

    return None


def _get_cached_title(url: str) -> str:
    """Retourne le titre mis en cache par trafilatura s'il existe localement."""
    if not url:
        return ""
    cache_file = CACHE_DIR / f"{get_url_hash(url)}.json"
    if cache_file.exists():
        try:
            with open(cache_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            return str(data.get("title") or "").strip()
        except Exception:
            return ""
    return ""


def _classify_tone(goldstein: float, avg_tone: float) -> tuple[str, str]:
    """Retourne (catégorie, libellé qualitatif) sans exposer de scores techniques bruts."""
    if goldstein <= -5.0 or avg_tone <= -4.5:
        return "tension", "Forte tension"
    if goldstein < -1.0 or avg_tone < -1.5:
        return "friction", "Frictions notables"
    if goldstein >= 3.0 and avg_tone >= 0.5:
        return "cooperation", "Signal coopératif"
    return "neutral", "Traitement factuel"


def _format_date(sqldate: int) -> str:
    s = str(sqldate)
    if len(s) == 8:
        return f"{s[6:8]}/{s[4:6]}/{s[:4]}"
    return s


def _load_translation_cache() -> dict[str, dict[str, str]]:
    if TRANSLATIONS_CACHE_FILE.exists():
        try:
            with open(TRANSLATIONS_CACHE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                return data
        except Exception:
            pass
    return {}


def _save_translation_cache(cache: dict[str, dict[str, str]]) -> None:
    try:
        TRANSLATIONS_CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(TRANSLATIONS_CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(cache, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def translate_events_to_french(
    events: list[dict[str, Any]],
    model_name: str = FALLBACK_LLM_MODEL,
) -> list[dict[str, Any]]:
    """
    Traduit en français les titres et lieux des actualités du globe en un seul appel batch
    via Gemini Flash Lite, avec mise en cache disque pour éviter toute retraduction.
    """
    if not events:
        return events

    cache = _load_translation_cache()
    to_translate: list[dict[str, Any]] = []

    for ev in events:
        key = f"{ev['title']}||{ev['location']}"
        cached = cache.get(key)
        if cached:
            ev["title"] = cached.get("title", ev["title"])
            if cached.get("location"):
                ev["location"] = cached["location"]
        else:
            to_translate.append({
                "id": ev["id"],
                "title": ev["title"],
                "location": ev["location"],
            })

    if not to_translate:
        return events

    load_dotenv()
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        return events

    instructions = (
        "Tu es un traducteur journalistique français spécialisé en actualités internationales.\n"
        "Traduis en français naturel et concis les champs 'title' et 'location' du tableau JSON fourni.\n"
        "Règles strictes :\n"
        "- Corrige la casse si un titre vient d'une URL (majuscules propres aux noms propres).\n"
        "- Garde exactement le même champ 'id' pour chaque élément.\n"
        "- Réponds UNIQUEMENT avec un tableau JSON valide : "
        "[{\"id\": 1, \"title\": \"...\", \"location\": \"...\"}, ...], sans texte avant/après ni bloc markdown."
    )

    try:
        llm = ChatGemini(model=model_name, api_key=api_key, temperature=0.1)
        translator = Agent(name="GlobeTranslator", instructions=instructions, llm=llm)
        response = translator.run(json.dumps(to_translate, ensure_ascii=False))
        raw = (getattr(response, "content", None) or "").strip()

        # Extraction robuste du tableau JSON [...]
        start_idx = raw.find("[")
        end_idx = raw.rfind("]")
        if start_idx == -1 or end_idx == -1 or end_idx <= start_idx:
            raise ValueError("Tableau JSON introuvable dans la réponse du modèle.")

        translated_items = json.loads(raw[start_idx : end_idx + 1])
        if isinstance(translated_items, list):
            by_id = {int(item["id"]): item for item in translated_items if "id" in item}
            for ev in events:
                tr = by_id.get(ev["id"])
                if tr and tr.get("title"):
                    cache_key = f"{ev['title']}||{ev['location']}"
                    new_title = str(tr["title"]).strip()
                    new_loc = str(tr.get("location") or ev["location"]).strip()
                    cache[cache_key] = {"title": new_title, "location": new_loc}
                    ev["title"] = new_title
                    ev["location"] = new_loc
            _save_translation_cache(cache)
    except Exception as e:
        print(f"[WARN] Traduction FR du globe ignorée : {e}")

    return events


def get_available_globe_date_bounds(db: GeopoliticsDatabase) -> tuple[date, date]:
    """Retourne les dates min et max disponibles dans DuckDB (basées sur DATEADDED)."""
    today = date.today()
    try:
        row = db.query_df(
            """
            SELECT MIN(DATEADDED) AS min_d, MAX(DATEADDED) AS max_d
            FROM events
            WHERE DATEADDED IS NOT NULL AND DATEADDED >= 20000101;
            """
        )
        if not row.empty and pd.notna(row.iloc[0]["min_d"]) and pd.notna(row.iloc[0]["max_d"]):
            min_dt = datetime.strptime(str(int(row.iloc[0]["min_d"])), "%Y%m%d").date()
            max_dt = datetime.strptime(str(int(row.iloc[0]["max_d"])), "%Y%m%d").date()
            return min_dt, max_dt
    except Exception:
        pass
    return today - timedelta(days=7), today


def get_globe_events(
    db: GeopoliticsDatabase,
    limit: int = 40,
    days_window: int = 7,
    start_date: Optional[int] = None,
    end_date: Optional[int] = None,
    translate_fr: bool = True,
) -> dict[str, Any]:
    """
    Extrait les actualités géopolitiques géolocalisées les plus marquantes sur une plage de dates
    (ou les N derniers jours par défaut), traduites en français si demandé, ainsi que les arcs bilatéraux.
    """
    # Détection de la présence éventuelle de ActionGeo_Lat / ActionGeo_Long dans la vue DuckDB
    cols_df = db.query_df("DESCRIBE events;")
    col_names = set(cols_df["column_name"].tolist()) if not cols_df.empty else set()
    has_lat_lon = "ActionGeo_Lat" in col_names and "ActionGeo_Long" in col_names

    if start_date is not None and end_date is not None:
        if start_date > end_date:
            start_date, end_date = end_date, start_date
    else:
        start_date, end_date = get_date_window(db, days=days_window)
    start_dt = datetime.strptime(str(start_date), "%Y%m%d")

    lat_lon_sql = (
        "arg_max(ActionGeo_Lat, NumMentions) AS raw_lat, arg_max(ActionGeo_Long, NumMentions) AS raw_lon,"
        if has_lat_lon
        else "NULL AS raw_lat, NULL AS raw_lon,"
    )

    query = f"""
    SELECT
        SOURCEURL,
        MAX(SQLDATE) AS sqldate,
        MAX(NumMentions) AS max_mentions,
        MAX(NumSources) AS max_sources,
        AVG(GoldsteinScale) AS avg_goldstein,
        AVG(AvgTone) AS avg_tone,
        arg_max(EventCode, NumMentions) AS event_code,
        arg_max(Actor1Name, NumMentions) AS actor1,
        arg_max(Actor1CountryCode, NumMentions) AS actor1_country,
        arg_max(Actor2Name, NumMentions) AS actor2,
        arg_max(Actor2CountryCode, NumMentions) AS actor2_country,
        arg_max(ActionGeo_FullName, NumMentions) AS location,
        arg_max(ActionGeo_CountryCode, NumMentions) AS geo_country,
        {lat_lon_sql}
        STRING_AGG(DISTINCT COALESCE(Actor1Name, '') || ' ' || COALESCE(Actor2Name, ''), ' ') AS all_actors
    FROM events
    WHERE DATEADDED >= ?
      AND DATEADDED <= ?
      AND SQLDATE >= ? AND SQLDATE <= ?
      AND SOURCEURL IS NOT NULL AND SOURCEURL != ''
      AND (ActionGeo_CountryCode IS NOT NULL OR Actor1CountryCode IS NOT NULL)
    GROUP BY SOURCEURL
    ORDER BY (LN(1 + MAX(NumMentions)) * LN(1 + MAX(NumSources))) DESC
    LIMIT 300;
    """

    df = db.query_df(query, [start_date, end_date, start_date, end_date])
    if df.empty:
        return {"events": [], "arcs": [], "date_range": f"{_format_date(start_date)} – {_format_date(end_date)}"}

    events: list[dict[str, Any]] = []
    arcs: list[dict[str, Any]] = []
    seen_headlines: set[str] = set()
    coord_counts: dict[tuple[float, float], int] = {}

    for _, row in df.iterrows():
        if len(events) >= limit:
            break

        url = str(row["SOURCEURL"]).strip()
        all_actors = str(row["all_actors"] or "")
        if is_domestic_noise(url, row["event_code"], all_actors):
            continue
        if has_stale_url_date(url, start_dt):
            continue

        raw_lat = float(row["raw_lat"]) if pd.notna(row["raw_lat"]) else None
        raw_lon = float(row["raw_lon"]) if pd.notna(row["raw_lon"]) else None
        location = str(row["location"] or "").strip()
        geo_country = str(row["geo_country"] or "").strip()
        a1_iso = str(row["actor1_country"] or "").strip()
        a2_iso = str(row["actor2_country"] or "").strip()

        coords = resolve_coordinates(location, geo_country, a1_iso, a2_iso, raw_lat, raw_lon)
        if not coords:
            continue

        headline = _get_cached_title(url) or url_to_readable_headline(url)
        if not headline or len(headline) < 15 or " " not in headline.strip():
            continue

        # Dédoublonnage simple par début de titre normalisé
        norm_key = "".join(c for c in headline.lower()[:42] if c.isalnum())
        if norm_key in seen_headlines:
            continue
        seen_headlines.add(norm_key)

        # Léger décalage en spirale si plusieurs actualités partagent exactement la même coordonnée
        base_key = (round(coords[0], 2), round(coords[1], 2))
        idx_at_coord = coord_counts.get(base_key, 0)
        coord_counts[base_key] = idx_at_coord + 1
        if idx_at_coord > 0:
            angle = idx_at_coord * 2.39996  # angle d'or
            radius = 0.55 * math.sqrt(idx_at_coord)
            lat = max(-85.0, min(85.0, coords[0] + radius * math.sin(angle)))
            lon = coords[1] + radius * math.cos(angle)
        else:
            lat, lon = coords

        goldstein = float(row["avg_goldstein"]) if pd.notna(row["avg_goldstein"]) else 0.0
        avg_tone = float(row["avg_tone"]) if pd.notna(row["avg_tone"]) else 0.0
        tone_cat, tone_label = _classify_tone(goldstein, avg_tone)

        mentions = int(row["max_mentions"]) if pd.notna(row["max_mentions"]) else 0
        sources = int(row["max_sources"]) if pd.notna(row["max_sources"]) else 0
        domain = (urlparse(url).netloc or "").replace("www.", "")

        a1_name = str(row["actor1"] or "").strip()
        a2_name = str(row["actor2"] or "").strip()
        actors_label = " ↔ ".join([a for a in (a1_name, a2_name) if a]) or "Acteurs internationaux"

        event_id = len(events) + 1
        events.append({
            "id": event_id,
            "title": headline,
            "url": url,
            "source_domain": domain,
            "date": _format_date(int(row["sqldate"])),
            "location": location or geo_country or "International",
            "lat": round(lat, 4),
            "lon": round(lon, 4),
            "actors": actors_label,
            "actor1_iso": a1_iso,
            "actor2_iso": a2_iso,
            "mentions": mentions,
            "sources": sources,
            "category": tone_cat,
            "tone_label": tone_label,
            "size": round(min(1.35, 0.32 + 0.14 * math.log1p(mentions)), 3),
        })

        # Arc bilatéral entre deux pays distincts
        if a1_iso and a2_iso and a1_iso != a2_iso and a1_iso in ISO3_COORDS and a2_iso in ISO3_COORDS:
            s_lat, s_lon = ISO3_COORDS[a1_iso]
            e_lat, e_lon = ISO3_COORDS[a2_iso]
            arcs.append({
                "event_id": event_id,
                "startLat": s_lat,
                "startLng": s_lon,
                "endLat": e_lat,
                "endLng": e_lon,
                "category": tone_cat,
                "label": f"{a1_iso} ↔ {a2_iso} — {headline}",
            })

    if translate_fr and events:
        events = translate_events_to_french(events)

    return {
        "events": events,
        "arcs": arcs,
        "date_range": f"{_format_date(start_date)} – {_format_date(end_date)}",
    }
