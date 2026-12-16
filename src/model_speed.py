"""Extension du modèle : choix de la vitesse et consommation de charbon (Phase 4 bis).

Lancer : python -m src.model_speed

Chaque arc (i, j) du réseau est dupliqué en arcs parallèles (i, j, v), v dans VITESSES.
    t_ijv = d_ij / v                                  durée (h)
    c_ijv = C_REF * (v / V_REF)^3 * t_ijv             charbon (t)  [loi cubique, hypothèse M]
    min  Z = alpha*T/T0 + beta*R/R0 + gamma*C/C0
    s.c. flux (un seul arc entrant et sortant par nœud du chemin), A_safe, couloir, 0 <= x <= 1
Le problème reste un plus court chemin : la matrice reste totalement unimodulaire,
le simplexe (GLOP) renvoie donc une solution entière.

Limite assumée : le risque r_ij ne dépend PAS de la vitesse dans ce modèle.
"""
from ortools.linear_solver import pywraplp

from src.model import STATUTS
from src.network import route_A_path

VITESSES = (18.0, 20.0, 22.0)   # nœuds (hypothèse M)
V_REF = 22.0                    # vitesse de référence du modèle
C_REF = 30.0                    # t/h à 22 nœuds : milieu de 620–825 t/jour (hypothèse M)
CO2_PAR_TONNE = 2.44            # t CO2 / t de charbon bitumineux (GIEC 2006, facteurs par défaut ; M)


def charbon(d_nm: float, v: float) -> float:
    """Charbon brûlé (t) sur un arc de d milles parcouru à v nœuds."""
    return C_REF * (v / V_REF) ** 3 * d_nm / v


def references(G, scenario: str) -> dict:
    """T0, R0, C0 : route prévue de 1912 à 22 nœuds (normalisation)."""
    A = route_A_path(G)
    e = list(zip(A, A[1:]))
    return {"T0": sum(G.edges[a]["distance_nm"] for a in e) / V_REF,
            "R0": sum(G.edges[a][f"r_{scenario}"] for a in e),
            "R0_eval": sum(G.edges[a]["r_C"] for a in e),
            "C0": sum(charbon(G.edges[a]["distance_nm"], V_REF) for a in e)}


def solve_speed(G, alpha: float, beta: float, gamma: float, scenario: str = "B",
                vitesses=VITESSES) -> dict:
    ref = references(G, scenario)
    solver = pywraplp.Solver.CreateSolver("GLOP")

    x = {}
    for u, v, d in G.edges(data=True):
        for s in vitesses:
            x[u, v, s] = solver.NumVar(0.0, 1.0, f"x[{u},{v},{s:g}]")

    for n in G.nodes:
        b = 1 if n == "QUE" else (-1 if n == "NYC" else 0)
        solver.Add(sum(x[n, w, s] for w in G.successors(n) for s in vitesses) -
                   sum(x[w, n, s] for w in G.predecessors(n) for s in vitesses) == b, f"flux[{n}]")

    interdits = 0
    for (u, v, s), var in x.items():
        if not G.edges[u, v][f"safe_{scenario}"] or not G.nodes[v].get("couloir_ok", True):
            var.SetUb(0.0)
            interdits += 1

    def cout(u, v, s):
        d = G.edges[u, v]
        return (alpha * d["distance_nm"] / s / ref["T0"] + beta * d[f"r_{scenario}"] / ref["R0"]
                + gamma * charbon(d["distance_nm"], s) / ref["C0"])

    solver.Minimize(sum(var * cout(u, v, s) for (u, v, s), var in x.items()))
    statut = STATUTS.get(solver.Solve(), "INCONNU")
    res = {"statut": statut, "alpha": alpha, "beta": beta, "gamma": gamma, "scenario": scenario,
           "nb_variables": solver.NumVariables(), "nb_contraintes": solver.NumConstraints(),
           "arcs_interdits": interdits, **ref}
    if statut != "OPTIMAL":
        return res

    val = {k: var.solution_value() for k, var in x.items()}
    choisis = {(u, v): s for (u, v, s), xv in val.items() if xv > 0.5}
    suivant = {u: v for u, v in choisis}
    chemin = ["QUE"]
    while chemin[-1] != "NYC":
        chemin.append(suivant[chemin[-1]])

    arcs = []
    for u, v in zip(chemin, chemin[1:]):
        d, s = G.edges[u, v], choisis[u, v]
        arcs.append({"de": u, "vers": v, "vitesse": s, "distance_nm": d["distance_nm"],
                     "duree_h": d["distance_nm"] / s, "charbon_t": charbon(d["distance_nm"], s),
                     "risque": d["r_C"], "max_rho_S": d[f"max_rho_S_{scenario}"]})
    T = sum(a["duree_h"] for a in arcs)
    C = sum(a["charbon_t"] for a in arcs)
    R = 100 * sum(a["risque"] for a in arcs) / ref["R0_eval"]
    res.update({"chemin": chemin, "arcs": arcs, "objectif": solver.Objective().Value(),
                "T": T, "R": R, "C": C, "CO2": C * CO2_PAR_TONNE,
                "termes": {"durée": alpha * T / ref["T0"],
                           "risque": beta * sum(G.edges[a][f"r_{scenario}"] for a in zip(chemin, chemin[1:])) / ref["R0"],
                           "charbon": gamma * C / ref["C0"]},
                "fractionnaires": sum(1 for xv in val.values() if 1e-6 < xv < 1 - 1e-6),
                "lat_min": min(G.nodes[n]["lat"] for n in chemin[1:-1])})
    return res


if __name__ == "__main__":
    from src.model import prepare_network
    G = prepare_network()
    ref = references(G, "B")
    print(f"Route A à 22 nœuds : T0 = {ref['T0']:.1f} h, charbon C0 = {ref['C0']:.0f} t, "
          f"CO2 = {ref['C0'] * CO2_PAR_TONNE:.0f} t\n")
    print(f"{'(a ; b ; g)':<18}{'statut':<9}{'T (h)':>7}{'R':>6}{'C (t)':>8}{'CO2 (t)':>9}  vitesses   fract.")
    for a, b, g in [(0.9, 0.1, 0.0), (0.6, 0.1, 0.3), (0.4, 0.2, 0.4), (0.2, 0.2, 0.6)]:
        r = solve_speed(G, a, b, g, "B")
        vs = sorted({x["vitesse"] for x in r["arcs"]})
        print(f"({a} ; {b} ; {g})".ljust(18) + f"{r['statut']:<9}{r['T']:>7.1f}{r['R']:>6.0f}{r['C']:>8.0f}"
              f"{r['CO2']:>9.0f}  {'/'.join(f'{v:g}' for v in vs):<10} {r['fractionnaires']}")
    print(f"\nTaille : {r['nb_variables']} variables, {r['nb_contraintes']} contraintes, "
          f"{r['arcs_interdits']} variables interdites")
    