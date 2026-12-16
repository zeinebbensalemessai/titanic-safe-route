"""Module 7 — La passerelle du 14 avril : rejouer la journée, alerte après alerte (horizon glissant)."""
import math

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard import data
from dashboard.ui import ALERTE_JOUR, ALERTE_SOIR, TEXTE, TEXTE_DOUX, TURQUOISE, badge, fmt, header, kpi, note
from src import passerelle as P
from src.whatif import R_INT_DEFAUT, zone_points

GRIS = "#8FA6BE"
JOURS = {0: "14 avril", 1: "15 avril", 2: "16 avril", 3: "17 avril", 4: "18 avril"}

if not data.neo4j_disponible():
    st.error("La base Neo4j en ligne ne répond pas. Une base gratuite se met en pause après quelques jours "
             "sans visite : réessaie dans une minute. Si le message persiste, contacte l'auteure du projet.")
    st.stop()


def date_heure(h: float) -> str:
    j, r = divmod(h, 24)
    m = round((r - int(r)) * 60)
    hh, mm = int(r) + m // 60, m % 60
    return f"{JOURS.get(int(j), '')} à {hh} h {mm:02d}"


header("Module 7 · La passerelle du 14 avril", "Rejouer la journée, alerte après alerte",
       "Le navire avance heure par heure. À chaque message reçu, OR-Tools recalcule la route depuis la position "
       "du navire à cet instant, comme un GPS qui recalcule quand un bouchon est annoncé.")

c1, c2 = st.columns([1.3, 1])
with c1:
    choix = st.radio("Priorité donnée au solveur", ["Durée d'abord (α = 0,9)", "Équilibre (α = 0,5)",
                                                    "Sécurité d'abord (α = 0,1)"], horizontal=True)
alpha = {"Durée": 0.9, "Équil": 0.5, "Sécur": 0.1}[choix[:5]]
with c2:
    mesaba = st.toggle("Le message du Mesaba (21 h 40) arrive à la passerelle", value=False,
                       help="Selon les enquêtes de 1912, ce message n'a pas été porté à la passerelle (H). "
                            "Activé, on simule qu'il l'a été (S).")

with st.spinner("OR-Tools rejoue la journée…"):
    res = data.passerelle(alpha, mesaba)
al = data.alertes()
etapes = res["etapes"]
ok = [e for e in etapes if e["statut"] == "OPTIMAL"]

# ---------------------------------------------------------------- indicateurs
k1, k2, k3, k4 = st.columns(4)
with k1:
    kpi("Recalculs", f"{len(etapes)}", f"{sum(bool(e.get('change')) for e in ok)} changements de route", "S")
with k2:
    kpi("À 23 h 40", f"{fmt(res['ecart_cqd_nm'], 0)} mi", "de la position de la collision", "S")
with k3:
    kpi("Marge", f"{fmt(res['marge_23h40_nm'], 0)} mi", "zone signalée la plus proche", "S")
with k4:
    retard = res["arrivee_nyc"] - res["arrivee_sans_alerte"] if res.get("arrivee_sans_alerte") else None
    jour, quand = date_heure(res["arrivee_nyc"]).split(" à ")
    kpi("New York", quand, f"{jour} · +{fmt(retard)} h vs sans alerte" if retard is not None else jour, "S")

# ---------------------------------------------------------------- carte animée
def cercle(lat, lon, r_nm, n=36):
    pts = []
    for k in range(n + 1):
        a = 2 * math.pi * k / n
        pts.append((lat + r_nm / 60 * math.cos(a), lon + r_nm / 60 * math.sin(a) / math.cos(math.radians(lat))))
    return pts


def anneaux(z):
    """Contour approché de la zone interdite : cercles de rayon R_int autour de points de la zone."""
    pts = zone_points(z)
    pts = pts[::4] if len(pts) > 8 else pts
    lat, lon = [], []
    for la, lo in pts:
        c = cercle(la, lo, R_INT_DEFAUT)
        lat += [p[0] for p in c] + [None]
        lon += [p[1] for p in c] + [None]
    return lat, lon


