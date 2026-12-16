"""Phase 5, étape 5.1 : le réseau du modèle stocké dans Neo4j, puis relu par le solveur.

Lancer : python -m src.graph_network

  export_network(G) : écrit les 137 points (GridPoint) et 950 arcs (SEA_ARC) dans Neo4j
  load_network()    : relit le réseau depuis Neo4j (Cypher) et reconstruit un graphe NetworkX
Le solveur OR-Tools peut alors travailler sur des données qui viennent du graphe.
"""
import networkx as nx

from src.neo4j_conn import run

ARC_PROPS = ["distance_nm", "duree_h", "max_rho_S_B", "r_B", "safe_B", "max_rho_S_C", "r_C", "safe_C"]


def export_network(G: nx.DiGraph) -> None:
    run("CREATE CONSTRAINT gridpoint_id_unique IF NOT EXISTS FOR (g:GridPoint) REQUIRE g.id IS UNIQUE")

    noeuds = [{"id": n, "lat": a["lat"], "lon": a["lon"], "type": a["type"],
               "couloir_ok": a.get("couloir_ok")} for n, a in G.nodes(data=True)]
    run("""UNWIND $rows AS n
           MERGE (g:GridPoint {id: n.id})
           SET g.lat = n.lat, g.lon = n.lon, g.type = n.type,
               g.couloir_ok = n.couloir_ok, g.provenance = 'M'""", rows=noeuds)

    arcs = [{"u": u, "v": v, "p": {k: d[k] for k in ARC_PROPS}} for u, v, d in G.edges(data=True)]
    run("""UNWIND $rows AS a
           MATCH (u:GridPoint {id: a.u}), (v:GridPoint {id: a.v})
           MERGE (u)-[r:SEA_ARC]->(v)
           SET r += a.p, r.provenance = 'M'""", rows=arcs)

    # Les deux ports du réseau pointent vers les nœuds Port du graphe de connaissances
    run("""MATCH (g:GridPoint), (p:Port) WHERE g.id = p.id
           MERGE (g)-[:LOCATED_AT]->(p)""")


def load_network() -> nx.DiGraph:
    """Reconstruit le réseau du modèle uniquement à partir de Neo4j."""
    G = nx.DiGraph()
    for r in run("MATCH (g:GridPoint) RETURN g.id AS id, g.lat AS lat, g.lon AS lon, "
                 "g.type AS type, g.couloir_ok AS couloir_ok"):
        attrs = {"lat": r["lat"], "lon": r["lon"], "type": r["type"]}
        if r["couloir_ok"] is not None:
            attrs["couloir_ok"] = r["couloir_ok"]
        G.add_node(r["id"], **attrs)
    for r in run("MATCH (u:GridPoint)-[a:SEA_ARC]->(v:GridPoint) "
                 "RETURN u.id AS u, v.id AS v, properties(a) AS p"):
        G.add_edge(r["u"], r["v"], **{k: r["p"][k] for k in ARC_PROPS})
    return G


if __name__ == "__main__":
    from src.model import prepare_network, solve

    print("1. Construction du réseau en Python (grille + risques)...")
    G_python = prepare_network()
    print("2. Écriture dans Neo4j...")
    export_network(G_python)
    print("3. Relecture depuis Neo4j...")
    G_neo4j = load_network()
    print(f"   {G_neo4j.number_of_nodes()} GridPoint, {G_neo4j.number_of_edges()} SEA_ARC "
          f"(attendu : {G_python.number_of_nodes()} et {G_python.number_of_edges()})")

    print("\n4. Le solveur sur les données Neo4j donne-t-il les mêmes routes ?")
    for nom, a, b, sc in [("B1", 0.9, 0.1, "B"), ("B3", 0.5, 0.5, "B"),
                          ("B2", 0.1, 0.9, "B"), ("C1", 0.9, 0.1, "C")]:
        r1, r2 = solve(G_python, a, b, sc), solve(G_neo4j, a, b, sc)
        ok = r1["chemin"] == r2["chemin"] and abs(r1["T"] - r2["T"]) < 1e-6
        print(f"   {nom} : T = {r2['T']:.1f} h, statut {r2['statut']} -> "
              f"{'IDENTIQUE' if ok else 'DIFFÉRENT'}")