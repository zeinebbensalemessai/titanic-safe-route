"""Accès aux données pour le dashboard.

Toutes les données viennent de Neo4j (requêtes Cypher de src/cypher_queries.py et
src/routes_store.py), sauf le tableau de validation calculé en Phase 4.
st.cache_data garde les résultats en mémoire : une requête n'est pas relancée à chaque clic.
"""
import pandas as pd
import streamlit as st

from src import cypher_queries as cq
from src import routes_store as rs
from src.config import PROCESSED


@st.cache_data(ttl=30, show_spinner=False)
def neo4j_disponible() -> bool:
    try:
        from src.neo4j_conn import get_driver
        with get_driver() as d:
            d.verify_connectivity()
        return True
    except Exception:
        return False


@st.cache_data(ttl=600, show_spinner=False)
def ship() -> dict:
    return cq.fiche_navire()


@st.cache_data(ttl=600, show_spinner=False)
def ports() -> pd.DataFrame:
    return cq.ports()


@st.cache_data(ttl=600, show_spinner=False)
def alertes() -> pd.DataFrame:
    return cq.alertes()


@st.cache_data(ttl=600, show_spinner=False)
def exposition(route_id: str) -> pd.DataFrame:
    return cq.exposition_route(route_id)


@st.cache_data(ttl=600, show_spinner=False)
def routes_simulees() -> pd.DataFrame:
    return rs.routes_simulees()


@st.cache_data(ttl=600, show_spinner=False)
def trace(route_id: str) -> pd.DataFrame:
    return rs.route_trace(route_id)


@st.cache_data(show_spinner=False)
def scenarios() -> pd.DataFrame | None:
    """Tableau de validation (Phase 4) : python -m src.validation doit avoir été lancé."""
    f = PROCESSED / "scenarios.csv"
    return pd.read_csv(f) if f.exists() else None


@st.cache_data(ttl=600, show_spinner=False)
def troncons(route_id: str) -> pd.DataFrame:
    return cq.troncons_route(route_id)


@st.cache_data(ttl=600, show_spinner=False)
def reseau() -> pd.DataFrame:
    """Les 950 arcs du modèle (SEA_ARC), lus dans Neo4j : extrémités et sûreté."""
    from src.neo4j_conn import run
    return pd.DataFrame(run("""MATCH (u:GridPoint)-[a:SEA_ARC]->(v:GridPoint)
                               RETURN u.lat AS lat_u, u.lon AS lon_u, v.lat AS lat_v, v.lon AS lon_v,
                                      a.safe_B AS safe_B, a.safe_C AS safe_C"""))

# ---------------------------------------------------------------- module 3 : graphe
@st.cache_data(ttl=600, show_spinner=False)
def graphe_connaissances() -> pd.DataFrame:
    """Toutes les relations du graphe de connaissances (sans la grille du modèle)."""
    from src.neo4j_conn import run
    return pd.DataFrame(run("""
        MATCH (a)-[r]->(b)
        WHERE NOT a:GridPoint AND NOT b:GridPoint
        RETURN a.id AS src, labels(a)[0] AS src_type, coalesce(a.nom, a.navire, a.id) AS src_nom,
               coalesce(a.provenance, a.prov_coord, '') AS src_prov, type(r) AS rel,
               b.id AS dst, labels(b)[0] AS dst_type, coalesce(b.nom, b.navire, b.id) AS dst_nom,
               coalesce(b.provenance, b.prov_coord, '') AS dst_prov"""))


@st.cache_data(ttl=600, show_spinner=False)
def comptage() -> tuple[pd.DataFrame, pd.DataFrame]:
    return cq.compter()


@st.cache_data(ttl=600, show_spinner=False)
def troncon_detail(leg_id: str) -> dict:
    return cq.contraintes_troncon(leg_id)


@st.cache_data(ttl=600, show_spinner=False)
def legs() -> pd.DataFrame:
    from src.neo4j_conn import run
    return pd.DataFrame(run("""MATCH (l:Leg)-[:CONNECTS {role:'origine'}]->(a), (l)-[:CONNECTS {role:'arrivee'}]->(b)
                               RETURN l.id AS id, a.nom + ' → ' + b.nom AS libelle ORDER BY l.id"""))


