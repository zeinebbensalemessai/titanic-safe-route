"""Module 7 : la passerelle du 14 avril — replanification en horizon glissant.

Lancer : python -m src.passerelle

On rejoue la journée du 14 avril 1912. À chaque alerte reçue, le programme linéaire est résolu
à nouveau (OR-Tools, GLOP) depuis la position du navire à cet instant, avec les seules alertes
connues à cette heure. Entre deux alertes, le navire suit la dernière route calculée.

Hypothèses (M) :
  - avant la première alerte (09:00), le navire suit la trajectoire historique Queenstown -> corner ;
    sa position est obtenue en remontant depuis la collision (23 h 40, position CQD) à 22 nœuds ;
  - vitesse constante de 22 nœuds ; heures des messages telles que rapportées par les enquêtes ;
  - le message du Mesaba n'est pas compté par défaut : selon les enquêtes, il n'a pas été transmis à la passerelle.
Tout ce qui sort de ce module est une simulation (S), pas un fait historique.
"""
import math

import numpy as np
from ortools.linear_solver import pywraplp

from src.model import STATUTS
from src.network import route_A_path
from src.whatif import R_INT_DEFAUT, _haversine, annoter, marge

CORNER = (42.0, -47.0)                      # H, enquêtes 1912
CQD = (41 + 46 / 60, -(50 + 14 / 60))       # H, position du message de détresse
H_COLLISION = 23 + 40 / 60                  # 23 h 40, heure du navire
V = 22.0                                    # nœuds (M)


def heure(hhmm: str) -> float:
    h, m = hhmm.split(":")
    return int(h) + int(m) / 60


def hhmm(h: float) -> str:
    j, h = divmod(h, 24)
    m = round((h - int(h)) * 60)
    h = int(h) + m // 60
    txt = f"{h:02d}:{m % 60:02d}"
    return txt + (f" (J+{int(j)})" if j else "")


def _slerp(a, b, f):
    """Point à la fraction f de l'orthodromie a -> b (lat, lon en degrés)."""
    la1, lo1, la2, lo2 = map(math.radians, (*a, *b))
    p1 = np.array([math.cos(la1) * math.cos(lo1), math.cos(la1) * math.sin(lo1), math.sin(la1)])
    p2 = np.array([math.cos(la2) * math.cos(lo2), math.cos(la2) * math.sin(lo2), math.sin(la2)])
    w = math.acos(max(-1.0, min(1.0, float(p1 @ p2))))
    if w < 1e-12:
        return a
    p = (math.sin((1 - f) * w) * p1 + math.sin(f * w) * p2) / math.sin(w)
    return (math.degrees(math.asin(p[2])), math.degrees(math.atan2(p[1], p[0])))


def _dist(a, b) -> float:
    return float(_haversine(a[0], a[1], b[0], b[1]))


def avancer(coords: list[tuple], d: float) -> tuple[tuple, int]:
    """Position après d milles le long d'une ligne brisée, et indice du segment atteint."""
    for i, (a, b) in enumerate(zip(coords, coords[1:])):
        L = _dist(a, b)
        if d <= L or i == len(coords) - 2:
            return _slerp(a, b, min(1.0, d / L if L else 1.0)), i
        d -= L
    return coords[-1], len(coords) - 2


def position_historique(G, h: float) -> tuple:
    """Position du Titanic réel à l'heure h (M) : on remonte depuis la collision à 22 nœuds."""
    trace = [(G.nodes["QUE"]["lat"], G.nodes["QUE"]["lon"]), CORNER, CQD]
    total = _dist(trace[0], trace[1]) + _dist(trace[1], trace[2])
    return avancer(trace, max(0.0, total - V * (H_COLLISION - h)))[0]


def normalisation(G, zones: list[dict], r_int: float = R_INT_DEFAUT) -> tuple[float, float]:
    """T0, R0 : durée et exposition de la route prévue face aux zones données."""
    H = G.copy()
    annoter(H, zones, r_int, V)
    A = list(zip(route_A_path(G), route_A_path(G)[1:]))
    return sum(H.edges[e]["duree_h"] for e in A), (sum(H.edges[e]["r_W"] for e in A) or 1.0)


