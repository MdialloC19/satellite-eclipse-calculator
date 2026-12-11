# Intercomparaison Orekit–CSPICE pour l'ombre totale : essai G16

**État au 10 décembre 2026 : intercomparaison numérique réussie sur un seul satellite et deux jours.** Le logiciel CSPICE N0067 a été exécuté par son interface Python SpiceyPy. Il n'y a pas eu de comparaison à une observation d'éclipse ni à une orbite indépendante : la trajectoire soumise à CSPICE a été calculée par Orekit. Les données détaillées et les huit frontières appariées sont dans le [résultat JSON](../benchmarks/results/spice-shadow-pilot-G16-2003-09-22-to-24.json). La cohorte multi-satellites et la précision d'une trajectoire TLE face à IGS relèvent des phases suivantes.

Le [protocole](spice-shadow-protocol.md) est conservé dans un commit distinct de l'implémentation et des mesures.

## Objectif et utilité de chaque action

**Objectif de ce travail : diagnostiquer un éventuel défaut du calcul géométrique de l'ombre totale dans le service, puis le corriger seulement si un écart reproductible en révèle un.** Comparer deux recherches de contacts sur la même trajectoire évite de confondre un défaut géométrique avec une erreur de prévision du TLE. Le pilote actuel ne révèle pas de défaut géométrique à corriger. Il ne valide pas à lui seul tous les choix physiques communs aux deux calculs.

| Élément ou action | Utilité pour ce diagnostic |
| --- | --- |
| [`EclipseCalculatorService` : propagateur TLE, Soleil et ellipsoïde Terre](../src/main/java/com/satellite/eclipse/service/EclipseCalculatorService.java) | Définir les positions et la forme des corps utilisées par l'application. Ces entrées sont reproduites côté CSPICE pour isoler la recherche géométrique. |
| `EclipseDetector` et son gestionnaire d'événements dans ce service | Détecter entrée et sortie de l'ombre ; gérer une éclipse déjà commencée ou encore active aux bornes de la requête. La conversion en `Instant` réduit les horaires retournés à la milliseconde. |
| `stepInSeconds` du service | Régler un rappel périodique du propagateur. Dans ce code, le rappel est vide : ce paramètre ne règle pas la précision de la recherche d'événements d'`EclipseDetector`. |
| [`scanFixedCohortForFullEclipses`](../src/test/java/com/satellite/eclipse/benchmark/SpiceReferenceExportTest.java) | Choisir un cas qui contient réellement de l'ombre totale. Ce balayage grossier ne sert pas de référence temporelle. |
| `exportHistoricalGeometryInputs` dans le même test | Exporter les **mêmes** états satellite/Soleil et orientations terrestres utilisés pour la comparaison ; exporter séparément contacts bruts Orekit et sorties du service. Cela permet d'attribuer un écart au détecteur ou à la mise en forme des résultats. |
| [Manifeste des noyaux](../benchmarks/manifests/spice-kernels-2003.json) et `load_kernels` | Figer logiciel, données temporelles, orientation terrestre et éphémérides ; rejeter une entrée modifiée. Le noyau DE440s sert au test secondaire du Soleil. |
| `read_states` et `write_spk` du [comparateur CSPICE](../benchmarks/scripts/compare_spice_shadow.py) | Convertir les états Orekit en temps SPICE et en SPK. Le SPK transporte ici la trajectoire Orekit : il n'est pas une orbite indépendante. |
| `position_error` | Vérifier que l'interpolation du SPK ne déplace pas les positions entre les états exportés. |
| `earth_orientation_error` et `solar_ephemeris_difference` | Quantifier séparément les différences de repère terrestre et de source solaire, qui peuvent déplacer une frontière d'ombre. |
| `search_events` avec `GFOCLT FULL` | Faire chercher par CSPICE les contacts d'ombre totale à partir de la Terre, du Soleil et du satellite. C'est l'autre calcul géométrique comparé à Orekit. |
| Pas SPK 60/30/15 s et pas de recherche 60/30/15/7,5 s | Distinguer une erreur d'interpolation de trajectoire d'une erreur de résolution de recherche d'événements. |
| `physical_contacts`, `pair_differences` et `check_subwindows` | Apparier les contacts, exclure les limites artificielles de fenêtre et tester les cas sans éclipse, multiples ou tronqués. |
| [Résultat JSON](../benchmarks/results/spice-shadow-pilot-G16-2003-09-22-to-24.json) | Conserver les horaires, écarts, contrôles et empreintes afin que la conclusion soit vérifiable. |

**Règle de correction :** si un cas échoue, vérifier dans l'ordre l'identité du satellite et les instants, les unités et repères, la forme/rayon des corps, l'interpolation SPK, le pas de recherche, puis la gestion des frontières dans le service. Modifier le code de production seulement après avoir isolé la cause, et refaire le même test avant/après. La comparaison avec une orbite IGS SP3 relève d'une question distincte : l'effet de l'erreur orbitale du TLE sur les horaires.

