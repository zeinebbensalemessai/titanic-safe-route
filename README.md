# Titanic Safe Route

**Knowledge Graph-Based Maritime Risk and Navigation Optimization**: un outil d'aide à la décision maritime
(projet de recherche opérationnelle, ESSAI, 2026/2027). Il est appliqué à la traversée du RMS Titanic
(Queenstown → New York, avril 1912) et à ses cinq alertes de glace.

**Tableau de bord en ligne :** https://titanic-safe-route-z4w8aedhfs69mbvs7qezap.streamlit.app/

> Simulation contrefactuelle : le projet illustre l'aide à la décision. Il n'affirme pas que l'optimisation
> aurait empêché le naufrage. Les routes calculées sont des résultats de modèle (S), pas des faits historiques.

## Le principe

```
Données 1912 (CSV sourcés) → Neo4j (graphe de connaissances + réseau) → OR-Tools (programme linéaire) → Streamlit
```

- **Graphe de connaissances (Neo4j)** : nœuds Ship, Port, Route, Leg, Warning, HazardZone, Iceberg, WeatherZone,
  Regulation, SafetyConstraint, et relations FOLLOWS, DEPARTS_FROM, ARRIVES_AT, CONTAINS, CONNECTS, EXPOSED_TO,
  REPORTS, CROSSES, SUBJECT_TO, APPLIES_TO.
- **Réseau de navigation** : 137 points (GridPoint, grille de 0,5° sur 9 méridiens de 47°W à 71°W, plus 2 ports)
  et 950 arcs (SEA_ARC), stockés dans Neo4j et relus par le solveur.
- **Modèle** : plus court chemin écrit comme un programme linéaire de flot,
  min Z = α·T/T0 + β·R/R0 (+ γ·C/C0 avec le choix de vitesse), sous les contraintes de flot, de sécurité
  (A_safe : arc interdit si ρS > 0,5) et de couloir saisonnier (47°W franchi au sud de 42°N).
  La matrice est totalement unimodulaire : le simplexe (GLOP) renvoie une solution entière, vérifiée par Dijkstra.

## Les sept modules du tableau de bord

| Module | Contenu |
|---|---|
| 1. Vue d'ensemble | indicateurs clés, carte, fiche navire, voyage, évolution depuis le poster |
| 2. Routes et météo | carte interactive filtrable (heure, type de risque), tronçons, disponibilité des données météo |
| 3. Graphe Neo4j | graphe, explorateur de tronçon, recherche, ports compatibles avec le navire, console Cypher en lecture seule |
| 4. Optimisation | pondérations α β γ, vitesse variable, modèle mathématique, simplexe et dualité |
| 5. Simulation what-if | ajout d'alerte, niveau de risque, rayon de sécurité, dérive des glaces, recalcul par le solveur |
| 7. Passerelle du 14 avril | la journée rejouée alerte après alerte : le PL est résolu à nouveau depuis la position du navire (horizon glissant) |
| 6. Performance et validation | comparaison des 6 routes, respect des contraintes, sensibilité, comparaison au poster |

## Provenance des données

Chaque valeur porte une étiquette : **H** historique 1912 · **I** institutionnel · **M** hypothèse de modélisation ·
**S** simulation. Les sources sont dans `docs/sources.md` et les hypothèses dans `docs/hypotheses.md`.

## Installation (Windows PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Crée un fichier `.env` à la racine du projet avec les informations de ta base Neo4j (locale ou Neo4j AuraDB Free) :

```
NEO4J_URI=neo4j://127.0.0.1:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=ton-mot-de-passe
NEO4J_DATABASE=neo4j
```

Pour Neo4j AuraDB, l'adresse commence par `neo4j+s://` (ou `neo4j+ssc://` si un antivirus bloque la connexion
sécurisée). Le fichier `.env` contient un mot de passe : il n'est jamais publié.

## Remplir la base Neo4j (une seule fois)

```powershell
python -m src.check_neo4j      # teste la connexion
python -m src.graph_schema     # contraintes d'unicité
python -m src.build_graph      # graphe de connaissances
python -m src.graph_network    # réseau : 137 points, 950 arcs
python -m src.routes_store     # routes calculées par le solveur
python -m src.validation       # tableau de validation (data/processed)
```

## Lancer le tableau de bord et les tests

```powershell
streamlit run app.py
python -m pytest -q            # 105 tests (18 demandent une base Neo4j joignable)
```

## Limites assumées

- Paramètres de risque (σS, σR, τ) non calibrés : leur effet est mesuré par l'analyse de sensibilité.
- Météo et confort des passagers modélisés mais non implémentés : aucune donnée météo fiable n'est chargée pour 1912
  (ERA5 commence en 1940 et n'est jamais utilisé comme observation de 1912).
- Une alerte radio signale une zone, pas la position exacte d'un iceberg.
- Consommation de charbon : loi cubique simplifiée (hypothèse M).
