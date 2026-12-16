"""Module 5 : simulation what-if. On modifie la situation, le PL est recalculé par OR-Tools.

Lancer : python -m src.whatif

Modifications possibles (toutes étiquetées S = simulation ou M = hypothèse) :
  - choisir les alertes connues (ex. ignorer le Mesaba, non transmis à la passerelle en 1912) ;
  - ajouter une alerte fictive (position, niveau de risque = facteur k sur sigma_S et sigma_R) ;
  - régler le rayon interdit R_int (milles) : sigma_S = R_int / sqrt(2 ln 2) (contrainte dure seulement ;
    la pénalité garde sigma_R = 100 milles, hypothèse M3, pour que seul l'ensemble A_safe change) ;
  - dériver toutes les zones vers le sud (dérive des glaces, en milles) ;
  - changer la vitesse du navire.
Le risque des 950 arcs est recalculé (NumPy), puis le PL du poster est résolu par GLOP.
"""
import math

import numpy as np

from src.config import EARTH_RADIUS_NM
from src.model import solve
from src.network import route_A_path

R_INT_DEFAUT = 60 * math.sqrt(2 * math.log(2))      # 70,6 milles (sigma_S = 60, tau = 0,5)
TAU = 0.5
SIGMA_R = 100.0                                       # milles, pénalité (M3)
N_PTS = 30                                            # échantillonnage d'un arc


def _haversine(lat1, lon1, lat2, lon2):
    """Distances orthodromiques (milles), vectorisées : tableaux NumPy diffusables."""
    p1, p2 = np.radians(lat1), np.radians(lat2)
    a = (np.sin((p2 - p1) / 2) ** 2
         + np.cos(p1) * np.cos(p2) * np.sin(np.radians(lon2 - lon1) / 2) ** 2)
    return 2 * EARTH_RADIUS_NM * np.arcsin(np.sqrt(np.clip(a, 0, 1)))


def zone_points(z: dict) -> np.ndarray:
    """Points représentant une zone (point, segment ou boîte), après dérive éventuelle."""
    if z["geometrie"] == "point":
        return np.array([[z["lat1"], z["lon1"]]])
    if z["geometrie"] == "segment":
        t = np.linspace(0, 1, 21)
        return np.c_[z["lat1"] + (z["lat2"] - z["lat1"]) * t, z["lon1"] + (z["lon2"] - z["lon1"]) * t]
    la = np.linspace(z["lat1"], z["lat2"], 11)
    lo = np.linspace(z["lon1"], z["lon2"], 11)
    g = np.array(np.meshgrid(la, lo)).reshape(2, -1).T
    return g


def _distances(pts: np.ndarray, z: dict) -> np.ndarray:
    """Distance de chaque point échantillon à la zone z (0 à l'intérieur d'une boîte)."""
    zp = zone_points(z)
    d = _haversine(pts[:, None, 0], pts[:, None, 1], zp[None, :, 0], zp[None, :, 1]).min(axis=1)
    if z["geometrie"] == "boite":
        la0, la1 = sorted((z["lat1"], z["lat2"]))
        lo0, lo1 = sorted((z["lon1"], z["lon2"]))
        dedans = (pts[:, 0] >= la0) & (pts[:, 0] <= la1) & (pts[:, 1] >= lo0) & (pts[:, 1] <= lo1)
        d[dedans] = 0.0
    return d


def deriver(z: dict, derive_nm: float) -> dict:
    """Déplace une zone vers le sud de derive_nm milles (1 minute de latitude = 1 mille)."""
    z = dict(z)
    for k in ("lat1", "lat2"):
        if z.get(k) is not None and z[k] == z[k]:
            z[k] = z[k] - derive_nm / 60
    return z


def annoter(G, zones: list[dict], r_int: float, vitesse: float) -> None:
    """Recalcule durée, risque max (seuil dur) et intégrale du risque (pénalité) pour chaque arc."""
    sigma_s = r_int / math.sqrt(2 * math.log(1 / (1 - TAU)))
    sigma_r = SIGMA_R
    arcs = list(G.edges)
    t = np.linspace(0, 1, N_PTS + 1)
    pts = np.concatenate([np.c_[G.nodes[u]["lat"] + (G.nodes[v]["lat"] - G.nodes[u]["lat"]) * t,
                                G.nodes[u]["lon"] + (G.nodes[v]["lon"] - G.nodes[u]["lon"]) * t] for u, v in arcs])
    prod_s = np.ones(len(pts))
    prod_r = np.ones(len(pts))
    for z in zones:
        d = _distances(pts, z)
        k = z.get("k", 1.0)
        prod_s *= 1 - np.exp(-d ** 2 / (2 * (sigma_s * k) ** 2))
        prod_r *= 1 - np.exp(-d ** 2 / (2 * (sigma_r * k) ** 2))
    rho_s = (1 - prod_s).reshape(len(arcs), N_PTS + 1)
    rho_r = (1 - prod_r).reshape(len(arcs), N_PTS + 1)
    for i, (u, v) in enumerate(arcs):
        e = G.edges[u, v]
        e["duree_h"] = e["distance_nm"] / vitesse
        pas = e["distance_nm"] / N_PTS
        e["max_rho_S_W"] = float(rho_s[i].max())
        e["safe_W"] = bool(rho_s[i].max() <= TAU)
        e["r_W"] = float(((rho_r[i][:-1] + rho_r[i][1:]) / 2 * pas).sum())


