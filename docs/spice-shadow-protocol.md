# Protocole d'intercomparaison Orekit–CSPICE : ombre totale

Ce protocole définit un essai **numérique de géométrie à trajectoire commune**. Le logiciel CSPICE recherche les frontières d'occultation à partir d'une trajectoire et, pour l'essai principal, d'une position solaire calculées par Orekit. La concordance ne validera donc ni l'orbite TLE face à une orbite mesurée ni les horaires face à une observation d'éclipse. Les [objectifs numériques](plan-validation-scientifique.md#phase-2--vérification-géométrique-à-trajectoire-identique) viennent du plan de validation scientifique ; le présent fichier fixe les entrées du pilote et sa méthode de calcul.

## Entrées et conventions

- Satellite pilote : GPS G16, NORAD 27663 ; TLE de la [cohorte historique](../benchmarks/fixtures/orbit-cohort-tles.tsv) pour le 22 septembre 2003. Fenêtre : du 22 septembre 2003 à 00:00 UTC au 24 septembre 2003 à 00:00 UTC.
- Export Orekit : positions et vitesses du satellite et du Soleil en GCRF, en km et km/s, toutes les 5 s. Export séparé des contacts bruts du détecteur Orekit et des périodes renvoyées par le service, dont la résolution est la milliseconde.
- Éphémérides SPICE : segments SPK type 9, degré 7, issus des mêmes états à des pas de 60, 30 et 15 s. Le test d'interpolation compare leurs positions aux états de la grille de 5 s non utilisés comme nœuds SPK.
- Recherche d'ombre : CSPICE `GFOCLT`, occultation `FULL`, Terre devant Soleil, observateur = satellite, correction de lumière `NONE`. Terre = ellipsoïde WGS84 ; Soleil = sphère de rayon 695 500 km. Repères inertiels GCRF côté Orekit et J2000 côté SPICE ; repères terrestres ITRF/IERS 2010 avec EOP simplifiés côté Orekit et ITRF93 côté SPICE. Mesurer le désaccord des repères terrestres et le conserver comme limite du pilote.
- Temps : noyau des secondes intercalaires fixé, conversion UTC ↔ ET contrôlée. Comparer les contacts comme instants et non comme chaînes de caractères.
- Noyaux : versions, URL, taille et SHA-256 dans le [manifeste](../benchmarks/manifests/spice-kernels-2003.json). Le script doit rejeter les fichiers dont la taille ou l'empreinte diffère.

## Comparaisons

1. Rechercher les contacts avec les trois pas SPK, à pas de recherche SPICE constant de 15 s.
2. Garder le SPK à 15 s et répéter la recherche avec des pas de 60, 30, 15 et 7,5 s.
3. Comparer le nombre, l'ordre et l'heure des contacts physiques avec les événements bruts Orekit et les sorties du service. Exclure les bornes artificielles de fenêtre de la statistique des contacts.
4. Tester une fenêtre sans éclipse, une fenêtre contenant plusieurs éclipses, une fenêtre commençant pendant l'ombre et une fenêtre se terminant pendant l'ombre.
5. Répéter la recherche en conservant la trajectoire Orekit et en remplaçant seulement le Soleil Orekit par le noyau planétaire SPICE DE440s. Mesurer séparément le changement des positions solaires et des contacts.

Les seuils du pilote sont ceux du plan : variation entre les réglages les plus fins < 0,25 s ; P95 des erreurs absolues de contact service/référence ≤ 2 s ; maximum ≤ 5 s ; aucun contact physique manqué. Publier chaque contact, les écarts signés, les empreintes des CSV d'entrée et les diagnostics d'interpolation. La réussite sur ce seul pilote ne permet pas de déclarer la précision du produit validée sur la cohorte.

Références : [NAIF GFOCLT](https://naif.jpl.nasa.gov/pub/naif/toolkit_docs/C/cspice/gfoclt_c.html), [NAIF SPK type 9](https://naif.jpl.nasa.gov/pub/naif/toolkit_docs/C/cspice/spkw09_c.html), [SPICE Toolkit](https://naif.jpl.nasa.gov/naif/toolkit).