def planifier(G, pos: tuple, suivants: list[str], zones: list[dict], alpha: float,
              norm: tuple[float, float], r_int: float = R_INT_DEFAUT) -> dict:
    """PL plus court chemin depuis la position du navire (nœud POS) jusqu'à New York.

    norm = (T0, R0) est fixé une fois pour toute la journée (à la première alerte) : ainsi les poids
    alpha et beta gardent le même sens d'une décision à l'autre."""
    H = G.copy()
    H.add_node("POS", lat=pos[0], lon=pos[1], couloir_ok=True)
    for v in suivants:
        H.add_edge("POS", v, distance_nm=_dist(pos, (H.nodes[v]["lat"], H.nodes[v]["lon"])))
    annoter(H, zones, r_int, V)

    T0, R0 = norm

    solver = pywraplp.Solver.CreateSolver("GLOP")
    x = {e: solver.NumVar(0.0, 1.0, f"x[{e[0]},{e[1]}]") for e in H.edges}
    for n in H.nodes:
        b = 1 if n == "POS" else (-1 if n == "NYC" else 0)
        solver.Add(sum(x[n, w] for w in H.successors(n)) - sum(x[w, n] for w in H.predecessors(n)) == b)
    for (u, v), var in x.items():
        # le premier arc (là où se trouve déjà le navire) ne peut pas être évité
        if u != "POS" and (not H.edges[u, v]["safe_W"] or not H.nodes[v].get("couloir_ok", True)):
            var.SetUb(0.0)
        if u == "POS" and not H.nodes[v].get("couloir_ok", True):
            var.SetUb(0.0)
    solver.Minimize(sum(var * (alpha * H.edges[e]["duree_h"] / T0 + (1 - alpha) * H.edges[e]["r_W"] / R0)
                        for e, var in x.items()))
    statut = STATUTS.get(solver.Solve(), "INCONNU")
    if statut != "OPTIMAL":
        return {"statut": statut}
    suivant = {u: v for (u, v), var in x.items() if var.solution_value() > 0.5}
    chemin = ["POS"]
    while chemin[-1] != "NYC":
        chemin.append(suivant[chemin[-1]])
    arcs = list(zip(chemin, chemin[1:]))
    return {"statut": statut, "noeuds": chemin[1:],
            "coords": [pos] + [(H.nodes[n]["lat"], H.nodes[n]["lon"]) for n in chemin[1:]],
            "T_restant": sum(H.edges[e]["duree_h"] for e in arcs),
            "arcs_interdits": sum(1 for *_, d in H.edges(data=True) if not d["safe_W"]),
            "fractionnaires": sum(1 for var in x.values() if 1e-6 < var.solution_value() < 1 - 1e-6),
            "lat_min": min(H.nodes[n]["lat"] for n in chemin[1:-1])}


def rejouer(G, alertes: list[dict], alpha: float = 0.9, mesaba: bool = False,
            r_int: float = R_INT_DEFAUT) -> dict:
    """Rejoue la journée. alertes : dicts avec nom, heure ('HH:MM'), contenu et la géométrie de la zone."""
    recues = sorted([a for a in alertes if mesaba or a["nom"] != "Mesaba"], key=lambda a: a["heure"])
    premier = list(G.successors("QUE"))                   # les nœuds du méridien 47°W
    etapes, plan, t_prev, pos = [], None, None, None
    for k, a in enumerate(recues):
        t = heure(a["heure"])
        if plan is None:
            pos = position_historique(G, t)
        else:
            pos, i = avancer(plan["coords"], V * (t - t_prev))
        if pos[1] > CORNER[1] + 1e-6:                    # encore à l'est de 47°W : tous les nœuds de 47°W
            suivants = premier
        else:                                            # sur la grille : on termine l'arc en cours
            suivants = [plan["noeuds"][i]]
        connues = recues[:k + 1]
        if k == 0:
            norm = normalisation(G, connues, r_int)         # fixée le matin, avec ce qui est connu à 09:00
        r = planifier(G, pos, suivants, connues, alpha, norm, r_int)
        r.update({"heure": a["heure"], "alerte": a["nom"], "contenu": a.get("contenu", ""), "pos": pos,
                  "nb_connues": len(connues)})
        if r["statut"] == "OPTIMAL":
            r["arrivee"] = t + r["T_restant"]
            r["change"] = plan is None or r["noeuds"] != plan["noeuds"][i:]   # route restante modifiée ?
            plan = r
        etapes.append(r)
        t_prev = t
    res = {"etapes": etapes, "mesaba": mesaba, "alpha": alpha}
    if plan is not None:
        pos_fin, _ = avancer(plan["coords"], V * (H_COLLISION - t_prev))
        toutes = [z for z in alertes]                    # les 5 zones signalées, pour mesurer après coup
        t0 = heure(recues[0]["heure"])                   # sans aucune alerte : route la plus rapide
        sans = planifier(G, position_historique(G, t0), premier, [], 1.0, normalisation(G, recues[:1], r_int), r_int)
        res["arrivee_sans_alerte"] = t0 + sans["T_restant"] if sans["statut"] == "OPTIMAL" else None
        res.update({"pos_23h40": pos_fin, "ecart_cqd_nm": _dist(pos_fin, CQD),
                    "marge_23h40_nm": min(float(np.min(_haversine(pos_fin[0], pos_fin[1], *_pts(z).T)))
                                          if z["geometrie"] != "boite" or not _dedans(pos_fin, z) else 0.0
                                          for z in toutes),
                    "arrivee_nyc": plan["arrivee"], "plan_final": plan})
    return res


