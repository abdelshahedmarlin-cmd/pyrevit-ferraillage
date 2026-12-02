# pyRevit Ferraillage

Extension pyRevit pour automatiser le ferraillage répétitif dans Revit :
on ferraille **une semelle à la main**, puis un clic copie tout le ferraillage
sur **toutes les semelles identiques** et calcule la **nomenclature acier en kg**.

![24 semelles ferraillées](images/resultat_24_semelles.png)

## Les deux boutons

L'extension ajoute un onglet **Ferraillage** dans Revit.

### 1. Copier ferraillage (panneau Semelles)

1. Sélectionner la semelle de référence (déjà ferraillée).
2. Cliquer sur **Copier ferraillage**.

Le script :
- récupère tout le ferraillage de la semelle de référence : nappes, cadres et attentes du poteau ;
- trouve toutes les semelles **du même type** dans le modèle ;
- copie le ferraillage dans chacune et l'héberge au bon endroit :
  - nappes et cadres → dans la semelle ;
  - attentes → dans le poteau posé sur la semelle ;
- ignore les semelles déjà ferraillées (pas de doublons si on reclique) ;
- fait tout en **une seule opération** : un seul Ctrl+Z annule tout ;
- affiche un rapport : semelles ferraillées, ignorées (avec la raison), erreurs.

![Bouton Copier ferraillage](images/bouton_copier.png)

### 2. Nomenclature acier (panneau Quantités)

- Calcule le poids de chaque armature (π·d²/4 × longueur totale × 7 850 kg/m³)
  et l'écrit dans le paramètre **Poids acier (kg)**.
- Crée la nomenclature **Nomenclature acier (kg)** : nombre de barres,
  longueur totale et poids par diamètre, avec le total général.

![Nomenclature acier](images/nomenclature_acier.png)

> Revit 2026 ne calcule pas le poids des armatures. Le poids est donc
> calculé par le script : relancer le bouton après toute modification du ferraillage.

## Installation

1. Installer [pyRevit](https://github.com/pyrevitlabs/pyRevit).
2. Copier le dossier `Ferraillage.extension` dans :
   `%APPDATA%\pyRevit\Extensions\`
3. Dans Revit : onglet **pyRevit → Recharger**.

## Conditions et limites

- Testé sur **Revit 2026** avec **pyRevit 7**.
- Les semelles cibles doivent être du **même type** et avoir la **même orientation**
  que la semelle de référence.
- Pour copier les attentes, chaque semelle doit porter un poteau centré de la même façon.
- Les semelles qui ne respectent pas ces conditions sont ignorées et listées dans le rapport.

## Contexte

Projet d'entraînement réalisé en apprenant le ferraillage sous Revit.
Les valeurs de ferraillage (diamètres, espacements, enrobages) sont **pédagogiques**
et ne proviennent pas d'une note de calcul.

Scripts développés avec l'aide de l'IA (Claude), puis testés, débogués et validés
dans Revit sur une maquette de 24 semelles isolées.

## Auteur

**Marlin Abdelshahed** — BIM Modeleur
