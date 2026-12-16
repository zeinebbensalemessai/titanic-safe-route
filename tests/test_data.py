"""Tests de la Phase 2. Lancer : python -m pytest -v"""
import pytest

from src.config import PROVENANCE
from src.geo import haversine_nm, parse_dms
from src.load_data import load_ports, load_route, load_ship, load_warnings


# ---------- Conversion des coordonnées ----------
def test_dms_nord():
    assert parse_dms("41°51'N") == pytest.approx(41.85)


def test_dms_ouest_negatif():
    # Ouest doit être négatif, sinon le navire apparaît en Asie sur la carte
    assert parse_dms("50°14'W") == pytest.approx(-50.2333, abs=1e-4)


def test_dms_avec_secondes():
    assert parse_dms("49°56'49''W") == pytest.approx(-(49 + 56 / 60 + 49 / 3600))


@pytest.mark.parametrize("bad", ["41°75'N", "91°00'N", "41.85", "41°51'X"])
def test_dms_invalide(bad):
    with pytest.raises(ValueError):
        parse_dms(bad)


# ---------- Distances ----------
def test_distance_nulle():
    assert haversine_nm(42, -47, 42, -47) == pytest.approx(0)


def test_un_degre_de_latitude_vaut_60_milles():
    # Définition historique du mille marin : 1 minute d'arc = 1 mille
    assert haversine_nm(41, -50, 42, -50) == pytest.approx(60, rel=0.01)


# ---------- Données ----------
def test_quatre_ports_attendus():
    assert set(load_ports()["nom"]) == {"Southampton", "Cherbourg", "Queenstown", "New York"}


def test_cinq_alertes_radio():
    w = load_warnings()
    assert len(w) == 5
    assert (w["type_info"] == "alerte_radio").all()


def test_provenance_valide_partout():
    for df, col in [(load_ports(), "prov_coord"), (load_warnings(), "provenance"),
                    (load_route(), "provenance"), (load_ship(), "provenance")]:
        assert df[col].isin(PROVENANCE.keys()).all()


def test_route_prevue_coherente_avec_poster():
    # Queenstown -> corner -> New York doit valoir environ 131,3 h x 22 nœuds
    r = load_route().set_index("point_id")
    q, c, ny = r.loc["P0"], r.loc["P1"], r.loc["P4"]
    d = haversine_nm(q.lat, q.lon, c.lat, c.lon) + haversine_nm(c.lat, c.lon, ny.lat, ny.lon)
    assert d == pytest.approx(131.3 * 22, rel=0.02)
