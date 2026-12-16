"""Module 4 — Laboratoire d'optimisation : le modèle PL, résolu en direct par OR-Tools."""
import folium
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from streamlit_folium import st_folium

from dashboard import data
from dashboard.ui import (ALERTE_JOUR, ALERTE_SOIR, ROUTE_COLORS, TURQUOISE, badge, fmt, header, kpi, note,
                          plotly_nuit)
from src.model_speed import C_REF, CO2_PAR_TONNE, VITESSES
from src.network import route_A_path

ESRI = "https://server.arcgisonline.com/ArcGIS/rest/services/{}/MapServer/tile/{{z}}/{{y}}/{{x}}"
PRESETS = {"B1 · durée": (0.9, 0.1, 0.0), "B3 · équilibre": (0.5, 0.5, 0.0), "B2 · sécurité": (0.1, 0.9, 0.0),
           "Économie de charbon": (0.4, 0.2, 0.4)}


def appliquer(nom: str) -> None:
    st.session_state.a, st.session_state.b, st.session_state.g = PRESETS[nom]


for k, v in zip("abg", PRESETS["B1 · durée"]):
    st.session_state.setdefault(k, v)

header("Module 4 · Laboratoire d'optimisation", "Le solveur à la barre",
       "Choisis les priorités : OR-Tools résout le programme linéaire sur le réseau lu dans Neo4j "
       "et explique sa route.")

if not data.neo4j_disponible():
    st.error("Neo4j n'est pas joignable. Démarre ta base (Running) puis recharge la page.")
    st.stop()

G = data.reseau_modele()

# ---------------------------------------------------------------- commandes
col_cmd, col_res = st.columns([1, 2.6], gap="large")
with col_cmd:
    st.markdown("**Préréglages**")
    for nom in PRESETS:
        st.button(nom, on_click=appliquer, args=(nom,), width="stretch")
    st.markdown("**Pondérations**")
    alpha = st.slider("α · durée", 0.0, 1.0, step=0.05, key="a")
    beta = st.slider("β · risque", 0.0, 1.0, step=0.05, key="b")
    gamma = st.slider("γ · charbon", 0.0, 1.0, step=0.05, key="g")
    scen = st.radio("Alertes connues", ["B", "C"], horizontal=True,
                    format_func=lambda s: "avant 14 h" if s == "B" else "les 5 alertes")
    vit = st.toggle("Vitesse variable", value=gamma > 0, help="18, 20 ou 22 nœuds par arc")
    vitesses = VITESSES if vit else (22.0,)

if alpha + beta + gamma == 0:
    with col_res:
        st.warning("Mets au moins une pondération au-dessus de 0.")
    st.stop()

r = data.optimiser(alpha, beta, gamma, scen, vitesses)
ref_rapide = data.optimiser(1.0, 0.0, 0.0, scen, (22.0,))       # route autorisée la plus rapide

with col_res:
    if r["statut"] != "OPTIMAL":
        st.error(f"Statut du solveur : {r['statut']}. Aucune route admissible avec ces contraintes.")
        st.stop()
    k1, k2, k3, k4 = st.columns(4)
    with k1:
        kpi("Durée", f"{fmt(r['T'])} h", f"{'+' if r['T'] >= r['T0'] else ''}{fmt(r['T'] - r['T0'])} h vs route A", "S")
    with k2:
        kpi("Exposition", fmt(r["R"], 0), "route A = 100", "S")
    with k3:
        kpi("Charbon", f"{fmt(r['C'], 0)} t", f"route A : {fmt(r['C0'], 0)} t", "M")
    with k4:
        kpi("CO₂ estimé", f"{fmt(r['CO2'], 0)} t", f"{CO2_PAR_TONNE} t par t de charbon", "M")

    # carte Folium : route A, route optimale, zones signalées connues
    A = route_A_path(G)
    m = folium.Map(location=[46, -41], zoom_start=4, tiles=None, control_scale=True)
    folium.TileLayer(ESRI.format("Canvas/World_Dark_Gray_Base"), attr="Esri, HERE, Garmin, © OpenStreetMap",
                     name="Fond sombre").add_to(m)
    for _, a in data.alertes().iterrows():
        if scen == "B" and a["heure"] >= "14:00":
            continue
        c = ALERTE_SOIR if a["heure"] >= "14:00" else ALERTE_JOUR
        folium.Circle((a["lat1"], a["lon1"]), radius=70.6 * 1852, color=c, weight=1, fill=True,
                      fill_opacity=0.08, tooltip=f"{a['navire']} {a['heure']} : rayon interdit 70,6 milles").add_to(m)
        folium.RegularPolygonMarker((a["lat1"], a["lon1"]), number_of_sides=3, radius=7, color=c, fill=True,
                                    fill_color=c, fill_opacity=0.9, tooltip=f"{a['navire']} {a['heure']}").add_to(m)
    pts_A = [(G.nodes[n]["lat"], G.nodes[n]["lon"]) for n in A]
    pts_r = [(G.nodes[n]["lat"], G.nodes[n]["lon"]) for n in r["chemin"]]
    folium.PolyLine(pts_A, color=ROUTE_COLORS["A"], weight=2.5, dash_array="8 6",
                    tooltip="Route prévue 1912 (A) : interdite par A_safe").add_to(m)
    folium.PolyLine(pts_r, color=TURQUOISE, weight=4, tooltip="Route optimale (OR-Tools)").add_to(m)
    for nom, p in [("Queenstown", pts_A[0]), ("New York", pts_A[-1])]:
        folium.CircleMarker(p, radius=6, color="#FFFFFF", fill=True, fill_color=TURQUOISE, fill_opacity=1,
                            tooltip=nom).add_to(m)
    st_folium(m, height=440, use_container_width=True, returned_objects=[])
    st.caption("Pointillés : route prévue de 1912. Turquoise : route choisie par le solveur. "
               "Cercles : rayon interdit de 70,6 milles autour des zones signalées connues.")

