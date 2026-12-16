"""Phase 2 : validation des données et rapport.

Lancer depuis la racine du projet :
    python -m src.validate

Le script :
  1. charge les fichiers bruts ;
  2. vérifie coordonnées, unités, provenance et cohérence avec le poster ;
  3. écrit les données nettoyées dans data/processed/ ;
  4. affiche un rapport OK / ATTENTION / MANQUANT.
"""
from src.config import LAT_MAX, LAT_MIN, LON_MAX, LON_MIN, PROCESSED, PROVENANCE
from src.geo import haversine_nm
from src.load_data import (load_parameters, load_ports, load_poster_results,
                           load_route, load_ship, load_warnings)

report = []  # liste de (statut, message)


def check(ok: bool, msg: str, level_if_bad: str = "ERREUR") -> None:
    report.append(("OK" if ok else level_if_bad, msg))


def in_zone(lat, lon) -> bool:
    return LAT_MIN <= lat <= LAT_MAX and LON_MIN <= lon <= LON_MAX


def main() -> int:
    ports, warnings, route = load_ports(), load_warnings(), load_route()
    ship, params, poster = load_ship(), load_parameters(), load_poster_results()

    # --- 1. Coordonnées dans la zone d'étude, longitudes Ouest négatives
    for name, df, cols in [("ports", ports, [("lat", "lon")]),
                           ("route", route, [("lat", "lon")]),
                           ("alertes", warnings, [("lat1", "lon1"), ("lat2", "lon2")])]:
        for k, (la, lo) in enumerate(cols, start=1):
            sub = df.dropna(subset=[la, lo])
            bad = sub[~sub.apply(lambda r: in_zone(r[la], r[lo]), axis=1)]
            label = name if len(cols) == 1 else f"{name} (point {k})"
            check(bad.empty, f"{label} : {len(sub)} positions dans la zone d'étude, longitudes Ouest négatives")

    # --- 2. Provenance renseignée et valide partout
    for name, df, col in [("ports", ports, "prov_coord"), ("alertes", warnings, "provenance"),
                          ("route", route, "provenance"), ("navire", ship, "provenance"),
                          ("paramètres", params, "provenance")]:
        ok = df[col].isin(PROVENANCE.keys()).all()
        check(ok, f"{name} : chaque ligne a une étiquette de provenance H/I/M/S")

    # --- 3. Les alertes sont des alertes radio, pas des positions d'icebergs
    check((warnings["type_info"] == "alerte_radio").all(),
          "alertes : toutes typées 'alerte_radio' (zone signalée, pas position exacte d'iceberg)")

    # --- 4. Ordre chronologique des alertes
    check(list(warnings["heure"]) == sorted(warnings["heure"]), "alertes : ordre chronologique respecté")
    report.append(("ATTENTION", "alertes : référence horaire (heure du navire émetteur ou du Titanic) à vérifier dans les enquêtes"))

    # --- 5. Les alertes sont bien autour de la zone de collision
    col = route.set_index("point_id").loc["P2"]
    wreck = route.set_index("point_id").loc["P3"]
    for _, w in warnings.iterrows():
        d = haversine_nm(w.lat1, w.lon1, col.lat, col.lon)
        check(d < 120, f"alerte {w.warning_id} ({w.navire}) : {d:.0f} milles de la collision")

    # --- 6. Écart position CQD / épave
    gap = haversine_nm(col.lat, col.lon, wreck.lat, wreck.lon)
    check(10 <= gap <= 16, f"collision CQD -> épave : {gap:.1f} milles (attendu environ 13)")

    # --- 7. Distance de la route prévue vs durée du poster
    q, c, ny = (route.set_index("point_id").loc[k] for k in ("P0", "P1", "P4"))
    d_qc = haversine_nm(q.lat, q.lon, c.lat, c.lon)
    d_cn = haversine_nm(c.lat, c.lon, ny.lat, ny.lon)
    v = float(ship.set_index("parametre").loc["vitesse_modele", "valeur"])
    t_a = float(poster.set_index("scenario").loc["A", "T_h"])
    d_poster = t_a * v
    d_ortho = d_qc + d_cn
    ecart = 100 * (d_poster - d_ortho) / d_ortho
    report.append(("INFO", f"route prévue Queenstown -> corner -> New York (orthodromies) : {d_ortho:.0f} milles"))
    report.append(("INFO", f"distance impliquée par le poster : {t_a} h x {v:.0f} nœuds = {d_poster:.0f} milles"))
    check(abs(ecart) < 5, f"écart poster / orthodromie : {ecart:+.1f} %", "ATTENTION")

    # --- 8. Cohérence interne du tableau du poster
    pa = poster.set_index("scenario")
    for s in ("B1", "B2", "B3", "C1"):
        dT = pa.loc[s, "T_h"] - pa.loc["A", "T_h"]
        pct = 100 * dT / pa.loc["A", "T_h"]
        check(abs(dT - pa.loc[s, "dT_h"]) < 0.05 and abs(pct - pa.loc[s, "dT_pct"]) < 0.05,
              f"poster {s} : ΔT = {dT:.1f} h ({pct:.1f} %) cohérent avec le tableau")
    rmin, rmax = pa.loc[["B1", "B2", "B3"], "R"].min(), pa.loc[["B1", "B2", "B3"], "R"].max()
    report.append(("INFO", f"exposition divisée par {100/rmax:.1f} à {100/rmin:.1f} (le poster dit « 4 à 15 »)"))

    # --- 9. Ce qui manque pour reconstruire le modèle
    for _, p in params[params["statut"] != "connu (poster)"].iterrows():
        report.append(("MANQUANT", f"paramètre {p.parametre} : {p.note}"))
    report.append(("MANQUANT", "Southampton et Cherbourg : hors du réseau du poster (affichage seulement)"))
    report.append(("MANQUANT", "météo 1912 (vent, vagues, visibilité, courants) : aucune donnée chargée, aucune inventée"))

    # --- Export des données propres
    PROCESSED.mkdir(parents=True, exist_ok=True)
    ports.to_csv(PROCESSED / "ports.csv", index=False)
    warnings.to_csv(PROCESSED / "ice_warnings.csv", index=False)
    route.to_csv(PROCESSED / "historical_route.csv", index=False)
    ship.to_csv(PROCESSED / "ship.csv", index=False)

    # --- Rapport
    print("=" * 72)
    print("RAPPORT DE VALIDATION — PHASE 2")
    print("=" * 72)
    for status, msg in report:
        print(f"[{status:9}] {msg}")
    n_err = sum(1 for s, _ in report if s == "ERREUR")
    print("-" * 72)
    print(f"{n_err} erreur(s). Données propres écrites dans {PROCESSED}")
    return 1 if n_err else 0


if __name__ == "__main__":
    raise SystemExit(main())
