"""Connexion à Neo4j.

Le mot de passe n'est JAMAIS écrit dans le code : il est lu dans le fichier .env
(qui reste sur ton ordinateur et ne se partage pas).
"""
import os

from dotenv import load_dotenv
from neo4j import GraphDatabase

from src.config import ROOT

load_dotenv(ROOT / ".env")

NEO4J_URI = os.getenv("NEO4J_URI", "neo4j://127.0.0.1:7687")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD")
NEO4J_DATABASE = os.getenv("NEO4J_DATABASE", "neo4j")


def get_driver():
    """Crée le « driver » : l'objet Python qui parle à Neo4j."""
    if not NEO4J_PASSWORD:
        raise RuntimeError("NEO4J_PASSWORD manquant : copie .env.example en .env et remplis-le.")
    return GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))


def run(query: str, **params) -> list[dict]:
    """Exécute une requête Cypher et renvoie les lignes sous forme de dictionnaires."""
    with get_driver() as driver:
        records, _, _ = driver.execute_query(query, params, database_=NEO4J_DATABASE)
        return [r.data() for r in records]