# ---------------------------------------------------------------- onglets
t1, t2, t4, t3 = st.tabs(["Pourquoi cette route ?", "Le modèle mathématique", "Simplexe et dualité",
                          "Détail des arcs"])

with t1:
    viol = [f"{u} → {v}" for u, v in zip(A, A[1:]) if not G.edges[u, v][f"safe_{scen}"]]
    vs = sorted({a["vitesse"] for a in r["arcs"]})
    st.markdown(
        f"- **La route prévue de 1912 est interdite** : {len(viol)} de ses arcs passent à moins de 70,6 milles "
        f"d'une zone signalée (contrainte A_safe), par exemple {viol[0] if viol else '—'}.\n"
        f"- **La route autorisée la plus rapide** fait {fmt(ref_rapide['T'])} h, avec une exposition de "
        f"{fmt(ref_rapide['R'], 0)}.\n"
        f"- **Tes priorités** acceptent {fmt(r['T'] - ref_rapide['T'])} h de plus pour ramener l'exposition à "
        f"{fmt(r['R'], 0)}" + (f" et le charbon à {fmt(r['C'], 0)} t" if gamma > 0 else "") + ".\n"
        f"- La route descend jusqu'à **{fmt(r['lat_min'])}°N**, à **{' / '.join(f'{v:g}' for v in vs)} nœuds**.")
    if vit and len(vs) == 1:
        st.caption("La vitesse choisie est la même sur tout le trajet : dans ce modèle, le coût du temps et du "
                   "charbon ne dépend pas du lieu. Elle varierait par zone si le risque dépendait de la vitesse "
                   "(perspective r_ij(v)).")
    termes = pd.DataFrame({"terme": list(r["termes"]), "valeur": list(r["termes"].values())})
    fb = go.Figure(go.Bar(x=termes["valeur"], y=termes["terme"], orientation="h",
                          marker_color=[ROUTE_COLORS["B3"], ALERTE_SOIR, ALERTE_JOUR],
                          text=[fmt(v, 3) for v in termes["valeur"]], textposition="outside"))
    plotly_nuit(fb, height=180)
    fb.update_layout(xaxis_title=f"contribution à Z (Z = {fmt(r['objectif'], 3)})")
    st.plotly_chart(fb, width="stretch")

with t2:
    st.latex(r"\min\; Z=\alpha\,\frac{T}{T_0}+\beta\,\frac{R}{R_0}+\gamma\,\frac{C}{C_0}")
    st.latex(r"T=\sum_{(i,j,v)}\frac{d_{ij}}{v}\,x_{ijv}\qquad R=\sum r_{ij}\,x_{ijv}\qquad "
             r"C=\sum c_{\mathrm{ref}}\Big(\frac{v}{22}\Big)^{3}\frac{d_{ij}}{v}\,x_{ijv}")
    st.markdown(
        "| Contrainte | Écriture |\n|---|---|\n"
        "| Flux | $\\sum_{j,v} x_{ijv}-\\sum_{j,v} x_{jiv}=b_i$, avec $b_{QUE}=1$, $b_{NYC}=-1$ |\n"
        "| Sécurité | $x_{ijv}=0$ si $(i,j)\\notin A_{safe}$ |\n"
        "| Couloir | passage de 47°W au sud de 42°N |\n"
        "| Signe | $0\\le x_{ijv}\\le 1$ (PL continu, solution entière par unimodularité) |")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Variables", f"{r['nb_variables']:,}".replace(",", " "))
    m2.metric("Contraintes de flux", r["nb_contraintes"])
    m3.metric("Variables interdites", r["arcs_interdits"])
    m4.metric("Valeurs fractionnaires", r["fractionnaires"])
    st.markdown(f"Statut **{r['statut']}** (GLOP, simplexe). Normalisation par la route A : T₀ = "
                f"{fmt(r['T0'])} h, C₀ = {fmt(r['C0'], 0)} t. Hypothèses {badge('M')} : c_ref = {C_REF:g} t/h "
                f"à 22 nœuds, loi cubique, risque indépendant de la vitesse.", unsafe_allow_html=True)

