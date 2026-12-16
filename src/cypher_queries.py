"""Étape 3.4 : les requêtes Cypher utilisées par le dashboard.

Chaque fonction pose UNE question au graphe et renvoie un tableau pandas.
Lancer la démonstration : python -m src.cypher_queries
"""
import pandas as pd

from src.neo4j_conn import run


def _df(query: str, **params) -> pd.DataFrame:
    return pd.DataFrame(run(query, **params))


# ---------- Module 1 : vue d'ensemble -------------------------------------
def fiche_navire() -> dict:
    """Toutes les caractéristiques du Titanic stockées dans le graphe."""
    return run("MATCH (s:Ship {id:'TITANIC'}) RETURN properties(s) AS navire")[0]["navire"]


def ports() -> pd.DataFrame:
    """Les 4 ports, d'est en ouest (ordre du voyage)."""
    return _df("""MATCH (p:Port)
                  RETURN p.id AS id, p.nom AS nom, p.role AS role, p.lat AS lat, p.lon AS lon,
                         p.arrivee AS arrivee, p.depart AS depart
                  ORDER BY p.lon DESC""")


def comparaison_routes() -> pd.DataFrame:
    """Distance, durée (à 22 nœuds, hypothèse) et nombre de zones d'alerte croisées, par route."""
    return _df("""MATCH (r:Route)-[:CONTAINS]->(l:Leg)
                  WITH r, sum(l.distance_nm) AS distance, sum(l.duree_h) AS duree
                  OPTIONAL MATCH (r)-[:CONTAINS]->(:Leg)-[:EXPOSED_TO]->(z:HazardZone)
                  RETURN r.id AS id, r.nom AS route, round(distance, 1) AS distance_nm,
                         round(duree, 1) AS duree_h, count(DISTINCT z) AS zones_alerte
                  ORDER BY id""")


# ---------- Module 2 : carte ----------------------------------------------
def troncons_route(route_id: str) -> pd.DataFrame:
    """Les tronçons d'une route, dans l'ordre, avec les coordonnées de leurs extrémités."""
    return _df("""MATCH (r:Route {id:$route_id})-[c:CONTAINS]->(l:Leg),
                        (l)-[:CONNECTS {role:'origine'}]->(a),
                        (l)-[:CONNECTS {role:'arrivee'}]->(b)
                  RETURN c.ordre AS ordre, l.id AS troncon,
                         a.nom AS depuis, a.lat AS lat_a, a.lon AS lon_a,
                         b.nom AS vers, b.lat AS lat_b, b.lon AS lon_b,
                         l.distance_nm AS distance_nm, l.duree_h AS duree_h, l.provenance AS provenance
                  ORDER BY ordre""", route_id=route_id)


def alertes() -> pd.DataFrame:
    """Les alertes radio et la géométrie de la zone qu'elles signalent (ordre chronologique)."""
    return _df("""MATCH (w:Warning)-[:REPORTS]->(z:HazardZone)
                  RETURN w.id AS id, w.navire AS navire, w.heure AS heure, w.contenu AS contenu,
                         z.geometrie AS geometrie, z.lat1 AS lat1, z.lon1 AS lon1,
                         z.lat2 AS lat2, z.lon2 AS lon2, w.provenance AS provenance
                  ORDER BY heure""")


def exposition_route(route_id: str) -> pd.DataFrame:
    """Quelles zones d'alerte une route croise, et à quelle distance minimale."""
    return _df("""MATCH (r:Route {id:$route_id})-[c:CONTAINS]->(l:Leg)
                        -[e:EXPOSED_TO]->(z:HazardZone)<-[:REPORTS]-(w:Warning)
                  RETURN c.ordre AS ordre, l.id AS troncon, w.navire AS alerte,
                         w.heure AS heure, e.distance_min_nm AS distance_milles
                  ORDER BY ordre, distance_milles""", route_id=route_id)


