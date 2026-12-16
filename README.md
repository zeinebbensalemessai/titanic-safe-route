# Titanic Safe Route — Phase 2 : données

Système d'aide à la décision maritime (projet de recherche opérationnelle, ESSAI).

## Contenu

```
data/raw/         données saisies à la main (ne jamais les modifier par code)
  ports.csv               4 ports : Southampton, Cherbourg, Queenstown, New York
  ice_warnings.csv        5 alertes radio du 14 avril 1912
  historical_route.csv    corner, position CQD, épave, destination
  ship.csv                fiche technique du Titanic
  model_parameters.csv    paramètres du modèle du poster (connus / manquants)
  poster_results.csv      résultats du poster, à reproduire en Phase 4
data/processed/   données nettoyées (créées par le script)
src/              code Python
tests/            tests automatiques
docs/             sources et hypothèses
```

## Installation sous Windows PowerShell

```powershell
cd titanic-safe-route
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Si PowerShell refuse d'activer l'environnement :

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

## Lancer la validation et les tests

```powershell
python -m src.validate
python -m pytest -v
```

Résultat attendu : `0 erreur(s)` puis `13 passed`.
