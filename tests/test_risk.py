"""Tests de l'indice de risque (Phase 4, étape 4.2)."""
import pytest

from src.network import build_network, route_A_path
from src.risk import (ALERTES_B, ALERTES_TOUTES, SIGMA_S, annotate_network,
                      load_zones, rayon_interdit, rho)

ZONES = load_zones()


def test_risque_maximal_sur_la_zone():
    z = ZONES["W2"]                       # alerte ponctuelle (Baltic)
    assert rho(z["lat1"], z["lon1"], [z], SIGMA_S) == pytest.approx(1.0)


def test_risque_nul_loin_des_alertes():
    assert rho(36.0, -70.0, list(ZONES.values()), SIGMA_S) < 1e-6


def test_risque_maximal_dans_la_boite_mesaba():
    assert rho(41.7, -49.7, [ZONES["W5"]], SIGMA_S) == pytest.approx(1.0)


def test_rayon_interdit_vaut_70_6_milles():
    # rho = 0,5 quand delta = sigma * racine(2 ln 2)
    assert rayon_interdit() == pytest.approx(70.6, abs=0.1)


def test_route_A_viole_A_safe_dans_les_deux_scenarios():
    G = build_network()
    annotate_network(G, ALERTES_B, "B")
    annotate_network(G, ALERTES_TOUTES, "C")
    aretes = list(zip(route_A_path(G), route_A_path(G)[1:]))
    assert not all(G.edges[e]["safe_B"] for e in aretes)
    assert not all(G.edges[e]["safe_C"] for e in aretes)
    # plus d'alertes => jamais plus d'arcs sûrs
    nb_B = sum(d["safe_B"] for *_, d in G.edges(data=True))
    nb_C = sum(d["safe_C"] for *_, d in G.edges(data=True))
    assert nb_C <= nb_B
    assert all(d["r_C"] >= 0 for *_, d in G.edges(data=True))