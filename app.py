"""Titanic Safe Route — point d'entrée du dashboard.

Lancer : streamlit run app.py
"""
import streamlit as st

from dashboard import data
from dashboard.ui import apply_style, provenance_legend

st.set_page_config(page_title="Titanic Safe Route", page_icon="⚓", layout="wide")
apply_style()


def a_venir(titre: str, contenu: str):
    """Page provisoire pour un module pas encore développé."""
    def page():
        st.title(titre)
        st.info(f"Module en cours de développement (Phase 6). Contenu prévu : {contenu}")
    return page


pages = [
    st.Page("app_pages/overview.py", title="Vue d'ensemble", icon="🧭", default=True),
        st.Page("app_pages/routes.py", title="Routes et météo", icon="🗺️", url_path="routes"),
        st.Page("app_pages/graph.py", title="Graphe Neo4j", icon="🕸️", url_path="graphe"),    
        st.Page("app_pages/optimization.py", title="Optimisation", icon="⚙️", url_path="optimisation"),
        st.Page("app_pages/simulation.py", title="Simulation", icon="🧪", url_path="simulation"),
        st.Page("app_pages/validation.py", title="Validation", icon="📊", url_path="validation")
]

with st.sidebar:
    st.markdown("<div style='font-family:IBM Plex Mono,monospace;font-size:.72rem;letter-spacing:.18em;"
                "color:#2EC4B6'>41°46'N · 50°14'W</div>", unsafe_allow_html=True)
    st.markdown("### Titanic Safe Route")
    st.caption("Aide à la décision maritime sous contraintes de sécurité")
nav = st.navigation(pages)

with st.sidebar:
    st.divider()
    st.markdown("**Provenance des données**")
    provenance_legend()
    st.divider()
    if data.neo4j_disponible():
        st.markdown("🟢 Neo4j connecté")
    else:
        st.markdown("🔴 Neo4j non joignable")

nav.run()