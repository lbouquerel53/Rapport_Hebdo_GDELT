"""
Interface en ligne de commande (CLI) pour l'Agent Conversationnel Gwenflow.

Usage interactif :
    uv run agent.py

Usage direct :
    uv run agent.py "Quels événements récents impliquent l'Arabie Saoudite ?"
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

root_dir = Path(__file__).resolve().parent
sys.path.insert(0, str(root_dir / "src"))

from rich.console import Console
from rich.panel import Panel
from projet_gdelt.agents.agent import create_geopolitical_agent

console = Console(highlight=False)


def interactive_chat():
    console.print(Panel(
        "[bold cyan]🌍 Agent Géopolitique Gwenflow (GDELT & NLP)[/bold cyan]\n"
        "Posez vos questions sur la situation internationale ou sur un pays en particulier.\n"
        "[dim]Tapez 'exit', 'quit' ou 'q' pour quitter.[/dim]",
        border_style="cyan"
    ))

    console.print("[dim]Initialisation de l'agent Gwenflow...[/dim]")
    agent = create_geopolitical_agent()
    console.print("[green]Agent prêt ![/green]\n")

    while True:
        try:
            user_input = input("\n👤 Vous > ").strip()
            if not user_input:
                continue
            if user_input.lower() in ("exit", "quit", "q"):
                console.print("[yellow]Au revoir ![/yellow]")
                break

            console.print("[cyan]⏳ Consultation de la base DuckDB et analyse en cours...[/cyan]")
            response = agent.run(user_input)
            console.print(Panel(response.content, title="🤖 Agent Géopolitique", border_style="green"))

        except (KeyboardInterrupt, EOFError):
            console.print("\n[yellow]Fermeture de l'agent.[/yellow]")
            break
        except Exception as e:
            console.print(f"[bold red]❌ Erreur : {e}[/bold red]")


def main():
    parser = argparse.ArgumentParser(description="Agent conversationnel géopolitique Gwenflow.")
    parser.add_argument("query", nargs="?", type=str, help="Question directe à poser à l'agent")
    args = parser.parse_args()

    if args.query:
        agent = create_geopolitical_agent()
        console.print(f"[cyan]Question :[/cyan] {args.query}\n")
        response = agent.run(args.query)
        console.print(Panel(response.content, title="🤖 Réponse de l'Agent", border_style="green"))
    else:
        interactive_chat()


if __name__ == "__main__":
    main()

