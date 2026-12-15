# Contrôle manuel de la géométrie d'ombre totale

Ce contrôle fournit des résultats numériques calculables avec une calculatrice, indépendamment d'Orekit et de CSPICE. Le [test Java](../src/test/java/com/satellite/eclipse/benchmark/AnalyticShadowGeometryTest.java) compare ces valeurs fixes à la fonction `g` du même `EclipseDetector` que celui utilisé par le service. Il vérifie **la géométrie instantanée des disques**, sans TLE, propagation, éphémérides ou recherche de dates de contact.

## Géométrie choisie

Toutes les distances ci-dessous sont en kilomètres. On travaille dans un plan fixe, avec une Terre **sphérique** :

| Objet | Position ou rayon |
| --- | ---: |
| Centre Terre | `(0, 0)` |
| Rayon Terre `R_T` | `6 378,137` |
| Centre Soleil | `(149 597 870,7, 0)` |
| Rayon Soleil `R_S` | `695 500` |
| Satellite côté nuit | `(-7 000, b)` |

Pour `b ≥ 0`, la distance du satellite à chaque centre est :

```text
d_T = √(7 000² + b²)
d_S = √((149 597 870,7 + 7 000)² + b²)
```

Les rayons apparents et la séparation angulaire des centres sont :

```text
α_T = asin(R_T / d_T)
α_S = asin(R_S / d_S)
γ   = atan(b / 7 000) − atan(b / (149 597 870,7 + 7 000))
M   = γ + α_S − α_T
```

Mettre la calculatrice en degrés **pour toutes** les fonctions trigonométriques, ou tout calculer en radians. `M < 0` signifie que le disque terrestre couvre complètement le disque solaire ; `M = 0` est le contact ; `M > 0` signifie que l'occultation n'est plus totale. Pour `b < 0`, remplacer `b` par `|b|` dans ces formules : la configuration sphérique est symétrique.

## Valeurs à vérifier soi-même

À `b = 6 000 km`, on trouve :

```text
d_T = 9 219,544457 km
γ   = 40,598996761°
α_T = 43,773247103°
α_S =  0,266364043°
M   = −2,907886300° = −0,050752190206 rad
```

En répétant le calcul près de la frontière :

| `b` (km) | `M` (degrés) | Conclusion |
| ---: | ---: | --- |
| 1 | −65,391937992 | Ombre totale, presque au centre |
| 6 345 | −0,007881449 | Ombre totale |
| 6 345,95886442 | ≈ 0 | Frontière |
| 6 346 | +0,000338095 | Plus d'ombre totale |
| 6 400 | +0,442609568 | Plus d'ombre totale |

On peut retrouver `6 345,95886442 km` sans programme : calculer `M` à `6 345` et `6 346`, puis répéter en divisant l'intervalle qui change de signe par deux. Le test fige cette frontière et plusieurs marges angulaires ; il ne recalcule pas les valeurs attendues à partir d'une fonction Orekit.

## Ce que chaque élément du test contrôle

- `ConstantPVCoordinatesProvider` fixe le Soleil à la position du tableau ; cela supprime l'incertitude d'éphémérides.
- `OneAxisEllipsoid` avec aplatissement zéro représente exactement la sphère du calcul manuel.
- `AbsolutePVCoordinates` fournit les positions choisies sans TLE. Sa vitesse non nulle sert seulement à construire l'attitude par défaut du `SpacecraftState` ; elle n'entre pas dans la géométrie instantanée.
- `EclipseDetector.g` est le calcul Orekit à confronter à la marge `M`. Son signe classe les cas ; sa valeur en radians et son zéro contrôlent la frontière.

Lancer uniquement ces tests depuis la racine du dépôt :

```sh
./mvnw -q -Dtest=AnalyticShadowGeometryTest test
```

**Limites :** la Terre réelle du service est un ellipsoïde WGS84 mobile, et le Soleil et le satellite suivent des trajectoires. Ce contrôle sphérique fixe ne valide donc ni les instants de contact G16, ni l'orientation terrestre, ni l'orbite TLE. Il complète le [pilote Orekit–CSPICE](spice-shadow-pilot.md) en apportant une référence géométrique qui ne vient d'aucun des deux moteurs. La position parfaitement colinéaire `b = 0` est évitée : dans Orekit 11.3.3, la construction du limbe de l'ellipsoïde y déclenche une exception de norme nulle. Le cas `b = 1 km` teste une configuration presque centrale sans cette singularité.
