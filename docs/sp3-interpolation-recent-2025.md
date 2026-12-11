# Benchmark SP3 récent : septembre 2025

## Question et données

Le même protocole de retrait de positions connu de la [note scientifique](sp3-interpolation-study.pdf) a été rejoué sur cinq jours plus récents : du **22 au 26 septembre 2025**, en temps GPS. Les sources sont les orbites **finales** de l'[International GNSS Service](https://igs.org/products/), échantillonnées toutes les 15 minutes. Elles sont au format SP3c et portent le repère **IGb20** dans leur en-tête. Le [manifeste](../benchmarks/manifests/recent-sp3-sources.json) enregistre leurs URL et les SHA-256 des fichiers compressés et décompressés ; les cinq fichiers compressés sont [conservés dans le dépôt](../benchmarks/fixtures/recent-2025/).

Les PRN **G14, G16 et G28** sont présents aux 96 époques de chacune des cinq journées : 15 séries satellite‑jour, soit 1 440 positions. Le choix reprend les mêmes dates de septembre et les mêmes *étiquettes* PRN qu'en 2003 pour faciliter la lecture des deux expériences. Une étiquette PRN ne prouve pas qu'il s'agit du même engin vingt-deux ans plus tard. Aucun TLE de 2025 ni aucune identité PRN–NORAD n'intervient dans ce test d'interpolation interne au SP3.

## Protocole et résultats

On conserve un point sur deux ou sur quatre (espacements de 30 et 60 minutes), puis on reconstruit les positions retirées par interpolation cartésienne locale de Lagrange à 4 ou 8 points. Les jours sont joints par PRN. Les cibles situées après le dernier point conservé sont exclues ; aucune extrapolation n'est comptée. Les mêmes cibles sont utilisées pour comparer les deux ordres à pas fixé.

| Pas conservé | Points | Positions testées | Moyenne (m) | Médiane (m) | RMSE (m) | P95 (m) | Maximum (m) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 30 min | 4 | 717 | 3 572,28 | 3 558,05 | 3 586,43 | 3 957,96 | 6 671,14 |
| 30 min | 8 | 717 | 3,834 | 3,405 | 5,440 | 4,996 | 61,397 |
| 60 min | 4 | 1 071 | 45 543,87 | 41 839,10 | 46 415,41 | 59 440,44 | 97 012,69 |
| 60 min | 8 | 1 071 | 782,13 | 586,77 | 1 306,32 | 1 054,72 | 12 151,75 |

**Lecture prudente.** Pour 30 minutes et 8 points, la médiane 2025 de 3,405 m est proche de la médiane 2003 de 3,471 m ; le P95 passe de 4,223 m à 4,996 m et le maximum de 43,991 m à 61,397 m. Le maximum 2025 est observé pour G16 le **26 septembre à 23:15 GPS**, près de la borne finale. Ces écarts portent sur des positions SP3 temporairement cachées, pas sur la position vraie du satellite. Les deux cohortes utilisent des repères différents (IGS00 et IGb20), et les observations voisines dans le temps sont corrélées. On ne peut pas en déduire une précision d'horaire d'éclipse.

Les [3 576 erreurs élémentaires](../benchmarks/results/recent-sp3-interpolation.csv), les [différences entre méthodes](../benchmarks/results/recent-sp3-interpolation-method-difference.csv), le [résumé par PRN et par jour](../benchmarks/results/recent-sp3-interpolation-summary.json) et la [figure des quatre configurations](../benchmarks/results/recent-sp3-interpolation.svg) permettent d'examiner les cas extrêmes.

La [vérification croisée avec Orekit](sp3-orekit-interpolation-comparison.md) recalcule aussi les positions masquées de cette cohorte, sans les fournir au propagateur SP3. Elle contrôle l'implémentation numérique mais ne change pas la portée physique des résultats ci-dessus.

![Erreur de reconstruction SP3 de la cohorte 2025](../benchmarks/results/recent-sp3-interpolation.svg)

## Reproduction

Depuis la racine du dépôt, avec Python 3 et les cinq fichiers versionnés :

```bash
PYTHONDONTWRITEBYTECODE=1 python3 benchmarks/scripts/validate_recent_sp3_interpolation.py --check
PYTHONDONTWRITEBYTECODE=1 python3 benchmarks/scripts/validate_sp3_interpolation.py --check
```

La première commande vérifie les empreintes, le format SP3c, le temps GPS, le repère IGb20, les 96 époques par jour, les positions présentes, puis recalcule et compare tous les artefacts 2025. La seconde vérifie que les résultats historiques de 2003 n'ont pas changé. Retirer `--check` de la première commande régénère uniquement les quatre artefacts `recent-sp3-interpolation*`.
