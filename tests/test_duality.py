"""Tests de la dualité (théorèmes du cours vérifiés numériquement)."""
import pytest

from src.duality import solve_with_duals
from src.model import prepare_network

G = prepare_network()
CAS = [(0.9, 0.1, "B"), (0.5, 0.5, "B"), (0.1, 0.9, "B"), (0.9, 0.1, "C"), (1.0, 0.0, "B")]


@pytest.mark.parametrize("alpha,beta,sc", CAS)
def test_dualite_forte(alpha, beta, sc):
    r = solve_with_duals(G, alpha, beta, sc)
    assert r["primal"] == pytest.approx(r["dual"], abs=1e-7)


@pytest.mark.parametrize("alpha,beta,sc", CAS)
def test_ecarts_complementaires(alpha, beta, sc):
    assert solve_with_duals(G, alpha, beta, sc)["ecarts_complementaires_max"] < 1e-7


def test_lever_une_contrainte_ne_degrade_jamais_z():
    p = solve_with_duals(G, 1.0, 0.0, "B")["prix_contraintes"]     # sans pénalité de risque
    z_modele = p[0]["Z"]
    assert all(c["Z"] <= z_modele + 1e-9 for c in p[1:])
    assert p[-1]["Z"] < z_modele                     # les contraintes ont bien un prix