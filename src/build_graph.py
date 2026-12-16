"""Étape 3.3 : construire le graphe de connaissances dans Neo4j.

Lancer : python -m src.build_graph

Deux temps :
  1. prepare() : lit les CSV et calcule tout en Python (testable sans Neo4j) ;
  2. load()    : écrit dans Neo4j avec MERGE (relançable sans doublons).
"""
import pandas as pd

from src.config import RAW
from src.geo import haversine_nm
from src.load_data import load_ports, load_route, load_ship, load_warnings

VITESSE = 22.0        # nœuds, hypothèse M1 (poster)
SEUIL_EXPOSITION = 60  # milles : sigma_S du poster, hypothèse M2


# ---------------------------------------------------------------- géométrie
def _sample_segment(lat1, lon1, lat2, lon2, n):
    """n+1 points régulièrement espacés entre deux positions (interpolation simple)."""
    return [(lat1 + (lat2 - lat1) * k / n, lon1 + (lon2 - lon1) * k / n) for k in range(n + 1)]


def zone_points(z: dict) -> list[tuple]:
    """Représente une zone d'alerte par des points : point, segment ou boîte."""
    if z["geometrie"] == "point":
        return [(z["lat1"], z["lon1"])]
    if z["geometrie"] == "segment":
        return _sample_segment(z["lat1"], z["lon1"], z["lat2"], z["lon2"], 20)
    # boîte : une grille de 11 x 11 points (bords inclus)
    lats = [z["lat1"] + (z["lat2"] - z["lat1"]) * k / 10 for k in range(11)]
    lons = [z["lon1"] + (z["lon2"] - z["lon1"]) * k / 10 for k in range(11)]
    return [(a, b) for a in lats for b in lons]


def inside_box(leg_pts, z: dict) -> bool:
    """Vrai si un point du tronçon est à l'intérieur d'une zone en forme de boîte."""
    if z["geometrie"] != "boite":
        return False
    la_min, la_max = sorted((z["lat1"], z["lat2"]))
    lo_min, lo_max = sorted((z["lon1"], z["lon2"]))
    return any(la_min <= a <= la_max and lo_min <= b <= lo_max for a, b in leg_pts)


def min_distance(leg_pts, zone_pts) -> float:
    return min(haversine_nm(a, b, c, d) for a, b in leg_pts for c, d in zone_pts)