def cypher_lecture(query: str) -> pd.DataFrame:
    """Exécute une requête Cypher en LECTURE SEULE (transaction de lecture : aucune écriture possible)."""
    from src.neo4j_conn import NEO4J_DATABASE, get_driver
    with get_driver() as driver, driver.session(database=NEO4J_DATABASE) as session:
        rows = session.execute_read(lambda tx: [r.data() for r in tx.run(query)])
    return pd.DataFrame(rows)

# ---------------------------------------------------------------- module 4 : optimisation
@st.cache_resource(show_spinner="Lecture du réseau dans Neo4j…")
def reseau_modele():
    """Le réseau du modèle (137 points, 950 arcs) relu depuis Neo4j, gardé en mémoire."""
    from src.graph_network import load_network
    return load_network()


@st.cache_data(show_spinner=False)
def optimiser(alpha: float, beta: float, gamma: float, scenario: str, vitesses: tuple) -> dict:
    """Résout le PL avec OR-Tools sur le réseau lu dans Neo4j (résultat gardé en mémoire)."""
    from src.model_speed import solve_speed
    return solve_speed(reseau_modele(), alpha, beta, gamma, scenario, vitesses)                                          

@st.cache_data(show_spinner=False)
def dualite(alpha: float, beta: float, scenario: str) -> dict:
    """Informations duales du simplexe (modèle du poster, vitesse fixe)."""
    from src.duality import solve_with_duals
    return solve_with_duals(reseau_modele(), alpha, beta, scenario)



# ---------------------------------------------------------------- module 5 : simulation what-if
@st.cache_data(show_spinner=False)
def simulation(garder: tuple, fictives: tuple, r_int: float, derive_nm: float, vitesse: float,
               alpha: float) -> dict:
    """Recalcule risque + PL pour une situation modifiée.

    garder   : navires dont l'alerte (Neo4j) est prise en compte ;
    fictives : alertes ajoutées, tuples (nom, lat, lon, k) — provenance S.
    """
    from src.whatif import simuler, zones_historiques
    zones = zones_historiques(alertes(), list(garder))
    zones += [{"nom": nom, "geometrie": "point", "lat1": la, "lon1": lo, "lat2": None, "lon2": None,
               "k": k, "provenance": "S"} for nom, la, lo, k in fictives]
    return simuler(reseau_modele(), zones, alpha, r_int, derive_nm, vitesse)




# ---------------------------------------------------------------- module 6 : performance et validation
@st.cache_data(show_spinner=False)
def performance() -> dict:
    """Comparaison des stratégies + 3 analyses de sensibilité, sur le réseau lu dans Neo4j."""
    from src.load_data import load_poster_results
    from src.performance import comparer, sensibilite_alpha, sensibilite_charbon, sensibilite_rayon
    from src.whatif import zones_historiques
    al = alertes()
    zones = zones_historiques(al, list(al["navire"]))
    G = reseau_modele()
    return {"comparaison": comparer(G, zones, load_poster_results()), "alpha": sensibilite_alpha(G),
            "rayon": sensibilite_rayon(G, zones), "charbon": sensibilite_charbon(G)}

# ---------------------------------------------------------------- module 7 : la passerelle du 14 avril
@st.cache_data(show_spinner=False)
def passerelle(alpha: float, mesaba: bool) -> dict:
    """Rejoue la journée : le PL est résolu à nouveau à chaque alerte, depuis la position du navire."""
    from src.passerelle import rejouer
    from src.whatif import zones_historiques
    al = alertes()
    zones = zones_historiques(al, list(al["navire"]))
    for z, (_, a) in zip(zones, al.iterrows()):
        z["heure"], z["contenu"] = a["heure"], a["contenu"]
    return rejouer(reseau_modele(), zones, alpha, mesaba)


@st.cache_data(ttl=600, show_spinner=False)
def ports_compatibles() -> pd.DataFrame:
    return cq.ports_compatibles()
