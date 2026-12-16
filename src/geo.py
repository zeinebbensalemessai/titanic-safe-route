"""Outils géographiques : lecture des coordonnées et calcul des distances."""
import math
import re

from src.config import EARTH_RADIUS_NM

# Une coordonnée comme 41°51'N ou 41°43'57''W :
# degrés, minutes, secondes (facultatives), puis la lettre N, S, E ou W.
_DMS = re.compile(r"^\s*(\d{1,3})°(\d{1,2})'(?:(\d{1,2})'')?\s*([NSEW])\s*$")


def parse_dms(text: str) -> float:
    """Convertit '41°51'N' en degrés décimaux (41.85).

    Ouest (W) et Sud (S) deviennent négatifs : c'est la convention
    utilisée par toutes les cartes et bibliothèques (Folium, Plotly...).
    """
    m = _DMS.match(str(text))
    if not m:
        raise ValueError(f"Coordonnée illisible : {text!r}")
    deg, minutes, sec, hemi = m.groups()
    deg, minutes, sec = int(deg), int(minutes), int(sec or 0)
    if minutes >= 60 or sec >= 60:
        raise ValueError(f"Minutes ou secondes >= 60 : {text!r}")
    value = deg + minutes / 60 + sec / 3600
    if hemi in "NS" and value > 90:
        raise ValueError(f"Latitude > 90° : {text!r}")
    if hemi in "EW" and value > 180:
        raise ValueError(f"Longitude > 180° : {text!r}")
    return -value if hemi in "SW" else value


def haversine_nm(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Distance orthodromique (le plus court chemin sur la sphère) en milles marins."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_NM * math.asin(math.sqrt(a))
