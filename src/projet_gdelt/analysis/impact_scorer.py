from collections import Counter, defaultdict
from datetime import datetime, timedelta
import math
import re
from typing import Any, Optional
from urllib.parse import urlparse

import pandas as pd

from projet_gdelt.database.duckdb_manager import GeopoliticsDatabase
from projet_gdelt.nlp.analyzer import analyze_article_nlp
from projet_gdelt.nlp.scraper import fetch_and_extract_article

# Mots-clés caractéristiques de faits divers domestiques, crimes locaux, faits divers people ou divertissement
NOISE_PATTERNS = {
    "russell-brand", "married-at-first-sight", "christmas-advert", "shooting-driver",
    "attempted-porsche-robbery", "cult-sentenced", "rock-anthem", "high-school-honors",
    "rape", "sexual-assault", "sex-assault", "lottery", "reality-tv", "celebrity",
    "killer-cop", "bottle-attack", "exposes-himself", "child-sex-abuse", "bereaved-families",
    "porsche", "fatal-crash", "dog-attack", "pedestrian-struck", "car-crash", "burglary",
    "shoplifting", "domestic-violence", "divorce", "grizzly-bear", "bear-cubs",
    "missing-girl", "missing-girls", "crime-watch", "horrified-allegations", "david-walliams",
    "jonathan-ross", "failed-injunction", "public-library", "vinterviews", "bad-religions",
    "australian-touring", "suspected-homicide-aboard-cruise", "cruise-ship-suspected-homicide",
    "building-collapse", "building-collapses", "brooklyn-collapse", "fitness-center",
    "logan-circle", "4-people-shot", "active-shooting", "chemical-gas-leak",
    "boat-collision", "tanker-collides", "tanker-hits-a-river-cruise", "crashed-cruise-ship",
    "armed-robberies", "pulling-knife", "genetic-test", "opinion-and-no-right",
    "millar-western", "ceqa-prop", "youth-jobs-scheme", "neets-rise", "hot-mic-banter",
    "golden-jubilee", "measles-elimination", "derailment", "train-crash", "kacey-musgraves",
    "miranda-lambert", "meghan-markle", "prince-harry", "andrew-block",
}

NOISE_URL_SEGMENTS = (
    "/entertainment/",
    "/showbiz/",
    "/sports/",
    "/lifestyle/",
    "/royal/",
    "/vinterviews/",
)

# Médias d'information nationale et internationale reconnus pour valoriser les URLs de référence
REPUTABLE_OUTLETS = {
    "reuters.com", "apnews.com", "bbc.com", "bbc.co.uk", "cnn.com", "nytimes.com",
    "theguardian.com", "washingtonpost.com", "lemonde.fr", "france24.com", "aljazeera.com",
    "japantoday.com", "channelnewsasia.com", "abcnews.go.com", "newsweek.com",
    "independent.co.uk", "ynetnews.com", "dw.com", "latimes.com",
    "hindustantimes.com", "businesstimes.com.sg",
    "theglobeandmail.com", "ibtimes.co.uk", "nypost.com", "inquirer.com",
    "chicagotribune.com", "aa.com.tr", "koreatimes.co.kr",
}

LOW_PRIORITY_OUTLETS = (
    "iheart.com",
    "patch.com",
    "regional_news",
    "winnipegfreepress.com",
)

# Indicateurs d'événements macro-étatiques, diplomatiques, militaires ou d'infrastructures critiques
STATE_MACRO_KEYWORDS = {
    "PRESIDENT", "PRIME MINISTER", "GOVERNMENT", "PARLIAMENT", "SENATE", "CONGRESS",
    "MINISTER", "MILITARY", "DEFENSE", "INTELLIGENCE", "ADMINISTRATION", "WHITE HOUSE",
    "KREMLIN", "PENTAGON", "NATO", "EUROPEAN", "UNITED NATIONS", "EMBASSY", "COALITION",
    "SANCTION", "SUMMIT", "TREATY", "CEASEFIRE", "MISSILE", "STRIKE", "WAR", "NUCLEAR",
    "ENVOY", "DIPLOMAT", "SECRETARY", "CHANCELLOR", "KING", "SUPREME COURT", "FAA",
    "OUTAGE", "CYBER", "ESPIONAGE", "SPY", "MICROSOFT", "NVIDIA",
}

STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "have", "has", "had", "not", "but",
    "are", "was", "were", "will", "would", "could", "should", "after", "before", "about",
    "into", "over", "under", "between", "among", "amid", "amidst", "against", "during",
    "news", "article", "articles", "story", "stories", "world", "national", "international",
    "local", "politics", "business", "report", "reports", "says", "said", "claims", "claim",
    "today", "latest", "update", "updates", "live", "breaking", "content", "index", "html",
    "htm", "php", "asp", "category", "highlight", "flashes", "spotlight", "post", "page",
    "pages", "view", "read", "more", "what", "when", "where", "which", "while", "who", "whom",
    "why", "how", "their", "there", "these", "those", "they", "them", "then", "than", "some",
    "such", "only", "other", "another", "first", "second", "third", "last", "next", "new",
    "year", "years", "month", "months", "week", "weeks", "day", "days", "hour", "hours",
    "time", "times", "make", "makes", "made", "take", "takes", "took", "give", "gives", "gave",
    "just", "like", "know", "need", "want", "look", "find", "tell", "call", "keep", "begin",
    "seem", "help", "turn", "start", "show", "hear", "play", "move", "live", "believe",
    "hold", "bring", "happen", "write", "provide", "sit", "stand", "lose", "pay", "meet",
    "include", "continue", "set", "learn", "change", "lead", "understand", "watch", "follow",
    "stop", "create", "speak", "allow", "add", "spend", "grow", "open", "walk", "win", "offer",
    "remember", "love", "consider", "appear", "buy", "wait", "serve", "die", "send", "expect",
    "build", "stay", "fall", "cut", "reach", "remain", "suggest", "raise", "pass",
    "sell", "require", "decide", "return", "explain", "hope", "develop", "carry", "break",
    "receive", "agree", "support", "hit", "produce", "eat", "cover", "catch", "draw", "choose",
    "state", "states", "united", "country", "countries", "people", "official", "officials",
    "authority", "authorities", "government", "governments", "leader", "leaders", "major",
    "plan", "plans", "deal", "deals", "head", "heads", "face", "faces", "back",
    "down", "out", "off", "near", "still", "even", "also", "very", "much", "many", "most",
    "several", "million", "billion", "three", "four", "five", "seven", "eight", "nine",
    "two", "six", "ten", "one", "man", "woman", "men", "women", "person", "child", "children",
    "family", "families", "police", "court", "judge", "city", "town", "county", "street",
    "road", "avenue", "center", "centre", "area", "region", "part", "side", "group",
    "nation", "npr", "bbc", "cnn", "ap", "reuters", "top", "big", "high", "low", "can",
    "following", "large", "end", "ahead", "life", "arts", "sci", "tech",
    "jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "sept", "oct", "nov", "dec",
    "january", "february", "march", "april", "june", "july", "august", "september",
    "october", "november", "december",
}

KEEP_2LETTER = {"us", "uk", "eu", "un", "ai"}

SYNONYM_MAP = {
    "russian": "russia", "moscow": "russia", "kremlin": "russia", "putin": "russia",
    "ukrainian": "ukraine", "kyiv": "ukraine", "zelensky": "ukraine", "zelenskyy": "ukraine",
    "iranian": "iran", "irans": "iran", "tehran": "iran", "irgc": "iran", "khamenei": "iran",
    "israeli": "israel", "jerusalem": "israel", "netanyahu": "israel", "idf": "israel",
    "palestinian": "gaza", "hamas": "gaza",
    "chinese": "china", "beijing": "china",
    "british": "uk", "britain": "uk", "london": "uk",
    "european": "eu", "europe": "eu", "brussels": "eu",
    "american": "us", "usa": "us", "washington": "us",
    "grounded": "ground", "flights": "flight", "airports": "airport", "departures": "departure",
    "sanctions": "sanction", "talks": "talk", "strikes": "strike", "attacks": "attack",
    "protests": "protest", "leaders": "leader", "envoys": "envoy", "meetings": "meeting",
}

