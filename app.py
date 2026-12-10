import sys
from pathlib import Path

# Ajout du dossier src au PYTHONPATH
root_dir = Path(__file__).resolve().parent
sys.path.insert(0, str(root_dir / "src"))

import streamlit as st
from projet_gdelt.analysis.report_generator import generate_weekly_report
from projet_gdelt.agents.agent import create_geopolitical_agent
from projet_gdelt.config import (
    DATA_DIR,
    DEFAULT_LLM_MODEL,
    FALLBACK_LLM_MODEL,
    PRIMARY_LLM_MODEL,
)
from projet_gdelt.database.duckdb_manager import GeopoliticsDatabase

# Configuration de la page Streamlit
st.set_page_config(
    page_title="GDELT Geopolitics Agent",
    page_icon="🌍",
    layout="wide",
    initial_sidebar_state="expanded",
)


def load_latest_report() -> str:
    """Charge le contenu du dernier rapport hebdomadaire sauvegardé."""
    report_file = DATA_DIR / "reports" / "weekly_report_latest.md"
    if report_file.exists():
        with open(report_file, "r", encoding="utf-8") as f:
            return f.read()
    return "Aucun rapport n'a encore été généré. Cliquez sur le bouton dans la barre latérale pour créer le premier rapport."


# Initialisation de la base de données
@st.cache_resource
def get_db():
    return GeopoliticsDatabase(read_only=True)


db = get_db()

# Barre latérale (Sidebar)
with st.sidebar:
    st.title("⚙️ Paramètres & Données")
    st.markdown(f"**Modèle Rapport :** `{PRIMARY_LLM_MODEL}`\n*(Repli : `{FALLBACK_LLM_MODEL}`)*")
    st.markdown(f"**Modèle Chat :** `{DEFAULT_LLM_MODEL}`")

    # Métriques de la base
    try:
        total_events = db.count_events()
        min_date, max_date = db.get_date_range()
        st.metric("Événements indexés", f"{total_events:,}")
        if min_date and max_date:
            st.caption(f"Période : {min_date} ➔ {max_date}")
    except Exception as e:
        st.error(f"Erreur DuckDB : {e}")

    st.divider()

    # Bouton de génération de rapport
    if st.button("🔄 Régénérer le Rapport Hebdomadaire", use_container_width=True):
        with st.spinner("Analyse NLP (GLiNER) et rédaction par Gwenflow en cours..."):
            try:
                generate_weekly_report(top_n=5)
                st.success("Rapport généré avec succès !")
                st.rerun()
            except Exception as e:
                st.error(f"Erreur : {e}")

    st.markdown("---")
    st.markdown("### 🎓 NLP & GenAI Project")
    st.caption(
        "- **Ingestion :** GDELT 2.0 / DuckDB\n"
        "- **NER :** GLiNER Zero-Shot\n"
        "- **Sentiment :** TextBlob\n"
        "- **Agent :** Gwenflow Tool-Calling"
    )

# Titre Principal
st.title("🌍 GDELT Geopolitics Intelligence Agent")
st.markdown(
    "Plateforme d'analyse géopolitique en temps réel combinant l'ingestion de flux **GDELT**, "
    "le traitement du langage naturel (**GLiNER & TextBlob**) et l'orchestration agentique (**Gwenflow**)."
)

# Onglets principaux
tab_report, tab_chat = st.tabs([
    "📄 Dernier Rapport Hebdomadaire",
    "💬 Agent Conversationnel Gwenflow"
])

# -------------------------------------------------------------
# Onglet 1 : Rapport Hebdomadaire
# -------------------------------------------------------------
with tab_report:
    report_content = load_latest_report()
    
    col_header, col_dl = st.columns([4, 1])
    with col_header:
        st.subheader("Mémo Géopolitique Consolidé (Top 5 Événements)")
    with col_dl:
        st.download_button(
            label="📥 Télécharger (.md)",
            data=report_content,
            file_name="rapport_geopolitique_gdelt.md",
            mime="text/markdown",
            use_container_width=True,
        )

    st.markdown("---")
    st.markdown(report_content)

# -------------------------------------------------------------
# Onglet 2 : Agent Conversationnel (Chat)
# -------------------------------------------------------------
with tab_chat:
    st.subheader("Interroger l'Historique Géopolitique Mondial")
    st.caption("L'agent Gwenflow interroge directement la base DuckDB locale avant de formuler ses réponses.")

    # Initialisation de l'agent dans la session Streamlit
    if "agent" not in st.session_state:
        try:
            st.session_state.agent = create_geopolitical_agent()
        except Exception as e:
            st.error(f"Erreur d'initialisation de l'agent : {e}")

    # Historique de chat
    if "messages" not in st.session_state:
        st.session_state.messages = [
            {
                "role": "assistant",
                "content": "Bonjour ! Je suis votre analyste géopolitique Gwenflow. Posez-moi des questions sur les tensions récentes, un pays particulier (ex: Arabie Saoudite, Ukraine, Israël) ou des acteurs spécifiques.",
            }
        ]

    # Suggestions de questions rapides
    st.markdown("**Suggestions rapides :**")
    cols = st.columns(3)
    sample_q1 = "Quels sont les événements majeurs récents en Arabie Saoudite ?"
    sample_q2 = "Quelle est la situation sécuritaire en Ukraine ?"
    sample_q3 = "Résume-moi les points clés du dernier rapport hebdomadaire."

    def set_prompt(p: str):
        st.session_state.current_prompt = p

    if cols[0].button("🇸🇦 Arabie Saoudite", use_container_width=True):
        set_prompt(sample_q1)
    if cols[1].button("🇺🇦 Ukraine", use_container_width=True):
        set_prompt(sample_q2)
    if cols[2].button("📋 Résumé Rapport", use_container_width=True):
        set_prompt(sample_q3)

    # Affichage de l'historique
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    # Entrée utilisateur
    user_prompt = st.chat_input("Posez votre question géopolitique...")
    if "current_prompt" in st.session_state and st.session_state.current_prompt:
        user_prompt = st.session_state.pop("current_prompt")

    if user_prompt:
        # Message utilisateur
        st.session_state.messages.append({"role": "user", "content": user_prompt})
        with st.chat_message("user"):
            st.markdown(user_prompt)

        # Réponse de l'agent
        with st.chat_message("assistant"):
            with st.spinner("L'agent Gwenflow consulte les données DuckDB et réfléchit..."):
                try:
                    response = st.session_state.agent.run(user_prompt)
                    bot_reply = response.content
                    st.markdown(bot_reply)
                    st.session_state.messages.append({"role": "assistant", "content": bot_reply})
                except Exception as e:
                    err_msg = f"Erreur lors de l'exécution de l'agent : {e}"
                    st.error(err_msg)
                    st.session_state.messages.append({"role": "assistant", "content": err_msg})