def marge(G, chemin: list[str], zones: list[dict]) -> float:
    t = np.linspace(0, 1, 21)
    pts = np.concatenate([np.c_[G.nodes[u]["lat"] + (G.nodes[v]["lat"] - G.nodes[u]["lat"]) * t,
                                G.nodes[u]["lon"] + (G.nodes[v]["lon"] - G.nodes[u]["lon"]) * t]
                          for u, v in zip(chemin, chemin[1:])])
    return float(min(_distances(pts, z).min() for z in zones)) if zones else float("inf")


def simuler(G_base, zones: list[dict], alpha: float, r_int: float = R_INT_DEFAUT,
            derive_nm: float = 0.0, vitesse: float = 22.0) -> dict:
    """Recalcule le risque, résout le PL et évalue la route (et la route prévue A)."""
    G = G_base.copy()
    zs = [deriver(z, derive_nm) for z in zones]
    annoter(G, zs, r_int, vitesse)
    A = route_A_path(G)
    aA = list(zip(A, A[1:]))
    R_A = sum(G.edges[e]["r_W"] for e in aA)
    res = {"zones": zs, "r_int": r_int, "route_A": A, "A_admissible": all(G.edges[e]["safe_W"] for e in aA),
           "T_A": sum(G.edges[e]["duree_h"] for e in aA), "marge_A": marge(G, A, zs),
           "arcs_interdits": sum(1 for *_, d in G.edges(data=True) if not d["safe_W"])}
    if R_A > 0:
        r = solve(G, alpha, 1 - alpha, "W")
    else:
        # route A sans risque (ex. aucune alerte) : R0 = 0, la normalisation R/R0 n'a pas de sens.
        # On minimise la durée seule (beta = 0) ; r_W est remplacé par une valeur > 0 sans effet sur Z.
        H = G.copy()
        for *_, d in H.edges(data=True):
            d["r_W"] = 1.0
        r = solve(H, 1.0, 0.0, "W")
    res["statut"] = r["statut"]
    if r["statut"] == "OPTIMAL":
        ch = r["chemin"]
        R = sum(G.edges[e]["r_W"] for e in zip(ch, ch[1:]))
        res.update({"chemin": ch, "T": r["T"], "R": 100 * R / R_A if R_A > 0 else 0.0,
                    "marge": marge(G, ch, zs), "lat_min": r["lat_min"],
                    "coords": [(G.nodes[n]["lat"], G.nodes[n]["lon"]) for n in ch]})
    res["coords_A"] = [(G.nodes[n]["lat"], G.nodes[n]["lon"]) for n in A]
    return res


def zones_historiques(alertes_df, garder: list[str]) -> list[dict]:
    """Zones des alertes de 1912 (DataFrame des alertes), en ne gardant que celles choisies."""
    out = []
    for _, a in alertes_df.iterrows():
        if a["navire"] in garder:
            out.append({"nom": a["navire"], "geometrie": a["geometrie"], "lat1": a["lat1"], "lon1": a["lon1"],
                        "lat2": a["lat2"], "lon2": a["lon2"], "k": 1.0, "provenance": "H"})
    return out


if __name__ == "__main__":
    import time

    from src.load_data import load_warnings
    from src.model import prepare_network

    G = prepare_network()
    al = load_warnings()
    tous = list(al["navire"])
    t0 = time.time()
    base = simuler(G, zones_historiques(al, tous), 0.9)
    print(f"Situation initiale (5 alertes) : T = {base['T']:.1f} h, R = {base['R']:.0f}, "
          f"marge = {base['marge']:.0f} milles   [{time.time() - t0:.2f} s]")
    ref = solve(G, 0.9, 0.1, "C")
    print(f"  -> même route que le modèle C1 : {base['chemin'] == ref['chemin']}")

    sans_mesaba = simuler(G, zones_historiques(al, [n for n in tous if n != "Mesaba"]), 0.9)
    print(f"Sans le Mesaba (non transmis en 1912) : T = {sans_mesaba['T']:.1f} h, "
          f"route A admissible : {sans_mesaba['A_admissible']}")

    fictive = zones_historiques(al, tous) + [{"nom": "Alerte fictive", "geometrie": "point",
                                             "lat1": 38.5, "lon1": -52.0, "lat2": None, "lon2": None, "k": 1.0}]
    f = simuler(G, fictive, 0.9)
    print(f"+ alerte fictive à 38,5°N 52°W : T = {f['T']:.1f} h, marge = {f['marge']:.0f} milles, "
          f"latitude min {f['lat_min']}°N")

    d = simuler(G, zones_historiques(al, tous), 0.9, derive_nm=40)
    print(f"Dérive de 40 milles vers le sud : T = {d['T']:.1f} h, marge = {d['marge']:.0f} milles")

    big = simuler(G, zones_historiques(al, tous), 0.9, r_int=150)
    print(f"Rayon interdit 150 milles : statut {big['statut']}, T = {big.get('T', float('nan')):.1f} h, "
          f"{big['arcs_interdits']} arcs interdits")