GENERIC_GEO_TOKENS = {
    "us", "uk", "eu", "un", "trump", "white", "house", "president",
    "minister", "military", "global", "foreign", "security", "national",
    "election", "policy", "flight", "congress", "senate", "democrat", "republican",
}

MONTH_MAP = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}


def get_date_window(
    db: GeopoliticsDatabase,
    days: int = 7,
    end_date: Optional[int] = None,
) -> tuple[int, int]:
    """
    Calcule la fenêtre temporelle dynamique stricte de N jours inclusifs
    au format SQLDATE/DATEADDED entier (ex: 20261109 à 20261115 pour days=7).
    Utilise MAX(DATEADDED) par défaut, avec fallback sur MAX(SQLDATE).
    """
    if end_date is None:
        max_date_val = None
        try:
            row = db.query_df("SELECT MAX(DATEADDED) as max_date FROM events WHERE DATEADDED IS NOT NULL")
            if not row.empty and row["max_date"].iloc[0] is not None:
                max_date_val = int(row["max_date"].iloc[0])
        except Exception:
            max_date_val = None

        if max_date_val is None:
            row = db.query_df("SELECT MAX(SQLDATE) as max_date FROM events WHERE SQLDATE IS NOT NULL")
            if not row.empty and row["max_date"].iloc[0] is not None:
                max_date_val = int(row["max_date"].iloc[0])

        if max_date_val is None:
            end_date = int(datetime.now().strftime("%Y%m%d"))
        else:
            end_date = max_date_val

    end_dt = datetime.strptime(str(end_date), "%Y%m%d")
    start_dt = end_dt - timedelta(days=max(1, days - 1))
    start_date = int(start_dt.strftime("%Y%m%d"))
    return start_date, end_date


def has_stale_url_date(url: str, start_dt: datetime) -> bool:
    """
    Détecte une date explicite dans l'URL (YYYY/MM/DD, YYYY-MM-DD ou YYYY/mon/DD)
    et rejette les articles publiés avant la fenêtre temporelle demandée.
    """
    cutoff = start_dt - timedelta(days=1)

    m_num = re.search(r"(20\d{2})[-/](0[1-9]|1[0-2])[-/](0[1-9]|[12]\d|3[01])", url)
    if m_num:
        try:
            u_dt = datetime(int(m_num.group(1)), int(m_num.group(2)), int(m_num.group(3)))
            if u_dt < cutoff:
                return True
        except ValueError:
            pass

    m_mon = re.search(
        r"/(20\d{2})/(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)/(0?[1-9]|[12]\d|3[01])/",
        url.lower(),
    )
    if m_mon:
        try:
            u_dt = datetime(int(m_mon.group(1)), MONTH_MAP[m_mon.group(2)], int(m_mon.group(3)))
            if u_dt < cutoff:
                return True
        except ValueError:
            pass

    return False


def is_domestic_noise(url: str, event_code: Any = None, all_actors: str = "") -> bool:
    """Détecte si un article correspond à un fait divers local, sport, people ou divertissement."""
    url_lower = url.lower()
    if any(pattern in url_lower for pattern in NOISE_PATTERNS):
        return True
    if any(seg in url_lower for seg in NOISE_URL_SEGMENTS):
        return True

    try:
        code_int = int(event_code) if pd.notna(event_code) else 0
    except (ValueError, TypeError):
        code_int = 0

    if code_int in (173, 180, 181, 182):
        actors_upper = all_actors.upper()
        if not any(k in actors_upper for k in STATE_MACRO_KEYWORDS):
            return True

    return False


