# Benchmarks et validation scientifique

Lancer les commandes depuis la racine du dépôt. Les répertoires ont des rôles distincts :

| Répertoire | Contenu |
| --- | --- |
| `fixtures/` | TLE et orbites SP3 figés utilisés comme entrées. |
| `manifests/` | Provenance, versions et empreintes des données et logiciels de référence. |
| `scripts/` | Préparation, comparaison, calcul des résumés et vérification. |
| `results/` | CSV, JSON et figures publiés, conservés dans Git. |
| `figures/` | Schémas explicatifs indépendants des résultats. |
| `target/` à la racine | Sorties temporaires des tests Java et fichiers SPICE générés. |

## Scripts

| Script | Rôle et sortie principale |
| --- | --- |
| `scripts/select_orbit_cohort.py` | Sélectionner les TLE historiques vérifiés dans `fixtures/orbit-cohort-tles.tsv` à partir des archives indiquées dans le manifeste de cohorte. |
| `scripts/generate_sgp4_reference.py` | Produire `results/sgp4-teme-reference.csv` avec `sgp4==2.27`. |
| `scripts/summarize_sgp4_comparison.py` | Résumer les 75 écarts Orekit–Vallado et créer la figure correspondante. |
| `scripts/plot_orbit_pilot.py` | Résumer et tracer la comparaison TLE–IGS du pilote G14. |
| `scripts/summarize_orbit_cohort.py` | Résumer les 1 440 écarts TLE–IGS de la cohorte. |
| `scripts/compare_spice_shadow.py` | Comparer les contacts d'ombre du pilote G16 avec CSPICE, à trajectoire Orekit identique. |
| `scripts/validate_sp3_interpolation.py` | Mesurer la reconstruction des points IGS de 2003 retirés. |
| `scripts/validate_recent_sp3_interpolation.py` | Rejouer le même protocole sur les produits IGS de 2025. |
| `scripts/validate_interepoch_sp3_interpolation.py` | Contrôler la reconstruction hors grille sur les produits ESA à cinq minutes. |
| `scripts/test_sp3_interpolation.py` | Tester l'interpolateur et l'audit des fichiers SP3. |
| `scripts/summarize_sp3_orekit_comparison.py` | Vérifier les sorties du test Java contre l'interpolation Python. |
| `scripts/check_benchmark_artifacts.py` | Vérifier les résultats publiés contre les CSV frais des tests Maven et les empreintes des entrées. |

Les tests Java qui produisent les CSV temporaires se trouvent dans `src/test/java/com/satellite/eclipse/benchmark/`. Les commandes de reproduction et les limites de chaque comparaison sont dans le [plan de validation](../docs/plan-validation-scientifique.md) et le [rapport SPICE](../docs/spice-shadow-pilot.md). Le pilote SPICE compare la géométrie à trajectoire commune ; il ne valide pas la précision de l'orbite TLE ni les heures d'éclipse observées.

Le [contrôle manuel de l'ombre sphérique](../docs/analytic-shadow-geometry.md) donne les formules et valeurs fixes comparées par `AnalyticShadowGeometryTest` au détecteur Orekit. Il vérifie la géométrie instantanée indépendamment du pilote G16.
