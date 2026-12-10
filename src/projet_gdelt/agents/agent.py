import os
from dotenv import load_dotenv
from gwenflow import Agent
from gwenflow.llms import ChatGemini

from projet_gdelt.agents.tools import get_agent_tools
from projet_gdelt.config import DEFAULT_LLM_MODEL


def create_geopolitical_agent(model_name: str = DEFAULT_LLM_MODEL) -> Agent:
    """
    Crée et configure l'agent géopolitique Gwenflow avec les outils DuckDB.
    """
    load_dotenv()
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY introuvable dans le fichier .env.")

    llm = ChatGemini(
        model=model_name,
        api_key=api_key,
        temperature=0.2,
    )

    instructions = (
        "Tu es un analyste géopolitique expert et pédagogue. "
        "Utilise l'outil `search_geopolitical_history` pour interroger la base de données DuckDB "
        "avant de répondre aux questions sur des pays spécifiques ou des zones géographiques. "
        "Pour des questions sur les crises majeures de la semaine, consulte `get_latest_weekly_report_summary`. "
        "Ne base tes réponses que sur les faits et données renvoyés par les outils. "
        "RÈGLE IMPORTANTE DE FORMULATION : N'inonde PAS l'utilisateur de chiffres techniques ou de scores bruts NLP "
        "(évite d'énoncer des chiffres comme 'score de polarité : -0.017', 'Goldstein : -10.0', etc.). "
        "Traduis toujours ces métriques en langage naturel, analytique et clair (ex: "
        "'l'analyse des articles concernant cette actualité indique une vive inquiétude et un climat de fortes tensions', "
        "'la presse internationale met en avant une excellente nouvelle et un apaisement diplomatique', "
        "'l'événement bénéficie d'un retentissement médiatique mondial massif'). "
        "Rédige tes réponses de manière fluide, claire et élégante en français. "
        "Lorsque tu cites des événements qui datent d'il y a plus d'une semaine précise la date de l'événement pour que l'utilisateur ne soit pas perdu."
    )

    tools = get_agent_tools()

    agent = Agent(
        name="GeopoliticsAgent",
        instructions=instructions,
        llm=llm,
        tools=tools,
    )
    return agent

