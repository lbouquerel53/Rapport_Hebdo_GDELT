from pathlib import Path
from typing import Any, Optional

import duckdb
import pandas as pd

from projet_gdelt.config import DB_PATH, PARQUET_DIR


class GeopoliticsDatabase:
    """Gestionnaire de la base de données DuckDB connectée aux fichiers Parquet GDELT."""

    def __init__(self, db_path: Path = DB_PATH, parquet_dir: Path = PARQUET_DIR, read_only: bool = True):
        self.db_path = db_path
        self.parquet_dir = parquet_dir
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.read_only = read_only
        try:
            self.conn = duckdb.connect(str(self.db_path), read_only=read_only)
            if not read_only:
                self.refresh_views()
        except duckdb.IOException:
            # Fallback en lecture seule si la base est déjà verrouillée par un autre processus (ex: Streamlit)
            self.conn = duckdb.connect(str(self.db_path), read_only=True)
            self.read_only = True

    def refresh_views(self) -> None:
        """
        Crée ou met à jour la vue 'events' pointant vers l'ensemble des fichiers Parquet.
        Supporte le partitionnement Hive (year=YYYY/month=MM).
        """
        parquet_pattern = (self.parquet_dir / "**" / "*.parquet").as_posix()
        files = list(self.parquet_dir.glob("**/*.parquet"))

        if files:
            query = f"""
            CREATE OR REPLACE VIEW events AS 
            SELECT * FROM read_parquet('{parquet_pattern}', hive_partitioning = true);
            """
            self.conn.execute(query)
        else:
            # Table vide si aucun fichier Parquet n'a encore été ingéré
            self.conn.execute("""
            CREATE OR REPLACE VIEW events AS 
            SELECT 
                CAST(NULL AS BIGINT) as GlobalEventID,
                CAST(NULL AS BIGINT) as SQLDATE,
                CAST(NULL AS VARCHAR) as Actor1Name,
                CAST(NULL AS VARCHAR) as Actor1CountryCode,
                CAST(NULL AS VARCHAR) as Actor2Name,
                CAST(NULL AS VARCHAR) as Actor2CountryCode,
                CAST(NULL AS VARCHAR) as EventCode,
                CAST(NULL AS DOUBLE) as GoldsteinScale,
                CAST(NULL AS BIGINT) as NumMentions,
                CAST(NULL AS BIGINT) as NumSources,
                CAST(NULL AS BIGINT) as NumArticles,
                CAST(NULL AS DOUBLE) as AvgTone,
                CAST(NULL AS VARCHAR) as ActionGeo_FullName,
                CAST(NULL AS VARCHAR) as ActionGeo_CountryCode,
                CAST(NULL AS VARCHAR) as SOURCEURL,
                CAST(NULL AS INTEGER) as year,
                CAST(NULL AS INTEGER) as month
            WHERE 1=0;
            """)

    def query_df(self, sql: str, params: Optional[list[Any]] = None) -> pd.DataFrame:
        """Exécute une requête SQL et retourne un DataFrame pandas."""
        if params:
            return self.conn.execute(sql, params).df()
        return self.conn.execute(sql).df()

    def count_events(self) -> int:
        """Retourne le nombre total d'événements indexés."""
        res = self.conn.execute("SELECT COUNT(*) FROM events").fetchone()
        return res[0] if res else 0

    def get_date_range(self) -> tuple[Optional[int], Optional[int]]:
        """Retourne la date minimale et maximale (au format YYYYMMDD)."""
        res = self.conn.execute(
            "SELECT MIN(SQLDATE), MAX(SQLDATE) FROM events WHERE SQLDATE IS NOT NULL"
        ).fetchone()
        if res and res[0] is not None:
            return res[0], res[1]
        return None, None

    def close(self) -> None:
        """Ferme la connexion DuckDB."""
        self.conn.close()

    def __enter__(self) -> "GeopoliticsDatabase":
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        self.close()

