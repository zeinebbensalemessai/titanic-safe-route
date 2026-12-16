"""Phase 4, étape 4.3 : le programme linéaire du poster, résolu par OR-Tools (GLOP).

Lancer : python -m src.model

    min  Z = alpha * T/T0 + beta * R/R0
         T = somme t_ij x_ij        (durée, heures)
         R = somme r_ij x_ij        (exposition, milles « pondérés par le risque »)
    s.c. flux    : somme_j x_ij - somme_j x_ji = b_i   (b_QUE = 1, b_NYC = -1, sinon 0)
         sécurité: x_ij = 0 si (i, j) hors de A_safe
         couloir : x_ij = 0 si j est sur 47°W au nord de 42°N
         signe   : 0 <= x_ij <= 1   (PL continu : aucune variable entière)

T0 et R0 = durée et exposition de la route prévue de 1912 (route A).
"""
import networkx as nx
from ortools.linear_solver import pywraplp

from src.network import build_network, path_metrics, route_A_path
from src.risk import ALERTES_B, ALERTES_TOUTES, annotate_network

STATUTS = {pywraplp.Solver.OPTIMAL: "OPTIMAL", pywraplp.Solver.FEASIBLE: "FAISABLE",
           pywraplp.Solver.INFEASIBLE: "INFAISABLE", pywraplp.Solver.UNBOUNDED: "NON BORNÉ",
           pywraplp.Solver.ABNORMAL: "ANORMAL", pywraplp.Solver.NOT_SOLVED: "NON RÉSOLU"}


def prepare_network():
    """Réseau + risques des scénarios B (alertes < 14 h) et C (5 alertes)."""
    G = build_network()
    annotate_network(G, ALERTES_B, "B")
    annotate_network(G, ALERTES_TOUTES, "C")
    return G


def references(G, scenario: str) -> tuple[float, float]:
    """T0 et R0 : durée et exposition de la route A (normalisation du poster)."""
    A = route_A_path(G)
    T0 = path_metrics(G, A)["duree_h"]
    R0 = sum(G.edges[u, v][f"r_{scenario}"] for u, v in zip(A, A[1:]))
    return T0, R0


def solve(G, alpha: float, beta: float, scenario: str = "B") -> dict:
    """Résout le PL pour des pondérations (alpha, beta) et un scénario d'alertes ('B' ou 'C')."""
    T0, R0 = references(G, scenario)
    solver = pywraplp.Solver.CreateSolver("GLOP")

    # Variables : une par arc, continue entre 0 et 1
    x = {(u, v): solver.NumVar(0.0, 1.0, f"x[{u},{v}]") for u, v in G.edges}

    # Contraintes de flux (conservation)
    for n in G.nodes:
        b = 1 if n == "QUE" else (-1 if n == "NYC" else 0)
        solver.Add(sum(x[n, v] for v in G.successors(n)) -
                   sum(x[u, n] for u in G.predecessors(n)) == b, f"flux[{n}]")

    # Sécurité et couloir : arcs fixés à 0
    nb_securite = nb_couloir = 0
    for (u, v), var in x.items():
        if not G.edges[u, v][f"safe_{scenario}"]:
            var.SetUb(0.0); nb_securite += 1
        if not G.nodes[v].get("couloir_ok", True):
            var.SetUb(0.0); nb_couloir += 1

    # Objectif
    solver.Minimize(sum(var * (alpha * G.edges[e]["duree_h"] / T0 + beta * G.edges[e][f"r_{scenario}"] / R0)
                        for e, var in x.items()))
    statut = STATUTS.get(solver.Solve(), "INCONNU")

    res = {"alpha": alpha, "beta": beta, "scenario": scenario, "statut": statut,
           "nb_variables": solver.NumVariables(), "nb_contraintes": solver.NumConstraints(),
           "arcs_interdits_securite": nb_securite, "arcs_interdits_couloir": nb_couloir,
           "T0": T0, "R0": R0}
    if statut != "OPTIMAL":
        return res

    valeurs = {e: var.solution_value() for e, var in x.items()}
    choisis = {e for e, val in valeurs.items() if val > 0.5}
    fractionnaires = sum(1 for val in valeurs.values() if 1e-6 < val < 1 - 1e-6)

    # Reconstituer le chemin en suivant les arcs choisis depuis Queenstown
    suivant = dict(choisis)
    chemin = ["QUE"]
    while chemin[-1] != "NYC":
        chemin.append(suivant[chemin[-1]])

    T = sum(G.edges[e]["duree_h"] for e in choisis)
    R_eval = sum(G.edges[e]["r_C"] for e in choisis)          # évaluation avec les 5 alertes
    R0_eval = references(G, "C")[1]
    res.update({"objectif": solver.Objective().Value(), "chemin": chemin, "T": T,
                "dT": T - T0, "dT_pct": 100 * (T - T0) / T0,
                "R": 100 * R_eval / R0_eval,                  # route A = 100, comme le poster
                "fractionnaires": fractionnaires,
                "lat_min": min(G.nodes[n]["lat"] for n in chemin if n not in ("QUE", "NYC"))})
    return res


def dijkstra_check(G, alpha, beta, scenario="B") -> list[str]:
    """Même problème résolu par Dijkstra (NetworkX) : doit donner le même chemin."""
    T0, R0 = references(G, scenario)
    H = nx.DiGraph()
    for u, v, d in G.edges(data=True):
        if d[f"safe_{scenario}"] and G.nodes[v].get("couloir_ok", True):
            H.add_edge(u, v, w=alpha * d["duree_h"] / T0 + beta * d[f"r_{scenario}"] / R0)
    return nx.shortest_path(H, "QUE", "NYC", weight="w")


if __name__ == "__main__":
    G = prepare_network()
    T0, _ = references(G, "C")
    print(f"Route A : T0 = {T0:.1f} h, R = 100 (référence)\n")
    print(f"{'Scénario':<10}{'(a ; b)':<12}{'Statut':<10}{'T (h)':>7}{'dT':>15}{'R':>6}"
          f"{'lat min':>9}{'fract.':>8}{'Dijkstra':>10}")
    for nom, a, b, sc in [("B1 Durée", 0.9, 0.1, "B"), ("B3 Équil.", 0.5, 0.5, "B"),
                          ("B2 Sécur.", 0.1, 0.9, "B"), ("C1 Alerte", 0.9, 0.1, "C")]:
        r = solve(G, a, b, sc)
        same = "identique" if dijkstra_check(G, a, b, sc) == r["chemin"] else "DIFFÉRENT"
        print(f"{nom:<10}({a} ; {b})  {r['statut']:<10}{r['T']:>7.1f}"
              f"{r['dT']:>+7.1f} h ({r['dT_pct']:+.1f}%){r['R']:>5.0f}{r['lat_min']:>8.1f}N"
              f"{r['fractionnaires']:>7}{same:>11}")
    r = solve(G, 0.9, 0.1, "B")
    print(f"\nTaille du PL : {r['nb_variables']} variables, {r['nb_contraintes']} contraintes de flux, "
          f"{r['arcs_interdits_securite']} arcs interdits (sécurité, B), {r['arcs_interdits_couloir']} (couloir)")
    print("Chemin B1 :", " -> ".join(r["chemin"]))
    