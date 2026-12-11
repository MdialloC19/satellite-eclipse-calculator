# Vérification de l'interpolation SP3 avec Orekit

## Question et périmètre

Nous comparons l'interpolation locale de Lagrange du benchmark Python avec **Orekit 11.3.3**, sur les mêmes positions SP3 temporairement retirées. Les cohortes IGS des **22–26 septembre 2003** (IGS00) et des **22–26 septembre 2025** (IGb20) sont traitées séparément, pour G14, G16 et G28. Cette expérience vérifie le calcul de l'interpolation, sans établir la précision absolue des orbites ou des horaires d'éclipse.

## Protocole

Chaque fichier SP3 contient 96 positions par jour, espacées de 900 s en temps GPS. Pour chaque PRN, les cinq journées sont jointes. On conserve une position sur deux ou sur quatre (pas de 30 ou 60 min) et on prédit les positions retirées avec 4 ou 8 points. Les cibles situées après le dernier point conservé sont exclues.

Pour éviter une fuite de la réponse, le test Java construit un objet SP3 **avec les seuls points conservés** avant d'appeler le propagateur SP3 d'Orekit. Il compare ensuite, au même instant GPS et dans le même repère :

1. la prédiction Python publiée et `TimeStampedPVCoordinates.interpolate` d'Orekit, avec exactement la même fenêtre de points et `CartesianDerivativesFilter.USE_P` ;
2. ce résultat Orekit et le propagateur SP3 natif, lui aussi alimenté uniquement par les points conservés ;
3. chacune des prédictions et la position SP3 retirée, qui sert ici de référence de reconstruction.

La première comparaison isole la formule d'interpolation. La deuxième contrôle notamment le choix de fenêtre effectué par le propagateur. Le test vérifie explicitement qu'aucune cible masquée ne figure dans sa fenêtre. Les positions sont comparées sans transformation entre IGS00 et IGb20. Les repères ITRF2000 et ITRF2020 sont respectivement fournis à Orekit pour lire les deux cohortes, puis chaque résultat est demandé dans son repère d'entrée.

## Résultats

| Cohorte | Pas conservé | Points | Cibles | Écart maximal Python–Orekit, même fenêtre | Médiane Orekit contre SP3 retiré | Maximum Orekit contre SP3 retiré |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2003 | 30 min | 4 | 717 | 0,872 µm | 3 616,922 m | 6 121,023 m |
| 2003 | 30 min | 8 | 717 | 0,837 µm | 3,471 m | 43,991 m |
| 2003 | 60 min | 4 | 1 071 | 0,871 µm | 42 940,461 m | 100 991,775 m |
| 2003 | 60 min | 8 | 1 071 | 0,814 µm | 591,913 m | 11 569,580 m |
| 2025 | 30 min | 4 | 717 | 0,871 µm | 3 558,046 m | 6 671,139 m |
| 2025 | 30 min | 8 | 717 | 0,803 µm | 3,405 m | 61,397 m |
| 2025 | 60 min | 4 | 1 071 | 0,868 µm | 41 839,097 m | 97 012,686 m |
| 2025 | 60 min | 8 | 1 071 | 0,845 µm | 586,772 m | 12 151,750 m |

Cela représente **7 152 comparaisons**. Pour ces mêmes points conservés, l'écart entre l'appel Orekit à fenêtre fixée et son propagateur SP3 natif est inférieur à la résolution de **10⁻⁹ m** du CSV produit. Les différences Python–Orekit sont limitées par les composantes `dx_m`, `dy_m`, `dz_m` du CSV Python, arrondies à **10⁻⁶ m** avant cette comparaison. Il serait donc injustifié d'interpréter le maximum de 0,872 µm comme une mesure de précision intrinsèque sous le micromètre.

Les deux implémentations utilisent le même modèle polynomial fondé uniquement sur les positions. Leur accord confirme la cohérence du code et du choix des points ; il n'est pas une validation indépendante de la trajectoire physique. Les erreurs de reconstruction de plusieurs mètres à plusieurs kilomètres restent visibles dans le tableau. La validation des instants d'entrée et de sortie d'éclipse demande encore une référence géométrique indépendante et un appariement d'événements.

## Reproduction

Depuis la racine du dépôt, avec Java 17 et les fixtures SP3 versionnées :

```bash
./mvnw -B -ntp -Dtest=Sp3InterpolationOrekitBenchmarkTest test
PYTHONDONTWRITEBYTECODE=1 python3 benchmarks/scripts/summarize_sp3_orekit_comparison.py --check
```

Le test produit `target/benchmark-sp3-orekit-comparison.csv`. Le script vérifie sa concordance avec les [7 152 lignes publiées](../benchmarks/results/sp3-orekit-interpolation-comparison.csv) et le [résumé par configuration](../benchmarks/results/sp3-orekit-interpolation-summary.json). Pour régénérer les deux artefacts publiés après une modification volontaire du benchmark, lancer le script sans `--check`.

Voir aussi le [protocole scientifique général](plan-validation-scientifique.md), les [résultats Python 2003](../benchmarks/results/sp3-interpolation-summary.json) et les [résultats Python 2025](../benchmarks/results/recent-sp3-interpolation-summary.json).
