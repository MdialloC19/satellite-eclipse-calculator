# Guide de test de l’API Eclipse Calculator

Ce guide permet de tester l’API REST du calculateur d’éclipses. Les TLE ci-dessous sont des exemples **figés**, à utiliser avec les dates indiquées. Une requête acceptée vérifie le fonctionnement de l’API ; elle ne prouve ni la provenance du TLE ni la précision scientifique des instants d’éclipse.

## Démarrer le service

Java 17 est nécessaire. Depuis la racine du dépôt, lancez le service avec le wrapper Maven :

```bash
./mvnw spring-boot:run
```

Sous Windows (Invite de commandes ou PowerShell), utilisez `mvnw.cmd spring-boot:run`. Le premier lancement peut télécharger Maven et ses dépendances. Les données Orekit livrées avec le dépôt doivent rester accessibles depuis le répertoire courant ; voir les [instructions de démarrage](../README.md#démarrage-local).

L’API écoute par défaut sur `http://localhost:8081/satellite-eclipse/api/eclipse/calculate`. La méthode est `POST` et le corps est un objet JSON.

## Format de la requête

```json
{
  "tle": {
    "satelliteName": "NOM_DU_SATELLITE",
    "line1": "PREMIÈRE_LIGNE_TLE",
    "line2": "DEUXIÈME_LIGNE_TLE"
  },
  "startDate": "DATE_DÉBUT_ISO8601",
  "endDate": "DATE_FIN_ISO8601",
  "stepInSeconds": 60
}
```

`tle`, `startDate` et `endDate` sont requis. Les deux lignes TLE doivent avoir 69 caractères, des sommes de contrôle valides et le même identifiant de satellite. Les dates sont des instants ISO 8601 et `startDate` doit précéder `endDate`. `stepInSeconds` est un entier positif facultatif, égal à `60` par défaut. Il définit le pas d’échantillonnage, **pas** la précision des instants détectés.

Par défaut, la fenêtre demandée ne peut pas dépasser 7 jours ou 100 000 échantillons ; ses deux extrémités doivent être à 14 jours au plus de l’époque du TLE. Cette limite est une règle de l’API, pas une garantie de précision orbitale. La [couverture des données Orekit](../README.md#données-orekit) impose aussi ses propres bornes.

## Exemples acceptés par l’API

Les quatre requêtes suivantes ont été exécutées contre le service avec le jeu de données du dépôt. Gardez les dates proches de l’époque indiquée dans chaque TLE ; ne remplacez pas seulement les dates par la date du jour.

### ISS : exemple historique de 2022

Enregistrez cet objet dans `request.json` pour exécuter les commandes de la section suivante :

```json
{
  "tle": {
    "satelliteName": "ISS (ZARYA)",
    "line1": "1 25544U 98067A   22085.41476591  .00007277  00000-0  13908-3 0  9991",
    "line2": "2 25544  51.6449 336.4797 0005408  61.7847  47.9568 15.49454906334477"
  },
  "startDate": "2022-03-26T00:00:00Z",
  "endDate": "2022-03-26T04:00:00Z",
  "stepInSeconds": 60
}
```

### NOAA-19 : exemple figé de 2026

```json
{
  "tle": {
    "satelliteName": "NOAA 19",
    "line1": "1 33591U 09005A   26335.88484444  .00000006  00000-0  27296-4 0  9994",
    "line2": "2 33591  98.9357  46.7278 0012759 275.9814  83.9904 14.13496288918173"
  },
  "startDate": "2026-12-01T00:00:00Z",
  "endDate": "2026-12-02T12:00:00Z",
  "stepInSeconds": 60
}
```

### Sentinel-2A : exemple figé de 2026

```json
{
  "tle": {
    "satelliteName": "SENTINEL-2A",
    "line1": "1 40697U 15028A   26335.90686093 -.00000089  00000-0 -17244-4 0  9993",
    "line2": "2 40697  98.5650  48.2955 0001226  92.4093 267.7231 14.30820404597715"
  },
  "startDate": "2026-12-01T00:00:00Z",
  "endDate": "2026-12-02T12:00:00Z",
  "stepInSeconds": 10
}
```

### Iridium-133 : exemple figé de 2025

```json
{
  "tle": {
    "satelliteName": "IRIDIUM 133",
    "line1": "1 43571U 18061F   25084.51862997  .00000069  00000-0  17697-4 0  9991",
    "line2": "2 43571  86.3994 189.6022 0002036  89.9756 270.1679 14.34217841345968"
  },
  "startDate": "2025-03-25T00:00:00Z",
  "endDate": "2025-03-25T12:00:00Z",
  "stepInSeconds": 60
}
```

## Envoyer la requête ISS

Après avoir enregistré le JSON de l’ISS dans `request.json`, choisissez l’un des outils suivants. Python `requests`, Node.js et Postman sont facultatifs et nécessitent leur propre installation.

### cURL

```bash
curl --fail-with-body -sS \
  -H 'Content-Type: application/json' \
  --data-binary @request.json \
  http://localhost:8081/satellite-eclipse/api/eclipse/calculate
```

### PowerShell

```powershell
Invoke-RestMethod -Method Post `
  -Uri 'http://localhost:8081/satellite-eclipse/api/eclipse/calculate' `
  -ContentType 'application/json' `
  -InFile 'request.json'
```

### Python avec `requests`

```python
import json
import requests

with open("request.json", encoding="utf-8") as file:
    payload = json.load(file)

response = requests.post(
    "http://localhost:8081/satellite-eclipse/api/eclipse/calculate",
    json=payload,
    timeout=30,
)
print(response.status_code)
print(response.json())
```

### JavaScript avec Node.js 18 ou plus récent

```javascript
const fs = require('node:fs');
const payload = JSON.parse(fs.readFileSync('request.json', 'utf8'));

fetch('http://localhost:8081/satellite-eclipse/api/eclipse/calculate', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(payload),
})
  .then(async response => {
    console.log(response.status);
    console.log(await response.json());
  })
  .catch(console.error);
```

### Postman

Créez une requête `POST` vers l’URL complète, choisissez **Body → raw → JSON**, collez le contenu de `request.json`, puis cliquez sur **Send**.

## Réponse attendue

La requête ISS renvoie HTTP `200` et un **tableau** d’intervalles. Avec les données livrées dans le dépôt, la réponse est :

```json
[
  {
    "entryTime": "2022-03-26T00:45:23.638Z",
    "exitTime": "2022-03-26T01:20:30.989Z",
    "durationMinutes": 35.12251666666667,
    "eclipseType": "umbra"
  },
  {
    "entryTime": "2022-03-26T02:18:21.142Z",
    "exitTime": "2022-03-26T02:53:27.376Z",
    "durationMinutes": 35.103899999999996,
    "eclipseType": "umbra"
  },
  {
    "entryTime": "2022-03-26T03:51:18.666Z",
    "exitTime": "2022-03-26T04:00:00Z",
    "durationMinutes": 8.688899999999999,
    "eclipseType": "umbra"
  }
]
```

Chaque objet contient `entryTime`, `exitTime`, `durationMinutes` et `eclipseType`. L’API ne renvoie pas d’objet enveloppe contenant `satellite`, `eclipses` ou `totalEclipseDurationMinutes`.

Le dernier intervalle se termine exactement à `endDate` : il est **coupé par la fenêtre demandée**. Cette borne ne correspond pas nécessairement à la sortie physique de l’ombre. La même remarque vaut pour un intervalle déjà en cours à `startDate`. La précision des instants d’entrée et de sortie reste à valider indépendamment.

### Provenance facultative des données Orekit

Ajoutez `?includeMetadata=true` à la même URL POST pour obtenir un objet
avec `periods` et `metadata.orekitData`. Sans le paramètre, ou avec
`false`, la réponse reste un tableau, y compris `[]`. Si l’option est
activée, un résultat vide donne `"periods": []` dans l’objet. Les réponses
d’erreur ne changent pas.

- `orekitData.status` vaut `bundled-match` lorsque les quatre fichiers suivis
  du jeu configuré correspondent au [manifeste fourni](../orekit-data-manifest.json)
  par leur taille et leur SHA-256 au démarrage. `files` indique le `name`
  stable (`earthOrientation`, `utcTai`, `itrf`, `solarEphemeris`) de chaque
  fichier, sa taille `bytes` et son empreinte `sha256`.
- Un jeu utilisable désigné par `OREKIT_DATA_PATH` qui ne correspond pas au
  manifeste renvoie `{"status": "unverified", "scope": "startup-manifest-files"}`,
  sans empreinte du jeu fourni ni chemin local.

Les deux statuts incluent `scope: "startup-manifest-files"`. Il s’agit d’un
instantané des quatre fichiers suivis au démarrage, et non d’un contrôle
de tout le répertoire ou des données utilisées pour une requête donnée.
Les fichiers supplémentaires et les modifications après le démarrage ne
sont pas pris en compte. Redémarrez l’application après toute modification
du jeu configuré. Cet instantané ne garantit ni la couverture ni la
précision d’une prédiction.

## Vérifier les erreurs HTTP 400

Ces exemples sont des **tests négatifs volontaires**. La réponse `400` signifie que l’API rejette une requête invalide comme prévu.
Pour les rejouer, remplacez le contenu de `request.json` par le corps indiqué et relancez la commande cURL. Avec `--fail-with-body`, cURL affiche l’erreur JSON et renvoie aussi un code de sortie non nul.

### TLE GPS à sommes de contrôle invalides

L’exemple GPS ci-dessous reprend un ancien TLE du guide. Ses deux sommes de contrôle sont invalides : il doit produire HTTP `400`, et non un calcul d’éclipse.

```json
{
  "tle": {
    "satelliteName": "GPS BIIR-07",
    "line1": "1 28874U 05038A   25084.53313657  .00000072  00000-0  00000-0 0  9994",
    "line2": "2 28874  55.7782 114.9025 0090068 248.1830 110.9596  2.00559640142150"
  },
  "startDate": "2025-03-25T00:00:00Z",
  "endDate": "2025-03-26T00:00:00Z"
}
```

Réponse attendue : `{"error":"Invalid TLE: check the format, identifiers, and checksums."}`.

### TLE absent

Envoyez `{"tle":null,"startDate":"2022-03-26T00:00:00Z","endDate":"2022-03-26T04:00:00Z"}`. Réponse attendue : `{"error":"The tle field is required"}`.

### Dates inversées

Reprenez la requête ISS valide et échangez `startDate` et `endDate`. Réponse attendue : `{"error":"startDate must be before endDate."}`.

Les messages d’erreur publics sont standardisés en anglais. Le présent guide reste en français, mais reproduit les réponses JSON réelles de l’API.

## Données TLE et dépannage

Pour de nouveaux calculs, obtenez un TLE proche de la fenêtre étudiée auprès de [CelesTrak](https://celestrak.org/NORAD/elements/) ou de [Space-Track](https://www.space-track.org/) (compte requis). Les TLE figés ci-dessus servent aux tests fonctionnels ; ils ne constituent pas une référence de précision orbitale ou d’éclipse. Pour valider scientifiquement les résultats, suivez le [plan de validation](plan-validation-scientifique.md).

- **HTTP 400** : vérifiez le JSON, les dates, les sommes de contrôle TLE, la proximité entre TLE et fenêtre, ainsi que les limites de durée et d’échantillonnage.
- **HTTP 404** : vérifiez le port, le chemin `/satellite-eclipse` et l’URL complète.
- **HTTP 500** : consultez les journaux du serveur et l’identifiant `requestId` renvoyé au client.
- **Données Orekit** : le service vérifie au démarrage UTC, les paramètres d’orientation terrestre (EOP) et les éphémérides solaires. Corrigez la configuration ou le jeu de données, puis redémarrez. Voir le [README](../README.md#données-orekit) pour `OREKIT_DATA_PATH` et `OREKIT_DATA_VALIDATION_DATE`. Les mises à jour se préparent hors de l’application ; les anciens fichiers de secours approximatifs ne remplacent pas les données officielles.
