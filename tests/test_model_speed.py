"""Tests de l'extension vitesse et charbon."""
import pytest

from src.model import prepare_network, solve
from src.model_speed import C_REF, charbon, references, solve_speed

G = prepare_network()


def test_charbon_a_22_noeuds_egal_c_ref_par_heure():
    # 22 milles à 22 nœuds = 1 h, donc C_REF tonnes
    assert charbon(22, 22) == pytest.approx(C_REF)


def test_ralentir_consomme_moins():
    assert charbon(100, 18) < charbon(100, 20) < charbon(100, 22)


def test_sans_charbon_meme_route_que_le_modele_du_poster():
    r1 = solve(G, 0.9, 0.1, "B")
    r2 = solve_speed(G, 0.9, 0.1, 0.0, "B", vitesses=(22.0,))
    assert r2["chemin"] == r1["chemin"]
    assert r2["T"] == pytest.approx(r1["T"])


@pytest.mark.parametrize("g", [0.0, 0.3, 0.6])
def test_solution_optimale_entiere_et_sure(g):
    r = solve_speed(G, 0.9 - g, 0.1, g, "B")
    assert r["statut"] == "OPTIMAL" and r["fractionnaires"] == 0
    for a in r["arcs"]:
        assert G.edges[a["de"], a["vers"]]["safe_B"]


def test_plus_de_poids_au_charbon_jamais_plus_de_charbon():
    c = [solve_speed(G, 0.9 - g, 0.1, g, "B")["C"] for g in (0.0, 0.3, 0.6)]
    assert c[0] >= c[1] >= c[2]


def test_route_A_consomme_moins_que_le_charbon_embarque():
    assert references(G, "B")["C0"] < 5900