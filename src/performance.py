"""Module 6 : performance et validation des stratégies de routage.

Lancer : python -m src.performance

1. Comparaison : route prévue de 1912 (évaluée, pas optimisée) et 5 stratégies calculées par OR-Tools.
   Toutes sont évaluées de la même façon, face aux 5 alertes (scénario C), même celles calculées
   avec les seules alertes reçues avant 14 h (B1, B3, B2) : on compare ce que chaque route aurait
   rencontré.
2. Respect des contraintes : flux (chemin continu QUE -> NYC), A_safe (aucun arc avec rho_S > 0,5),
   couloir (47°W franchi au sud de 42°N).
3. Sensibilité : pondération alpha, rayon de sécurité, poids du charbon gamma.
"""
import pandas as pd

from src.model_speed import CO2_PAR_TONNE, V_REF, charbon, solve_speed
from src.network import route_A_path
from src.whatif import marge, simuler

# id, nom, alpha, beta, gamma, alertes connues au calcul, vitesses permises (nœuds)
STRATEGIES = [
    ("B1", "Priorité durée", 0.9, 0.1, 0.0, "B", (22.0,)),
    ("B3", "Équilibrée", 0.5, 0.5, 0.0, "B", (22.0,)),
    ("B2", "Priorité sécurité", 0.1, 0.9, 0.0, "B", (22.0,)),
    ("C1", "Après nouvelle alerte", 0.9, 0.1, 0.0, "C", (22.0,)),
    ("E1", "Économie de charbon", 0.4, 0.2, 0.4, "B", (18.0, 20.0, 22.0)),
]


def evaluer(G, chemin: list[str], vitesses: list[float] | None, zones: list[dict]) -> dict:
    """Indicateurs d'une route, toujours face aux 5 alertes (r_C, safe_C)."""
    arcs = list(zip(chemin, chemin[1:]))
    v = vitesses or [V_REF] * len(arcs)
    A = route_A_path(G)
    R0 = sum(G.edges[a]["r_C"] for a in zip(A, A[1:]))
    d = [G.edges[a]["distance_nm"] for a in arcs]
    T = sum(di / vi for di, vi in zip(d, v))
    C = sum(charbon(di, vi) for di, vi in zip(d, v))
    return {"T_h": T, "distance_nm": sum(d), "v_moy": sum(d) / T,
            "R": 100 * sum(G.edges[a]["r_C"] for a in arcs) / R0,
            "charbon_t": C, "CO2_t": C * CO2_PAR_TONNE,
            "marge_nm": marge(G, chemin, zones),
            "lat_min": min(G.nodes[n]["lat"] for n in chemin[1:-1]),
            "rho_max": max(G.edges[a]["max_rho_S_C"] for a in arcs),
            "arcs_non_surs": sum(not G.edges[a]["safe_C"] for a in arcs),
            "couloir_ok": all(G.nodes[n].get("couloir_ok", True) for n in chemin),
            "flux_ok": (chemin[0] == "QUE" and chemin[-1] == "NYC" and len(set(chemin)) == len(chemin)
                        and all(G.has_edge(*a) for a in arcs)),
            "chemin": " -> ".join(chemin)}


def comparer(G, zones: list[dict], poster: pd.DataFrame | None = None) -> pd.DataFrame:
    """Une ligne par stratégie : paramètres, statut du solveur, indicateurs, contraintes, poster."""
    A = route_A_path(G)
    lignes = [{"id": "A", "strategie": "Route prévue 1912", "alpha": None, "beta": None, "gamma": None,
               "alertes": "—", "statut": "évaluée", "fractionnaires": None,
               **evaluer(G, A, None, zones)}]
    for sid, nom, a, b, g, sc, vs in STRATEGIES:
        r = solve_speed(G, a, b, g, sc, vs)
        ligne = {"id": sid, "strategie": nom, "alpha": a, "beta": b, "gamma": g,
                 "alertes": "avant 14 h" if sc == "B" else "les 5", "statut": r["statut"]}
        if r["statut"] == "OPTIMAL":
            ligne.update(fractionnaires=r["fractionnaires"],
                         **evaluer(G, r["chemin"], [x["vitesse"] for x in r["arcs"]], zones))
        lignes.append(ligne)
    df = pd.DataFrame(lignes)
    df["contraintes_ok"] = df["flux_ok"] & (df["arcs_non_surs"] == 0) & df["couloir_ok"]
    df["dT_h"] = df["T_h"] - df.loc[df["id"] == "A", "T_h"].iloc[0]
    if poster is not None:
        p = poster.set_index("scenario")
        for col in ("T_h", "R", "marge_nm"):
            df[f"{col}_poster"] = df["id"].map(p[col])
    return df


