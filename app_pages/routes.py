"""Module 2 — Routes et météo : carte interactive de l'Atlantique Nord."""
import folium
import pandas as pd
import streamlit as st
from streamlit_folium import st_folium

from dashboard import data
from dashboard.ui import ALERTE_JOUR, ALERTE_SOIR, ROUTE_COLORS, badge, header, note

RAYON_INTERDIT_M = 70.6 * 1852          # 70,6 milles en mètres (rayon de A_safe, sigma_S = 60, tau = 0,5)
ROUTES = {"R_OPT_B1": ("B1 Durée", "B1"), "R_OPT_B3": ("B3 Équilibre", "B3"),
          "R_OPT_B2": ("B2 Sécurité", "B2"), "R_OPT_C1": ("C1 Nouvelle alerte", "C1")}

header("Module 2 · Routes et météo", "Atlantique Nord, 10–14 avril 1912",
       "Ports, trajectoires, zones signalées et routes alternatives calculées par le solveur.")

if not data.neo4j_disponible():
    st.error("La base Neo4j en ligne ne répond pas. Une base gratuite se met en pause après quelques jours sans visite : réessaie dans une minute. Si le message persiste, contacte l'auteure du projet.")
    st.stop()

# ---------------------------------------------------------------- filtres
al = data.alertes()
heures = sorted(al["heure"]) + ["23:40"]
f1, f2, f3 = st.columns([2, 2, 2], gap="large")
with f1:
    jusqua = st.select_slider("Alertes reçues jusqu'à (14 avril)", options=heures, value="23:40",
                              help="Rejoue la journée : seules les alertes déjà reçues sont affichées.")
with f2:
    risques = st.multiselect("Types de risque", ["Zones signalées", "Rayon interdit (A_safe)", "Iceberg heurté"],
                             default=["Zones signalées", "Rayon interdit (A_safe)", "Iceberg heurté"])
with f3:
    alternatives = st.multiselect("Routes calculées par le solveur", list(ROUTES),
                                  default=["R_OPT_B1"], format_func=lambda r: ROUTES[r][0])
voir_reseau = st.toggle("Afficher le réseau de navigation (950 arcs du modèle)", value=False)

recues = al[al["heure"] <= jusqua]

# ---------------------------------------------------------------- carte
m = folium.Map(location=[44, -45], zoom_start=5, tiles=None, control_scale=True)
ESRI = "https://server.arcgisonline.com/ArcGIS/rest/services/{}/MapServer/tile/{{z}}/{{y}}/{{x}}"
folium.TileLayer(ESRI.format("Canvas/World_Dark_Gray_Base"), attr="Esri, HERE, Garmin, © OpenStreetMap",
                 name="Fond sombre (nuit)").add_to(m)
folium.TileLayer(ESRI.format("Ocean/World_Ocean_Base"), attr="Esri, GEBCO, NOAA",
                 name="Carte océanique", show=False).add_to(m)
folium.TileLayer("OpenStreetMap", name="OpenStreetMap", show=False).add_to(m)

if voir_reseau:
    for _, a in data.reseau().iterrows():
        folium.PolyLine([(a.lat_u, a.lon_u), (a.lat_v, a.lon_v)], color="#4A6A8A",
                        weight=0.6, opacity=0.5).add_to(m)

# Trajectoire réelle (tronçons Neo4j) et route prévue (tracé du modèle)
reel = data.troncons("R_REELLE_1912")
pts_reel = [(reel.iloc[0].lat_a, reel.iloc[0].lon_a)] + list(zip(reel.lat_b, reel.lon_b))
folium.PolyLine(pts_reel, color="#FFFFFF", weight=2.5, opacity=0.9,
                tooltip="Trajectoire réelle 1912 (H) : Southampton → collision").add_to(m)
prevue = data.trace("R_PREVUE_1912")
folium.PolyLine(list(zip(prevue.lat, prevue.lon)), color="#9FB3C8", weight=2.5, dash_array="8 6",
                tooltip="Route prévue 1912 (A), tracé dans la grille du modèle").add_to(m)

for rid in alternatives:
    t = data.trace(rid)
    nom, key = ROUTES[rid]
    folium.PolyLine(list(zip(t.lat, t.lon)), color=ROUTE_COLORS[key], weight=3.5,
                    tooltip=f"{nom} (S) — calculée par OR-Tools").add_to(m)

