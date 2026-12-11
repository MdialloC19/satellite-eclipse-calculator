# Interpolation entre les époques SP3 natives : contrôle 2025

## Question et données

Les orbites finales combinées IGS de la cohorte 2025 sont échantillonnées toutes les 15 minutes. Une recherche de frontière d'éclipse peut demander une position à 5 ou 10 minutes entre deux époques. Pour contrôler cette interpolation, nous utilisons les [orbites finales ESA à 5 minutes, semaine GPS 2385](https://navigation-office.esa.int/products/gnss-products/2385/) des 22–26 septembre 2025, pour G14, G16 et G28. Les cinq fichiers SP3d, leurs URL et leurs SHA-256 sont dans le [manifeste](../benchmarks/manifests/esa-2025-5min-sources.json). Les 289 époques quotidiennes comprennent celle de 00:00 du lendemain ; celle-ci est dédupliquée pour obtenir 1 440 époques par satellite sur les cinq jours.

Les produits ESA déclarent le repère IGS20 et les produits combinés IGS le repère IGb20, tous deux datés en temps GPS. [L'IGS indique des paramètres de transformation de datum nuls entre IGS20 et IGb20](https://lists.igs.org/pipermail/igsmail/2024/008539.html) ; cela n'annule pas les différences résiduelles entre produits. Aux 1 440 époques communes, l'écart de position IGS–ESA est de **0,0136 m en médiane**, **0,0280 m au P95** et **0,0486 m au maximum**. Ce contrôle permet d'interpréter la comparaison croisée ; il ne fait d'aucun produit une vérité physique.

## Protocole

Pour chaque satellite, nous conservons une position ESA sur 3, 6 ou 12, soit un pas de **15, 30 ou 60 minutes**. Les autres positions ESA à 5 et 10 minutes après chaque époque de la grille IGS de 15 minutes sont masquées pendant l'ajustement. Une interpolation cartésienne locale de Lagrange, à **4 ou 8 points**, les prédit. La distance 3D entre prédiction et position ESA masquée est l'**erreur de reconstruction ESA**. Chaque cible est strictement encadrée par les premières et dernières époques conservées : aucune extrapolation n'entre dans les chiffres.

En parallèle, les mêmes époques conservées du produit IGS sont interpolées aux mêmes cibles. La distance à la position ESA à 5 minutes est un **écart IGS–ESA hors grille**, qui cumule les différences de produit et l'interpolation. Il ne faut pas la présenter comme une erreur d'interpolation pure ni comme une erreur d'orbite absolue. ESA étant un centre d'analyse dont la solution contribue à la combinaison IGS, les deux produits ne sont pas statistiquement indépendants.

La formule, le choix des fenêtres et la définition du P95 (rang supérieur) sont les mêmes que dans la [note scientifique](sp3-interpolation-study.pdf). Le [script reproductible](../benchmarks/scripts/validate_interepoch_sp3_interpolation.py) publie les distances individuelles et le [résumé JSON](../benchmarks/results/sp3-interepoch-2025-summary.json).

## Résultats

| Pas conservé | Points | Cibles par méthode | Reconstruction ESA : médiane | P95 | Maximum | Écart IGS–ESA hors grille : médiane |
|---|---:|---:|---:|---:|---:|---:|
| 15 min | 4 | 2 874 | 196,832 m | 218,330 m | 448,694 m | 196,839 m |
| **15 min** | **8** | **2 874** | **0,012 m** | **0,018 m** | **0,301 m** | **0,019 m** |
| 30 min | 4 | 2 868 | 2 724,244 m | 3 383,093 m | 7 027,984 m | 2 724,251 m |
| 30 min | 8 | 2 868 | 2,352 m | 4,129 m | 74,178 m | 2,357 m |
| 60 min | 4 | 2 856 | 42 220,448 m | 57 357,774 m | 102 709,414 m | 42 220,458 m |
| 60 min | 8 | 2 856 | 541,552 m | 953,318 m | 12 444,241 m | 541,556 m |

**Lecture.** Dans cette cohorte, à 15 minutes et huit points, la reconstruction ESA est centimétrique pour la plupart des cibles, mais le maximum est **0,301 m** pour G16 le 26 septembre à 23:40 GPS, près de la dernière borne. La médiane de l'écart entre la prédiction IGS et la position ESA est **0,019 m** ; ce nombre ne peut pas isoler l'erreur de l'interpolateur IGS. À quatre points, la trajectoire dans le repère terrestre se reconstruit beaucoup moins bien, même avec un pas de 15 minutes. Espacer les points conservés à 30 ou 60 minutes dégrade nettement les résultats. Les effectifs diffèrent légèrement car la fin de la série n'est pas extrapolée.

Ces mesures ne couvrent que trois PRN GPS et cinq jours. Elles n'évaluent ni les autres constellations, ni la précision physique des orbites, ni les frontières ou durées d'éclipse. La gestion des premières et dernières fenêtres de données reste une décision distincte à formaliser.

## Reproduction

Depuis la racine du dépôt, avec les fichiers du manifeste présents dans `benchmarks/fixtures/esa-2025/` :

```bash
PYTHONDONTWRITEBYTECODE=1 python3 benchmarks/scripts/validate_interepoch_sp3_interpolation.py --check
```

Sans `--check`, le script régénère les [17 196 lignes hors grille](../benchmarks/results/sp3-interepoch-2025.csv), les [1 440 comparaisons aux époques communes](../benchmarks/results/sp3-interepoch-native-2025.csv) et le [résumé](../benchmarks/results/sp3-interepoch-2025-summary.json). Il vérifie les empreintes des fichiers, le pas temporel, les époques communes et les recouvrements entre jours. Les distances du CSV sont arrondies à 10⁻⁶ m ; les statistiques JSON sont calculées avant cet arrondi.