# ---------- Module 3 : explorateur du graphe ------------------------------
def contraintes_troncon(leg_id: str) -> dict:
    """Tout ce qui s'applique à un tronçon : contraintes, expositions, météo, routes, règlements."""
    rows = run("""MATCH (l:Leg {id:$leg_id})
                  OPTIONAL MATCH (c:SafetyConstraint)-[:APPLIES_TO]->(l)
                  WITH l, collect(DISTINCT c.nom) AS contraintes
                  OPTIONAL MATCH (l)-[e:EXPOSED_TO]->(z)
                  WITH l, contraintes,
                       collect(DISTINCT z.id + ' (' + toString(e.distance_min_nm) + ' milles)') AS expositions
                  OPTIONAL MATCH (l)-[:CROSSES]->(w:WeatherZone)
                  WITH l, contraintes, expositions,
                       collect(DISTINCT w.nom + ' : ' + w.statut_donnees) AS meteo
                  OPTIONAL MATCH (r:Route)-[:CONTAINS]->(l)
                  OPTIONAL MATCH (r)-[:SUBJECT_TO]->(g:Regulation)
                  RETURN l.id AS troncon, l.distance_nm AS distance_nm, contraintes, expositions, meteo,
                         collect(DISTINCT r.nom) AS routes, collect(DISTINCT g.nom) AS reglements""",
               leg_id=leg_id)
    return rows[0] if rows else {}


def reglements(epoque: str | None = None) -> pd.DataFrame:
    """Les règlements, filtrés par époque ('1912' ou 'moderne') si demandé."""
    return _df("""MATCH (g:Regulation)
                  WHERE $epoque IS NULL OR g.epoque = $epoque
                  RETURN g.theme AS theme, g.epoque AS epoque, g.nom AS nom, g.resume AS resume,
                         g.dans_modele AS dans_modele, g.provenance AS provenance
                  ORDER BY theme, epoque""", epoque=epoque)


def recherche(texte: str) -> pd.DataFrame:
    """Recherche plein texte simple sur les noms et identifiants de tous les nœuds."""
    return _df("""MATCH (n)
                  WITH n, coalesce(n.nom, n.navire, n.id) AS libelle
                  WHERE toLower(libelle) CONTAINS toLower($texte) OR toLower(n.id) CONTAINS toLower($texte)
                  RETURN labels(n)[0] AS type, n.id AS id, libelle
                  ORDER BY type, id LIMIT 25""", texte=texte)


def compter() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Nombre de nœuds par type et de relations par type (contrôle qualité)."""
    noeuds = _df("MATCH (n) RETURN labels(n)[0] AS type, count(*) AS nb ORDER BY type")
    relations = _df("MATCH ()-[r]->() RETURN type(r) AS type, count(*) AS nb ORDER BY type")
    return noeuds, relations


# ---------- Démonstration -------------------------------------------------
if __name__ == "__main__":
    pd.set_option("display.width", 140)
    pd.set_option("display.max_colwidth", 40)

    print("\n=== Ports ===");                       print(ports().to_string(index=False))
    print("\n=== Comparaison des routes ===");       print(comparaison_routes().to_string(index=False))
    print("\n=== Tronçons de la route prévue ===")
    print(troncons_route("R_PREVUE_1912")[["ordre", "troncon", "depuis", "vers", "distance_nm", "duree_h"]].to_string(index=False))
    print("\n=== Exposition de la route prévue ==="); print(exposition_route("R_PREVUE_1912").to_string(index=False))
    print("\n=== Explorateur : tronçon corner -> New York ===")
    for k, v in contraintes_troncon("L_CORNER_NYC").items():
        print(f"  {k:<12} {v}")
    print("\n=== Règlements de 1912 ===");          print(reglements("1912")[["theme", "nom", "dans_modele"]].to_string(index=False))
    print("\n=== Recherche « mesaba » ===");        print(recherche("mesaba").to_string(index=False))


PORTS_COMPATIBLES = """MATCH (s:Ship {id: 'TITANIC'})-[:FOLLOWS]->(:Route)-[:CONTAINS]->(:Leg)-[:CONNECTS]->(p:Port)
WITH DISTINCT s, p
RETURN p.nom AS port, p.role AS role, p.escale_mode AS mode_escale,
       p.escale_mode = 'quai' AS accostage_a_quai, p.escale_note AS detail,
       s.longueur AS longueur_navire_m, s.tirant_eau AS tirant_eau_m
ORDER BY CASE role WHEN 'depart' THEN 0 WHEN 'escale' THEN 1 ELSE 2 END"""


def ports_compatibles() -> pd.DataFrame:
    """Ports de la route du navire et possibilité d'y accoster à quai, compte tenu de sa taille."""
    return _df(PORTS_COMPATIBLES)
