"""Tests de la connexion Neo4j -> NetworkX -> OR-Tools (Phase 5)."""
import pytest

try:
    from src.neo4j_conn import get_driver
    with get_driver() as _d:
        _d.verify_connectivity()
    NEO4J_OK = True
except Exception:
    NEO4J_OK = False

pytestmark = pytest.mark.skipif(not NEO4J_OK, reason="Neo4j non démarré")

if NEO4J_OK:
    from src.graph_network import export_network, load_network
    from src.model import prepare_network, solve

    G_PY = prepare_network()
    export_network(G_PY)
    G_NEO = load_network()


def test_reseau_complet_dans_neo4j():
    assert G_NEO.number_of_nodes() == G_PY.number_of_nodes() == 137
    assert G_NEO.number_of_edges() == G_PY.number_of_edges() == 950


@pytest.mark.parametrize("alpha,beta,sc", [(0.9, 0.1, "B"), (0.5, 0.5, "B"),
                                            (0.1, 0.9, "B"), (0.9, 0.1, "C")])
def test_memes_routes_depuis_neo4j(alpha, beta, sc):
    r_py, r_neo = solve(G_PY, alpha, beta, sc), solve(G_NEO, alpha, beta, sc)
    assert r_neo["statut"] == "OPTIMAL"
    assert r_neo["chemin"] == r_py["chemin"]
    assert r_neo["T"] == pytest.approx(r_py["T"])