# ---------------------------------------------------------------- préparation
def prepare() -> dict:
    ports, route, warnings, ship = load_ports(), load_route(), load_warnings(), load_ship()
    regs = pd.read_csv(RAW / "regulations.csv", encoding="utf-8")

    # Positions connues par identifiant (ports + points de route)
    pos = {r.port_id: (r.lat, r.lon) for r in ports.itertuples()}
    pos.update({"CORNER": tuple(route.set_index("point_id").loc["P1", ["lat", "lon"]]),
                "COLLISION": tuple(route.set_index("point_id").loc["P2", ["lat", "lon"]])})

    # --- Nœuds ---------------------------------------------------------------
    s = ship.set_index("parametre")["valeur"].to_dict()
    ship_node = {"id": "TITANIC", "nom": "RMS Titanic", "provenance": "H", **s}

    port_nodes = [{"id": r.port_id, "nom": r.nom, "role": r.role, "lat": r.lat, "lon": r.lon,
                   "arrivee": r.arrivee, "depart": r.depart,
                   "prov_coord": r.prov_coord, "prov_horaire": r.prov_horaire, "note": r.note,
                   "escale_mode": r.escale_mode, "escale_note": r.escale_note}
                  for r in ports.itertuples()]

    wp = route.set_index("point_id")
    waypoint_nodes = [
        {"id": "CORNER", "nom": "Corner (virage)", "provenance": "H", "lat": wp.loc["P1", "lat"], "lon": wp.loc["P1", "lon"], "note": wp.loc["P1", "note"]},
        {"id": "COLLISION", "nom": "Collision (position CQD)", "provenance": "H", "lat": wp.loc["P2", "lat"], "lon": wp.loc["P2", "lon"], "note": wp.loc["P2", "note"]},
        {"id": "EPAVE", "nom": "Épave (1985)", "provenance": "I", "lat": wp.loc["P3", "lat"], "lon": wp.loc["P3", "lon"], "note": wp.loc["P3", "note"]},
    ]

    # --- Tronçons : (id, origine, arrivée, provenance du tracé) -----------
    leg_defs = [("L_SOU_CHE", "SOU", "CHE", "H"), ("L_CHE_QUE", "CHE", "QUE", "H"),
                ("L_QUE_CORNER", "QUE", "CORNER", "H"), ("L_CORNER_COLLISION", "CORNER", "COLLISION", "H"),
                ("L_CORNER_NYC", "CORNER", "NYC", "M")]
    leg_nodes, leg_pts = [], {}
    for lid, a, b, prov in leg_defs:
        d = haversine_nm(*pos[a], *pos[b])
        leg_nodes.append({"id": lid, "origine": a, "arrivee": b, "distance_nm": round(d, 1),
                          "duree_h": round(d / VITESSE, 2), "provenance": prov,
                          "note": "Distance orthodromique entre extrémités (calculée) ; durée à 22 nœuds (hypothèse M)"})
        leg_pts[lid] = _sample_segment(*pos[a], *pos[b], 200)

    routes = [
        {"id": "R_PREVUE_1912", "nom": "Route prévue 1912 (A)", "provenance": "H", "depart": "SOU", "arrivee": "NYC",
         "legs": ["L_SOU_CHE", "L_CHE_QUE", "L_QUE_CORNER", "L_CORNER_NYC"]},
        {"id": "R_REELLE_1912", "nom": "Trajectoire réelle 1912", "provenance": "H", "depart": "SOU", "arrivee": None,
         "legs": ["L_SOU_CHE", "L_CHE_QUE", "L_QUE_CORNER", "L_CORNER_COLLISION"]},
    ]

    # --- Alertes et zones -----------------------------------------------------
    warning_nodes, zone_nodes, exposures = [], [], []
    for w in warnings.itertuples():
        zid = f"Z_{w.warning_id}"
        warning_nodes.append({"id": w.warning_id, "navire": w.navire, "heure": w.heure,
                              "contenu": w.contenu_resume, "type_info": w.type_info,
                              "provenance": w.provenance, "source": w.source, "note": w.note, "zone": zid})
        z = {"id": zid, "geometrie": w.geometrie, "lat1": w.lat1, "lon1": w.lon1,
             "lat2": w.lat2 if w.lat2 == w.lat2 else None, "lon2": w.lon2 if w.lon2 == w.lon2 else None,
             "provenance": "H", "note": "Zone signalée par radio, pas une position exacte d'iceberg"}
        zone_nodes.append(z)
        zpts = zone_points(z)
        for lid in leg_pts:
            d = 0.0 if inside_box(leg_pts[lid], z) else min_distance(leg_pts[lid], zpts)
            if d <= SEUIL_EXPOSITION:
                exposures.append({"leg": lid, "zone": zid, "distance_min_nm": round(d, 1)})

    iceberg = {"id": "ICE_COLLISION", "nom": "Iceberg heurté", "provenance": "H",
               "lat": pos["COLLISION"][0], "lon": pos["COLLISION"][1],
               "note": "Position approximative = position CQD ; seul iceberg localisé du projet"}

    weather = {"id": "WZ_ATLANTIQUE_NORD", "nom": "Atlantique Nord (route)", "provenance": "I",
               "statut_donnees": "aucune donnée 1912 chargée",
               "sources_possibles": "20CRv3 (NCAR) : vent et pression, estimations ; ERA5 exclu (débute en 1940)"}

    constraints = [
        {"id": "SC_ASAFE", "nom": "Seuil dur A_safe", "provenance": "M",
         "regle": "arc interdit si max rho_S > tau (sigma_S = 60 milles, tau = 0,5)", "base": "alertes radio [5]"},
        {"id": "SC_COULOIR", "nom": "Couloir route sud saisonnière", "provenance": "H",
         "regle": "passage de 47°W au sud de 42°N", "base": "REG_1912_COULOIRS"},
    ]
    ocean_legs = ["L_QUE_CORNER", "L_CORNER_COLLISION", "L_CORNER_NYC"]

    return {"ship": ship_node, "ports": port_nodes, "waypoints": waypoint_nodes, "legs": leg_nodes,
            "routes": routes, "warnings": warning_nodes, "zones": zone_nodes, "exposures": exposures,
            "iceberg": iceberg, "weather": weather, "constraints": constraints,
            "regulations": regs.to_dict("records"), "ocean_legs": ocean_legs}


