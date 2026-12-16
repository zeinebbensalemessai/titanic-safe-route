"""Configuration centrale du projet Titanic Safe Route.

Toutes les constantes et tous les chemins sont ici, pour ne jamais
les recopier à plusieurs endroits du code.
"""
from pathlib import Path

# Dossier racine du projet (le dossier qui contient src/, data/, tests/)
ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"            # données saisies à la main, jamais modifiées par le code
PROCESSED = ROOT / "data" / "processed"  # données nettoyées, produites par le code

# Rayon moyen de la Terre en milles marins (1 mille marin = 1 852 m).
# Toutes les distances du projet sont en milles marins, les vitesses en nœuds
# (1 nœud = 1 mille marin par heure), donc durée (h) = distance / vitesse.
EARTH_RADIUS_NM = 3440.065

# Les 4 étiquettes de provenance, les mêmes que sur le poster.
PROVENANCE = {
    "H": "Historique 1912 (enquêtes, sources d'époque)",
    "I": "Institutionnel (NCAR, IIP, OMI, découverte de l'épave)",
    "M": "Hypothèse de modélisation",
    "S": "Simulation (scénario artificiel)",
}

# Zone géographique de l'étude : Atlantique Nord + Manche.
# Convention : latitudes Nord positives, longitudes Ouest NÉGATIVES.
LAT_MIN, LAT_MAX = 35.0, 56.0
LON_MIN, LON_MAX = -80.0, 0.0
