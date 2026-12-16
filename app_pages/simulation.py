"""Module 5 — Simulation what-if : on change la situation, OR-Tools recalcule la route."""
import folium
import pandas as pd
import streamlit as st
from streamlit_folium import st_folium

from dashboard import data
from dashboard.ui import ALERTE_JOUR, ALERTE_SOIR, ROUTE_COLORS, TURQUOISE, badge, fmt, header, kpi, note
from src.whatif import R_INT_DEFAUT

ESRI = "https://server.arcgisonline.com/ArcGIS/rest/services/{}/MapServer/tile/{{z}}/{{y}}/{{x}}"
FICTIVE = "#C77DFF"                                    # couleur des alertes simulées (S)
RAYONS = [30.0, 40.0, 50.0, 60.0, round(R_INT_DEFAUT, 1), 80.0, 100.0, 125.0, 150.0, 175.0, 200.0, 225.0, 250.0]
NIVEAUX = {"faible": 0.75, "moyen": 1.0, "élevé": 1.5, "très élevé": 2.0}
VITESSES = [18.0, 19.0, 20.0, 21.0, 22.0, 22.5, 23.0]

if not data.neo4j_disponible():
    st.error("Neo4j n'est pas joignable. Démarre ta base (Running) puis recharge la page.")
    st.stop()

AL = data.alertes()
NAVIRES = list(AL["navire"])
HEURE = dict(zip(AL["navire"], AL["heure"]))
CASES = {n: f"wi_c{i}" for i, n in enumerate(NAVIRES)}          # une case à cocher par alerte
DEFAUT = {**{c: True for c in CASES.values()}, "wi_fict": False, "wi_lat": 38.0, "wi_lon": 55.0, "wi_niv": "moyen",
          "wi_r": round(R_INT_DEFAUT, 1), "wi_d": 0, "wi_v": 22.0, "wi_a": 0.9}
SCENARIOS = {
    "Situation du poster": {},
    "Mesaba non transmis": {CASES["Mesaba"]: False},
    "Alerte sur la route": {"wi_fict": True, "wi_lat": 38.0, "wi_lon": 55.0, "wi_niv": "moyen"},
    "Dérive de 40 milles": {"wi_d": 40},
    "Prudence extrême": {"wi_r": 250.0},
}


def appliquer(nom: str) -> None:
    for k, v in {**DEFAUT, **SCENARIOS[nom]}.items():
        st.session_state[k] = v


for k, v in DEFAUT.items():
    st.session_state.setdefault(k, v)

header("Module 5 · Simulation what-if", "Et si… ?",
       "Change la situation du 14 avril : le risque des 950 arcs est recalculé, puis OR-Tools résout à nouveau "
       "le programme linéaire. Aucune route n'est dessinée à la main.")

st.markdown("**Scénarios rapides**")
cols = st.columns(len(SCENARIOS))
for c, nom in zip(cols, SCENARIOS):
    c.button(nom, on_click=appliquer, args=(nom,), width="stretch")

# ---------------------------------------------------------------- commandes
col_cmd, col_res = st.columns([1, 2.6], gap="large")
with col_cmd:
    with st.form("whatif"):
        st.markdown("**Alertes reçues à la passerelle**")
        garder = [n for n in NAVIRES if st.checkbox(f"{n} · {HEURE[n]}", key=CASES[n])]
        st.caption("En 1912, le message du Mesaba (21 h 40) n'a pas été porté à la passerelle " + badge("H"),
                   unsafe_allow_html=True)
        st.markdown("**Nouvelle alerte** " + badge("S"), unsafe_allow_html=True)
        fict = st.toggle("Ajouter une alerte fictive", key="wi_fict")
        lat = st.slider("Latitude (°N)", 36.0, 44.0, step=0.1, key="wi_lat")
        lon = st.slider("Longitude (°W)", 44.0, 70.0, step=0.5, key="wi_lon")
        niv = st.select_slider("Niveau de risque", list(NIVEAUX), key="wi_niv",
                               help="Multiplie le rayon d'influence de cette alerte (faible ×0,75 … très élevé ×2).")
        st.markdown("**Sécurité et environnement** " + badge("M"), unsafe_allow_html=True)
        r_int = st.select_slider("Rayon de sécurité (milles)", RAYONS, key="wi_r",
                                 help="Distance sous laquelle un point est interdit (ρS > 0,5). Poster : 70,6.")
        derive = st.slider("Dérive des glaces vers le sud (milles)", 0, 60, step=5, key="wi_d",
                           help="Les glaces signalées se déplacent avec le courant du Labrador (hypothèse).")
        vitesse = st.select_slider("Vitesse du navire (nœuds)", VITESSES, key="wi_v")
        alpha = st.slider("Priorité à la durée α (β = 1 − α)", 0.05, 1.0, step=0.05, key="wi_a")
        st.form_submit_button("Recalculer la route", type="primary", width="stretch")

