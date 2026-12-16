"""Étape 3.2 : règles d'unicité du graphe Neo4j.

Lancer : python -m src.graph_schema

Chaque type de nœud (label) a une propriété « id » unique.
IF NOT EXISTS : on peut relancer le script sans erreur.
"""
from src.neo4j_conn import run

# Les 11 types de nœuds du graphe (cahier des charges + Waypoint et HazardZone)
LABELS = [
    "Ship",              # le navire
    "Route",             # un itinéraire complet (prévu, réel, optimisé...)
    "Leg",               # un tronçon entre deux points
    "Port",              # Southampton, Cherbourg, Queenstown, New York
    "Waypoint",          # point de passage qui n'est pas un port (corner, collision)
    "Warning",           # alerte radio (message)
    "HazardZone",        # zone signalée par une alerte (point, segment, boîte)
    "Iceberg",           # iceberg observé (pas une alerte !)
    "WeatherZone",       # zone météo (sans données pour 1912 à ce stade)
    "Regulation",        # règlement de 1912 ou moderne
    "SafetyConstraint",  # contrainte du modèle PL (A_safe, couloir)
]


def create_schema() -> None:
    for label in LABELS:
        name = f"{label.lower()}_id_unique"
        run(f"CREATE CONSTRAINT {name} IF NOT EXISTS "
            f"FOR (n:{label}) REQUIRE n.id IS UNIQUE")


def show_schema() -> list[dict]:
    return run("SHOW CONSTRAINTS YIELD name, labelsOrTypes, properties "
               "RETURN name, labelsOrTypes[0] AS label, properties[0] AS propriete "
               "ORDER BY label")


if __name__ == "__main__":
    create_schema()
    rows = show_schema()
    for r in rows:
        print(f"  {r['label']:<17} -> {r['propriete']} unique   ({r['name']})")
    print(f"{len(rows)} règle(s) d'unicité dans la base (attendu : {len(LABELS)}).")
