"""Phase 5, étape 5.2 : enregistrer les routes calculées par OR-Tools dans Neo4j.

Lancer : python -m src.routes_store

Chaque route optimisée devient un nœud Route (provenance S = simulation) relié :
  - aux points de la grille qu'elle traverse : PASSES_THROUGH {ordre}
  - à ses ports : DEPARTS_FROM / ARRIVES_AT
  - aux contraintes qu'elle respecte : SUBJECT_TO (A_safe, couloir)
La route prévue de 1912 reçoit aussi son tracé dans la grille, pour la carte.
"""
from datetime import datetime

import pandas as pd

from src.neo4j_conn import run
from src.network import route_A_path

SCENARIOS = [("R_OPT_B1", "B1 Durée", 0.9, 0.1, "B"), ("R_OPT_B3", "B3 Équilibre", 0.5, 0.5, "B"),
             ("R_OPT_B2", "B2 Sécurité", 0.1, 0.9, "B"), ("R_OPT_C1", "C1 Nouvelle alerte", 0.9, 0.1, "C")]


def _write_path(route_id: str, chemin: list[str]) -> None:
    """Remplace le tracé d'une route (si on la recalcule, l'ancien tracé est effacé)."""
    run("MATCH (:Route {id:$id})-[p:PASSES_THROUGH]->() DELETE p", id=route_id)
    run("""UNWIND range(0, size($chemin) - 1) AS i
           MATCH (r:Route {id:$id}), (g:GridPoint {id:$chemin[i]})
           MERGE (r)-[p:PASSES_THROUGH]->(g) SET p.ordre = i + 1""", id=route_id, chemin=chemin)


def save_route(res: dict, route_id: str, nom: str, marge_nm: float | None = None) -> None:
    """Enregistre le résultat de solve() comme une route simulée."""
    props = {"id": route_id, "nom": nom, "provenance": "S", "methode": "PL OR-Tools (GLOP)",
             "alpha": res["alpha"], "beta": res["beta"], "scenario_alertes": res["scenario"],
             "statut": res["statut"], "T_h": res["T"], "dT_h": res["dT"], "R": res["R"],
             "lat_min": res["lat_min"], "calcule_le": datetime.now().isoformat(timespec="seconds")}
    if marge_nm is not None:
        props["marge_nm"] = marge_nm
    run("MERGE (r:Route {id:$p.id}) SET r += $p", p=props)
    run("""MATCH (r:Route {id:$id}), (d:Port {id:'QUE'}), (a:Port {id:'NYC'})
           MERGE (r)-[:DEPARTS_FROM]->(d) MERGE (r)-[:ARRIVES_AT]->(a)""", id=route_id)
    run("""MATCH (r:Route {id:$id}), (c:SafetyConstraint)
           MERGE (r)-[:SUBJECT_TO]->(c)""", id=route_id)
    _write_path(route_id, res["chemin"])


def save_all() -> None:
    from src.graph_network import export_network
    from src.model import prepare_network, solve
    from src.validation import marge_nm

    G = prepare_network()
    export_network(G)                                   # s'assure que la grille est dans Neo4j
    _write_path("R_PREVUE_1912", route_A_path(G))       # tracé de la route A dans la grille
    for route_id, nom, a, b, sc in SCENARIOS:
        res = solve(G, a, b, sc)
        save_route(res, route_id, nom, marge_nm(G, res["chemin"]))


# ---------- Lecture (utilisée par le dashboard) ---------------------------
def routes_simulees() -> pd.DataFrame:
    return pd.DataFrame(run("""MATCH (r:Route {provenance:'S'})
                               RETURN r.id AS id, r.nom AS nom, r.alpha AS alpha, r.beta AS beta,
                                      r.T_h AS T_h, r.dT_h AS dT_h, r.R AS R, r.marge_nm AS marge_nm,
                                      r.statut AS statut, r.calcule_le AS calcule_le
                               ORDER BY id"""))


def route_trace(route_id: str) -> pd.DataFrame:
    """Coordonnées ordonnées d'une route, prêtes pour la carte."""
    return pd.DataFrame(run("""MATCH (:Route {id:$id})-[p:PASSES_THROUGH]->(g:GridPoint)
                               RETURN p.ordre AS ordre, g.id AS point, g.lat AS lat, g.lon AS lon
                               ORDER BY ordre""", id=route_id))


if __name__ == "__main__":
    pd.set_option("display.width", 140)
    save_all()
    print("=== Routes simulées enregistrées dans Neo4j ===")
    print(routes_simulees().round(1).to_string(index=False))
    t = route_trace("R_OPT_B1")
    print(f"\nTracé de B1 relu depuis Neo4j : {len(t)} points, "
          f"de {t.iloc[0].point} à {t.iloc[-1].point}, latitude minimale {t.lat.min()}°N")