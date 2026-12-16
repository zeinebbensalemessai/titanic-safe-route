"""Dualité du plus court chemin : lecture des informations duales du simplexe (GLOP).

Lancer : python -m src.duality

Primal (P) : min  sum c_ij x_ij
             s.c. sum_j x_ij - sum_j x_ji = b_i     (variable duale y_i, libre)
                  0 <= x_ij <= u_ij                 (u_ij = 1 si l'arc est admissible, 0 s'il est interdit)
Dual   (D) : max  sum_i b_i y_i - sum_ij u_ij w_ij
             s.c. y_i - y_j - w_ij <= c_ij ,  w_ij >= 0

Coût réduit (donné par GLOP) : d_ij = c_ij - (y_i - y_j).
Écarts complémentaires : x_ij = 0 => d_ij >= 0 ; 0 < x_ij < 1 => d_ij = 0 ; x_ij = 1 => d_ij <= 0 (w_ij = -d_ij).
Arc interdit (u_ij = 0) avec d_ij < 0 : taux marginal (sensibilité locale) ; comme le dual est dégénéré,
rouvrir un seul arc ne change rien. Le prix d'une contrainte se mesure donc globalement : on la lève
entièrement et on relance le simplexe.
Potentiels : pi_i = y_QUE - y_i (pi_QUE = 0). Le dual peut être dégénéré (plusieurs jeux de y optimaux).
"""
from ortools.linear_solver import pywraplp

from src.model import references


def _resoudre(G, cout: dict, admis: set) -> tuple[float, list]:
    """Valeur optimale et chemin du PL pour un ensemble d'arcs admissibles donné."""
    s = pywraplp.Solver.CreateSolver("GLOP")
    x = {e: s.NumVar(0.0, 1.0 if e in admis else 0.0, "") for e in G.edges}
    for n in G.nodes:
        b = 1 if n == "QUE" else (-1 if n == "NYC" else 0)
        s.Add(sum(x[n, w] for w in G.successors(n)) - sum(x[w, n] for w in G.predecessors(n)) == b)
    s.Minimize(sum(cout[e] * x[e] for e in G.edges))
    s.Solve()
    suivant = {u: v for (u, v), var in x.items() if var.solution_value() > 0.5}
    chemin = ["QUE"]
    while chemin[-1] != "NYC":
        chemin.append(suivant[chemin[-1]])
    return s.Objective().Value(), chemin


def solve_with_duals(G, alpha: float, beta: float, scenario: str = "B") -> dict:
    T0, R0 = references(G, scenario)
    cout = {(u, v): alpha * d["duree_h"] / T0 + beta * d[f"r_{scenario}"] / R0 for u, v, d in G.edges(data=True)}
    admis = {e for e in G.edges if G.edges[e][f"safe_{scenario}"] and G.nodes[e[1]].get("couloir_ok", True)}

    solver = pywraplp.Solver.CreateSolver("GLOP")
    x = {e: solver.NumVar(0.0, 1.0 if e in admis else 0.0, f"x[{e[0]},{e[1]}]") for e in G.edges}
    flux = {}
    for n in G.nodes:
        b = 1 if n == "QUE" else (-1 if n == "NYC" else 0)
        flux[n] = solver.Add(sum(x[n, w] for w in G.successors(n)) - sum(x[w, n] for w in G.predecessors(n)) == b)
    solver.Minimize(sum(cout[e] * x[e] for e in G.edges))
    solver.Solve()

    y = {n: c.dual_value() for n, c in flux.items()}
    d = {e: x[e].reduced_cost() for e in G.edges}
    xv = {e: x[e].solution_value() for e in G.edges}
    w = {e: max(0.0, -d[e]) for e in admis}                       # duales des bornes x <= 1
    primal = solver.Objective().Value()
    dual = (y["QUE"] - y["NYC"]) - sum(w.values())                # sum b_i y_i - sum u_ij w_ij

    # écarts complémentaires sur les arcs admissibles
    viol = 0.0
    for e in admis:
        if xv[e] < 1e-9:
            viol = max(viol, -d[e])
        elif xv[e] > 1 - 1e-9:
            viol = max(viol, d[e])
        else:
            viol = max(viol, abs(d[e]))

    choisis = [e for e in G.edges if xv[e] > 0.5]
    suivant = dict(choisis)
    chemin = ["QUE"]
    while chemin[-1] != "NYC":
        chemin.append(suivant[chemin[-1]])

    # prix des contraintes (sensibilité globale) : on lève une contrainte entière et on relance le simplexe
    _, R0_eval = references(G, "C")
    sans_couloir = {e for e in G.edges if G.edges[e][f"safe_{scenario}"]}
    sans_asafe = {e for e in G.edges if G.nodes[e[1]].get("couloir_ok", True)}
    prix = []
    for nom, ens in [("Toutes les contraintes (modèle)", admis), ("Sans le couloir saisonnier", sans_couloir),
                     ("Sans A_safe (alertes ignorées)", sans_asafe), ("Sans aucune contrainte", set(G.edges))]:
        z, ch = _resoudre(G, cout, ens)
        ar = list(zip(ch, ch[1:]))
        prix.append({"cas": nom, "Z": z, "T_h": sum(G.edges[e]["duree_h"] for e in ar),
                     "R": 100 * sum(G.edges[e]["r_C"] for e in ar) / R0_eval})
    nb_actifs = sum(1 for e in G.edges if e not in admis and d[e] < -1e-9)

    return {"primal": primal, "dual": dual, "ecart": abs(primal - dual), "iterations": solver.iterations(),
            "chemin": chemin, "ecarts_complementaires_max": viol, "prix_contraintes": prix, "nb_arcs_interdits_actifs": nb_actifs,
            "potentiels": [{"point": n, "potentiel": y["QUE"] - y[n]} for n in chemin],
            "somme_by": y["QUE"] - y["NYC"], "somme_w": sum(w.values()), "nb_admis": len(admis)}


if __name__ == "__main__":
    from src.model import prepare_network
    G = prepare_network()
    for a, b in [(0.9, 0.1), (0.5, 0.5)]:
        r = solve_with_duals(G, a, b, "B")
        print(f"=== alpha = {a}, beta = {b} : {r['iterations']} itérations du simplexe ===")
        print(f"Primal = {r['primal']:.6f} | Dual = {r['somme_by']:.6f} - {r['somme_w']:.6f} = {r['dual']:.6f}"
              f"  -> écart {r['ecart']:.1e}")
        print(f"Écarts complémentaires : violation max {r['ecarts_complementaires_max']:.1e}")
        print(f"{r['nb_arcs_interdits_actifs']} arcs interdits ont un coût réduit < 0 (taux local, dual dégénéré)")
        print("Prix des contraintes (on lève la contrainte et on relance) :")
        for p in r["prix_contraintes"]:
            print(f"  {p['cas']:<34} Z = {p['Z']:.4f}  T = {p['T_h']:.1f} h  R = {p['R']:.0f}")
        print()