ZONES = []
for _, a in al.iterrows():
    z = {"nom": a["navire"], "heure": a["heure"], "geometrie": a["geometrie"], "lat1": a["lat1"], "lon1": a["lon1"],
         "lat2": a["lat2"], "lon2": a["lon2"]}
    z["lat_c"], z["lon_c"] = anneaux(z)
    z["transmis"] = mesaba or a["navire"] != "Mesaba"
    ZONES.append(z)


def reste_du_plan(h):
    """Route encore prévue à l'heure h : position du navire puis nœuds restants."""
    passees = [e for e in ok if P.heure(e["heure"]) <= h]
    if not passees:
        return []
    e = passees[-1]
    pos, i = P.avancer(e["coords"], P.V * (h - P.heure(e["heure"])))
    return [pos] + e["coords"][i + 1:]


def trace_historique(h):
    pts = [P.position_historique(G, t) for t in [9 + k * (h - 9) / 30 for k in range(31)]]
    return pts


G = data.reseau_modele()
debut = P.heure(etapes[0]["heure"])
instants = sorted({round(debut + k / 3, 4) for k in range(int((P.H_COLLISION - debut) * 3) + 1)} |
                  {P.heure(e["heure"]) for e in etapes} | {P.H_COLLISION})


def donnees(h):
    hist = trace_historique(h)
    sil = P.sillage(G, res, h)
    plan = reste_du_plan(h)
    nav = P.position_a(res, h)
    tr = [
        go.Scattergeo(lat=[p[0] for p in hist], lon=[p[1] for p in hist], mode="lines",
                      line=dict(color=GRIS, width=2, dash="dash"), name="Titanic réel (trajectoire estimée)",
                      hoverinfo="skip"),
        go.Scattergeo(lat=[hist[-1][0]], lon=[hist[-1][1]], mode="markers",
                      marker=dict(size=11, color=GRIS, line=dict(color="#07131F", width=2)),
                      name="Titanic réel", hovertemplate="Titanic réel (position estimée, M)<extra></extra>"),
        go.Scattergeo(lat=[p[0] for p in sil], lon=[p[1] for p in sil], mode="lines",
                      line=dict(color=TURQUOISE, width=3), name="Navire guidé par le solveur", hoverinfo="skip"),
        go.Scattergeo(lat=[p[0] for p in plan], lon=[p[1] for p in plan], mode="lines",
                      line=dict(color=TURQUOISE, width=2, dash="dot"), name="Route prévue par le solveur",
                      hoverinfo="skip"),
        go.Scattergeo(lat=[nav[0]] if nav else [], lon=[nav[1]] if nav else [], mode="markers",
                      marker=dict(size=13, color=TURQUOISE, symbol="diamond", line=dict(color="#FFFFFF", width=2)),
                      name="Navire du modèle", hovertemplate="Navire guidé par le solveur (S)<extra></extra>"),
    ]
    for z in ZONES:
        connue = P.heure(z["heure"]) <= h + 1e-9 and z["transmis"]
        couleur = ALERTE_SOIR if z["heure"] >= "14:00" else ALERTE_JOUR
        tr.append(go.Scattergeo(lat=z["lat_c"] if connue else [], lon=z["lon_c"] if connue else [], mode="lines",
                                fill="toself", fillcolor="rgba(255,94,87,0.10)" if z["heure"] >= "14:00"
                                else "rgba(245,176,65,0.10)", line=dict(color=couleur, width=1),
                                name=f"{z['nom']} {z['heure']}", hoverinfo="name", showlegend=False))
    vues = [z for z in ZONES if P.heure(z["heure"]) <= h + 1e-9]
    tr.append(go.Scattergeo(
        lat=[z["lat1"] for z in vues], lon=[z["lon1"] for z in vues], mode="markers",
        marker=dict(symbol="triangle-up", size=11,
                    color=[(ALERTE_SOIR if z["heure"] >= "14:00" else ALERTE_JOUR) if z["transmis"] else "rgba(0,0,0,0)"
                           for z in vues], line=dict(color=[TEXTE if z["transmis"] else GRIS for z in vues], width=1)),
        hovertext=[f"{z['nom']} {z['heure']}" + ("" if z["transmis"] else " : non transmis à la passerelle")
                   for z in vues], hoverinfo="text", showlegend=False))
    fin = h >= P.H_COLLISION - 1e-6
    tr.append(go.Scattergeo(lat=[P.CQD[0]] if fin else [], lon=[P.CQD[1]] if fin else [], mode="markers+text",
                            text=["collision 23 h 40"] if fin else [], textposition="bottom left",
                            textfont=dict(color="#FF5E57", size=12),
                            marker=dict(size=16, symbol="x", color="#FF5E57"), showlegend=False,
                            hovertemplate="Collision du Titanic réel, 41°46'N 50°14'W (H)<extra></extra>"))
    return tr


