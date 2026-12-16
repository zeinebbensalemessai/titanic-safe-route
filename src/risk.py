"""Phase 4, étape 4.2 : l'indice de risque et l'ensemble des arcs sûrs A_safe.

Lancer : python -m src.risk

Formule du poster, pour un point p et les zones w signalées par les alertes :
    rho_sigma(p) = 1 - prod_w ( 1 - exp(-delta_w(p)^2 / (2 sigma^2)) )
    delta_w(p)   = distance (milles) de p à la zone w (0 si p est dans une boîte)

Deux usages, deux valeurs de sigma :
  - seuil dur  (sigma_S = 60 milles) : arc dans A_safe si max sur l'arc de rho_S <= tau = 0,5
  - pénalité   (sigma_R = 100 milles) : r_ij = intégrale de rho_R le long de l'arc (milles)

Hypothèse M8 : l'a priori « Grands Bancs en avril » du poster n'est PAS inclus
(sa forme n'est pas donnée). r_ij ne contient que l'effet des alertes.
"""
import math

from src.geo import haversine_nm
from src.load_data import load_warnings

SIGMA_S = 60.0     # milles (M2)
SIGMA_R = 100.0    # milles (M3)
TAU = 0.5          # (M4)
N_POINTS_ARC = 30  # points d'échantillonnage le long d'un arc

# Scénario B : alertes reçues avant 14 h ; scénario C (et évaluation) : les 5 alertes
ALERTES_B = ["W1", "W2", "W3"]
ALERTES_TOUTES = ["W1", "W2", "W3", "W4", "W5"]


# ---------------------------------------------------------------- zones
def load_zones() -> dict:
    """Les 5 zones signalées, indexées par identifiant d'alerte."""
    zones = {}
    for w in load_warnings().itertuples():
        z = {"geometrie": w.geometrie, "lat1": w.lat1, "lon1": w.lon1, "lat2": w.lat2, "lon2": w.lon2}
        if w.geometrie == "point":
            z["pts"] = [(w.lat1, w.lon1)]
        elif w.geometrie == "segment":
            z["pts"] = [(w.lat1 + (w.lat2 - w.lat1) * k / 20, w.lon1 + (w.lon2 - w.lon1) * k / 20)
                        for k in range(21)]
        else:  # boîte : contour + intérieur (grille 11 x 11)
            z["pts"] = [(w.lat1 + (w.lat2 - w.lat1) * i / 10, w.lon1 + (w.lon2 - w.lon1) * j / 10)
                        for i in range(11) for j in range(11)]
        zones[w.warning_id] = z
    return zones


def distance_to_zone(lat: float, lon: float, z: dict) -> float:
    """delta_w(p) en milles."""
    if z["geometrie"] == "boite":
        la_min, la_max = sorted((z["lat1"], z["lat2"]))
        lo_min, lo_max = sorted((z["lon1"], z["lon2"]))
        if la_min <= lat <= la_max and lo_min <= lon <= lo_max:
            return 0.0
    return min(haversine_nm(lat, lon, a, b) for a, b in z["pts"])


# ---------------------------------------------------------------- indice
def rho(lat: float, lon: float, zones: list[dict], sigma: float) -> float:
    """Indice de risque en un point (entre 0 et 1)."""
    produit = 1.0
    for z in zones:
        d = distance_to_zone(lat, lon, z)
        produit *= 1.0 - math.exp(-d * d / (2 * sigma * sigma))
    return 1.0 - produit


def arc_points(a: dict, b: dict, n: int = N_POINTS_ARC) -> list[tuple]:
    return [(a["lat"] + (b["lat"] - a["lat"]) * k / n, a["lon"] + (b["lon"] - a["lon"]) * k / n)
            for k in range(n + 1)]


def arc_risk(a: dict, b: dict, zones: list[dict]) -> dict:
    """Pour un arc : max de rho_S (seuil dur) et intégrale de rho_R (pénalité)."""
    pts = arc_points(a, b)
    longueur = haversine_nm(a["lat"], a["lon"], b["lat"], b["lon"])
    rho_s = [rho(la, lo, zones, SIGMA_S) for la, lo in pts]
    rho_r = [rho(la, lo, zones, SIGMA_R) for la, lo in pts]
    # intégrale par la méthode des trapèzes : somme des moyennes x pas
    pas = longueur / (len(pts) - 1)
    integrale = sum((rho_r[k] + rho_r[k + 1]) / 2 * pas for k in range(len(pts) - 1))
    return {"max_rho_S": max(rho_s), "r": integrale}


def annotate_network(G, scenario_alertes: list[str], prefix: str) -> None:
    """Ajoute à chaque arc : max_rho_S_<prefix>, r_<prefix>, safe_<prefix>."""
    all_zones = load_zones()
    zones = [all_zones[k] for k in scenario_alertes]
    for u, v, data in G.edges(data=True):
        res = arc_risk(G.nodes[u], G.nodes[v], zones)
        data[f"max_rho_S_{prefix}"] = res["max_rho_S"]
        data[f"r_{prefix}"] = res["r"]
        data[f"safe_{prefix}"] = res["max_rho_S"] <= TAU


def rayon_interdit(sigma: float = SIGMA_S, tau: float = TAU) -> float:
    """Distance sous laquelle une alerte seule rend un point interdit (rho > tau)."""
    return sigma * math.sqrt(-2 * math.log(1 - tau))


if __name__ == "__main__":
    from src.network import build_network, route_A_path

    print(f"Une alerte seule interdit tout point à moins de {rayon_interdit():.1f} milles "
          f"(sigma_S = {SIGMA_S:.0f}, tau = {TAU})")

    G = build_network()
    annotate_network(G, ALERTES_B, "B")
    annotate_network(G, ALERTES_TOUTES, "C")

    n = G.number_of_edges()
    nb_B = sum(d["safe_B"] for *_, d in G.edges(data=True))
    nb_C = sum(d["safe_C"] for *_, d in G.edges(data=True))
    print(f"Arcs sûrs : {nb_B}/{n} avec les alertes reçues avant 14 h (scénario B)")
    print(f"            {nb_C}/{n} avec les 5 alertes (scénario C)")

    A = route_A_path(G)
    aretes = list(zip(A, A[1:]))
    R_A = sum(G.edges[e]["r_C"] for e in aretes)
    viol_B = [e for e in aretes if not G.edges[e]["safe_B"]]
    viol_C = [e for e in aretes if not G.edges[e]["safe_C"]]
    print(f"\nRoute A : exposition brute R0 = {R_A:.1f} (normalisée à 100 ; évaluée avec les 5 alertes)")
    print(f"  arcs hors A_safe (scénario B) : {[f'{u}->{v}' for u, v in viol_B]}")
    print(f"  arcs hors A_safe (scénario C) : {[f'{u}->{v}' for u, v in viol_C]}")
    print(f"  max rho_S sur la route A (5 alertes) : {max(G.edges[e]['max_rho_S_C'] for e in aretes):.2f}")