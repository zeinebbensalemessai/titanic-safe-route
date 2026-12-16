"""Tests de l'enregistrement des routes dans Neo4j (Phase 5, étape 5.2)."""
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
    from src.neo4j_conn import run
    from src.routes_store import route_trace, routes_simulees, save_all
    save_all()
    ROUTES = routes_simulees()


def test_quatre_routes_simulees_optimales():
    assert len(ROUTES) == 4
    assert (ROUTES["statut"] == "OPTIMAL").all()


def test_trace_de_B1_complet():
    t = route_trace("R_OPT_B1")
    assert t.iloc[0]["point"] == "QUE" and t.iloc[-1]["point"] == "NYC"
    assert list(t["ordre"]) == list(range(1, len(t) + 1))


def test_route_prevue_passe_par_le_corner():
    assert "N42_W47" in set(route_trace("R_PREVUE_1912")["point"])


def test_simulation_jamais_confondue_avec_l_historique():
    # Le Titanic n'a « suivi » que des routes de 1912, jamais une route simulée
    assert run("MATCH (:Ship)-[:FOLLOWS]->(r:Route {provenance:'S'}) RETURN r") == []


def test_recalcul_sans_doublon():
    save_all()                                   # relancer ne doit rien dupliquer
    assert len(routes_simulees()) == 4
    assert len(route_trace("R_OPT_B1")) == len(set(route_trace("R_OPT_B1")["point"]))