with t3:
    df = pd.DataFrame(r["arcs"])[["de", "vers", "vitesse", "distance_nm", "duree_h", "charbon_t", "max_rho_S"]]
    df.columns = ["De", "Vers", "Vitesse (nœuds)", "Distance (milles)", "Durée (h)", "Charbon (t)", "Risque max ρS"]
    st.dataframe(df.round(2), hide_index=True, width="stretch")

with t4:
    if alpha + beta == 0:
        st.info("L'analyse duale porte sur le modèle du poster : mets un poids sur α ou β.")
    else:
        if gamma > 0 or vit:
            st.caption("Analyse duale du modèle du poster : vitesse fixe à 22 nœuds, γ ignoré.")
        du = data.dualite(alpha, beta, scen)
        d1, d2, d3, d4 = st.columns(4)
        d1.metric("Itérations du simplexe", du["iterations"])
        d2.metric("Valeur du primal", f"{du['primal']:.6f}")
        d3.metric("Valeur du dual", f"{du['dual']:.6f}")
        d4.metric("Écart primal − dual", f"{du['ecart']:.0e}")
        st.markdown("**Le dual du plus court chemin : le problème des potentiels**")
        st.latex(r"\max\; y_{QUE}-y_{NYC}-\sum_{(i,j)} u_{ij}\,w_{ij}"
                 r"\quad\text{s.c.}\quad y_i-y_j-w_{ij}\le c_{ij},\;\; w_{ij}\ge 0")
        st.markdown(
            f"- ✅ **Dualité forte** : primal = dual (écart {du['ecart']:.0e}).\n"
            f"- ✅ **Écarts complémentaires** : violation maximale {du['ecarts_complementaires_max']:.0e} "
            f"(arc choisi ⇒ coût réduit ≤ 0 ; arc non choisi ⇒ coût réduit ≥ 0).\n"
            f"- **Interprétation** : le potentiel π_i = y_QUE − y_i est le coût optimal pour aller de "
            f"Queenstown jusqu'au point i.")
        cp1, cp2 = st.columns([3, 2], gap="large")
        with cp1:
            st.markdown("**Prix des contraintes** · on lève une contrainte et on relance le simplexe")
            pc = pd.DataFrame(du["prix_contraintes"])
            base = pc.iloc[0]
            pc["Gain sur Z"] = base["Z"] - pc["Z"]
            pc["Heures gagnées"] = base["T_h"] - pc["T_h"]
            pc["Exposition R"] = pc["R"]
            st.dataframe(pc[["cas", "Gain sur Z", "Heures gagnées", "Exposition R"]].rename(columns={"cas": "Cas"})
                         .round({"Gain sur Z": 4, "Heures gagnées": 1, "Exposition R": 0}),
                         hide_index=True, width="stretch")
            if pc["Gain sur Z"].abs().max() < 1e-9:
                st.caption("Prix nul : avec ces pondérations, la pénalité de risque β·R éloigne déjà la route des "
                           "alertes ; les contraintes dures ne sont pas actives. Essaie β = 0 pour les voir agir.")
            st.caption(f"{du['nb_arcs_interdits_actifs']} arcs interdits ont un coût réduit négatif : c'est un taux "
                       "local. Le dual étant dégénéré, rouvrir un seul arc ne change rien ; le prix d'une contrainte "
                       "se mesure donc en la levant entièrement.")
        with cp2:
            st.markdown("**Potentiels le long de la route**")
            st.dataframe(pd.DataFrame(du["potentiels"]).rename(columns={"point": "Point", "potentiel": "π"})
                         .round({"π": 4}), hide_index=True, width="stretch", height=300)

note("Résultats de simulation (S) sur le réseau de démonstration ; consommation et CO₂ estimés à partir "
     "d'hypothèses (M), pas de mesures de 1912.")