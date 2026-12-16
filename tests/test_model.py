"""Tests du programme linéaire (Phase 4, étape 4.3)."""
import pytest

from src.model import dijkstra_check, prepare_network, solve

G = prepare_network()
SCENARIOS = [(0.9, 0.1, "B"), (0.5, 0.5, "B"), (0.1, 0.9, "B"), (0.9, 0.1, "C")]


@pytest.mark.parametrize("alpha,beta,sc", SCENARIOS)
def test_solution_optimale_et_entiere(alpha, beta, sc):
    r = solve(G, alpha, beta, sc)
    assert r["statut"] == "OPTIMAL"
    assert r["fractionnaires"] == 0          # unimodularité : x_ij in {0, 1} sans PLNE


@pytest.mark.parametrize("alpha,beta,sc", SCENARIOS)
def test_meme_chemin_que_dijkstra(alpha, beta, sc):
    assert solve(G, alpha, beta, sc)["chemin"] == dijkstra_check(G, alpha, beta, sc)


@pytest.mark.parametrize("alpha,beta,sc", SCENARIOS)
def test_solution_respecte_securite_et_couloir(alpha, beta, sc):
    ch = solve(G, alpha, beta, sc)["chemin"]
    for u, v in zip(ch, ch[1:]):
        assert G.edges[u, v][f"safe_{sc}"]
        assert G.nodes[v].get("couloir_ok", True)


def test_B1_proche_du_poster():
    # Poster : B1 = 140,6 h. Tolérance de 2 % (réseau reconstruit, a priori non inclus)
    assert solve(G, 0.9, 0.1, "B")["T"] == pytest.approx(140.6, rel=0.02)


def test_plus_de_securite_jamais_plus_d_exposition():
    R = [solve(G, a, b, "B")["R"] for a, b, _ in SCENARIOS[:3]]
    assert R[0] >= R[1] >= R[2]