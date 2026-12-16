"""Tests du module 6 : performance et validation."""
import pytest

from src.load_data import load_poster_results, load_warnings
from src.model import prepare_network
from src.performance import comparer, sensibilite_alpha, sensibilite_charbon, sensibilite_rayon
from src.whatif import zones_historiques

G = prepare_network()
AL = load_warnings()
Z = zones_historiques(AL, list(AL["navire"]))
DF = comparer(G, Z, load_poster_results()).set_index("id")


def test_six_routes_comparees():
    assert list(DF.index) == ["A", "B1", "B3", "B2", "C1", "E1"]


def test_toutes_les_strategies_sont_optimales_et_entieres():
    opt = DF.drop(index="A")
    assert (opt["statut"] == "OPTIMAL").all()
    assert (opt["fractionnaires"] == 0).all()


def test_route_A_viole_A_safe_et_les_autres_la_respectent():
    assert DF.loc["A", "arcs_non_surs"] > 0 and not DF.loc["A", "contraintes_ok"]
    assert DF.drop(index="A")["contraintes_ok"].all()


def test_durees_proches_du_poster():
    ecart = (DF["T_h"] - DF["T_h_poster"]).dropna().abs()
    assert (ecart <= 1.5).all()


def test_compromis_duree_risque():
    # plus la sécurité pèse, plus la route est longue et moins elle est exposée
    assert DF.loc["B1", "T_h"] < DF.loc["B3", "T_h"] < DF.loc["B2", "T_h"]
    assert DF.loc["B1", "R"] > DF.loc["B3", "R"] > DF.loc["B2", "R"]


def test_economie_de_charbon():
    assert DF.loc["E1", "charbon_t"] < DF.loc["B1", "charbon_t"]
    assert DF.loc["E1", "CO2_t"] == pytest.approx(DF.loc["E1", "charbon_t"] * 2.44)


def test_sensibilite_alpha_extremites():
    sa = sensibilite_alpha(G, n=11)
    assert sa["T_h"].iloc[-1] <= sa["T_h"].min() + 1e-6      # alpha = 1 : la plus rapide
    assert sa["R"].iloc[0] <= sa["R"].min() + 1e-6           # alpha = 0 : la moins exposée


def test_sensibilite_rayon_monotone():
    sr = sensibilite_rayon(G, Z, rayons=(70.6, 150, 250))
    assert list(sr["arcs_fermes"]) == sorted(sr["arcs_fermes"])
    assert sr["statut"].iloc[-1] == "INFAISABLE"


def test_sensibilite_charbon_baisse():
    sc = sensibilite_charbon(G, gammas=(0.0, 0.9))
    assert sc["charbon_t"].iloc[1] < sc["charbon_t"].iloc[0]