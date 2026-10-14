"""
Script principal de génération du rapport géopolitique hebdomadaire.
Usage :
    uv run report.py
    (ou avec options : uv run report.py --top 5)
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

# Ajout du dossier src au PYTHONPATH
root_dir = Path(__file__).resolve().parent
sys.path.insert(0, str(root_dir / "src"))

from rich.console import Console
from rich.panel import Panel
from projet_gdelt.analysis.report_generator import generate_weekly_report

console = Console(highlight=False)


def main():
    parser = argparse.ArgumentParser(
        description="Génération du rapport géopolitique hebdomadaire avec Gwenflow et NLP."
    )
    parser.add_argument(
        "--top",
        type=int,
        default=5,
        help="Nombre d'événements majeurs à intégrer au rapport (défaut: 5)",
    )
    args = parser.parse_args()

    console.print(f"[bold cyan]🔍 Analyse des {args.top} événements majeurs et rédaction du rapport via Gwenflow...[/bold cyan]")
    
    try:
        content, saved_path = generate_weekly_report(top_n=args.top)
        console.print(f"[bold green]✨ Rapport généré et sauvegardé avec succès dans :[/bold green] [yellow]{saved_path}[/yellow]")
        console.print(f"[dim]Version à jour disponible dans : data/reports/weekly_report_latest.md[/dim]\n")
        
        # Affichage d'un aperçu
        preview = "\n".join(content.split("\n")[:25]) + "\n\n... (voir le fichier complet pour la suite)"
        console.print(Panel(preview, title="Aperçu du Rapport Généré", border_style="green"))

    except Exception as e:
        console.print(f"[bold red]❌ Erreur lors de la génération du rapport : {e}[/bold red]")


if __name__ == "__main__":
    main()

