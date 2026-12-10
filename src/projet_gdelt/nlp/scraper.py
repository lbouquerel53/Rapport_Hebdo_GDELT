import hashlib
import json
from pathlib import Path
from typing import Optional

import trafilatura
from trafilatura.settings import use_config

from projet_gdelt.config import DATA_DIR

CACHE_DIR = DATA_DIR / "cache" / "articles"


def get_url_hash(url: str) -> str:
    """Génère une clé de hash MD5 pour identifier une URL dans le cache."""
    return hashlib.md5(url.encode("utf-8")).hexdigest()


def fetch_and_extract_article(url: str, timeout: int = 10) -> Optional[dict[str, str]]:
    """
    Télécharge et extrait le contenu textuel d'un article de presse.
    Utilise un cache local sur disque pour ne jamais scraper deux fois la même URL.
    
    Retourne un dictionnaire avec 'title', 'text' et 'url', ou None si échec.
    """
    if not url or not url.startswith("http"):
        return None

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_file = CACHE_DIR / f"{get_url_hash(url)}.json"

    # Vérification du cache local
    if cache_file.exists():
        try:
            with open(cache_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass

    # Téléchargement via trafilatura avec timeout configuré
    try:
        config = use_config()
        config.set("DEFAULT", "DOWNLOAD_TIMEOUT", str(timeout))
        downloaded = trafilatura.fetch_url(url, config=config)
        if not downloaded:
            return None

        # Extraction du texte nettoyé et des métadonnées
        extracted = trafilatura.extract(
            downloaded,
            include_comments=False,
            include_tables=False,
            output_format="json",
            with_metadata=True,
        )

        if not extracted:
            return None

        data = json.loads(extracted)
        result = {
            "url": url,
            "title": data.get("title") or "",
            "text": data.get("text") or "",
            "date": data.get("date") or "",
        }

        # On ne stocke que si du texte a été trouvé
        if result["text"]:
            with open(cache_file, "w", encoding="utf-8") as f:
                json.dump(result, f, ensure_ascii=False, indent=2)
            return result

        return None

    except Exception:
        return None

