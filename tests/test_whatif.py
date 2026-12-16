"""Tests du module 5 : simulation what-if."""
import pytest

from src.load_data import load_warnings
from src.model import prepare_network, solve
from src.whatif import R_INT_DEFAUT, annoter, deriver, simuler, zones_historiques

G = prepare_network()
AL = load_warnings()
TOUTES = list(AL["navire"])
ZONES = zones_historiques(AL, TOUTES)


def test_rayon_par_defaut_est_celui_du_poster():
    assert R_INT_DEFAUT == pytest.approx(70.6, abs=0.05)


def test_risque_vectorise_identique_au_modele_d_origine():
    H = G.copy()
    annoter(H, ZONES, R_INT_DEFAUT, 22)
    for e in G.edges:
        assert H.edges[e]["r_W"] == pytest.approx(G.edges[e]["r_C"], abs=1e-9)
        assert H.edges[e]["safe_W"] == G.edges[e]["safe_C"]


def test_situation_initiale_redonne_la_route_C1():
    s = simuler(G, ZONES, 0.9)
    assert s["statut"] == "OPTIMAL"
    assert s["chemin"] == solve(G, 0.9, 0.1, "C")["chemin"]
    assert not s["A_admissible"]           # la route prévue traverse une zone interdite


def test_le_reseau_d_origine_n_est_pas_modifie():
    avant = dict(G.edges[next(iter(G.edges))])
    simuler(G, ZONES, 0.9, r_int=150, derive_nm=50, vitesse=18)
    assert dict(G.edges[next(iter(G.edges))]) == avant


def test_derive_deplace_vers_le_sud():
    z = deriver({"geometrie": "point", "lat1": 42.0, "lon1": -50.0, "lat2": None, "lon2": None}, 30)
    assert z["lat1"] == pytest.approx(41.5) and z["lat2"] is None


def test_sans_alerte_route_la_plus_rapide_et_A_admissible():
    s = simuler(G, [], 0.9)
    assert s["A_admissible"] and s["arcs_interdits"] == 0
    assert s["T"] <= s["T_A"] + 1e-6


def test_plus_grand_rayon_plus_d_arcs_interdits():
    a = simuler(G, ZONES, 0.9, r_int=50)["arcs_interdits"]
    b = simuler(G, ZONES, 0.9, r_int=100)["arcs_interdits"]
    assert a < b


def test_route_recalculee_respecte_le_rayon_interdit():
    fictive = {"nom": "test", "geometrie": "point", "lat1": 40.0, "lon1": -53.0,
               "lat2": None, "lon2": None, "k": 1.5}
    s = simuler(G, ZONES + [fictive], 0.9)
    assert s["statut"] == "OPTIMAL"
    # rho_S <= 0,5 le long de la route : à au moins R_int (x k) de chaque zone, aux points échantillonnés près
    assert s["marge"] >= R_INT_DEFAUT * 0.95


def test_ralentir_allonge_la_duree():
    assert simuler(G, ZONES, 0.9, vitesse=18)["T"] > simuler(G, ZONES, 0.9, vitesse=22)["T"]