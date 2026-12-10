"""
Script principal de mise à jour des données GDELT.
Usage simple :
    uv run download.py
    (ou avec options : uv run download.py --days 7 --min-mentions 5)
"""

import argparse
import sys
from pathlib import Path

# Support UTF-8 sur Windows
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

# Ajout du dossier src au PYTHONPATH si exécuté directement
root_dir = Path(__file__).resolve().parent
sys.path.insert(0, str(root_dir / "src"))

from rich.console import Console

from projet_gdelt.config import DEFAULT_DAYS_HISTORY, DEFAULT_MIN_MENTIONS
from projet_gdelt.database.duckdb_manager import GeopoliticsDatabase
from projet_gdelt.ingestion.downloader import download_last_n_days

console = Console(highlight=False)


def main():
    parser = argparse.ArgumentParser(
        description="Télécharge et synchronise les données GDELT des N derniers jours."
    )
    parser.add_argument(
        "--days",
        type=int,
        default=DEFAULT_DAYS_HISTORY,
        help=f"Nombre de jours passés à synchroniser (défaut: {DEFAULT_DAYS_HISTORY})",
    )
    parser.add_argument(
        "--min-mentions",
        type=int,
        default=DEFAULT_MIN_MENTIONS,
        help=f"Seuil minimal de mentions par événement (défaut: {DEFAULT_MIN_MENTIONS})",
    )
    args = parser.parse_args()

    console.print(
        f"[bold cyan]🌍 Synchronisation hebdomadaire GDELT ({args.days} jours, seuil: {args.min_mentions}+ mentions)...[/bold cyan]"
    )

    # 1. Téléchargement et conversion en Parquet partitionné
    download_last_n_days(n_days=args.days, min_mentions=args.min_mentions)

    # 2. Rafraîchissement de la base DuckDB
    console.print("[bold cyan][INFO] Mise a jour de la base de donnees DuckDB...[/bold cyan]")
    with GeopoliticsDatabase(read_only=False) as db:
        db.refresh_views()
        total_events = db.count_events()
        min_date, max_date = db.get_date_range()

    console.print(f"[bold green]✨ Base a jour ! Total evenements indexes : {total_events:,}[/bold green]")
    if min_date and max_date:
        console.print(f"[dim]Période couverte : {min_date} à {max_date}[/dim]")


if __name__ == "__main__":
    main()