# ---------------------------------------------------------------- écriture Neo4j
def load(g: dict) -> None:
    from src.neo4j_conn import run

    run("MERGE (s:Ship {id: $p.id}) SET s += $p", p=g["ship"])
    run("UNWIND $rows AS p MERGE (n:Port {id: p.id}) SET n += p", rows=g["ports"])
    run("UNWIND $rows AS p MERGE (n:Waypoint {id: p.id}) SET n += p", rows=g["waypoints"])

    # Tronçons + CONNECTS vers leurs deux extrémités (Port ou Waypoint)
    run("""UNWIND $rows AS p
           MERGE (l:Leg {id: p.id}) SET l += p
           WITH l, p
           MATCH (a {id: p.origine}) WHERE a:Port OR a:Waypoint
           MATCH (b {id: p.arrivee}) WHERE b:Port OR b:Waypoint
           MERGE (l)-[:CONNECTS {role: 'origine'}]->(a)
           MERGE (l)-[:CONNECTS {role: 'arrivee'}]->(b)""", rows=g["legs"])

    # Routes : FOLLOWS, DEPARTS_FROM, ARRIVES_AT, CONTAINS (avec l'ordre)
    for r in g["routes"]:
        props = {k: v for k, v in r.items() if k != "legs" and v is not None}
        run("MERGE (r:Route {id: $p.id}) SET r += $p", p=props)
        run("MATCH (s:Ship {id:'TITANIC'}), (r:Route {id:$id}) MERGE (s)-[:FOLLOWS]->(r)", id=r["id"])
        run("MATCH (r:Route {id:$id}), (p:Port {id:$dep}) MERGE (r)-[:DEPARTS_FROM]->(p)", id=r["id"], dep=r["depart"])
        if r["arrivee"]:
            run("MATCH (r:Route {id:$id}), (p:Port {id:$arr}) MERGE (r)-[:ARRIVES_AT]->(p)", id=r["id"], arr=r["arrivee"])
        run("""UNWIND range(0, size($legs) - 1) AS i
               MATCH (r:Route {id:$id}), (l:Leg {id:$legs[i]})
               MERGE (r)-[c:CONTAINS]->(l) SET c.ordre = i + 1""", id=r["id"], legs=r["legs"])

    # Alertes -> zones signalées
    run("UNWIND $rows AS p MERGE (z:HazardZone {id: p.id}) SET z += p", rows=g["zones"])
    run("""UNWIND $rows AS p
           MERGE (w:Warning {id: p.id}) SET w += p
           WITH w, p MATCH (z:HazardZone {id: p.zone}) MERGE (w)-[:REPORTS]->(z)""", rows=g["warnings"])

    # Exposition des tronçons aux zones
    run("""UNWIND $rows AS e
           MATCH (l:Leg {id: e.leg}), (z:HazardZone {id: e.zone})
           MERGE (l)-[x:EXPOSED_TO]->(z) SET x.distance_min_nm = e.distance_min_nm""", rows=g["exposures"])

    # Iceberg heurté : exposé sur le tronçon corner -> collision
    run("""MERGE (i:Iceberg {id: $p.id}) SET i += $p
           WITH i MATCH (l:Leg {id:'L_CORNER_COLLISION'})
           MERGE (l)-[x:EXPOSED_TO]->(i) SET x.distance_min_nm = 0.0""", p=g["iceberg"])

    # Météo (sans données) et contraintes de sécurité
    run("MERGE (w:WeatherZone {id: $p.id}) SET w += $p", p=g["weather"])
    run("""UNWIND $legs AS lid MATCH (l:Leg {id: lid}), (w:WeatherZone {id:'WZ_ATLANTIQUE_NORD'})
           MERGE (l)-[:CROSSES]->(w)""", legs=g["ocean_legs"])
    run("UNWIND $rows AS p MERGE (c:SafetyConstraint {id: p.id}) SET c += p", rows=g["constraints"])
    run("""UNWIND $legs AS lid MATCH (l:Leg {id: lid}), (c:SafetyConstraint)
           MERGE (c)-[:APPLIES_TO]->(l)""", legs=g["ocean_legs"])

    # Réglementations : seules celles de 1912 s'appliquent aux routes de 1912
    run("UNWIND $rows AS p MERGE (g:Regulation {id: p.id}) SET g += p", rows=g["regulations"])
    run("""MATCH (r:Route), (g:Regulation {epoque:'1912'})
           MERGE (r)-[:SUBJECT_TO]->(g)""")


def summary() -> None:
    from src.neo4j_conn import run
    print("Nœuds :")
    for r in run("MATCH (n) RETURN labels(n)[0] AS type, count(*) AS nb ORDER BY type"):
        print(f"  {r['type']:<17} {r['nb']}")
    print("Relations :")
    for r in run("MATCH ()-[r]->() RETURN type(r) AS type, count(*) AS nb ORDER BY type"):
        print(f"  {r['type']:<17} {r['nb']}")


if __name__ == "__main__":
    graph = prepare()
    load(graph)
    summary()
