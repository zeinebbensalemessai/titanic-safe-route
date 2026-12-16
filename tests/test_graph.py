"""Tests du graphe Neo4j (Phase 3).

Ils sont ignorés (« skipped ») si Neo4j n'est pas joignable.
Prérequis : python -m src.build_graph a été lancé.
"""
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
    from src import cypher_queries as q
    from src.neo4j_conn import run


def test_nombre_de_noeuds_et_relations():
    # Graphe de connaissances seul : ni réseau du modèle, ni routes simulées (provenance S)
    noeuds = run("""MATCH (n) WHERE NOT n:GridPoint AND coalesce(n.provenance, '') <> 'S'
                    RETURN count(n) AS nb""")[0]["nb"]
    relations = run("""MATCH (a)-[r]->()
                       WHERE NOT type(r) IN ['SEA_ARC', 'LOCATED_AT', 'PASSES_THROUGH']
                         AND coalesce(a.provenance, '') <> 'S'
                       RETURN count(r) AS nb""")[0]["nb"]
    assert noeuds == 38
    assert relations == 56

def test_onze_regles_unicite():
    assert len(run("SHOW CONSTRAINTS YIELD name RETURN name")) >= 11


def test_pas_de_doublon_de_port():
    # La règle d'unicité doit empêcher deux nœuds Port avec le même id
    assert run("MATCH (p:Port) WITH p.id AS id, count(*) AS n WHERE n > 1 RETURN id") == []


def test_route_prevue_traverse_la_zone_mesaba():
    expo = q.exposition_route("R_PREVUE_1912")
    mesaba = expo[expo["alerte"] == "Mesaba"]
    assert not mesaba.empty
    assert mesaba["distance_milles"].min() == 0.0


def test_route_prevue_depuis_queenstown_coherente_avec_poster():
    # Le poster compte la traversée depuis Queenstown : environ 131,3 h à 22 nœuds
    t = q.troncons_route("R_PREVUE_1912")
    ocean = t[t["troncon"].isin(["L_QUE_CORNER", "L_CORNER_NYC"])]
    assert ocean["duree_h"].sum() == pytest.approx(131.3, rel=0.01)


def test_alertes_jamais_confondues_avec_icebergs():
    # Une alerte signale une zone (HazardZone), jamais directement un iceberg
    assert run("MATCH (:Warning)-[:REPORTS]->(i:Iceberg) RETURN i") == []


def test_normes_modernes_non_appliquees_aux_routes_1912():
    assert run("MATCH (:Route)-[:SUBJECT_TO]->(g:Regulation {epoque:'moderne'}) RETURN g") == []


def test_explorateur_troncon():
    info = q.contraintes_troncon("L_CORNER_NYC")
    assert "Seuil dur A_safe" in info["contraintes"]
    assert any("Z_W5" in e for e in info["expositions"])
