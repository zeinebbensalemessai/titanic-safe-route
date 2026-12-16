"""Module 1 — Executive Overview : la décision en un coup d'œil."""
import plotly.graph_objects as go
import streamlit as st

from dashboard import data
from dashboard.ui import (ALERTE_JOUR, ALERTE_SOIR, LIGNE, NAVY, NUIT, NUIT_2, ROUTE_COLORS, badge, fmt,
                          header, kpi, note, plotly_nuit)


def date_fr(texte: str) -> str:
    """'1912-04-10 18:30' -> '10 avr. · 18 h 30'"""
    jour, heure = texte[8:10].lstrip("0"), texte[11:].replace(":", " h ")
    return f"{jour} avr. · {heure}"


header("Module 1 · Vue d'ensemble", "La traversée du 14 avril 1912",
       "RMS Titanic, Queenstown → New York : la route prévue face à une route optimisée "
       "sous contraintes de sécurité.")

if not data.neo4j_disponible():
    st.error("La base Neo4j en ligne ne répond pas. Une base gratuite se met en pause après quelques jours sans visite : réessaie dans une minute. Si le message persiste, contacte l'auteure du projet.")
    st.stop()

sc = data.scenarios()
if sc is None:
    st.error("Tableau de validation absent : lance d'abord `python -m src.validation`.")
    st.stop()
sc = sc.set_index("scenario")
A, B1 = sc.loc["A"], sc.loc["B1"]

note("<b>Version finale du tableau de bord.</b> Les routes sont calculées par OR-Tools sur un réseau reconstruit "
     "(137 points, 950 arcs) lu dans Neo4j. Les paramètres de risque ne sont pas calibrés : ce sont des résultats "
     "de simulation (S), pas des résultats historiques. Les chiffres ont évolué depuis le poster : voir l'encadré "
     "« Du poster au tableau de bord » ci-dessous.")

# ---------------------------------------------------------------- KPI
c1, c2, c3, c4 = st.columns(4)
with c1:
    kpi("Route prévue", f"{fmt(A.T_h)} h", "Queenstown → New York, 22 nœuds", "M")
with c2:
    kpi("Route B1", f"{fmt(B1.T_h)} h", f"+{fmt(B1.dT_h)} h (+{fmt(B1.dT_pct)} %)", "S")
with c3:
    kpi("Exposition", f"100 → {fmt(B1.R, 0)}", "indice R, route prévue = 100", "S")
with c4:
    kpi("Marge", f"0 → {fmt(B1.marge_nm, 0)} mi", "distance aux 5 alertes", "S")

st.write("")

# ---------------------------------------------------------------- évolution depuis le poster
with st.expander("📌 Du poster au tableau de bord : ce qui a évolué depuis le poster du 13 décembre", expanded=True):
    ids = ["B1", "B3", "B2", "C1"]
    duree = lambda col: " · ".join(f"{i} {fmt(sc.loc[i, col])}" for i in ids)
    expo = lambda col: " · ".join(f"{i} {fmt(sc.loc[i, col], 0)}" for i in ids)
    ecart = (sc["T_h"] - sc["T_h_poster"]).abs().max()
    st.markdown(
        "Le poster présentait les **premiers résultats** sur un réseau de démonstration. Le tableau de bord "
        "présente la **version finale**, recalculée sur un réseau reconstruit et documenté.")
    st.markdown(f"""
| Élément | Poster (13 déc.) | Tableau de bord (final) | Pourquoi |
|---|---|---|---|
| Réseau | 135 nœuds, 1 191 arcs | 135 nœuds + 2 ports, **950 arcs** | règle du poster non documentée ; ici un arc relie deux méridiens voisins si Δlat ≤ 2° (hypothèse M9) |
| Durées (h) | {duree("T_h_poster")} | {duree("T_h")} | même modèle, autre réseau : écart ≤ {fmt(ecart)} h |
| Exposition R (prévue = 100) | {expo("R_poster")} | {expo("R")} | l'a priori « Grands Bancs en avril » du poster n'est pas reproduit, sa forme n'étant pas connue (M8) |
| Scénario C1 (nouvelle alerte) | B1 décalée de 0,5° au sud | **même route que B1** | sur le réseau final, B1 passe déjà loin des zones signalées le soir |
| Neo4j et Streamlit | prévus (pointillés) | **réalisés** : le solveur lit les 950 arcs et les alertes dans Neo4j | — |
| Vitesse et charbon | modélisés, non calculés | **optimisés** : arcs parallèles 18/20/22 nœuds (modules 4 et 6) | — |
| Simulation what-if, dualité | — | **ajoutées** (modules 4 et 5) | — |
| Passerelle du 14 avril | — | **ajoutée** (module 7) : la journée rejouée, le PL résolu à chaque alerte depuis la position du navire | réponse à la limite « réseau statique » du poster |
| Ports compatibles | — | **ajoutée** (module 3) : requête Cypher navire → route → tronçons → ports | demandé par le cahier des charges |
| Météo et confort | modélisés, non calculés | **toujours non implémentés** | aucune donnée météo fiable chargée pour 1912 (voir module 2) |

Le **classement des stratégies ne change pas** : plus la sécurité pèse (β grand), plus la route est longue
et moins elle est exposée. Détail complet : module 6, onglet « Face au poster ».
""")