def extract_url_tokens(url: str) -> list[str]:
    """
    Extrait et normalise les tokens sémantiques du chemin d'une URL de presse
    pour permettre le clustering thématique non supervisé.
    """
    path = urlparse(url.lower()).path
    # Supprimer les UUIDs et identifiants hexadécimaux pour éviter les faux tokens
    path = re.sub(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", " ", path)
    words = re.findall(r"[a-z]{2,}", path)
    tokens: list[str] = []
    for w in words:
        if len(w) == 2 and w not in KEEP_2LETTER:
            continue
        if w in STOPWORDS:
            continue
        w = SYNONYM_MAP.get(w, w)
        if len(w) > 5 and w.endswith("s") and not w.endswith(("ss", "us", "is", "as")):
            w = w[:-1]
        w = SYNONYM_MAP.get(w, w)
        if w not in STOPWORDS and w not in tokens:
            tokens.append(w)
    return tokens


def _is_opaque_slug(slug: str) -> bool:
    """Détecte les slugs d'URL opaques (UUID, identifiants numériques purs)."""
    clean = re.sub(r"\.(html?|php|asp|cms|shtml)$", "", slug.lower())
    return bool(re.match(r"^(article[-_])?[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", clean))


def url_to_readable_headline(url: str) -> str:
    """Convertit le slug final d'une URL de presse en titre lisible de secours."""
    path = urlparse(url).path
    segments = [s for s in path.split("/") if s and not s.isdigit()]
    if not segments:
        return url
    slug = segments[-1]
    if _is_opaque_slug(slug):
        return ""
    slug = re.sub(r"\.(html?|php|asp|cms|shtml)$", "", slug, flags=re.IGNORECASE)
    slug = re.sub(r"^\d+\.", "", slug)
    slug = re.sub(r"[-_][A-Za-z0-9]{16,}$", "", slug)
    slug = re.sub(r"[-_]\d{4,}$", "", slug)
    words = [w for w in re.split(r"[-_]+", slug) if w and not (len(w) >= 6 and w.isdigit())]
    if not words:
        return ""
    headline = " ".join(words)
    return headline[0].upper() + headline[1:]


def rate_article_url(url: str, sources: int, recency_mult: float = 1.0, art_score: float = 0.0) -> float:
    """Note la pertinence, la fraîcheur et la qualité éditoriale d'une URL candidate."""
    domain = urlparse(url.lower()).netloc.removeprefix("www.")
    # art_score intègre déjà la fraîcheur ; ne pas la multiplier une seconde fois
    score = art_score if art_score > 0 else float(sources) * recency_mult

    if any(domain == outlet or domain.endswith(f".{outlet}") for outlet in REPUTABLE_OUTLETS):
        score *= 1.15
    if any(low in domain for low in LOW_PRIORITY_OUTLETS):
        score *= 0.65
    if "protester" in url.lower():
        score *= 0.8
    return score


def _build_cluster_title(countries: Counter, headline: str) -> str:
    """Construit un titre de sujet dynamique propre à partir des pays impliqués et du titre réel."""
    clean_countries = [c for c, _ in countries.most_common(3) if c and c not in {"INC", "UNK", "None", "nan"}]
    clean_headline = " ".join(headline.split()).strip()
    if len(clean_headline) > 140:
        clean_headline = clean_headline[:137].rsplit(" ", 1)[0] + "..."
    if clean_countries:
        return f"🌐 {' / '.join(clean_countries[:2])} — {clean_headline}"
    return f"🌐 {clean_headline}"


def _build_related_developments(items: list[dict[str, Any]], max_items: int = 4) -> list[dict[str, str]]:
    """
    Extrait jusqu'à 4 dépêches distinctes et chronologiques du cluster
    pour restituer l'évolution réelle de la crise sur la semaine.
    """
    selected: list[dict[str, Any]] = []
    # Parcourir des plus récentes et mieux scorées vers les plus anciennes pour retenir les angles majeurs
    ordered = sorted(items, key=lambda x: (x["sqldate"], x["art_score"]), reverse=True)
    for it in ordered:
        headline = url_to_readable_headline(str(it["row"]["SOURCEURL"]))
        if not headline:
            continue
        toks = it["tokens"]
        is_duplicate = False
        for prev in selected:
            union_size = len(toks | prev["tokens"])
            if union_size > 0 and len(toks & prev["tokens"]) / union_size >= 0.65:
                is_duplicate = True
                break
        if not is_duplicate:
            selected.append({**it, "_headline": headline})
        if len(selected) >= max_items:
            break

    # Tri chronologique croissant pour la narration
    selected.sort(key=lambda x: (x["sqldate"], -x["art_score"]))
    return [
        {
            "date": str(it["sqldate"]),
            "headline": it["_headline"],
            "url": str(it["row"]["SOURCEURL"]),
        }
        for it in selected
    ]


def get_top_impact_events(
    db: GeopoliticsDatabase,
    top_n: int = 5,
    enrich_nlp: bool = True,
    days: int = 7,
    end_date: Optional[int] = None,
) -> list[dict[str, Any]]:
    """
    Extrait les événements géopolitiques à plus fort impact des 7 derniers jours depuis DuckDB.

    Pipeline 100% dynamique :
    1. Fenêtre stricte de 7 jours inclusifs croisant DATEADDED et SQLDATE.
    2. Agrégation SQL par SOURCEURL (élimine le sur-comptage multi-lignes GDELT).
    3. Filtrage du bruit domestique/people/sport et des articles porteurs d'une date d'URL antérieure.
    4. Pondération de fraîcheur (Recency Decay) et clustering thématique dynamique non supervisé.
    5. Sélection de l'article de référence le plus pertinent/récent, extraction de chronologie et enrichissement NLP.
    """
    start_date, end_date = get_date_window(db, days=days, end_date=end_date)
    start_dt = datetime.strptime(str(start_date), "%Y%m%d")
    end_dt = datetime.strptime(str(end_date), "%Y%m%d")
    span_days = max(1, (end_dt - start_dt).days)

    query = """
    SELECT
        SOURCEURL,
        MAX(SQLDATE) as sqldate,
        MAX(DATEADDED) as dateadded,
        COUNT(*) as rows_cnt,
        MAX(NumMentions) as max_mentions,
        MAX(NumSources) as max_sources,
        ARG_MAX(GoldsteinScale, ABS(GoldsteinScale)) as goldstein,
        AVG(AvgTone) as avg_tone,
        ARG_MAX(GlobalEventID, NumMentions) as event_id,
        ARG_MAX(COALESCE(Actor1Name, 'Non spécifié'), NumMentions) as actor1,
        ARG_MAX(COALESCE(Actor1CountryCode, 'INC'), NumMentions) as actor1_country,
        ARG_MAX(COALESCE(Actor2Name, 'Non spécifié'), NumMentions) as actor2,
        ARG_MAX(COALESCE(Actor2CountryCode, 'INC'), NumMentions) as actor2_country,
        ARG_MAX(EventCode, NumMentions) as event_code,
        ARG_MAX(ActionGeo_FullName, NumMentions) as location,
        ARG_MAX(ActionGeo_CountryCode, NumMentions) as geo_country,
        STRING_AGG(DISTINCT COALESCE(Actor1CountryCode, '') || ',' || COALESCE(Actor2CountryCode, ''), ',') as all_countries,
        STRING_AGG(DISTINCT COALESCE(Actor1Name, '') || ' ' || COALESCE(Actor2Name, ''), ' ') as all_actors
    FROM events
    WHERE DATEADDED >= ? AND DATEADDED <= ?
      AND SQLDATE >= ? AND SQLDATE <= ?
      AND SOURCEURL IS NOT NULL
      AND SOURCEURL != ''
      AND (Actor1CountryCode IS NOT NULL OR Actor2CountryCode IS NOT NULL OR ActionGeo_CountryCode IS NOT NULL)
    GROUP BY SOURCEURL
    ORDER BY (LN(1 + MAX(NumMentions)) * LN(1 + MAX(NumSources))) DESC
    LIMIT 500;
    """

    df = db.query_df(query, [start_date, end_date, start_date, end_date])
    if df.empty:
        return []

    items: list[dict[str, Any]] = []
    for _, row in df.iterrows():
        url = str(row["SOURCEURL"])
        all_actors = str(row["all_actors"] or "")

        if is_domestic_noise(url, row["event_code"], all_actors):
            continue
        if has_stale_url_date(url, start_dt):
            continue

        tokens = extract_url_tokens(url)
        if len(tokens) < 2:
            continue

        country_set = {
            c.strip()
            for c in str(row["all_countries"] or "").split(",")
            if c.strip() and c.strip() not in ("INC", "None", "nan", "UNK")
        }
        if not country_set:
            geo_c = str(row["geo_country"] or "").strip()
            if geo_c and geo_c not in ("INC", "None", "nan", "UNK"):
                country_set.add(geo_c)

        actors_upper = all_actors.upper()
        url_upper = url.upper()
        a1c = str(row["actor1_country"] or "INC")
        a2c = str(row["actor2_country"] or "INC")
        is_intl = len(country_set) >= 2 or (a1c != a2c and a1c != "INC" and a2c != "INC")
        has_macro = any(k in actors_upper or k in url_upper for k in STATE_MACRO_KEYWORDS)

        if not is_intl and not has_macro:
            continue

        sqldate_int = int(row["sqldate"])
        ev_dt = datetime.strptime(str(sqldate_int), "%Y%m%d")
        days_ago = max(0, (end_dt - ev_dt).days)
        recency_mult = 1.0 + 0.06 * max(0, span_days - min(days_ago, span_days))

        g_val = abs(float(row["goldstein"])) if pd.notna(row["goldstein"]) else 0.0
        goldstein_mult = 1.0 + 0.04 * g_val

        max_mentions = int(row["max_mentions"]) if pd.notna(row["max_mentions"]) else 0
        max_sources = int(row["max_sources"]) if pd.notna(row["max_sources"]) else 0
        art_score = math.log(1 + max_mentions) * math.log(1 + max_sources) * recency_mult * goldstein_mult

        if is_intl:
            art_score *= 1.15
        if has_macro:
            art_score *= 1.10

        items.append({
            "row": row,
            "tokens": set(tokens),
            "token_list": tokens,
            "countries": country_set,
            "art_score": art_score,
            "recency_mult": recency_mult,
            "sqldate": sqldate_int,
        })

    if not items:
        return []

    # Clustering dynamique non supervisé par similarité sémantique des tokens et pays
    clusters: list[dict[str, Any]] = []
    for item in sorted(items, key=lambda x: x["art_score"], reverse=True):
        best_cluster = None
        best_sim = 0.0
        for cluster in clusters:
            common_tokens = item["tokens"] & cluster["core_tokens"]
            specific_common = common_tokens - GENERIC_GEO_TOKENS
            common_countries = item["countries"] & cluster["countries"]

            matches = len(common_tokens) >= 2 and len(specific_common) >= 1
            if matches:
                sim = len(common_tokens) + 0.5 * len(specific_common) + (0.5 if common_countries else 0.0)
                if sim > best_sim:
                    best_sim = sim
                    best_cluster = cluster

        if best_cluster is not None:
            best_cluster["items"].append(item)
            best_cluster["token_counts"].update(item["tokens"])
            best_cluster["country_counts"].update(item["countries"])
            best_cluster["countries"].update(item["countries"])
            best_cluster["core_tokens"] = {t for t, _ in best_cluster["token_counts"].most_common(15)}
        else:
            clusters.append({
                "items": [item],
                "token_counts": Counter(item["tokens"]),
                "country_counts": Counter(item["countries"]),
                "core_tokens": set(item["tokens"]),
                "countries": set(item["countries"]),
            })

    # Score final de chaque cluster
    for cluster in clusters:
        cluster["items"].sort(key=lambda x: (x["art_score"], x["sqldate"]), reverse=True)
        top_item = cluster["items"][0]
        corroboration_bonus = 1.0 + 0.18 * math.log(len(cluster["items"]))
        cluster["final_score"] = round(top_item["art_score"] * corroboration_bonus, 2)
        cluster["total_mentions"] = sum(
            int(x["row"]["max_mentions"]) if pd.notna(x["row"]["max_mentions"]) else 0
            for x in cluster["items"]
        )
        cluster["total_sources"] = sum(
            int(x["row"]["max_sources"]) if pd.notna(x["row"]["max_sources"]) else 0
            for x in cluster["items"]
        )
        cluster["min_date"] = min(x["sqldate"] for x in cluster["items"])
        cluster["max_date"] = max(x["sqldate"] for x in cluster["items"])
        cluster["top_keywords"] = [t for t, _ in cluster["token_counts"].most_common(5)]

    clusters.sort(key=lambda c: c["final_score"], reverse=True)

    cutoff_scrape = start_dt - timedelta(days=2)
    events_output: list[dict[str, Any]] = []

    for cluster in clusters[:top_n]:
        # Tri des articles candidats en valorisant qualité de source, score et fraîcheur
        candidates = sorted(
            cluster["items"],
            key=lambda it: rate_article_url(
                str(it["row"]["SOURCEURL"]),
                int(it["row"]["max_sources"]) if pd.notna(it["row"]["max_sources"]) else 0,
                recency_mult=it["recency_mult"],
                art_score=it["art_score"],
            ),
            reverse=True,
        )
        best_item = candidates[0]
        best_row = best_item["row"]
        best_url = str(best_row["SOURCEURL"])
        fallback_headline = url_to_readable_headline(best_url) or " ".join(cluster["top_keywords"][:4]).title()

        date_range_str = (
            f"{cluster['min_date']} à {cluster['max_date']}"
            if cluster["min_date"] != cluster["max_date"]
            else str(cluster["max_date"])
        )
        related_devs = _build_related_developments(cluster["items"], max_items=4)
        cid_slug = "_".join(cluster["top_keywords"][:3]).upper() or "TOPIC"

        event_data: dict[str, Any] = {
            "event_id": best_row["event_id"],
            "sqldate": str(best_row["sqldate"]),
            "date_range": date_range_str,
            "topic_title": _build_cluster_title(cluster["country_counts"], fallback_headline),
            "cluster_id": f"CLUSTER_{cid_slug}",
            "cluster_keywords": cluster["top_keywords"],
            "cluster_mentions": cluster["total_mentions"],
            "cluster_sources": cluster["total_sources"],
            "cluster_events_count": len(cluster["items"]),
            "related_developments": related_devs,
            "actor1": best_row["actor1"],
            "actor1_country": best_row["actor1_country"],
            "actor2": best_row["actor2"],
            "actor2_country": best_row["actor2_country"],
            "event_code": str(best_row["event_code"]),
            "goldstein": float(best_row["goldstein"]) if pd.notna(best_row["goldstein"]) else 0.0,
            "num_mentions": int(best_row["max_mentions"]) if pd.notna(best_row["max_mentions"]) else 0,
            "num_sources": int(best_row["max_sources"]) if pd.notna(best_row["max_sources"]) else 0,
            "impact_score": cluster["final_score"],
            "location": best_row["location"],
            "source_url": best_url,
            "article_title": fallback_headline,
            "nlp_entities": {"persons": [], "organizations": [], "companies": [], "locations": []},
            "nlp_sentiment": {
                "polarity": 0.0,
                "subjectivity": 0.0,
                "label": "Non analysé",
                "narrative": "Traitement sobre et factuel.",
            },
        }

        if enrich_nlp:
            for cand in candidates[:5]:
                cand_row = cand["row"]
                cand_url = str(cand_row["SOURCEURL"])
                if not cand_url or not cand_url.startswith("http"):
                    continue
                article = fetch_and_extract_article(cand_url)
                if not article or not article.get("text"):
                    continue

                # Éviter un article scrapé dont la métadonnée de date est antérieure à la fenêtre
                art_date_str = str(article.get("date") or "").strip()
                if re.match(r"^\d{4}-\d{2}-\d{2}$", art_date_str):
                    try:
                        art_dt = datetime.strptime(art_date_str, "%Y-%m-%d")
                        if art_dt < cutoff_scrape:
                            continue
                    except ValueError:
                        pass

                scraped_title = (article.get("title") or "").strip() or url_to_readable_headline(cand_url) or fallback_headline
                event_data["event_id"] = cand_row["event_id"]
                event_data["sqldate"] = str(cand_row["sqldate"])
                event_data["actor1"] = cand_row["actor1"]
                event_data["actor1_country"] = cand_row["actor1_country"]
                event_data["actor2"] = cand_row["actor2"]
                event_data["actor2_country"] = cand_row["actor2_country"]
                event_data["location"] = cand_row["location"]
                event_data["source_url"] = cand_url
                event_data["article_title"] = scraped_title
                event_data["topic_title"] = _build_cluster_title(cluster["country_counts"], scraped_title)

                nlp_res = analyze_article_nlp(scraped_title, article.get("text", ""))
                event_data["nlp_entities"] = nlp_res["entities"]
                event_data["nlp_sentiment"] = nlp_res["sentiment"]
                break

        events_output.append(event_data)

    return events_output
