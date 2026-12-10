from pathlib import Path

# Chemins principaux du projet
BASE_DIR = Path(__file__).resolve().parent.parent.parent
DATA_DIR = BASE_DIR / "data"
PARQUET_DIR = DATA_DIR / "parquet"
DB_PATH = DATA_DIR / "geopolitics.duckdb"

# Paramètres des sources GDELT
GDELT_DAILY_BASE_URL = "https://data.gdeltproject.org/events/"
GDELT_20_BASE_URL = "http://data.gdeltproject.org/gdeltv2/"
GDELT_LASTUPDATE_URL = "http://data.gdeltproject.org/gdeltv2/lastupdate.txt"

# Paramètres d'ingestion par défaut
DEFAULT_MIN_MENTIONS = 5  # Seuil minimal strict de mentions pour éliminer le bruit
DEFAULT_DAYS_HISTORY = 7  # Fenêtre temporelle par défaut (7 derniers jours pour rapport hebdo)
REQUEST_TIMEOUT = 60      # Timeout en secondes
USER_AGENT = "GDELT-Geopolitics-Agent/1.0 (Academic Research; NLP Master 2)"

# Modèles LLM Gwenflow
PRIMARY_LLM_MODEL = "gemini-4-hydrogen"       # Modèle primaire à fort raisonnement (Gemini Hydrogen)
FALLBACK_LLM_MODEL = "gemini-3.5-flash-lite"  # Modèle de repli rapide
VALIDATOR_LLM_MODEL = FALLBACK_LLM_MODEL      # Agent valideur de cohérence (rapide et léger)
DEFAULT_LLM_MODEL = FALLBACK_LLM_MODEL        # Rétrocompatibilité
