# Plan de validation scientifique des éclipses

**Version initiale : 2 décembre 2026.** Ce protocole a été défini avant les comparaisons présentées ci-dessous. Les tests logiciels et la CI vérifient le fonctionnement du projet ; les mesures physiques sont rapportées séparément.

## Question et périmètre

Le service calcule les intervalles d'**ombre totale** de la Terre à partir d'un TLE et d'une fenêtre UTC. On évaluera séparément (1) la propagation du TLE, (2) le calcul géométrique des frontières d'ombre pour une trajectoire fixée, et (3) l'erreur de bout en bout face à une orbite précise. La dernière mesure additionne les erreurs du TLE, des éphémérides, des repères, de la géométrie et de la conversion temporelle ; elle ne permet pas, seule, d'attribuer l'erreur à une ligne de code.

Les sorties à comparer sont `entryTime`, `exitTime` et `durationMinutes`. Une frontière égale au début ou à la fin de la fenêtre est une **borne tronquée**, pas l'instant physique d'entrée ou de sortie ; on l'exclut des statistiques d'instants physiques et on la compte séparément. La version actuelle ne calcule pas la pénombre.

## Sources et cas figés

| Rôle | Source | État au 11 décembre |
|---|---|---|
| TLE historique | [Archive CelesTrak GPS BIIR-06](https://celestrak.org/norad/archives/legacy/gps2r-06.zip) | Archive de 68 267 octets récupérée ; SHA-256 `fdb39062c1772be63cd8890c11c6c5db5f9197b56e6b2a2c68dd5770662bc51`. Un TLE valide de l'objet NORAD 26605, époque `2003-09-22T12:36:19.352736Z`, est figé dans `benchmarks/fixtures/`. Les 2 102 paires de l'archive satisfont les sommes de contrôle TLE. |
| Orbite précise | [Produits finaux IGS](https://igs.org/products/) et [accès aux archives](https://connect.igs.org/products-access/) | Cinq fichiers SP3a/IGS00 du 22 au 26 septembre 2003 ont été récupérés sur le [miroir Scripps](https://garner.ucsd.edu/pub/products/1237/). Chaque fichier a une cadence de 900 s et 96 positions pour chacun des PRN 14, 16 et 28. Les URL et empreintes des dix fichiers compressés et décompressés figurent dans le [manifeste de cohorte](../benchmarks/manifests/orbit-cohort-sources.json). Les écarts orbitaux sont mesurés ci-dessous ; les horaires d'éclipse ne le sont pas. |
| Recherche indépendante d'éclipses | [NASA/JPL SPICE, `GFOCLT`](https://naif.jpl.nasa.gov/pub/naif/toolkit_docs/C/cspice/gfoclt_c.html) et [guide Geometry Finder](https://naif.jpl.nasa.gov/pub/naif/toolkit_docs/C/req/gf.html) | `GFOCLT`, observateur = satellite, corps occultant = Terre, corps occulté = Soleil, mode `FULL` pour l'ombre totale. Les noyaux du pilote G16 sont figés dans le [manifeste](../benchmarks/manifests/spice-kernels-2003.json) ; l'extension à la cohorte reste à faire. |
| Conversion vers SPICE | [NASA/JPL MKSPK](https://naif.jpl.nasa.gov/pub/naif/toolkit_docs/C/ug/mkspk.html) | Le pilote utilise un SPK de type 9 construit à partir des états Orekit datés (position et vitesse). Le type 10 construit directement depuis les TLE est un contrôle distinct : il ne garantit pas la trajectoire identique. |

**Origine du protocole.** Les produits finaux IGS fournissent les positions orbitales de comparaison ; la documentation NASA/JPL de [`GFOCLT`](https://naif.jpl.nasa.gov/pub/naif/toolkit_docs/C/cspice/gfoclt_c.html) définit la recherche des occultations, et le [guide MKSPK](https://naif.jpl.nasa.gov/pub/naif/toolkit_docs/C/ug/mkspk.html) décrit la construction d’un SPK à partir d’états datés. Nous séparons la géométrie à trajectoire identique des horaires obtenus avec le TLE et l’orbite IGS. Les cadences SPK et seuils chiffrés de la phase 2 sont des choix expérimentaux du projet. Le [pilote G16](spice-shadow-pilot.md) mesure la première comparaison ; il ne fournit pas encore d'erreur horaire face à une orbite indépendante.

Le [manifeste](../benchmarks/manifests/reference-manifest.json) contient la provenance et laisse la précision **des horaires d'éclipse** à `null`. Les données Orekit présentes dans le dépôt sont des **entrées du modèle** et ne sont pas une référence indépendante de résultat. Les catalogues d'éclipses solaires vus depuis le sol ne répondent pas à la question de l'ombre terrestre vue depuis un satellite.

## Protocole préenregistré

### Phase 0 — Intégrité et synchronisation

**État : partiellement validé.** Les TLE, SP3, identités PRN/NORAD, repères IGS00/ITRF2000 et époques GPS/UTC sont contrôlés et documentés. Les noyaux et conversions SPICE sont figés pour le pilote G16 ; leur emploi sur la cohorte reste à vérifier.

Figer versions d'Orekit, SPICE, scripts et noyaux ; conserver URL, taille, SHA-256, date d'acquisition, époque du TLE et identifiants NORAD/PRN. Vérifier les sommes de contrôle, le même satellite, la couverture EOP et solaire, les unités, les repères TEME/terrestre/inertiel, et UTC contre GPS/ET. Comparer les temps sous forme d'instants, avec secondes intercalaires explicites. Un décalage d'une heure ou d'une seconde entière invalide l'essai. Ne calculer aucune statistique si les correspondances ou les conversions ne sont pas prouvées.

### Phase 1 — Vérification orbitale à TLE identique

**État : validé pour les 15 TLE et les 75 états TEME prévus.** Le [résumé](../benchmarks/results/sgp4-orekit-summary.json) et le [CSV](../benchmarks/results/sgp4-orekit-comparison.csv) conservent les mesures.

Pour chaque TLE retenu, calculer position et vitesse à l'époque puis à `−12, −6, 0, +6, +12` heures avec Orekit et une implémentation distincte, ici `python-sgp4` fondée sur le code Vallado. Comparer directement les états TEME aux mêmes instants et dans les mêmes unités. Rapporter l'écart de norme `||r_Orekit − r_ref||` en mètres et `||v_Orekit − v_ref||` en m/s, à chaque décalage ; tracer l'écart orbital en fonction du temps depuis l'époque du TLE. Toute divergence doit être examinée avant d'interpréter les éclipses. Aucun seuil d'« exactitude réelle » n'est déduit de cet accord entre propagateurs qui utilisent tous deux SGP4/SDP4.

**Résultat de la comparaison des implémentations — 2 décembre 2026.** Les 15 TLE figés (3 satellites × 5 jours) ont été propagés avec [python-sgp4 2.27](https://github.com/brandon-rhodes/python-sgp4), qui exécute le code C++ de Vallado, et avec Orekit 11.3.3. Pour ces orbites GPS de période voisine de 12 h, la bibliothèque Python sélectionne sa branche profonde `SDP4` (`method=d`) en mode amélioré ; les constantes WGS72 sont demandées explicitement. Les deux sorties sont comparées **dans TEME**, aux mêmes minutes depuis l'époque UTC de chaque TLE : `−720`, `−360`, `0`, `+360` et `+720`. Aucune transformation terrestre ou interpolation SP3 n'intervient dans cette comparaison.

| Écart entre implémentations | Position | Vitesse |
|---|---:|---:|
| 75 états comparés | TEME, en m | TEME, en m/s |
| Médiane | 0,000002709 m | 0,000000000395 m/s |
| Maximum | 0,000010578 m | 0,000000001542 m/s |

Les [75 vecteurs de référence](../benchmarks/results/sgp4-teme-reference.csv), les [écarts par cas](../benchmarks/results/sgp4-orekit-comparison.csv), le [résumé statistique](../benchmarks/results/sgp4-orekit-summary.json) et le [manifeste avec empreintes](../benchmarks/manifests/sgp4-reference.json) sont versionnés. Le test Maven relit les vecteurs figés sans installer Python et échoue au-delà de **0,1 m** en position ou **0,001 m/s** en vitesse ; ces bornes sont des garde-fous de cohérence numérique, pas des seuils de précision physique.

![Écart numérique Orekit–Vallado selon les heures depuis l'époque du TLE](../benchmarks/results/sgp4-orekit-offsets.svg)

Pour régénérer les vecteurs avec la version épinglée, créer un environnement Python isolé, installer `sgp4==2.27`, puis lancer `python benchmarks/scripts/generate_sgp4_reference.py`. Ensuite : `./mvnw -B -ntp -Dtest=Sgp4ImplementationBenchmarkTest test` et `python3 benchmarks/scripts/summarize_sgp4_comparison.py`. Le script vérifie la version et les empreintes des données. Cet accord très serré prouve que les deux **implémentations d'une même théorie** donnent presque les mêmes vecteurs pour ces 75 états. Il ne valide pas la trajectoire réelle ni les horaires d'éclipse ; les écarts avec IGS ci-dessous restent de l'ordre du kilomètre.

### Résultat pilote de la phase 1 — 22 septembre 2003

**État : validé pour la comparaison des positions à 96 époques SP3 natives.** Les horaires d'éclipse restent hors de ce résultat.

Une première comparaison des positions est exécutée **sans SPICE ni noyau de temps SPICE**, avec le TLE figé et les 96 positions PRN 14 du SP3 IGS final. Le parseur SP3 d'Orekit lit le temps GPS ; le TLE est lu en UTC avec les données temporelles Orekit déjà versionnées. L'en-tête `IGS00` est interprété dans ITRF2000 pour cette comparaison kilométrique. Les positions TLE sont transformées dans ce repère aux 96 époques SP3 natives.

| Mesure de `||r_TLE − r_IGS||` | Résultat pilote |
|---|---:|
| Nombre d'échantillons | 96, espacés de 900 s |
| Minimum | 2 063,178 m |
| Moyenne | 4 429,225 m |
| Médiane | 3 437,382 m |
| RMSE | 4 823,400 m |
| P95 (rang supérieur) | 7 648,925 m |
| Maximum | 7 832,723 m |
| Échantillon le plus proche de l'époque du TLE | 3 154,034 m, à −0,109 h |

Les [96 écarts CSV](../benchmarks/results/orbit-igs12371.csv), le [résumé avec sommes de contrôle](../benchmarks/results/orbit-igs12371-summary.json) et la figure explicative sont versionnés.

![Comparaison illustrée des deux trajectoires et courbe des écarts mesurés](../benchmarks/results/orbit-igs12371.svg)

La courbe cumulative suivante montre la répartition des 96 écarts de position. Elle ne représente toujours pas des erreurs d’horaires d’éclipse.

![Répartition cumulative des 96 écarts de position TLE–IGS](../benchmarks/results/orbit-igs12371-cdf.svg) Reproduction : `./mvnw -o -B -ntp -Dtest=Sp3OrbitBenchmarkTest test`, puis copier `target/benchmark-orbit-igs12371.csv` dans `benchmarks/results/orbit-igs12371.csv` et exécuter `python3 benchmarks/scripts/plot_orbit_pilot.py`. Ce résultat porte sur **un satellite et un jour** ; il mesure un écart orbital et ne donne aucun écart d'heure d'éclipse.

### Étape orbitale étendue — 22 au 26 septembre 2003

**État : validé pour les 1 440 comparaisons de positions de la cohorte figée.** La reconstruction de positions SP3 retirées et sa comparaison avec Orekit sont terminées sur les cohortes 2003 et 2025. Un contrôle complémentaire à 5 et 10 minutes entre les époques IGS natives de 2025 est également terminé sur un produit ESA à 5 minutes ; il caractérise la reconstruction de cette trajectoire, sans valider les horaires d'éclipse.

La [chronologie officielle de l'IGS](https://www.acc.igs.org/igs-frames.html) place la semaine GPS 1237 dans l'intervalle IGS00 (semaines 1143–1252), **aligné sur ITRF2000**. Cette source justifie l'approximation IGS00 → ITRF2000 au niveau des écarts kilométriques mesurés ici ; elle ne prouve pas une identité des coordonnées au centimètre ni l'incertitude des orbites SP3. Le [rapport technique IGS 2001–2002](https://files.igs.org/pub/resource/technical_reports/2001-2002_techreport.pdf#page=41) donne des résidus millimétriques pour les stations du repère, sans constituer une borne d'erreur pour chaque position satellitaire.

Le [fichier de métadonnées IGS](https://files.igs.org/pub/station/general/igs_satellite_metadata.snx) fournit les identités datées : G14 = SVN G041 = NORAD 26605, G16 = G056 = 27663, G28 = G044 = 26407 pour septembre 2003. Le fichier reçu a une empreinte conservée dans le manifeste. Pour chaque satellite et chaque journée GPS, le TLE valide le plus proche de **12:00 UTC** est choisi sans regarder l'écart de position ; l'archive TLE, sa somme de contrôle et les 15 paires choisies sont figées. Il existe une lacune de l'archive G16 autour du 23 septembre : le TLE choisi pour cette journée a une époque le 24 septembre à 17:35 UTC, soit 29,6 h après le midi de sélection. Les âges réels signés sont enregistrés pour chaque comparaison.

Le parseur lit les époques SP3 en GPS. En septembre 2003, **GPS − UTC = 13 s** : le premier échantillon de la journée GPS du 22 septembre correspond à `2003-09-21T23:59:47Z`. Le test compare ces instants, contrôle les quinze premières époques SP3, et vérifie qu'un décalage erroné de 13 s déplacerait la position propagée de plus de 30 km. Les 1 440 écarts sont calculés aux époques SP3 natives, sans interpolation.

| Écart `||r_TLE − r_IGS||` | 3 satellites × 5 jours |
|---|---:|
| Échantillons | 1 440 (15 cas × 96) |
| Minimum | 0,133 km |
| Moyenne | 4,741 km |
| Médiane | 4,162 km |
| RMSE | 5,376 km |
| P95 (rang supérieur) | 9,204 km |
| Maximum | 11,050 km |

La figure représente la médiane des **96 positions** par couple satellite/jour ; les points d'une même journée sont corrélés et ne constituent pas 96 expériences indépendantes. Les mesures détaillées, les résultats par satellite et par journée, et l'âge des TLE sont dans le [CSV](../benchmarks/results/orbit-cohort.csv) et le [résumé JSON](../benchmarks/results/orbit-cohort-summary.json).

![Médiane quotidienne des écarts de position pour GPS G14, G16 et G28](../benchmarks/results/orbit-cohort.svg)

Reproduction depuis la racine du dépôt :

```bash
./mvnw -B -ntp -Dtest=Sp3OrbitCohortBenchmarkTest test
python3 benchmarks/scripts/summarize_orbit_cohort.py
```

Pour régénérer les TLE choisis, télécharger les trois archives à l'URL et à l'empreinte du [manifeste](../benchmarks/manifests/orbit-cohort-sources.json) dans un même dossier, puis lancer `python3 benchmarks/scripts/select_orbit_cohort.py --archive-dir <dossier>`. Cette étape valide les sommes de contrôle TLE avant la sélection. **Aucune erreur d'entrée ou de sortie d'éclipse n'est déduite de ces écarts orbitaux.** Un pilote SPICE G16 est maintenant disponible ; les recherches sur toute la cohorte restent à faire.

### Phase 2 — Vérification géométrique à trajectoire identique

**État : intercomparaison pilote réalisée.** La [comparaison G16 sur 48 h](spice-shadow-pilot.md) exécute CSPICE sur une trajectoire et un Soleil issus d'Orekit ; elle vérifie huit contacts physiques, la convergence numérique et les fenêtres tronquées. Une orbite ou une observation indépendante n'a pas encore servi à valider les horaires. La généralisation à la cohorte et la comparaison orbitale IGS restent à faire.

Le schéma ci-dessous montre l’entrée et la sortie de l’ombre totale. Il explique la géométrie testée ; il ne représente pas les mesures d'horaire du pilote.

![Schéma Terre–Soleil–satellite montrant ombre totale, pénombre et frontières d’éclipse](../benchmarks/figures/eclipses-schema.svg)

**Clarification méthodologique du 8 décembre 2026.** Les objectifs numériques ci-dessous appartiennent au protocole initial ; les contrôles suivants précisent comment les éprouver. Le pilote G16 en exécute une partie ; les mesures de cohorte restent à faire.

1. **Figer les conventions.** Relever les paramètres réellement employés par le service : ellipsoïde terrestre WGS84 dans ITRF/IERS 2010, rayon solaire et éphéméride du Soleil Orekit, échelle des dates et fenêtre UTC. Fixer les noyaux SPICE (temps, corps, repères, éphémérides), leurs versions et empreintes. Vérifier les vecteurs Terre--Soleil et les coordonnées du satellite aux mêmes instants après conversion vers ET/TDB et vers un repère commun. Pour la comparaison géométrique de base, utiliser `GFOCLT FULL` avec `ABCORR=NONE` : la correction de temps de lumière est étudiée ensuite comme variante explicitement distincte. `GFOCLT` ignore la composante d'aberration stellaire `+S` [NAIF, `GFOCLT`](https://naif.jpl.nasa.gov/pub/naif/toolkit_docs/C/cspice/gfoclt_c.html).
2. **Garantir la trajectoire identique.** Exporter positions *et vitesses* Orekit datées et construire à partir d'elles un SPK d'états (type 9 ou 13, choix justifié). Le relire dans SPICE et mesurer `||r_SPK-r_Orekit||` aux époques exportées **et entre ces époques**, notamment près des contacts. Enregistrer erreurs maximale et percentile élevé, intervalle couvert, type, degré et cadence SPK. Un SPK type 10 construit depuis le TLE teste une autre propagation et ne sert pas de référence principale pour isoler la géométrie [NAIF, MKSPK](https://naif.jpl.nasa.gov/pub/naif/toolkit_docs/C/ug/mkspk.html).
3. **Tester séparément les deux pas.** À réglage de recherche `GFOCLT` fixe, comparer les cadences d'états SPK de 60, 30 puis 15 s et contrôler positions relues et frontières. Puis, avec un SPK figé, réduire le `STEP` de recherche `GFOCLT` et documenter sa tolérance de convergence ; `STEP` doit être inférieur à la plus courte éclipse et au plus court intervalle entre éclipses que l'on veut détecter. Il affecte la détection des événements, tandis que la tolérance règle le raffinement des frontières [NAIF, `GFOCLT`](https://naif.jpl.nasa.gov/pub/naif/toolkit_docs/C/cspice/gfoclt_c.html). Contrôler séparément les réglages du détecteur Orekit. Le `stepInSeconds` de l'API commande son échantillonnage à pas fixe, **pas** le pas de recherche `GFOCLT` ni la précision temporelle du détecteur Orekit.
4. **Comparer les événements.** Sur la même fenêtre, traiter les cas sans événement, multiples et tronqués ; apparier les seules frontières physiques pour calculer les écarts signés en secondes. Conserver les événements bruts, les paramètres de recherche et les unités. Les instants renvoyés par le service sont convertis en millisecondes : cette quantification doit être signalée dans le budget d'erreur. Répéter ensuite avec les éphémérides solaires SPICE pour isoler l'effet du choix de source solaire, sans mélanger ce résultat avec la comparaison harmonisée.

**Portes de validation :** ne pas interpréter un écart d'horaire tant que l'identité de la trajectoire et les conversions temps/repère ne sont pas démontrées ; ne pas conclure sur la géométrie tant que la cadence SPK et le pas de recherche n'ont pas convergé séparément. Publier ces diagnostics, même si les objectifs échouent.

**Objectifs numériques préenregistrés, et non résultats obtenus :** variation des frontières < **0,25 s** entre les deux réglages les plus fins ; puis, avec sources et conventions harmonisées, erreur absolue au 95e percentile ≤ **2 s**, maximum ≤ **5 s**, et **0 événement omis**. Un dépassement ouvre une analyse de géométrie, de temps, de repères ou de résolution ; il n'est pas masqué par un changement a posteriori des seuils.

**Résultat pilote mesuré :** sur G16, 5 périodes et 8 contacts physiques concordent entre le service et SPICE ; le maximum de `service − SPICE` en valeur absolue est **0,000453085 s**. Les deux réglages les plus fins ne déplacent pas les contacts au nanoseconde reportée. Le test sans éclipse, celui avec trois éclipses et les deux fenêtres tronquées passent. Le changement de Soleil Orekit vers DE440s déplace au maximum un contact de **0,000002682 s**. Ces valeurs ne sont pas des statistiques de cohorte ni une précision orbitale ; voir les [résultats détaillés](../benchmarks/results/spice-shadow-pilot-G16-2003-09-22-to-24.json).

### Phase 3 — Comparaison indépendante à l'orbite IGS

**État : partiellement validé.** Les écarts de position TLE–IGS aux époques natives sont mesurés. **Interpolation SP3 : Validé** pour la reconstruction de points retirés sur la cohorte figée ; la comparaison des événements reste à faire.

Comparer le TLE au SP3 du même satellite d'abord **aux époques natives de 15 minutes**, sans interpolation, et relever l'écart spatial. Interpoler ensuite l'orbite SP3 pour trouver les événements entre échantillons ; mesurer l'erreur d'interpolation par retrait d'un point sur deux et prédiction des points retirés. Répéter avec deux ordres d'interpolation et conserver l'écart entre méthodes comme incertitude numérique. Rechercher les éclipses sur l'orbite SP3 par SPICE, puis comparer aux sorties du service. L'écart contient notamment l'erreur de prévision du TLE : le rapport ne l'appellera pas « erreur du détecteur ».

**Protocole d'interpolation figé avant mesure.** Le script `benchmarks/scripts/validate_sp3_interpolation.py` audite d'abord les 15 séries SP3 : empreintes SHA-256, 96 époques GPS par jour à 900 s, ordre strict, coordonnées finies et absence de doublons. Les cinq journées sont jointes par PRN pour conserver la continuité aux changements de date. Deux méthodes locales en coordonnées cartésiennes IGS00 sont comparées : Lagrange sur **4 points (degré 3)** et sur **8 points (degré 7)**. On garde un échantillon sur deux (pas de 1 800 s) et prédit les points retirés ; un échantillon sur quatre (pas de 3 600 s) sert de contrôle de sensibilité. La fenêtre glisse près des extrémités, sans utiliser le point à prédire. Les points après le dernier échantillon conservé sont exclus : aucune extrapolation. Les écarts spatiaux seront publiés en mètres avec médiane, RMSE, P95 au rang supérieur et maximum, par pas et méthode. Cette expérience mesure l'erreur de reconstruction des positions retirées, pas l'incertitude absolue du SP3 ni la précision horaire des éclipses.

**Résultats du contrôle par points retirés — 4 décembre 2026.** Les 15 séries (3 PRN × 5 jours) ont passé l'audit. Les résultats utilisent les méthodes fixées ci-dessus ; les erreurs sont des distances 3D entre position interpolée et position SP3 retirée.

| Pas retenu | Points | Échantillons retirés évalués | Médiane | RMSE | P95 | Maximum |
|---|---:|---:|---:|---:|---:|---:|
| 30 min | 4 | 717 | 3 616,9 m | 3 642,3 m | 3 932,9 m | 6 121,0 m |
| 30 min | 8 | 717 | 3,47 m | 5,1 m | 4,22 m | 43,99 m |
| 60 min | 4 | 1 071 | 42 940,5 m | 47 190,5 m | 60 301,8 m | 100 991,8 m |
| 60 min | 8 | 1 071 | 591,9 m | 1 343,6 m | 925,4 m | 11 569,6 m |

Le maximum de **43,99 m** du cas « 30 min / 8 points » se situe près de la dernière borne de la cohorte : les fenêtres locales y sont asymétriques. En excluant, à titre de diagnostic **après mesure**, les deux premières et les deux dernières heures, son maximum descend à **4,26 m** sur 696 points. Ce constat ne modifie ni la méthode ni les résultats principaux. Les derniers points sans encadrement par deux époques conservées sont exclus et comptés dans le résumé. La différence spatiale entre les deux prédictions, à chaque point retiré, est conservée comme **indicateur de sensibilité numérique**, avec une médiane de **3 613,8 m** à 30 min et **42 441,5 m** à 60 min. Cet écart entre méthodes ne constitue pas à lui seul une borne statistique de l'erreur : le choix du modèle d'interpolation domine et devra être explicité dans la comparaison des événements. Les [3 576 erreurs individuelles](../benchmarks/results/sp3-interpolation.csv), les [1 788 écarts entre méthodes](../benchmarks/results/sp3-interpolation-method-difference.csv), le [résumé par PRN et par jour avec audit](../benchmarks/results/sp3-interpolation-summary.json) et la [figure par pas et méthode](../benchmarks/results/sp3-interpolation.svg) permettent de reproduire et examiner les écarts.

La [note scientifique](sp3-interpolation-study.pdf), avec son [source LaTeX](sp3-interpolation-study.tex), détaille les équations, les conventions et les références. Une [seconde cohorte d'orbites finales IGS (22–26 septembre 2025)](sp3-interpolation-recent-2025.md) a été auditée et testée séparément en IGb20 : pour 30 min et 8 points, médiane 3,405 m, P95 4,996 m et maximum 61,397 m sur 717 positions retirées. Ses [sources](../benchmarks/manifests/recent-sp3-sources.json) et [résultats](../benchmarks/results/recent-sp3-interpolation-summary.json) sont distincts de 2003. Cela reste une validation de reconstruction SP3, pas une validation temporelle des éclipses.

**Vérification croisée avec Orekit 11.3.3 — 5 décembre 2026 : validée pour l'implémentation.** Les 7 152 positions masquées des cohortes 2003 et 2025 ont été recalculées avec Orekit à partir des seuls points conservés, d'abord avec la même fenêtre que Python puis avec le propagateur SP3 natif. L'écart maximal Python–Orekit à fenêtre identique est de **0,872 µm** ; celui entre les deux appels Orekit est inférieur à la résolution de 10⁻⁹ m du CSV. Les vecteurs Python publiés sont arrondis à 10⁻⁶ m par composante : ce test ne démontre donc pas une précision intrinsèque sous le micromètre. La [méthode, les huit configurations et les limites](sp3-orekit-interpolation-comparison.md) sont documentées séparément. Comme les deux codes évaluent un polynôme fondé sur les positions SP3, cet accord ne valide ni l'orbite réelle ni les horaires d'éclipse.

**Contrôle hors grille — 5 décembre 2026 : validé pour la trajectoire ESA 2025.** Cinq fichiers d'orbites finales ESA à pas de 5 minutes fournissent des positions masquées aux phases +5 et +10 minutes entre les époques IGS de 15 minutes. Sur **2 874 cibles par méthode** avec des points conservés tous les 15 minutes, l'interpolation ESA à huit points donne une erreur 3D médiane de **0,012 m**, un P95 de **0,018 m** et un maximum de **0,301 m**. La comparaison IGS interpolé–ESA donne **0,019 m en médiane**, mais contient aussi les écarts entre produits et repères ; elle n'est pas une erreur d'interpolation pure. Les [six configurations, les sources et les limites](sp3-interepoch-validation-2025.md) sont décrites séparément. La politique de traitement des bornes de données et la précision des horaires d'éclipse restent à définir et mesurer.

![Erreurs de reconstruction SP3 selon le pas et l'ordre d'interpolation](../benchmarks/results/sp3-interpolation.svg)

Reproduction : `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s benchmarks -p 'test_sp3_interpolation.py'`, puis `PYTHONDONTWRITEBYTECODE=1 python3 benchmarks/scripts/validate_sp3_interpolation.py --check`. Pour le contrôle Orekit, lancer `./mvnw -B -ntp -Dtest=Sp3InterpolationOrekitBenchmarkTest test`, puis `PYTHONDONTWRITEBYTECODE=1 python3 benchmarks/scripts/summarize_sp3_orekit_comparison.py --check`. Pour le contrôle hors grille, lancer `PYTHONDONTWRITEBYTECODE=1 python3 benchmarks/scripts/validate_interepoch_sp3_interpolation.py --check`. Les chiffres ne démontrent toujours pas la précision des horaires d'éclipse ; il faut d'abord une référence géométrique SPICE et la comparaison d'événements.

La cohorte **orbitale** de 3 satellites GPS et 5 journées est désormais figée. Elle ne garantit pas encore **30 événements complets** pour la mesure des horaires. Avant d'examiner ces écarts, compter les événements complets et, si nécessaire, étendre les dates selon une règle écrite et figée. Utiliser le TLE valide le plus proche de midi UTC pour chaque journée ; enregistrer l'âge réel du TLE et garder les deux frontières dans la politique de ±14 jours de l'API. Les jours sans éclipses restent dans le dénominateur de détection. Inclure au moins une fenêtre sans événement, une avec plusieurs événements et des fenêtres tronquées ; distinguer ces tests de comportement des statistiques physiques.

### Phase 4 — Statistiques, courbes et décision

**État : partiellement validé.** Les statistiques orbitales et leurs figures sont publiées ; les statistiques d'événements et la décision sur la précision temporelle restent à faire.

Apparier les événements dans l'ordre chronologique et dans une fenêtre maximale de **30 minutes** ; au-delà, compter séparément faux positifs et événements manqués. Pour chaque frontière non tronquée, définir `Δt = t_service − t_référence` en secondes et publier **effectif N, biais signé, MAE, RMSE, médiane de |Δt|, P95 de |Δt| et maximum de |Δt|**. Pour les durées, publier l'écart absolu en secondes et relatif en %, en excluant les durées de référence nulles. Pour l'orbite, publier les mêmes résumés sur `||Δr||` aux époques SP3 natives et la distribution selon l'âge du TLE. Pour la détection, publier TP/FP/FN, précision et rappel, avec un cas « sans événement » explicite. Calculer des intervalles de confiance bootstrap à 95 % par **journée**, pas par événement corrélé.

Produire les figures avec données tabulaires exportées en CSV : **(1)** chronologie des intervalles service/référence ; **(2)** nuage `t_service` contre `t_référence` avec diagonale ; **(3)** erreur d'entrée et de sortie par événement ; **(4)** courbe de distribution cumulée de `|Δt|` ; **(5)** écart orbital et écart d'éclipse selon l'âge du TLE ; **(6)** erreur d'interpolation SP3 selon le pas. Chaque figure indique unités, source, effectif, fenêtre, version de code et conventions. Conserver les cas extrêmes individuels pour diagnostic.

**Décision à prendre après mesures :** la phase 2 a les seuils de cohérence ci-dessus ; pour la phase 3, publier les écarts d'horaires observés et leur incertitude avant de proposer une tolérance d'usage. Un seuil universel de précision orbitale pour un TLE serait injustifié sans mission, âge des éléments et besoin opérationnel définis. Les RMSE et P95 orbitaux figurent ci-dessus ; le pilote G16 donne des écarts de contact, mais aucun biais, RMSE ou P95 **des horaires d'éclipse de la cohorte** n'est encore disponible.

## Plan de travail par étapes

| Étape | Travail | Livrable vérifiable | État et suite |
|---|---|---|---|
| 1 — Sources et protocole | Figer les TLE, les sources IGS, la correspondance PRN et les conventions de temps et de repères. | [Manifeste des sources](../benchmarks/manifests/orbit-cohort-sources.json) et [protocole](#protocole-préenregistré). | **Validé** : sources et règles de comparaison documentées. |
| 2 — Propagation et comparaison orbitale | Comparer SGP4/SDP4 et Orekit, puis les positions TLE et SP3 avec les conversions de temps et de repères. | [Comparaison TEME](../benchmarks/results/sgp4-orekit-summary.json), [écarts orbitaux](../benchmarks/results/orbit-cohort.csv) et [résumé](../benchmarks/results/orbit-cohort-summary.json). | **Validé pour les positions** : les écarts orbitaux sont mesurés ; ils ne donnent pas encore une précision horaire des éclipses. |
| 3 — Interpolation SP3 | Contrôler la reconstruction des positions retirées et les positions entre époques, puis définir la politique aux bornes des données. | [Contrôle par points retirés](../benchmarks/results/sp3-interpolation-summary.json), [comparaison avec Orekit](sp3-orekit-interpolation-comparison.md) et [contrôle hors grille](sp3-interepoch-validation-2025.md). | **Contrôles de position validés** ; politique aux bornes et utilisation de l'orbite interpolée dans la référence d'éclipse à finaliser. |
| 4 — Référence géométrique SPICE | Vérifier les contacts, la convergence numérique et les cas limites, puis étendre le contrôle à la cohorte. | [Méthode et résultats du pilote G16](spice-shadow-pilot.md), puis résultats reproductibles pour les autres cas. | **Pilote G16 réalisé** ; extension à la cohorte et contrôle des cas limites à faire. |
| 5 — Horaires d'éclipse | Compter les événements complets, calculer les contacts sur l'orbite SP3 interpolée et les apparier aux sorties du service. | Événements bruts, règles d'appariement et écarts d'entrée, de sortie et de durée. | **À faire** : cette étape établira la comparaison temporelle avec une orbite indépendante. |
| 6 — Synthèse et décision | Calculer les statistiques temporelles, examiner les cas extrêmes et publier les courbes et les limites. | Rapport chiffré, figures et décision sur l'usage des résultats. | **À faire pour les éclipses** ; les [statistiques orbitales](../benchmarks/results/orbit-cohort-summary.json) sont déjà publiées. |

Les contrôles SGP4/SDP4, la comparaison orbitale SP3, les contrôles d'interpolation et le pilote géométrique SPICE ont chacun une portée distincte. La précision des horaires d'éclipse reste à mesurer avec la référence orbitale indépendante. Si une source manque, publier les résultats disponibles avec leurs limites et signaler les mesures absentes sans les inventer.
