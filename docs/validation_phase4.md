# Validation du modèle (Phase 4)

Modèle de plus court chemin sous contraintes de sécurité, reconstruit à partir du poster
et résolu par OR-Tools (GLOP). Résultats **préliminaires de simulation** sur un réseau
de démonstration : ce ne sont pas des résultats historiques validés.

## 1. Ce qui est reproduit

| Scénario | T poster (h) | T modèle (h) | Écart | Marge poster (milles) | Marge modèle |
|---|---|---|---|---|---|
| A Route prévue | 131,3 | 131,5 | +0,2 | 0 | 0 |
| B1 Durée | 140,6 | 140,9 | +0,3 | 215 | 220 |
| B3 Équilibre | 144,1 | 145,0 | +0,9 | 265 | 308 |
| B2 Sécurité | 147,3 | 146,2 | −1,1 | 265 | 325 |
| C1 Nouvelle alerte | 142,2 | 140,9 | −1,3 | 242 | 220 |

- Durées : écart ≤ 1,3 h sur tous les scénarios.
- La route A traverse une zone signalée et viole A_safe.
- Intégralité : 0 solution fractionnaire ; même chemin que Dijkstra dans tous les cas.
- Sensibilité (41 valeurs de α) : coude net vers α ≈ 0,9. De α = 0,9 à 1, on gagne
  5,8 h mais l'exposition passe de 19 à 101 (poster : 5 h, de 26 à 69).

## 2. Écarts et explications

| Écart | Cause | Statut |
|---|---|---|
| 950 arcs au lieu de 1 191 | Règle de création des arcs non donnée sur le poster (M9) | Documenté |
| R plus faible (B1 : 19 au lieu de 26) | A priori « Grands Bancs » non inclus, forme inconnue (M8) | Documenté |
| C1 identique à B1 | B1 passe déjà à 37,5°N : les alertes du soir ne la touchent pas dans ce réseau | Documenté |
| B3 et B2 à 36°N | Bord inférieur de la grille (15 latitudes, 36–43°N) : solution limitée par la grille | À signaler |
| α = 0 : 154,4 h | Sans poids sur la durée, plusieurs routes ont un risque quasi nul ; le solveur en choisit une longue | Cas limite, non retenu |

Aucun paramètre n'a été ajusté pour retrouver les chiffres du poster.

## 3. Fichiers produits

- `data/processed/scenarios.csv` : tableau des 5 scénarios, valeurs du modèle et du poster.
- `data/processed/sensibilite.csv` : 41 valeurs de α, durée, exposition, chemin.