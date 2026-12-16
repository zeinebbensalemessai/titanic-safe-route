"""Tests du réseau maritime (Phase 4, étape 4.1)."""
import networkx as nx
import pytest

from src.network import (CORNER, MERIDIENS, build_network, node_id,
                         path_metrics, route_A_path)

G = build_network()


def test_135_noeuds_de_grille_comme_le_poster():
    grille = [n for n, a in G.nodes(data=True) if a["type"] == "grille"]
    assert len(grille) == 135


def test_le_corner_est_un_noeud():
    assert node_id(*CORNER) in G


def test_tous_les_arcs_vont_vers_l_ouest():
    # Le réseau est sans cycle : le PL de plus court chemin est bien défini
    assert all(G.nodes[v]["lon"] < G.nodes[u]["lon"] for u, v in G.edges)
    assert nx.is_directed_acyclic_graph(G)


def test_duree_egale_distance_sur_vitesse():
    for u, v, a in G.edges(data=True):
        assert a["duree_h"] == pytest.approx(a["distance_nm"] / 22.0)


def test_couloir_marque_au_nord_de_42N_sur_47W():
    interdits = [n for n, a in G.nodes(data=True)
                 if a["type"] == "grille" and not a["couloir_ok"]]
    assert sorted(interdits) == sorted([node_id(42.5, MERIDIENS[0]), node_id(43.0, MERIDIENS[0])])


def test_route_A_reproduit_le_poster():
    A = route_A_path(G)
    assert A[0] == "QUE" and A[1] == node_id(*CORNER) and A[-1] == "NYC"
    assert path_metrics(G, A)["duree_h"] == pytest.approx(131.3, rel=0.005)
    