fictives = ((("Alerte fictive", lat, -lon, NIVEAUX[niv]),) if fict else ())
init = data.simulation(tuple(NAVIRES), (), round(R_INT_DEFAUT, 1), 0.0, 22.0, 0.9)
s = data.simulation(tuple(garder), fictives, float(r_int), float(derive), float(vitesse), float(alpha))
ok = s["statut"] == "OPTIMAL"

# ---------------------------------------------------------------- résultats
with col_res:
    if not ok:
        st.error(f"Statut du solveur : **{s['statut']}**. Avec un rayon de {fmt(r_int)} milles, les zones "
                 f"interdites ({s['arcs_interdits']} arcs sur 950) ferment tous les passages du réseau "
                 "(grille limitée à 36°N–43°N) : aucune route sûre n'existe. Le modèle le dit au lieu d'en inventer une.")
    k1, k2, k3, k4 = st.columns(4)
    with k1:
        kpi("Durée", f"{fmt(s['T'])} h" if ok else "—",
            f"{'+' if s['T'] >= init['T'] else ''}{fmt(s['T'] - init['T'])} h vs initiale" if ok else "infaisable", "S")
    with k2:
        kpi("Exposition", fmt(s["R"], 0) if ok else "—", "route A = 100", "S")
    with k3:
        kpi("Marge", f"{fmt(s['marge'], 0)} mi" if ok and s["zones"] else "—", "zone la plus proche", "S")
    with k4:
        kpi("Arcs fermés", f"{s['arcs_interdits']}", f"initial : {init['arcs_interdits']} / 950", "S")

    # carte : route prévue A, route initiale, route recalculée, zones (après dérive)
    m = folium.Map(location=[40.5, -56], zoom_start=5, tiles=None, control_scale=True)   # zone des glaces
    folium.TileLayer(ESRI.format("Canvas/World_Dark_Gray_Base"), attr="Esri, HERE, Garmin, © OpenStreetMap",
                     name="Fond sombre").add_to(m)
    for z in s["zones"]:
        if z.get("provenance") == "S":
            c, info = FICTIVE, f"{z['nom']} (S), niveau ×{z['k']:g}"
        else:
            c = ALERTE_SOIR if HEURE[z["nom"]] >= "14:00" else ALERTE_JOUR
            info = f"{z['nom']} {HEURE[z['nom']]}" + (f", déplacée de {derive} milles vers le sud (M)" if derive else "")
        rayon = r_int * z.get("k", 1.0) * 1852
        if z["geometrie"] == "point":
            pts = [(z["lat1"], z["lon1"])]
        elif z["geometrie"] == "segment":
            pts = [(z["lat1"] + (z["lat2"] - z["lat1"]) * t / 4, z["lon1"] + (z["lon2"] - z["lon1"]) * t / 4)
                   for t in range(5)]
            folium.PolyLine([(z["lat1"], z["lon1"]), (z["lat2"], z["lon2"])], color=c, weight=3, tooltip=info).add_to(m)
        else:
            pts = [(la, lo) for la in (z["lat1"], z["lat2"]) for lo in (z["lon1"], z["lon2"])]
            folium.Rectangle([(z["lat1"], z["lon1"]), (z["lat2"], z["lon2"])], color=c, weight=2, fill=True,
                             fill_opacity=0.25, tooltip=info).add_to(m)
        for p in pts:
            folium.Circle(p, radius=rayon, color=c, weight=1, opacity=0.5, fill=True, fill_opacity=0.12,
                          tooltip=info).add_to(m)
        folium.RegularPolygonMarker(pts[0], number_of_sides=3, radius=7, color=c, fill=True, fill_color=c,
                                    fill_opacity=0.9, tooltip=info).add_to(m)
    ignorees = [n for n in NAVIRES if n not in garder]
    for _, a in AL[AL["navire"].isin(ignorees)].iterrows():
        folium.RegularPolygonMarker((a["lat1"], a["lon1"]), number_of_sides=3, radius=7, color="#7F8C9A",
                                    fill=False, tooltip=f"{a['navire']} {a['heure']} : alerte ignorée").add_to(m)
    folium.PolyLine(s["coords_A"], color=ROUTE_COLORS["A"], weight=2, dash_array="8 6",
                    tooltip="Route prévue 1912 (A)" + (" : admissible" if s["A_admissible"] else " : interdite")).add_to(m)
    folium.PolyLine(init["coords"], color="#5DA9FF", weight=2.5, opacity=0.8, dash_array="2 6",
                    tooltip=f"Route initiale (5 alertes, paramètres du poster) : {fmt(init['T'])} h").add_to(m)
    if ok:
        folium.PolyLine(s["coords"], color=TURQUOISE, weight=4,
                        tooltip=f"Route recalculée par OR-Tools : {fmt(s['T'])} h").add_to(m)
    for nom, p in [("Queenstown", s["coords_A"][0]), ("New York", s["coords_A"][-1])]:
        folium.CircleMarker(p, radius=6, color="#FFFFFF", fill=True, fill_color=TURQUOISE, fill_opacity=1,
                            tooltip=nom).add_to(m)
    st_folium(m, height=470, use_container_width=True, returned_objects=[])
    st.caption("Carte centrée sur la zone des glaces (Queenstown est à l'est, hors cadre). "
               "Turquoise : route recalculée. Bleu pointillé : route initiale. Gris tireté : route prévue de 1912. "
               "Zones colorées : rayon de sécurité autour de chaque zone signalée (violet = alerte fictive). "
               "Triangle vide : alerte ignorée.")