**Travail géométrique restant :** ajouter quelques configurations simples dont la frontière d'ombre peut être calculée analytiquement, afin de contrôler les hypothèses que les deux logiciels partagent ; tester d'autres géométries d'éclipse, notamment des passages proches de la limite ; puis harmoniser les repères terrestres ou borner l'effet du désaccord mesuré. Une comparaison SP3 n'est pas nécessaire pour décider si le détecteur géométrique fonctionne sur une trajectoire donnée.

## Protocole

Le TLE du satellite GPS G16, NORAD 27663, du 22 septembre 2003 provient de la [cohorte figée](../benchmarks/fixtures/orbit-cohort-tles.tsv). La fenêtre est du 22 septembre 2003 à 00:00 UTC au 24 septembre 2003 à 00:00 UTC. Le [test Java](../src/test/java/com/satellite/eclipse/benchmark/SpiceReferenceExportTest.java) exporte 34 561 états du satellite et du Soleil calculés par Orekit en GCRF, à 5 s d'intervalle. Il exporte aussi les événements bruts du détecteur Orekit et les périodes réellement retournées par `EclipseCalculatorService` à la milliseconde.

Le [script Python](../benchmarks/scripts/compare_spice_shadow.py) construit des SPK de type 9, degré 7, avec les mêmes états échantillonnés à 60, 30 et 15 s. Pour chaque SPK, SPICE cherche les occultations `GFOCLT FULL` : Terre devant Soleil, observateur = satellite, correction de lumière = `NONE`, Terre ellipsoïdale WGS84, rayon solaire de 695 500 km. Le Soleil et l'orbite sont donc **les entrées Orekit communes aux deux moteurs** ; l'opération indépendante testée est la recherche géométrique des frontières d'ombre. `ITRF93` dans SPICE est comparé à `ITRF/IERS_2010/simpleEOP` dans le service ; leur différence est mesurée, et ces repères ne sont pas déclarés rigoureusement identiques.

Le script répète le pas de recherche SPICE à 60, 30, 15 et 7,5 s sur le SPK à 15 s. Une seconde passe conserve le satellite Orekit et remplace uniquement le Soleil par le noyau planétaire NAIF `de440s.bsp`. Les quatre sous-fenêtres vérifient explicitement : zéro éclipse ; trois éclipses complètes ; une entrée déjà active au début ; une sortie après la fin. Les bornes tronquées sont exclues des comparaisons d'instants physiques.

## Résultats de cet essai

| Mesure | Valeur |
| --- | ---: |
| Périodes retournées par le service | 5, dont 2 tronquées |
| Frontières physiques comparées | 8 |
| Maximum de `service − SPICE` en valeur absolue | 0,000453085 s |
| P95 de `|service − SPICE|` sur les 8 contacts | 0,0004497523 s |
| Maximum de `SPICE − détecteur Orekit brut` en valeur absolue | 0,000185624 s |
| Variation des frontières SPK 30 s → 15 s | 0 s à 10⁻⁹ s près |
| Variation des frontières recherche 15 s → 7,5 s | 0 s à 10⁻⁹ s près |
| Erreur maximale d'interpolation du satellite à 15 s contre la grille à 5 s | 0,0000842 m |
| Différence maximale des repères terrestres, projetée à la surface | 0,0867 m |
| Écart maximal de position solaire DE440s − Orekit, échantillonné à 60 s | 100,60 m |
| Déplacement maximal des contacts avec le Soleil DE440s | 0,000002682 s |

Ces chiffres passent les objectifs de cohérence géométrique préenregistrés pour **ce cas**. Ils montrent que deux moteurs de recherche d'éclipse, Orekit et CSPICE, concordent sur des entrées communes. Ils ne constituent pas une estimation de l'erreur orbitale du TLE ni de la précision du produit pour tous les satellites. La sortie du service est arrondie à la milliseconde, ce qui explique une partie de l'écart de 0,00045 s. Les différences de repère terrestre et de source solaire restent quantifiées séparément. Les données d'entrée sont datées de 2003, alors que le calcul a été exécuté en 2026.

## Reproduction

Sous Java 17, depuis la racine du dépôt :

```sh
./mvnw -q -Dtest=SpiceReferenceExportTest test
python3 -m venv .venv
.venv/bin/python -m pip install 'spiceypy==8.4.0' 'numpy==2.5.5'
```

Télécharger dans `target/spice-kernels/` les quatre fichiers et URL indiqués dans le [manifeste](../benchmarks/manifests/spice-kernels-2003.json), puis lancer :

```sh
.venv/bin/python benchmarks/scripts/compare_spice_shadow.py
```

Le script vérifie taille et SHA-256 de chaque noyau, l'empreinte du TLE et les versions Python. Il écrit le résultat JSON versionné avec les empreintes des CSV d'entrée. Les gros noyaux et les états intermédiaires restent dans `target/`. Les versions utilisées sont Orekit 11.3.3, CSPICE N0067 via SpiceyPy 8.4.0 et NumPy 2.5.5. Les références du calcul géométrique sont la [documentation NAIF de GFOCLT](https://naif.jpl.nasa.gov/pub/naif/toolkit_docs/C/cspice/gfoclt_c.html) et la [documentation SPK type 9](https://naif.jpl.nasa.gov/pub/naif/toolkit_docs/C/cspice/spkw09_c.html).