# Zones signalées et rayon interdit
for _, a in recues.iterrows():
    c = ALERTE_SOIR if a["heure"] >= "14:00" else ALERTE_JOUR
    info = f"<b>{a['navire']}</b> — {a['heure']}<br>{a['contenu']}<br><i>zone signalée par radio (H)</i>"
    if a["geometrie"] == "boite":
        coins = [(a.lat1, a.lon1), (a.lat2, a.lon2)]
        if "Zones signalées" in risques:
            folium.Rectangle(coins, color=c, weight=2, fill=True, fill_opacity=0.25, popup=info).add_to(m)
        centres = [((a.lat1 + a.lat2) / 2, (a.lon1 + a.lon2) / 2)]
    elif a["geometrie"] == "segment":
        if "Zones signalées" in risques:
            folium.PolyLine([(a.lat1, a.lon1), (a.lat2, a.lon2)], color=c, weight=5, popup=info).add_to(m)
        centres = [(a.lat1, a.lon1), (a.lat2, a.lon2)]
    else:
        if "Zones signalées" in risques:
            folium.RegularPolygonMarker((a.lat1, a.lon1), number_of_sides=3, radius=8, color=c,
                                        fill=True, fill_color=c, fill_opacity=0.9, popup=info).add_to(m)
        centres = [(a.lat1, a.lon1)]
    if "Rayon interdit (A_safe)" in risques:
        for p in centres:
            folium.Circle(p, radius=RAYON_INTERDIT_M, color=c, weight=1, fill=True, fill_opacity=0.06,
                          tooltip="Rayon interdit : 70,6 milles (hypothèse M)").add_to(m)

if "Iceberg heurté" in risques and jusqua == "23:40":
    folium.Marker((41.7667, -50.2333), tooltip="Collision 14 avril, 23 h 40 (position CQD, H)",
                  icon=folium.Icon(color="red", icon="remove")).add_to(m)

for _, p in data.ports().iterrows():
    folium.CircleMarker((p.lat, p.lon), radius=6, color="#FFFFFF", fill=True, fill_color="#2EC4B6",
                        fill_opacity=1, tooltip=f"{p['nom']} ({p['role']})").add_to(m)

folium.LayerControl(collapsed=True).add_to(m)
st_folium(m, height=560, use_container_width=True, returned_objects=[])

st.caption(f"{len(recues)} alerte(s) affichée(s). Une alerte radio signale une zone, pas la position "
           "exacte d'un iceberg. Le rayon interdit dépend des hypothèses σS = 60 milles et τ = 0,5.")

# ---------------------------------------------------------------- tronçons
st.subheader("Tronçons de la route prévue")
tr = data.troncons("R_PREVUE_1912")[["ordre", "depuis", "vers", "distance_nm", "duree_h", "provenance"]]
tr.columns = ["Ordre", "Depuis", "Vers", "Distance (milles)", "Durée à 22 nœuds (h)", "Provenance du tracé"]
st.dataframe(tr, hide_index=True, width="stretch")

# ---------------------------------------------------------------- météo
st.subheader("Conditions météorologiques")
note("<b>Aucune donnée météo de 1912 n'est chargée dans ce projet, et aucune n'est inventée.</b> "
     "Le tableau indique, variable par variable, ce qui existe et comment le récupérer.")
meteo = pd.DataFrame([
    ["Vent", "Non chargé", "Réanalyse NOAA-CIRES 20CRv3 (1836–2015) : estimation, pas une observation", "I"],
    ["Pression", "Non chargé", "Réanalyse 20CRv3", "I"],
    ["Vagues (houle)", "Non disponible pour 1912", "Aucune source retenue : scénarios simulés uniquement", "S"],
    ["Visibilité", "Non disponible pour 1912", "Témoignages des enquêtes (nuit claire, sans lune) : qualitatif", "H"],
    ["Courants", "Non disponible pour 1912", "Climatologies modernes possibles, à étiqueter comme hypothèse", "M"],
    ["ERA5", "Exclu", "Commence en 1940 : jamais utilisé comme observation de 1912", "I"],
], columns=["Variable", "Statut", "Source possible", "Provenance"])
st.dataframe(meteo, hide_index=True, width="stretch")
st.markdown(f"Légende des provenances : {badge('H')} historique · {badge('I')} institutionnel · "
            f"{badge('M')} hypothèse · {badge('S')} simulation", unsafe_allow_html=True)
