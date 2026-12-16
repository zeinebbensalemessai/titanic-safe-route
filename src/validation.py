"""Phase 4, étape 4.4 : validation complète du modèle face au poster.

Lancer : python -m src.validation

Produit :
  data/processed/scenarios.csv    les 5 scénarios (A, B1, B3, B2, C1) + valeurs du poster
  data/processed/sensibilite.csv  41 valeurs de alpha (beta = 1 - alpha), scénario B
"""
import pandas as pd

from src.config import PROCESSED
from src.load_data import load_poster_results
from src.model import prepare_network, references, solve
from src.network import route_A_path
from src.risk import arc_points, distance_to_zone, load_zones

SCENARIOS = [("B1", "Durée", 0.9, 0.1, "B"), ("B3", "Équilibre", 0.5, 0.5, "B"),
             ("B2", "Sécurité", 0.1, 0.9, "B"), ("C1", "Nouvelle alerte", 0.9, 0.1, "C")]


def marge_nm(G, chemin) -> float:
    """Distance minimale (milles) entre la route et les 5 zones signalées."""
    zones = list(load_zones().values())
    pts = [p for u, v in zip(chemin, chemin[1:]) for p in arc_points(G.nodes[u], G.nodes[v], 20)]
    return min(distance_to_zone(la, lo, z) for la, lo in pts for z in zones)


def tableau_scenarios(G) -> pd.DataFrame:
    poster = load_poster_results().set_index("scenario")
    A = route_A_path(G)
    T0, _ = references(G, "C")
    lignes = [{"scenario": "A", "nom": "Route prévue 1912", "alpha": None, "beta": None,
               "T_h": T0, "dT_h": 0.0, "dT_pct": 0.0, "R": 100.0, "marge_nm": marge_nm(G, A),
               "asafe_ok": False, "statut": "—", "chemin": " -> ".join(A)}]
    for sid, nom, a, b, sc in SCENARIOS:
        r = solve(G, a, b, sc)
        lignes.append({"scenario": sid, "nom": nom, "alpha": a, "beta": b, "T_h": r["T"],
                       "dT_h": r["dT"], "dT_pct": r["dT_pct"], "R": r["R"],
                       "marge_nm": marge_nm(G, r["chemin"]), "asafe_ok": True,
                       "statut": r["statut"], "chemin": " -> ".join(r["chemin"])})
    df = pd.DataFrame(lignes).set_index("scenario")
    for col in ("T_h", "R", "marge_nm"):          # mêmes noms de colonnes que poster_results.csv
        df[f"{col}_poster"] = poster[col]
    df["ecart_T_h"] = df["T_h"] - df["T_h_poster"]
    return df.reset_index()


def sensibilite(G, n: int = 41) -> pd.DataFrame:
    lignes = []
    for k in range(n):
        a = k / (n - 1)
        r = solve(G, a, 1 - a, "B")
        lignes.append({"alpha": round(a, 3), "beta": round(1 - a, 3), "T_h": r["T"], "R": r["R"],
                       "lat_min": r["lat_min"], "chemin": " -> ".join(r["chemin"])})
    return pd.DataFrame(lignes)


if __name__ == "__main__":
    pd.set_option("display.width", 160)
    G = prepare_network()

    sc = tableau_scenarios(G)
    PROCESSED.mkdir(parents=True, exist_ok=True)
    sc.to_csv(PROCESSED / "scenarios.csv", index=False)
    print("=== Scénarios : notre modèle face au poster ===")
    print(sc[["scenario", "nom", "T_h", "T_h_poster", "ecart_T_h", "R", "R_poster",
              "marge_nm", "marge_nm_poster", "asafe_ok"]].round(1).to_string(index=False))

    se = sensibilite(G)
    se.to_csv(PROCESSED / "sensibilite.csv", index=False)
    print("\n=== Sensibilité (scénario B, beta = 1 - alpha) ===")
    print(f"{se['chemin'].nunique()} routes différentes sur {len(se)} valeurs de alpha")
    print(se.drop_duplicates("chemin")[["alpha", "T_h", "R", "lat_min"]]
          .round({"alpha": 3, "T_h": 1, "R": 1, "lat_min": 1}).to_string(index=False))
    r09 = se[se.alpha == 0.9].iloc[0]
    r10 = se[se.alpha == 1.0].iloc[0]
    print(f"\nDe alpha = 0,9 à alpha = 1 : on gagne {r09.T_h - r10.T_h:.1f} h, "
          f"l'exposition passe de {r09.R:.0f} à {r10.R:.0f}  (poster : 5 h, de 26 à 69)")