def sensibilite_alpha(G, n: int = 41) -> pd.DataFrame:
    """beta = 1 - alpha, alertes d'avant 14 h, 22 nœuds (comme le poster)."""
    lignes = []
    for k in range(n):
        a = round(k / (n - 1), 3)
        r = solve_speed(G, a, round(1 - a, 3), 0.0, "B", (22.0,))
        lignes.append({"alpha": a, "T_h": r["T"], "R": r["R"], "lat_min": r["lat_min"],
                       "chemin": " -> ".join(r["chemin"])})
    df = pd.DataFrame(lignes)
    df["route_no"] = pd.factorize(df["chemin"])[0] + 1
    return df


def sensibilite_rayon(G, zones: list[dict], rayons=(30, 50, 70.6, 100, 125, 150, 175, 200, 225, 250)) -> pd.DataFrame:
    """Rayon de sécurité (contrainte dure), 5 alertes, alpha = 0,9."""
    lignes = []
    for r_int in rayons:
        s = simuler(G, zones, 0.9, r_int=float(r_int))
        lignes.append({"rayon_nm": float(r_int), "statut": s["statut"], "T_h": s.get("T"),
                       "R": s.get("R"), "arcs_fermes": s["arcs_interdits"], "lat_min": s.get("lat_min")})
    return pd.DataFrame(lignes)


def sensibilite_charbon(G, gammas=(0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9)) -> pd.DataFrame:
    """Poids du charbon gamma ; alpha et beta gardent le rapport 9:1 de B1 ; vitesses 18/20/22 nœuds."""
    lignes = []
    for g in gammas:
        a, b = round(0.9 * (1 - g), 3), round(0.1 * (1 - g), 3)
        r = solve_speed(G, a, b, g, "B", (18.0, 20.0, 22.0))
        lignes.append({"gamma": g, "alpha": a, "beta": b, "T_h": r["T"], "R": r["R"],
                       "charbon_t": r["C"], "CO2_t": r["CO2"],
                       "v_moy": sum(x["distance_nm"] for x in r["arcs"]) / r["T"]})
    return pd.DataFrame(lignes)


if __name__ == "__main__":
    import time

    from src.load_data import load_poster_results, load_warnings
    from src.model import prepare_network
    from src.whatif import zones_historiques

    pd.set_option("display.width", 180)
    G = prepare_network()
    al = load_warnings()
    Z = zones_historiques(al, list(al["navire"]))

    t0 = time.time()
    df = comparer(G, Z, load_poster_results())
    print(f"=== Comparaison des stratégies ({time.time() - t0:.1f} s) ===")
    print(df[["id", "strategie", "statut", "T_h", "T_h_poster", "distance_nm", "R", "charbon_t", "CO2_t",
              "marge_nm", "arcs_non_surs", "couloir_ok", "contraintes_ok"]].round(1).to_string(index=False))

    t0 = time.time()
    sa = sensibilite_alpha(G)
    print(f"\n=== Sensibilité alpha ({time.time() - t0:.1f} s) : {sa['route_no'].max()} routes différentes ===")
    t0 = time.time()
    sr = sensibilite_rayon(G, Z)
    print(f"\n=== Sensibilité rayon ({time.time() - t0:.1f} s) ===")
    print(sr.round(1).to_string(index=False))
    t0 = time.time()
    sc = sensibilite_charbon(G)
    print(f"\n=== Sensibilité charbon ({time.time() - t0:.1f} s) ===")
    print(sc.round(1).to_string(index=False))