# ---------------------------------------------------------------- comparaison et explication
c1, c2 = st.columns([1.4, 1], gap="large")
with c1:
    st.markdown("**Situation initiale et situation simulée**")

    def ligne(r):
        o = r["statut"] == "OPTIMAL"
        return [r["statut"], f"{fmt(r['T'])} h" if o else "—", fmt(r["R"], 0) if o else "—",
                f"{fmt(r['marge'], 0)} milles" if o and r["zones"] else "—",
                f"{fmt(r['lat_min'])}°N" if o else "—", r["arcs_interdits"],
                "oui" if r["A_admissible"] else "non", len(r["zones"])]

    st.dataframe(pd.DataFrame({"Indicateur": ["Statut", "Durée", "Exposition R", "Marge minimale", "Latitude minimale",
                                              "Arcs fermés", "Route prévue A admissible", "Alertes prises en compte"],
                               "Initiale": ligne(init), "Simulée": ligne(s)}).astype(str),
                 hide_index=True, width="stretch")
with c2:
    st.markdown("**Ce que dit le solveur**")
    if ok:
        msg = []
        if s["chemin"] == init["chemin"]:
            msg.append("La route **ne change pas** : la pénalité de risque l'éloignait déjà assez des zones, "
                       "les modifications ne touchent pas les arcs qu'elle utilise.")
        else:
            dT = s["T"] - init["T"]
            msg.append(f"La route **change** : {'+' if dT >= 0 else ''}{fmt(dT)} h par rapport à la situation initiale, "
                       f"latitude minimale {fmt(s['lat_min'])}°N.")
        msg.append("La route prévue de 1912 reste **interdite** par la contrainte de sécurité." if not s["A_admissible"]
                   else f"La route prévue de 1912 devient **admissible** ({fmt(s['T_A'])} h).")
        if vitesse != 22.0:
            msg.append(f"À {vitesse:g} nœuds, toutes les durées sont multipliées par {fmt(22 / vitesse, 2)}.")
        st.markdown("\n".join(f"- {t}" for t in msg))
    else:
        st.markdown("- Aucune route : réduis le rayon de sécurité ou retire une alerte.")
    with st.expander("Comment le recalcul fonctionne"):
        st.latex(r"\rho_\sigma(p)=1-\prod_w\Big(1-e^{-\delta_w(p)^2/(2\,(k_w\sigma)^2)}\Big)")
        st.markdown(
            f"- Rayon de sécurité $R$ : $\\sigma_S = R/\\sqrt{{2\\ln 2}}$ ({fmt(r_int)} milles → σS = "
            f"{fmt(r_int / 1.1774, 1)}). Un arc est interdit si $\\max \\rho_S > 0{{,}}5$.\n"
            "- Pénalité : σR = 100 milles (hypothèse M3), multipliée par le niveau $k_w$ de chaque alerte.\n"
            "- Dérive : chaque zone descend de $d/60$ degré de latitude (1 minute = 1 mille).\n"
            "- Puis le PL du poster est résolu par GLOP sur les 950 arcs lus dans Neo4j.")

note("Simulation (S) : ces situations n'ont pas eu lieu. La dérive, le rayon de sécurité et les niveaux de risque "
     "sont des hypothèses de modélisation (M) ; seules les 5 alertes et leurs positions viennent des enquêtes de 1912 (H).")