def _pts(z):
    from src.whatif import zone_points
    return zone_points(z)


def _dedans(p, z) -> bool:
    la0, la1 = sorted((z["lat1"], z["lat2"]))
    lo0, lo1 = sorted((z["lon1"], z["lon2"]))
    return la0 <= p[0] <= la1 and lo0 <= p[1] <= lo1


def position_a(res: dict, h: float) -> tuple:
    """Position du navire du modèle à l'heure h (pour l'affichage)."""
    etapes = [e for e in res["etapes"] if e["statut"] == "OPTIMAL"]
    passees = [e for e in etapes if heure(e["heure"]) <= h]
    if not passees:
        return None
    e = passees[-1]
    return avancer(e["coords"], V * (h - heure(e["heure"])))[0]


def sillage(G, res: dict, h: float) -> list[tuple]:
    """Trajet réellement parcouru par le navire du modèle depuis 09:00 jusqu'à l'heure h."""
    etapes = [e for e in res["etapes"] if e["statut"] == "OPTIMAL" and heure(e["heure"]) <= h]
    pts = []
    for k, e in enumerate(etapes):
        fin = heure(etapes[k + 1]["heure"]) if k + 1 < len(etapes) else h
        d = V * (fin - heure(e["heure"]))
        acc, seg = [e["coords"][0]], e["coords"]
        for a, b in zip(seg, seg[1:]):
            L = _dist(a, b)
            if d <= L:
                acc.append(_slerp(a, b, d / L if L else 1))
                break
            acc.append(b)
            d -= L
        pts += acc
    return pts


if __name__ == "__main__":
    import time

    from src.load_data import load_warnings
    from src.model import prepare_network
    from src.whatif import zones_historiques

    G = prepare_network()
    al = load_warnings()
    zs = zones_historiques(al, list(al["navire"]))
    for z, (_, a) in zip(zs, al.iterrows()):
        z["heure"] = a["heure"]
    for mes in (False, True):
        t0 = time.time()
        r = rejouer(G, zs, 0.9, mesaba=mes)
        print(f"\n=== Mesaba compté : {mes}  ({time.time() - t0:.1f} s) ===")
        for e in r["etapes"]:
            print(f"{e['heure']} {e['alerte']:<24} pos {e['pos'][0]:.2f}N {e['pos'][1]:.2f}  {e['statut']}  "
                  f"arrivée {hhmm(e.get('arrivee', 0))}  lat min {e.get('lat_min')}  change {e.get('change')}  "
                  f"fract {e.get('fractionnaires')}")
        print(f"À 23 h 40 : {r['pos_23h40'][0]:.2f}N {r['pos_23h40'][1]:.2f}, à {r['ecart_cqd_nm']:.0f} milles "
              f"de la position CQD, marge aux zones {r['marge_23h40_nm']:.0f} milles")
        print("Position historique 09:00 :", tuple(round(c, 2) for c in position_historique(G, 9.0)))
