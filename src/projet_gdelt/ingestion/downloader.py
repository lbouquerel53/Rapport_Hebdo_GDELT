import io
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

import polars as pl
import requests
from tqdm import tqdm

from projet_gdelt.config import (
    DEFAULT_DAYS_HISTORY,
    DEFAULT_MIN_MENTIONS,
    GDELT_20_BASE_URL,
    GDELT_DAILY_BASE_URL,
    GDELT_LASTUPDATE_URL,
    PARQUET_DIR,
    REQUEST_TIMEOUT,
    USER_AGENT,
)
from projet_gdelt.ingestion.schema import (
    COLUMN_DTYPES,
    GDELT_20_EVENT_COLUMNS,
    GDELT_DAILY_EVENT_COLUMNS,
    SELECTED_COLUMNS,
)


def is_archive_ingested(archive_id: str, output_dir: Path = PARQUET_DIR) -> bool:
    """Vérifie si une archive (journalière ou 15-min) a déjà été convertie en Parquet."""
    matches = list(output_dir.glob(f"**/*events_{archive_id}.parquet"))
    return len(matches) > 0


def process_zip_bytes_to_parquet(
    content_bytes: bytes,
    archive_id: str,
    target_year: int,
    target_month: int,
    min_mentions: int = DEFAULT_MIN_MENTIONS,
    output_dir: Path = PARQUET_DIR,
) -> Optional[Path]:
    """
    Extrait un fichier TSV GDELT en mémoire, filtre les colonnes et le seuil de mentions,
    et enregistre le Parquet selon l'Option B (partitionné par target_year / target_month).
    """
    with zipfile.ZipFile(io.BytesIO(content_bytes)) as archive:
        csv_files = [n for n in archive.namelist() if n.endswith(".CSV") or n.endswith(".csv")]
        if not csv_files:
            return None
        with archive.open(csv_files[0]) as f:
            raw_bytes = f.read()

    # Détection du nombre de colonnes sur la 1ère ligne
    first_newline = raw_bytes.find(b"\n")
    first_line = raw_bytes[:first_newline].decode("utf-8", errors="ignore")
    col_count = len(first_line.split("\t"))

    columns_schema = GDELT_DAILY_EVENT_COLUMNS if col_count <= 58 else GDELT_20_EVENT_COLUMNS

    df = pl.read_csv(
        io.BytesIO(raw_bytes),
        separator="\t",
        has_header=False,
        new_columns=columns_schema,
        truncate_ragged_lines=True,
        ignore_errors=True,
    )

    total_raw = len(df)

    # Filtrer les colonnes sélectionnées
    available_cols = [c for c in SELECTED_COLUMNS if c in df.columns]
    df = df.select(available_cols)

    # Conversion des types numériques
    for col, dtype in COLUMN_DTYPES.items():
        if col in df.columns:
            try:
                if dtype == "int64":
                    df = df.with_columns(pl.col(col).cast(pl.Int64, strict=False))
                elif dtype == "float64":
                    df = df.with_columns(pl.col(col).cast(pl.Float64, strict=False))
            except Exception:
                pass

    # Filtrage strict sur le seuil de mentions
    if "NumMentions" in df.columns:
        df = df.filter(pl.col("NumMentions") >= min_mentions)

    if len(df) == 0:
        return None

    # OPTION B : Partitionnement Hive selon la date d'archive / ingestion
    part_dir = output_dir / f"year={target_year:04d}" / f"month={target_month:02d}"
    part_dir.mkdir(parents=True, exist_ok=True)
    target_file = part_dir / f"events_{archive_id}.parquet"

    df.write_parquet(target_file, compression="snappy")
    print(
        f"[OK] Ingestion terminee pour {archive_id}: "
        f"{len(df):,}/{total_raw:,} evenements retenus (seuil: {min_mentions}+ mentions)."
    )
    return target_file


def download_daily_archive(
    date_str: str,
    min_mentions: int = DEFAULT_MIN_MENTIONS,
    output_dir: Path = PARQUET_DIR,
) -> Optional[Path]:
    """
    Télécharge et traite l'archive quotidienne consolidée de GDELT pour une date YYYYMMDD.
    Ex: date_str = '20261007'
    """
    if is_archive_ingested(date_str, output_dir):
        print(f"[SKIP] Jour {date_str} deja present localement.")
        return None

    url = f"{GDELT_DAILY_BASE_URL}{date_str}.export.CSV.zip"
    headers = {"User-Agent": USER_AGENT}

    try:
        response = requests.get(url, headers=headers, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
    except requests.HTTPError as e:
        print(f"[WARN] Archive quotidienne non disponible pour {date_str} ({e})")
        return None

    target_year = int(date_str[:4])
    target_month = int(date_str[4:6])

    return process_zip_bytes_to_parquet(
        content_bytes=response.content,
        archive_id=date_str,
        target_year=target_year,
        target_month=target_month,
        min_mentions=min_mentions,
        output_dir=output_dir,
    )


def download_last_n_days(
    n_days: int = DEFAULT_DAYS_HISTORY,
    min_mentions: int = DEFAULT_MIN_MENTIONS,
    output_dir: Path = PARQUET_DIR,
) -> list[Path]:
    """
    Télécharge les archives quotidiennes consolidées des N derniers jours complets.
    Permet de constituer immédiatement l'historique hebdomadaire requis.
    """
    # On commence par hier (J-1) jusqu'à J-N (car la journée d'aujourd'hui n'est pas encore finie)
    today = datetime.now(timezone.utc).date()
    ingested_files = []

    print(f"[INFO] Synchronisation des {n_days} derniers jours d'evenements GDELT...")
    for i in range(1, n_days + 1):
        target_date = today - timedelta(days=i)
        date_str = target_date.strftime("%Y%m%d")
        saved = download_daily_archive(date_str, min_mentions=min_mentions, output_dir=output_dir)
        if saved:
            ingested_files.append(saved)

    return ingested_files
