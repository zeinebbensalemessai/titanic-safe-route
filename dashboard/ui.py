"""Identité visuelle « carte marine de nuit » : couleurs, polices, cartes KPI, badges de provenance."""
import streamlit as st

# ---------------------------------------------------------------- palette
NUIT, NUIT_2, LIGNE = "#07131F", "#0F2236", "#1E3A57"     # fonds et traits de la carte
TEXTE, TEXTE_DOUX = "#E3ECF5", "#8FA6BE"
TURQUOISE, OR = "#2EC4B6", "#F5B041"
NAVY = "#E3ECF5"                       # (nom conservé : couleur des ports sur les cartes)
ALERTE_JOUR, ALERTE_SOIR, DANGER = "#F5B041", "#FF5E57", "#FF5E57"

# Couleurs des 4 provenances (mêmes lettres que le poster, teintes lisibles sur fond sombre)
PROV = {"H": ("#2FA36B", "Historique 1912"), "I": ("#3D7BD9", "Institutionnel"),
        "M": ("#D9932B", "Hypothèse"), "S": ("#E0525A", "Simulation")}

# Couleurs fixes des routes, réutilisées sur toutes les pages
ROUTE_COLORS = {"A": "#C9D6E3", "B1": "#FF9F43", "B3": "#5DA9FF", "B2": "#2EC4B6", "C1": "#E56BB0"}

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500&family=IBM+Plex+Sans:wght@400;500;600&display=swap');
html, body, [class*="css"], .stMarkdown, p, li, label {{ font-family: 'IBM Plex Sans', sans-serif; }}
.stApp {{
  background-color: {NUIT};
  background-image: linear-gradient(rgba(46,196,182,.035) 1px, transparent 1px),
                    linear-gradient(90deg, rgba(46,196,182,.035) 1px, transparent 1px);
  background-size: 64px 64px;
}}
section[data-testid="stSidebar"] {{ background: #050E18; border-right: 1px solid {LIGNE}; }}
section[data-testid="stSidebar"] a[aria-current="page"] {{ background: rgba(46,196,182,.16); border-radius: 6px; }}
[data-testid="stMainBlockContainer"] {{ padding-top: 4.2rem !important; max-width: 1350px; }}
header[data-testid="stHeader"] {{ background: transparent; }}
h1 {{ font-weight: 600 !important; letter-spacing: -0.02em; }}
h1, h2, h3 {{ color: {TEXTE}; }}
.eyebrow {{ font-family: 'IBM Plex Mono', monospace; font-size: .75rem; letter-spacing: .18em;
            text-transform: uppercase; color: {TURQUOISE}; margin-bottom: -.4rem; }}
.kpi {{ background: rgba(15,34,54,.85); border: 1px solid {LIGNE}; border-top: 2px solid {TURQUOISE};
        border-radius: 10px; padding: .8rem 1rem; height: 100%; }}
.kpi .lab {{ font-family: 'IBM Plex Mono', monospace; font-size: .72rem; text-transform: uppercase;
             letter-spacing: .1em; color: {TEXTE_DOUX}; }}
.kpi .val {{ font-family: 'IBM Plex Mono', monospace; font-size: clamp(1.15rem, 1.7vw, 1.6rem);
             font-weight: 500; color: {TEXTE}; line-height: 1.35; white-space: nowrap; }}
.kpi .sub {{ font-size: .82rem; color: {TEXTE_DOUX}; }}
.badge {{ display: inline-block; padding: 1px 7px; border-radius: 4px; color: #fff !important;
          font-family: 'IBM Plex Mono', monospace; font-size: .68rem; font-weight: 500; vertical-align: middle; }}
.note {{ background: rgba(245,176,65,.08); border: 1px solid rgba(245,176,65,.35); border-radius: 8px;
         padding: .55rem .9rem; font-size: .88rem; color: #F3D9A4; margin-bottom: 1rem; }}
.strategy {{ background: rgba(46,196,182,.08); border: 1px solid rgba(46,196,182,.35); border-radius: 10px;
             padding: .9rem 1.1rem; }}
.muted {{ color: {TEXTE_DOUX}; }}
table td {{ border-color: {LIGNE} !important; }}
</style>
"""


def apply_style() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def header(eyebrow: str, titre: str, sous_titre: str = "") -> None:
    """Titre de page : petite ligne technique au-dessus, titre, phrase d'introduction."""
    st.markdown(f'<div class="eyebrow">{eyebrow}</div>', unsafe_allow_html=True)
    st.title(titre)
    if sous_titre:
        st.caption(sous_titre)


def badge(code: str) -> str:
    """Petit badge coloré H / I / M / S, à insérer dans du texte HTML."""
    color, label = PROV[code]
    return f'<span class="badge" style="background:{color}" title="{label}">{code}</span>'


def kpi(label: str, value: str, sub: str = "", prov: str | None = None) -> None:
    b = f" {badge(prov)}" if prov else ""
    st.markdown(f'<div class="kpi"><div class="lab">{label}{b}</div>'
                f'<div class="val">{value}</div><div class="sub">{sub}</div></div>',
                unsafe_allow_html=True)


def note(text: str) -> None:
    st.markdown(f'<div class="note">{text}</div>', unsafe_allow_html=True)


def provenance_legend() -> None:
    """Légende des provenances, affichée dans la barre latérale."""
    lignes = "<br>".join(f"{badge(k)} {lab}" for k, (_, lab) in PROV.items())
    st.markdown(f'<div style="font-size:.85rem;line-height:1.9">{lignes}</div>', unsafe_allow_html=True)


def plotly_nuit(fig, height: int = 360):
    """Applique le style nuit à un graphique Plotly (fond transparent, texte clair)."""
    fig.update_layout(template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      font=dict(family="IBM Plex Sans", color=TEXTE), height=height,
                      margin=dict(l=0, r=0, t=10, b=0))
    return fig


def fmt(x: float, d: int = 1) -> str:
    """Nombre à la française : 131,5 au lieu de 131.5, espace pour les milliers."""
    return f"{x:,.{d}f}".replace(",", " ").replace(".", ",")