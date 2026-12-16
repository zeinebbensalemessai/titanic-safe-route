"""Étape 3.1 : vérifier que Python arrive à parler à Neo4j.

Lancer : python -m src.check_neo4j
"""
from src.neo4j_conn import NEO4J_DATABASE, NEO4J_URI, get_driver, run


def main() -> int:
    print(f"Connexion à {NEO4J_URI} (base « {NEO4J_DATABASE} »)...")
    try:
        with get_driver() as driver:
            driver.verify_connectivity()
    except Exception as e:  # message clair pour une débutante
        print(f"ÉCHEC : {e}")
        print("Vérifie : la base est démarrée (Start / Running), le mot de passe du .env, l'adresse.")
        return 1

    version = run("CALL dbms.components() YIELD name, versions RETURN name, versions[0] AS version")[0]
    nb = run("MATCH (n) RETURN count(n) AS nb")[0]["nb"]
    print(f"OK : {version['name']} {version['version']}")
    print(f"Nœuds actuellement dans la base : {nb}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
