"""Tests de la validation (Phase 4, étape 4.4)."""
import pytest

from src.model import prepare_network
from src.validation import sensibilite, tableau_scenarios

G = prepare_network()
SC = tableau_scenarios(G).set_index("scenario")
SE = sensibilite(G)


def test_route_A_traverse_une_zone():
    assert SC.loc["A", "marge_nm"] == pytest.approx(0.0, abs=0.5)


def test_routes_optimisees_respectent_les_alertes():
    for s in ("B1", "B3", "B2", "C1"):
        assert SC.loc[s, "marge_nm"] > 70.6      # hors du rayon interdit


def test_durees_proches_du_poster():
    # Écart d'au plus 1,5 h sur chaque scénario (réseau reconstruit)
    assert (SC["ecart_T_h"].abs() <= 1.5).all()


def test_sensibilite_41_valeurs():
    assert len(SE) == 41


def test_compromis_duree_risque():
    # Plus alpha augmente (priorité à la durée), plus T baisse et plus R monte
    assert SE["T_h"].is_monotonic_decreasing
    assert SE["R"].is_monotonic_increasing