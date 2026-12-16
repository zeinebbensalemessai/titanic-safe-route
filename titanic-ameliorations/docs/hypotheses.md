# Registre des hypothèses (provenance M)

| N° | Hypothèse | Valeur | Pourquoi | Statut |
|----|-----------|--------|----------|--------|
| M1 | Vitesse constante | 22 nœuds | Vitesse proche de celle du 14 avril (poster) | Repris du poster |
| M2 | Échelle du seuil dur σS | 60 milles | Poster | Non calibré |
| M3 | Échelle de la pénalité σR | 100 milles | Incertitude de dérive (poster) | Non calibré |
| M4 | Seuil de risque τ | 0,5 | Poster | Non calibré |
| M5 | Grille | 0,5°, 9 méridiens | Poster | Méridiens exacts **inconnus** |
| M6 | Coordonnées des ports | Centre-ville | Pas de position de mouillage documentée ici | Approximatif |
| M7 | Une alerte = une zone | Point, segment ou boîte | Le message donne une position ou un intervalle, pas un iceberg | À formaliser en Phase 4 |
| M8 | A priori « Grands Bancs en avril » | — | Cité sur le poster | **Forme inconnue** |

| M10 | Rayon de sécurité réglable (module 5) | σS = R / √(2 ln 2) ; R = 70,6 milles ⇔ σS = 60 | Ne change que la contrainte dure A_safe ; la pénalité garde σR = 100 (M3) | Scénario de simulation (S) |
| M11 | Niveau de risque d'une alerte (module 5) | facteur k ∈ {0,75 ; 1 ; 1,5 ; 2} sur σS et σR de cette alerte | Représente une alerte plus ou moins grave | Non calibré, illustratif |
| M12 | Dérive des glaces (module 5) | toutes les zones descendent de d milles vers le sud (d/60 degré) | Courant du Labrador orienté vers le sud ; direction et vitesse simplifiées | Non calibré, illustratif |
## Unités et conventions

- Distances : milles marins (1 mille = 1 852 m). Vitesses : nœuds. Durées : heures.
- Coordonnées : degrés décimaux, Nord positif, **Ouest négatif**.
- Durée d'un arc : t = d / v.

## Module 7 : la passerelle du 14 avril

| Code | Hypothèse | Valeur | Justification | Statut |
|---|---|---|---|---|
| M13 | Position du Titanic réel au cours du 14 avril | remontée depuis la collision (23 h 40, position CQD) à 22 nœuds, sur Queenstown → corner → CQD | aucune position horaire fiable ; la vitesse de 22 nœuds est celle du modèle | Estimation (M) |
| M14 | Normalisation T0, R0 au cours de la journée | fixée à la première décision (zones connues à 09:00) | α garde le même sens d'une décision à l'autre | Choix de modélisation |
| M15 | Heures des messages | telles que rapportées par les enquêtes | la référence horaire (navire émetteur ou Titanic) reste incertaine | À vérifier |