# ---------------------------------------------------------------- carte + risques
col_map, col_risk = st.columns([3, 2], gap="large")

with col_map:
    st.subheader("Route prévue et route optimisée")
    fig = go.Figure()
    al = data.alertes()
    for _, a in al.iterrows():
        soir = a["heure"] >= "14:00"
        fig.add_trace(go.Scattergeo(
            lon=[a["lon1"]], lat=[a["lat1"]], mode="markers",
            marker=dict(symbol="triangle-up", size=11, color=ALERTE_SOIR if soir else ALERTE_JOUR,
                        line=dict(width=1, color=NUIT)),
            name=f"{a['navire']} ({a['heure']})", hovertemplate=f"{a['navire']} — {a['heure']}<br>"
            f"{a['contenu']}<extra>alerte radio</extra>", showlegend=False))
    for rid, label, key, dash in [("R_PREVUE_1912", "Route prévue 1912 (A)", "A", "dash"),
                                  ("R_OPT_B1", "Route optimisée B1", "B1", "solid")]:
        t = data.trace(rid)
        fig.add_trace(go.Scattergeo(lon=t["lon"], lat=t["lat"], mode="lines",
                                    line=dict(width=3, color=ROUTE_COLORS[key], dash=dash),
                                    name=label, hoverinfo="skip"))
    p = data.ports()
    p = p[p["id"].isin(["QUE", "NYC"])]
    fig.add_trace(go.Scattergeo(lon=p["lon"], lat=p["lat"], text=p["nom"], mode="markers+text",
                                textposition="top center", marker=dict(size=8, color=NAVY),
                                textfont=dict(color=NAVY), showlegend=False, hoverinfo="text"))
    fig.update_geos(projection_type="mercator", fitbounds="locations",
                    showland=True, landcolor=NUIT_2, showocean=True, oceancolor=NUIT,
                    coastlinecolor=LIGNE, showcountries=False, showframe=False,
                    bgcolor="rgba(0,0,0,0)", resolution=50)
    plotly_nuit(fig, height=420)
    fig.update_layout(legend=dict(orientation="h", y=-0.02, x=0, font=dict(size=12)))
    st.plotly_chart(fig, width="stretch")
    st.caption("Triangles : zones signalées par radio (ambre : avant 14 h ; rouge : soirée). "
               "Ce sont des zones annoncées, pas des positions exactes d'icebergs.")

with col_risk:
    st.subheader("Synthèse des risques")
    ex = data.exposition("R_PREVUE_1912").drop_duplicates("alerte")
    st.markdown(f"La route prévue passe à proximité des **{len(ex)} zones signalées** "
                f"le 14 avril {badge('H')} :", unsafe_allow_html=True)
    for _, r in ex.sort_values("heure").iterrows():
        d = r["distance_milles"]
        etat = "🔴 traverse la zone" if d == 0 else f"à {fmt(d)} milles"
        st.markdown(f"- **{r['heure']}** · {r['alerte']} : {etat}")
    st.markdown(f"Distances calculées sur le tracé direct corner → New York {badge('M')}. Sur la grille du "
                "modèle (modules 4 à 6), la route prévue est approchée par des points tous les 0,5° : elle longe "
                "42°N et touche aussi le segment signalé par le Caronia (marge 0). "
                "Le message du Mesaba n'a, selon les enquêtes, pas été transmis à la passerelle.",
                unsafe_allow_html=True)

