"""Module 3 — Graphe de connaissances Neo4j : visualiser, explorer, interroger."""
import re

import networkx as nx
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard import data
from dashboard.ui import LIGNE, NUIT, TEXTE, TEXTE_DOUX, badge, fmt, header, kpi, plotly_nuit

# Une couleur par type de nœud (les routes simulées ont leur propre teinte)
COULEURS = {"Ship": "#E3ECF5", "Route": "#5DA9FF", "Route (simulée)": "#E0525A", "Leg": "#2EC4B6",
            "Port": "#2FA36B", "Waypoint": "#7FB8A8", "Warning": "#F5B041", "HazardZone": "#FF5E57",
            "Iceberg": "#FFFFFF", "WeatherZone": "#8FA6BE", "Regulation": "#B48CF0",
            "SafetyConstraint": "#D9932B"}

REQUETES = {
    "Zones d'alerte croisées par la route prévue": """MATCH (r:Route {id:'R_PREVUE_1912'})-[c:CONTAINS]->(l:Leg)-[e:EXPOSED_TO]->(z:HazardZone)<-[:REPORTS]-(w:Warning)
RETURN c.ordre AS ordre, l.id AS troncon, w.navire AS alerte, w.heure AS heure, e.distance_min_nm AS distance_milles
ORDER BY ordre, distance_milles""",
    "Règlements de 1912 applicables aux routes historiques": """MATCH (r:Route)-[:SUBJECT_TO]->(g:Regulation {epoque:'1912'})
RETURN r.nom AS route, g.theme AS theme, g.nom AS reglement, g.dans_modele AS dans_le_modele
ORDER BY route, theme""",
    "Contraintes de sécurité par tronçon": """MATCH (c:SafetyConstraint)-[:APPLIES_TO]->(l:Leg)
RETURN l.id AS troncon, collect(c.nom) AS contraintes ORDER BY troncon""",
    "Routes simulées par le solveur": """MATCH (r:Route {provenance:'S'})
RETURN r.nom AS route, r.alpha AS alpha, r.beta AS beta, round(r.T_h, 1) AS duree_h,
       round(r.R, 1) AS exposition, round(r.marge_nm) AS marge_milles, r.statut AS statut ORDER BY route""",
    "Arcs du réseau interdits par A_safe (alertes < 14 h)": """MATCH (u:GridPoint)-[a:SEA_ARC {safe_B:false}]->(v:GridPoint)
RETURN u.id AS depuis, v.id AS vers, round(a.max_rho_S_B * 100) / 100 AS risque_max ORDER BY risque_max DESC LIMIT 25""",
}
ECRITURE = re.compile(r"\b(CREATE|MERGE|DELETE|DETACH|SET|REMOVE|DROP|LOAD|FOREACH)\b", re.IGNORECASE)

header("Module 3 · Graphe de connaissances", "Ce que sait le système",
       "Navire, ports, routes, tronçons, alertes, zones, règlements et contraintes, reliés dans Neo4j "
       "et interrogés en Cypher.")

if not data.neo4j_disponible():
    st.error("La base Neo4j en ligne ne répond pas. Une base gratuite se met en pause après quelques jours sans visite : réessaie dans une minute. Si le message persiste, contacte l'auteure du projet.")
    st.stop()

# ---------------------------------------------------------------- chiffres
noeuds, relations = data.comptage()
n_grille = int(noeuds.loc[noeuds["type"] == "GridPoint", "nb"].sum())
n_arcs = int(relations.loc[relations["type"] == "SEA_ARC", "nb"].sum())
c1, c2, c3, c4 = st.columns(4)
with c1:
    kpi("Nœuds de connaissance", str(int(noeuds["nb"].sum()) - n_grille), f"{len(noeuds) - 1} types")
with c2:
    kpi("Relations", str(int(relations["nb"].sum()) - n_arcs - int(relations.loc[relations["type"].isin(
        ["PASSES_THROUGH", "LOCATED_AT"]), "nb"].sum())), "graphe de connaissances")
