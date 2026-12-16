"""Chargement des fichiers bruts et conversion des coordonnées.

Chaque fonction lit un CSV de data/raw/ et renvoie un DataFrame propre,
avec des colonnes lat/lon en degrés décimaux.
"""
import pandas as pd

from src.config import RAW
from src.geo import parse_dms


def _read(name: str) -> pd.DataFrame:
    # keep_default_na=False : une case vide reste une chaîne vide, pas un NaN
    return pd.read_csv(RAW / name, encoding="utf-8", keep_default_na=False)


def _add_latlon(df: pd.DataFrame, lat_col: str, lon_col: str, lat_out: str, lon_out: str) -> pd.DataFrame:
    df[lat_out] = df[lat_col].apply(lambda x: parse_dms(x) if x else None)
    df[lon_out] = df[lon_col].apply(lambda x: parse_dms(x) if x else None)
    return df


def load_ports() -> pd.DataFrame:
    return _add_latlon(_read("ports.csv"), "lat_dms", "lon_dms", "lat", "lon")


def load_warnings() -> pd.DataFrame:
    df = _read("ice_warnings.csv")
    df = _add_latlon(df, "lat1_dms", "lon1_dms", "lat1", "lon1")
    df = _add_latlon(df, "lat2_dms", "lon2_dms", "lat2", "lon2")
    return df


def load_route() -> pd.DataFrame:
    return _add_latlon(_read("historical_route.csv"), "lat_dms", "lon_dms", "lat", "lon")


def load_ship() -> pd.DataFrame:
    df = _read("ship.csv")
    df["valeur"] = pd.to_numeric(df["valeur"])
    return df


def load_parameters() -> pd.DataFrame:
    return _read("model_parameters.csv")


def load_poster_results() -> pd.DataFrame:
    return pd.read_csv(RAW / "poster_results.csv", encoding="utf-8")
