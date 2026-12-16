"""Phase 4, étape 4.1 : le réseau maritime G = (V, A).

Lancer : python -m src.network

CHOIX DE CONCEPTION (hypothèses M, documentées dans docs/hypotheses.md) :
  - 9 méridiens de 47°W à 71°W, tous les 3° : le premier est celui du corner
    (42°N 47°W), là où la route sud saisonnière tourne vers New York ;
  - 15 latitudes de 36,0°N à 43,0°N, tous les 0,5° (pas de grille du poster) ;
    -> 9 x 15 = 135 nœuds de grille, + Queenstown et New York ;
  - arcs : Queenstown -> chaque nœud du 1er méridien ; d'un méridien au suivant
    (vers l'ouest) avec un changement de latitude d'au plus 2° ; dernier méridien
    -> New York ;
  - durée d'un arc : distance orthodromique / 22 nœuds.
Le poster annonce 1 191 arcs, mais ne donne pas la règle de création des arcs :
ce nombre n'est pas reproductible tel quel (voir le rapport).
"""
import networkx as nx

from src.geo import haversine_nm

MERIDIENS = [-47.0 - 3.0 * k for k in range(9)]          # 47W, 50W, ..., 71W
LATITUDES = [36.0 + 0.5 * k for k in range(15)]           # 36,0N ... 43,0N
DELTA_LAT_MAX = 2.0                                       # degrés entre méridiens voisins
VITESSE = 22.0                                            # nœuds (hypothèse M1)
QUEENSTOWN = ("QUE", 51.85, -8.30)
NEW_YORK = ("NYC", 40.70, -74.0167)
CORNER = (42.0, -47.0)


def node_id(lat: float, lon: float) -> str:
    """Nom lisible d'un nœud : 'N38.5_W50' = 38,5°N 50°W."""
    return f"N{lat:g}_W{-lon:g}"


def build_network(vitesse: float = VITESSE) -> nx.DiGraph:
    G = nx.DiGraph()

    # --- Nœuds
    for pid, lat, lon in (QUEENSTOWN, NEW_YORK):
        G.add_node(pid, lat=lat, lon=lon, type="port")
    for lon in MERIDIENS:
        for lat in LATITUDES:
            G.add_node(node_id(lat, lon), lat=lat, lon=lon, type="grille",
                       # contrainte de couloir : 47W doit être franchi au sud de 42N (ou à 42N)
                       couloir_ok=not (lon == MERIDIENS[0] and lat > CORNER[0]))

    def add_arc(u, v):
        a, b = G.nodes[u], G.nodes[v]
        d = haversine_nm(a["lat"], a["lon"], b["lat"], b["lon"])
        G.add_edge(u, v, distance_nm=d, duree_h=d / vitesse)

    # --- Arcs
    for lat in LATITUDES:                                   # Queenstown -> 1er méridien
        add_arc("QUE", node_id(lat, MERIDIENS[0]))
    for lon1, lon2 in zip(MERIDIENS, MERIDIENS[1:]):        # méridien -> méridien suivant
        for la in LATITUDES:
            for lb in LATITUDES:
                if abs(la - lb) <= DELTA_LAT_MAX:
                    add_arc(node_id(la, lon1), node_id(lb, lon2))
    for lat in LATITUDES:                                   # dernier méridien -> New York
        add_arc(node_id(lat, MERIDIENS[-1]), "NYC")
    return G


def nearest_lat(lat: float) -> float:
    return min(LATITUDES, key=lambda x: abs(x - lat))


def route_A_path(G: nx.DiGraph) -> list[str]:
    """Route prévue de 1912 dans la grille : Queenstown -> corner -> New York.

    Après le corner, on suit l'orthodromie corner -> New York en prenant, sur chaque
    méridien, le nœud de grille le plus proche (pas de 0,5°).
    """
    import math
    (la1, lo1), (la2, lo2) = CORNER, NEW_YORK[1:]
    p1, l1, p2, l2 = map(math.radians, (la1, lo1, la2, lo2))

    def gc_lat(lon):  # latitude de l'orthodromie à une longitude donnée
        lo = math.radians(lon)
        num = math.tan(p1) * math.sin(l2 - lo) + math.tan(p2) * math.sin(lo - l1)
        return math.degrees(math.atan(num / math.sin(l2 - l1)))

    path = ["QUE", node_id(*CORNER)]
    for lon in MERIDIENS[1:]:
        path.append(node_id(nearest_lat(gc_lat(lon)), lon))
    path.append("NYC")
    return path


def path_metrics(G: nx.DiGraph, path: list[str]) -> dict:
    d = sum(G.edges[u, v]["distance_nm"] for u, v in zip(path, path[1:]))
    t = sum(G.edges[u, v]["duree_h"] for u, v in zip(path, path[1:]))
    return {"distance_nm": d, "duree_h": t}


if __name__ == "__main__":
    G = build_network()
    grille = [n for n, a in G.nodes(data=True) if a["type"] == "grille"]
    print(f"Nœuds : {G.number_of_nodes()} ({len(grille)} de grille + 2 ports) — poster : 135")
    print(f"Arcs  : {G.number_of_edges()} — poster : 1 191 (règle non donnée sur le poster)")
    print(f"Tous les arcs vont vers l'ouest : {all(G.nodes[v]['lon'] < G.nodes[u]['lon'] for u, v in G.edges)}")
    print(f"Un chemin existe de Queenstown à New York : {nx.has_path(G, 'QUE', 'NYC')}")

    A = route_A_path(G)
    m = path_metrics(G, A)
    print(f"\nRoute A dans la grille : {' -> '.join(A)}")
    print(f"  distance = {m['distance_nm']:.0f} milles, durée = {m['duree_h']:.1f} h  (poster : 131,3 h)")

    plus_court = nx.shortest_path(G, "QUE", "NYC", weight="duree_h")
    m2 = path_metrics(G, plus_court)
    print(f"\nPlus court chemin en durée (sans aucune contrainte) : {m2['duree_h']:.1f} h")
    print("  (attendu : un peu moins que la route A, puisqu'il ignore le couloir et les alertes)")