def titre(h):
    msg = [e for e in etapes if abs(P.heure(e["heure"]) - h) < 1e-6]
    if h >= P.H_COLLISION - 1e-6:
        return "<b>23 h 40</b> · le Titanic réel heurte l'iceberg"
    if msg:
        e = msg[0]
        return f"<b>{e['heure'].replace(':', ' h ')}</b> · message reçu : {e['alerte']} → OR-Tools recalcule la route"
    return f"<b>{P.hhmm(h).replace(':', ' h ')}</b> · le navire suit la route calculée"


fig = go.Figure(data=donnees(instants[0]),
                frames=[go.Frame(data=donnees(h), name=f"{h:.4f}", layout=dict(title_text=titre(h)))
                        for h in instants])
fig.add_trace(go.Scattergeo(lat=[G.nodes["NYC"]["lat"]], lon=[G.nodes["NYC"]["lon"]], mode="markers+text",
                            text=["New York"], textposition="bottom right", textfont=dict(color=TEXTE),
                            marker=dict(size=8, color="#FFFFFF"), showlegend=False, hoverinfo="skip"))
fig.update_geos(projection_type="mercator", lonaxis_range=[-75, -38], lataxis_range=[35.5, 46.5],
                showland=True, landcolor="#15283C", showocean=True, oceancolor="#0B1B2C", showlakes=False,
                coastlinecolor="#2B4560", showcountries=False, showframe=False, bgcolor="rgba(0,0,0,0)",
                lataxis_showgrid=True, lonaxis_showgrid=True, lataxis_gridcolor="rgba(143,166,190,0.12)",
                lonaxis_gridcolor="rgba(143,166,190,0.12)", lataxis_dtick=2, lonaxis_dtick=5)
fig.update_layout(
    height=600, margin=dict(l=0, r=0, t=90, b=10), paper_bgcolor="rgba(0,0,0,0)",
    font=dict(family="IBM Plex Sans", color=TEXTE),
    title=dict(text=titre(instants[0]), x=0.0, xanchor="left", y=0.985, yanchor="top", font=dict(size=17)),
    legend=dict(orientation="h", y=1.0, yanchor="bottom", x=0, font=dict(size=12), bgcolor="rgba(0,0,0,0)"),
    updatemenus=[dict(type="buttons", direction="left", x=0.0, y=0.0, xanchor="left", yanchor="top",
                      pad=dict(t=10), showactive=False,
                      bgcolor="#0F2236", bordercolor="#2EC4B6", font=dict(color=TEXTE),
                      buttons=[dict(label="▶ Rejouer la journée", method="animate",
                                    args=[None, dict(frame=dict(duration=450, redraw=True), fromcurrent=False,
                                                     transition=dict(duration=0), mode="immediate")]),
                               dict(label="❚❚ Pause", method="animate",
                                    args=[[None], dict(frame=dict(duration=0, redraw=False), mode="immediate")])])],
    sliders=[dict(active=0, x=0.24, y=0.0, yanchor="top", len=0.76, pad=dict(t=10), currentvalue=dict(visible=False),
                  font=dict(color=TEXTE_DOUX, size=10), bgcolor="#0F2236", activebgcolor="#2EC4B6",
                  steps=[dict(label=P.hhmm(h) if abs(h - round(h)) < 1e-6 and int(round(h)) % 2 == 1 else "",
                              method="animate",
                              args=[[f"{h:.4f}"], dict(frame=dict(duration=0, redraw=True), mode="immediate")])
                         for h in instants])])