with c3:
    kpi("Points de grille", str(n_grille), "réseau du modèle (GridPoint)", "M")
with c4:
    kpi("Arcs du modèle", str(n_arcs), "SEA_ARC lus par OR-Tools", "M")

st.write("")

# ---------------------------------------------------------------- dessin du graphe
st.subheader("Le graphe")
g = data.graphe_connaissances()
types_dispo = sorted(set(g["src_type"]) | set(g["dst_type"]))
choix = st.multiselect("Types de nœuds affichés", types_dispo,
                       default=[t for t in types_dispo if t != "Regulation"],
                       help="Masque des types pour alléger le dessin.")

G = nx.Graph()
for _, r in g[g["src_type"].isin(choix) & g["dst_type"].isin(choix)].iterrows():
    for nid, typ, nom, prov in [(r.src, r.src_type, r.src_nom, r.src_prov), (r.dst, r.dst_type, r.dst_nom, r.dst_prov)]:
        cle = "Route (simulée)" if typ == "Route" and prov == "S" else typ
        G.add_node(nid, type=cle, nom=nom, prov=prov)
    G.add_edge(r.src, r.dst, rel=r.rel)

if G.number_of_nodes() == 0:
    st.info("Aucun nœud à afficher : choisis au moins deux types reliés entre eux.")
else:
    pos = nx.spring_layout(G, seed=7, k=1.6 / max(G.number_of_nodes(), 1) ** 0.5, iterations=200)
    fig = go.Figure()
    ex, ey, mx, my, mt = [], [], [], [], []
    for u, v, d in G.edges(data=True):
        ex += [pos[u][0], pos[v][0], None]
        ey += [pos[u][1], pos[v][1], None]
        mx.append((pos[u][0] + pos[v][0]) / 2)
        my.append((pos[u][1] + pos[v][1]) / 2)
        mt.append(d["rel"])
    fig.add_trace(go.Scatter(x=ex, y=ey, mode="lines", line=dict(color=LIGNE, width=1), hoverinfo="skip",
                             showlegend=False))
    fig.add_trace(go.Scatter(x=mx, y=my, mode="markers", marker=dict(size=6, color=LIGNE, opacity=0),
                             text=mt, hovertemplate="%{text}<extra>relation</extra>", showlegend=False))
    for typ in sorted({d["type"] for _, d in G.nodes(data=True)}):
        ns = [n for n, d in G.nodes(data=True) if d["type"] == typ]
        fig.add_trace(go.Scatter(
            x=[pos[n][0] for n in ns], y=[pos[n][1] for n in ns], mode="markers", name=typ,
            marker=dict(size=[10 + 2.2 * G.degree(n) for n in ns], color=COULEURS.get(typ, TEXTE_DOUX),
                        line=dict(width=1.5, color=NUIT)),
            text=[f"<b>{G.nodes[n]['nom']}</b><br>{typ} · {n}" for n in ns],
            hovertemplate="%{text}<extra></extra>"))
    plotly_nuit(fig, height=560)
    fig.update_layout(xaxis=dict(visible=False), yaxis=dict(visible=False),
                      legend=dict(orientation="h", y=-0.04, font=dict(size=12)), hovermode="closest")
    st.plotly_chart(fig, width="stretch")
    st.caption("Taille d'un nœud = nombre de relations. Survole un nœud ou le milieu d'un lien pour le détail. "
               "Les routes calculées par le solveur sont en rouge (provenance S).")

st.divider()

