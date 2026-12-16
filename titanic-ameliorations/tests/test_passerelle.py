"""Tests du module 7 : la passerelle du 14 avril (replanification en horizon glissant)."""
import pytest

from src import passerelle as P
from src.build_graph import prepare
from src.load_data import load_warnings
from src.model import prepare_network
from src.whatif import zones_historiques

G = prepare_network()
AL = load_warnings()
ZONES = zones_historiques(AL, list(AL["navire"]))
for z, (_, a) in zip(ZONES, AL.iterrows()):
    z["heure"], z["contenu"] = a["heure"], a["contenu_resume"]
RES = P.rejouer(G, ZONES, 0.9, mesaba=False)


def test_position_historique_arrive_a_la_collision():
    pos = P.position_historique(G, P.H_COLLISION)
    assert pos[0] == pytest.approx(P.CQD[0], abs=1e-6) and pos[1] == pytest.approx(P.CQD[1], abs=1e-6)


def test_une_decision_par_message_transmis():
    assert [e["alerte"] for e in RES["etapes"]] == ["Caronia", "Baltic (relais Athinai)", "Amerika", "Californian"]
    assert len(P.rejouer(G, ZONES, 0.9, mesaba=True)["etapes"]) == 5


def test_chaque_resolution_est_optimale_et_entiere():
    for e in RES["etapes"]:
        assert e["statut"] == "OPTIMAL" and e["fractionnaires"] == 0
        assert e["noeuds"][-1] == "NYC"


def test_le_navire_avance_a_22_noeuds_entre_deux_decisions():
    e1, e2 = RES["etapes"][1], RES["etapes"][2]                      # 13:42 puis 13:45
    d = P._dist(e1["pos"], e2["pos"])
    assert d == pytest.approx(22 * 3 / 60, rel=0.05)


def test_les_alertes_retardent_l_arrivee():
    assert RES["arrivee_nyc"] > RES["arrivee_sans_alerte"]
    arrivees = [e["arrivee"] for e in RES["etapes"]]
    assert arrivees == sorted(arrivees)                               # alpha = 0,9 : chaque alerte retarde


def test_a_23h40_le_navire_du_modele_est_loin_des_zones():
    assert RES["marge_23h40_nm"] > 70.6                                # au-delà du rayon interdit
    assert RES["ecart_cqd_nm"] > 0


def test_ports_ont_un_mode_d_escale():
    ports = {p["id"]: p["escale_mode"] for p in prepare()["ports"]}
    assert ports == {"SOU": "quai", "CHE": "rade", "QUE": "rade", "NYC": "quai"}