st.divider()

# ---------------------------------------------------------------- navire + voyage
col_ship, col_trip = st.columns(2, gap="large")

with col_ship:
    st.subheader("Fiche technique du RMS Titanic")
    s = data.ship()
    lignes = [("Longueur", "longueur", "m"), ("Largeur", "largeur", "m"), ("Tirant d'eau", "tirant_eau", "m"),
              ("Jauge brute", "jauge_brute", "GRT"), ("Puissance", "puissance", "ch"),
              ("Vitesse de service", "vitesse_service", "nœuds"), ("Capacité des soutes", "capacite_soutes", "t"),
              ("Consommation de charbon", None, "t/jour"), ("Canots (places)", None, "")]
    html = "<table style='width:100%;font-size:.92rem'>"
    for lab, key, unit in lignes:
        if key:
            v = f"{fmt(s[key], 0 if float(s[key]).is_integer() else 1)} {unit}"
        elif lab.startswith("Consommation"):
            v = f"{fmt(s['conso_charbon_min'], 0)} – {fmt(s['conso_charbon_max'], 0)} t/jour"
        else:
            v = f"{fmt(s['canots'], 0)} ({fmt(s['places_canots'], 0)} places)"
        html += f"<tr><td class='muted'>{lab}</td><td><b>{v}</b></td><td>{badge('H')}</td></tr>"
    html += (f"<tr><td class='muted'>Vitesse du modèle</td><td><b>{fmt(s['vitesse_modele'], 0)} nœuds</b>"
             f"</td><td>{badge('M')}</td></tr></table>")
    st.markdown(html, unsafe_allow_html=True)
    st.caption("Sources : Royal Museums Greenwich ; Encyclopedia Titanica. Plusieurs valeurs varient selon les sources.")

with col_trip:
    st.subheader("Le voyage")
    for _, r in data.ports().iterrows():
        horaire = " — ".join(x for x in [f"arrivée {date_fr(r['arrivee'])}" if r["arrivee"] else "",
                                         f"départ {date_fr(r['depart'])}" if r["depart"] else ""] if x)
        role = {"depart": "Départ", "escale": "Escale", "destination": "Destination"}[r["role"]]
        st.markdown(f"**{r['nom']}** — {role}  \n<span class='muted' style='font-size:.88rem'>"
                    f"{horaire or 'jamais atteinte'}</span>", unsafe_allow_html=True)
    st.markdown(f"Collision le **14 avril à 23 h 40** vers 41°46'N, 50°14'W {badge('H')}, "
                "après le virage au *corner* 42°N 47°W.", unsafe_allow_html=True)

st.divider()

# ---------------------------------------------------------------- stratégie
st.subheader("Stratégie de navigation recommandée par le modèle")
lat_b1 = data.trace("R_OPT_B1")["lat"].min()
st.markdown(
    f"<div class='strategy'>Avec les alertes reçues avant 14 h, le programme linéaire "
    f"(α = 0,9 durée, β = 0,1 sécurité) contourne les zones signalées par le sud, jusqu'à "
    f"<b>{fmt(lat_b1)}°N</b>. La traversée s'allonge de <b>{fmt(B1.dT_h)} h</b>, mais l'exposition passe de "
    f"<b>100 à {fmt(B1.R, 0)}</b> et la route reste à <b>{fmt(B1.marge_nm, 0)} milles</b> des zones "
    f"signalées. L'analyse de sensibilité place α ≈ 0,9 au coude de la courbe durée–exposition : au-delà, "
    f"chaque heure gagnée coûte beaucoup d'exposition. {badge('S')}</div>",
    unsafe_allow_html=True)
st.caption("Simulation contrefactuelle : elle illustre l'aide à la décision et n'affirme pas "
           "que l'optimisation aurait empêché le naufrage.")
