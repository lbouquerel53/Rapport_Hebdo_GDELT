__version__ = "0.1.0"


def main() -> None:
    print(
        "GDELT Geopolitics Intelligence Agent (v" + __version__ + ")\n"
        "Commandes disponibles :\n"
        "  - uv run download.py            : Synchroniser les 7 derniers jours GDELT\n"
        "  - uv run report.py              : Générer le mémo géopolitique hebdomadaire\n"
        "  - uv run agent.py               : Lancer l'agent conversationnel en CLI\n"
        "  - uv run streamlit run app.py   : Ouvrir l'interface web Streamlit"
    )
