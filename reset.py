"""
Script de réinitialisation de la base de données.
Supprime tous les fichiers Parquet et la base DuckDB locale pour repartir de zéro.

Usage :
    uv run reset.py
"""

import shutil
import sys
from pathlib import Path

# Support UTF-8 sur Windows
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

# Ajout du dossier src au PYTHONPATH
root_dir = Path(__file__).resolve().parent
sys.path.insert(0, str(root_dir / "src"))

from rich.console import Console
from projet_gdelt.config import DATA_DIR

console = Console(highlight=False)


def reset_database() -> None:
    """Supprime l'intégralité du répertoire data/."""
    if not DATA_DIR.exists():
        console.print("[yellow][INFO] Le dossier data/ n'existe pas encore. Rien à réinitialiser.[/yellow]")
        return

    try:
        shutil.rmtree(DATA_DIR)
        console.print("[bold green]🧹 Base de données et fichiers Parquet supprimés. Le projet est remis à zéro ![/bold green]")
    except Exception as e:
        console.print(f"[bold red][ERREUR] Impossible de supprimer {DATA_DIR} : {e}[/bold red]")


if __name__ == "__main__":
    reset_database()