st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
st.caption("Clique sur ▶ ou fais glisser le curseur. Turquoise : navire guidé par le solveur (trait plein : trajet "
           "parcouru ; pointillés : route encore prévue). Gris : Titanic réel. Zones colorées : rayon de sécurité de "
           "70,6 milles autour des zones signalées, affichées seulement après réception du message.")

# ---------------------------------------------------------------- journal de bord
st.markdown("**Journal de bord : les messages et les décisions du solveur**")
lignes = []
for e in etapes:
    if e["statut"] != "OPTIMAL":
        decision = f"aucune route sûre ({e['statut']})"
    elif e is etapes[0]:
        decision = f"première route : descend jusqu'à {fmt(e['lat_min'])}°N"
    elif e.get("change"):
        decision = f"route modifiée : descend jusqu'à {fmt(e['lat_min'])}°N"
    else:
        decision = "route inchangée : elle évite déjà la zone"
    lignes.append({"Heure": e["heure"], "Message": e["alerte"], "Contenu (résumé)": e["contenu"],
                   "Position du navire": f"{fmt(e['pos'][0], 2)}°N {fmt(-e['pos'][1], 2)}°W",
                   "Décision du solveur": decision,
                   "Arrivée prévue à New York": date_heure(e["arrivee"]) if "arrivee" in e else "—"})
if not mesaba:
    lignes.append({"Heure": "21:40", "Message": "Mesaba", "Contenu (résumé)": "non transmis à la passerelle (H)",
                   "Position du navire": "—", "Décision du solveur": "aucune : le message n'arrive pas",
                   "Arrivée prévue à New York": "—"})
st.dataframe(pd.DataFrame(lignes).sort_values("Heure"), hide_index=True, width="stretch")

# ---------------------------------------------------------------- conclusion
p = res["pos_23h40"]
st.markdown(
    f"<div class='strategy'>À <b>23 h 40</b>, le Titanic réel heurte l'iceberg vers 41°46'N 50°14'W {badge('H')}. "
    f"Dans la simulation, le navire guidé par le solveur se trouve vers <b>{fmt(p[0], 1)}°N {fmt(-p[1], 1)}°W</b>, "
    f"à <b>{fmt(res['ecart_cqd_nm'], 0)} milles</b> de là et à <b>{fmt(res['marge_23h40_nm'], 0)} milles</b> de la zone "
    f"signalée la plus proche. Il arriverait à New York le <b>{date_heure(res['arrivee_nyc'])}</b> (heure du navire)"
    + (f", soit {fmt(retard)} h plus tard qu'en ignorant les alertes" if retard is not None else "")
    + f". {badge('S')}</div>", unsafe_allow_html=True)
st.write("")
with st.expander("Comment ça marche (horizon glissant)"):
    st.markdown(
        "1. **Avant 09:00**, le navire suit la trajectoire historique vers le *corner* 42°N 47°W.\n"
        "2. **À chaque message**, on garde les seules zones connues à cette heure et on résout le programme "
        "linéaire du poster *depuis la position du navire* : un nœud « POS » est ajouté au réseau, relié aux "
        "points de 47°W tant que le navire est à l'est de ce méridien, ou au point suivant de son arc sinon.\n"
        "3. **Entre deux messages**, le navire suit la dernière route calculée, à 22 nœuds.\n"
        "4. Les normalisations T0 et R0 sont fixées à la première décision : α garde le même sens toute la journée.\n\n"
        "À chaque résolution, le simplexe renvoie une solution entière (0 valeur fractionnaire), comme dans le module 4.")

note("Simulation (S) : cette journée rejouée n'a pas eu lieu. La position du Titanic réel est estimée en remontant "
     "depuis la collision à 22 nœuds (M) ; les heures des messages sont celles rapportées par les enquêtes, dont la "
     "référence horaire reste incertaine. Le modèle n'affirme pas que le naufrage aurait été évité.")