# ---------------------------------------------------------------- explorateur de tronçon
col_exp, col_rech = st.columns([3, 2], gap="large")
with col_exp:
    st.subheader("Explorateur de tronçon")
    lg = data.legs()
    leg = st.selectbox("Tronçon", lg["id"], format_func=lambda i: lg.set_index("id").loc[i, "libelle"],
                       index=int((lg["id"] == "L_CORNER_NYC").idxmax()))
    d = data.troncon_detail(leg)
    st.markdown(f"<span class='muted'>Distance orthodromique :</span> **{d['distance_nm']} milles**",
                unsafe_allow_html=True)
    blocs = [("Contraintes de sécurité", d["contraintes"], "M"), ("Zones et iceberg exposés", d["expositions"], "H"),
             ("Météo", d["meteo"], "I"), ("Routes qui l'empruntent", d["routes"], None),
             ("Règlements applicables", d["reglements"], "H")]
    for titre, items, prov in blocs:
        b = f" {badge(prov)}" if prov else ""
        contenu = "".join(f"<li>{x}</li>" for x in items) if items else "<li class='muted'>aucun</li>"
        st.markdown(f"<div style='margin:.4rem 0'><b>{titre}</b>{b}<ul style='margin:.2rem 0 0 1rem'>"
                    f"{contenu}</ul></div>", unsafe_allow_html=True)

with col_rech:
    st.subheader("Recherche")
    texte = st.text_input("Nom ou identifiant", placeholder="mesaba, corner, SOLAS…")
    if texte:
        res = data.cq.recherche(texte)
        if res.empty:
            st.info("Aucun résultat.")
        else:
            st.dataframe(res, hide_index=True, width="stretch")

st.divider()

# ---------------------------------------------------------------- ports compatibles
st.subheader("Ports compatibles avec le navire")
st.caption("Requête Cypher : depuis le navire, on suit sa route, ses tronçons et les ports qu'ils relient, "
           "puis on lit pour chaque port s'il peut accueillir à quai un paquebot de cette taille.")
from src.cypher_queries import PORTS_COMPATIBLES  # noqa: E402
pc = data.ports_compatibles()
if pc.empty or pc["mode_escale"].isna().all():
    st.info("Information d'escale absente de la base : relance `python -m src.build_graph`.")
else:
    s0 = pc.iloc[0]
    st.markdown(f"Navire : **{fmt(s0.longueur_navire_m)} m** de long, **{fmt(s0.tirant_eau_m)} m** de tirant d'eau "
                f"{badge('H')}. **{int(pc.accostage_a_quai.sum())} ports sur {len(pc)}** peuvent l'accueillir à quai ; "
                "aux autres, il mouille en rade et les passagers arrivent par transbordeur.", unsafe_allow_html=True)
    st.dataframe(pc[["port", "role", "mode_escale", "accostage_a_quai", "detail"]].rename(columns={
        "port": "Port", "role": "Rôle", "mode_escale": "Escale", "accostage_a_quai": "À quai", "detail": "Détail (H)"}),
        hide_index=True, width="stretch")
    with st.expander("Voir la requête Cypher"):
        st.code(PORTS_COMPATIBLES, language="cypher")

st.divider()

# ---------------------------------------------------------------- console Cypher
st.subheader("Console Cypher")
st.caption("Requêtes exécutées en direct sur Neo4j, dans une transaction en lecture seule.")
nom_req = st.selectbox("Requête prête à l'emploi", list(REQUETES) + ["Ma propre requête"])
requete = st.text_area("Cypher", value=REQUETES.get(nom_req, "MATCH (n:Port) RETURN n.nom AS port, n.lat AS lat, n.lon AS lon"),
                       height=130)
if st.button("Exécuter", type="primary"):
    if ECRITURE.search(requete):
        st.error("Cette console est en lecture seule : CREATE, MERGE, DELETE, SET… ne sont pas autorisés.")
    else:
        try:
            res = data.cypher_lecture(requete)
            st.success(f"{len(res)} ligne(s).")
            st.dataframe(res.head(200), hide_index=True, width="stretch")
        except Exception as e:  # message clair, pas de trace technique
            st.error(f"Requête refusée par Neo4j : {e}")