# API Test Guide for Eclipse Calculator

This document contains the information needed to test the Eclipse Calculator REST API, including example requests and TLE data for various satellites.

## Basic API Information

- **Base URL**: `http://localhost:8081/satellite-eclipse/api`
- **Main endpoint**: `/eclipse/calculate`
- **HTTP method**: POST
- **Data format**: JSON
- **Dependencies**: Orekit library for orbital calculations and astronomical data

## Data Models for Requests

### Request Format

```json
{
  "tle": {
    "satelliteName": "SATELLITE_NAME",
    "line1": "FIRST_TLE_LINE",
    "line2": "SECOND_TLE_LINE"
  },
  "startDate": "START_DATE_ISO8601",
  "endDate": "END_DATE_ISO8601"
}
```

### TLE Data Examples

Here are TLE examples for different satellites you can use to test the API:

#### 1. International Space Station (ISS)

```json
{
  "tle": {
    "satelliteName": "ISS (ZARYA)",
    "line1": "1 25544U 98067A   22085.41476591  .00007277  00000-0  13908-3 0  9990",
    "line2": "2 25544  51.6449 336.4797 0005408  61.7847  47.9568 15.49454906334473"
  },
  "startDate": "2025-03-25T00:00:00Z",
  "endDate": "2025-03-26T00:00:00Z"
}
```

#### 2. NOAA-19 Weather Satellite

```json
{
  "tle": {
    "satelliteName": "NOAA 19",
    "line1": "1 33591U 09005A   25084.51023600  .00000082  00000-0  67956-4 0  9990",
    "line2": "2 33591  99.1709 149.6914 0013503 297.9226  62.0429 14.12432383828952"
  },
  "startDate": "2025-03-25T00:00:00Z",
  "endDate": "2025-03-26T00:00:00Z"
}
```

#### 3. Sentinel-2A Earth Observation Satellite

```json
{
  "tle": {
    "satelliteName": "SENTINEL-2A",
    "line1": "1 40697U 15028A   25084.47617259 -.00000016  00000-0  21213-4 0  9997",
    "line2": "2 40697  98.5686 131.0303 0001113  82.1501 278.9845 14.30820665510128"
  },
  "startDate": "2025-03-25T00:00:00Z",
  "endDate": "2025-03-26T00:00:00Z"
}
```

#### 4. GPS IIR-M Satellite (PRN 07)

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

#### 5. Iridium-133 Communication Satellite

```json
{
  "tle": {
    "satelliteName": "IRIDIUM 133",
    "line1": "1 43571U 18061F   25084.51862997  .00000069  00000-0  17697-4 0  9991",
    "line2": "2 43571  86.3994 189.6022 0002036  89.9756 270.1679 14.34217841345968"
  },
  "startDate": "2025-03-25T00:00:00Z",
  "endDate": "2025-03-25T12:00:00Z"
}
```

## Methods for Testing the API

### 1. Using cURL

Here's how to test the API using cURL:

```bash
curl -X POST http://localhost:8081/satellite-eclipse/api/eclipse/calculate \
  -H "Content-Type: application/json" \
  -d '{
    "tle": {
      "satelliteName": "ISS (ZARYA)",
      "line1": "1 25544U 98067A   22085.41476591  .00007277  00000-0  13908-3 0  9990",
      "line2": "2 25544  51.6449 336.4797 0005408  61.7847  47.9568 15.49454906334473"
    },
    "startDate": "2025-03-25T00:00:00Z",
    "endDate": "2025-03-26T00:00:00Z"
  }'
```

### 2. Using Python with requests

```python
import requests
import json

url = "http://localhost:8081/satellite-eclipse/api/eclipse/calculate"

payload = {
    "tle": {
      "satelliteName": "ISS (ZARYA)",
      "line1": "1 25544U 98067A   22085.41476591  .00007277  00000-0  13908-3 0  9990",
      "line2": "2 25544  51.6449 336.4797 0005408  61.7847  47.9568 15.49454906334473"
    },
    "startDate": "2025-03-25T00:00:00Z",
    "endDate": "2025-03-26T00:00:00Z"
}

headers = {
    "Content-Type": "application/json"
}

response = requests.post(url, headers=headers, data=json.dumps(payload))

print(response.status_code)
print(response.json())
```

### 3. Using JavaScript with fetch

```javascript
const url = 'http://localhost:8081/satellite-eclipse/api/eclipse/calculate';

const data = {
    tle: {
      satelliteName: "ISS (ZARYA)",
      line1: "1 25544U 98067A   22085.41476591  .00007277  00000-0  13908-3 0  9990",
      line2: "2 25544  51.6449 336.4797 0005408  61.7847  47.9568 15.49454906334473"
    },
    startDate: "2025-03-25T00:00:00Z",
    endDate: "2025-03-26T00:00:00Z"
};

fetch(url, {
  method: 'POST',
  headers: {
    'Content-Type': 'application/json',
  },
  body: JSON.stringify(data),
})
.then(response => response.json())
.then(data => console.log(data))
.catch((error) => console.error('Error:', error));
```

### 4. Using Postman

1. Open Postman
2. Create a new POST request
3. Enter the URL: `http://localhost:8081/satellite-eclipse/api/eclipse/calculate`
4. Go to the "Body" tab
5. Select "raw" and "JSON"
6. Copy-paste one of the JSON examples above
7. Click "Send"

## Expected Response Format

```json
{
  "satellite": "SATELLITE_NAME",
  "eclipses": [
    {
      "entryTime": "ENTRY_TIME_ISO8601",
      "exitTime": "EXIT_TIME_ISO8601",
      "durationMinutes": DURATION_IN_MINUTES
    },
    ...
  ],
  "totalEclipseDurationMinutes": TOTAL_DURATION_IN_MINUTES
}
```

## Where to Find Current TLE Data

To get current TLE data for your tests, you can check these sources:

1. **CelesTrak**: [https://celestrak.org/NORAD/elements/](https://celestrak.org/NORAD/elements/)
2. **Space-Track**: [https://www.space-track.org/](https://www.space-track.org/) (requires registration)
3. **N2YO**: [https://www.n2yo.com/](https://www.n2yo.com/)

## Testing Tips

1. **Calculation Period**: To see multiple eclipses, choose a period of at least 24 hours
2. **TLE Recency**: Use recent TLEs for better accuracy
3. **Diverse Orbits**: Test with different orbit types (LEO, MEO, GEO) to see differences in eclipse periods
4. **Validation**: You can validate your results by comparing them with other tools like STK (Systems Tool Kit) or GMAT (General Mission Analysis Tool)

## Troubleshooting

### Common Issues

1. **HTTP 400 (Bad Request)**: Check your JSON format and ensure dates are in ISO 8601 format
2. **HTTP 404 (Not Found)**: Check the API URL and application context
3. **HTTP 500 (Server Error)**: Check server logs for more details

### Orekit Data Issues

The service checks the configured directory, UTC, EOP, and solar ephemeris at startup. If it fails, check the server diagnostic with the path and failing component, then correct the dataset and restart.

The default dataset is `orekit-data-master/`. The `orekit.data.path` and `orekit.data.validation-date` settings (or `OREKIT_DATA_PATH` and `OREKIT_DATA_VALIDATION_DATE`) are detailed in the [README](README.en.md#orekit-data). The validation date must be covered by the selected dataset; it proves that representative data can be read, not that the dataset is current. To use another trusted Orekit dataset, preserve its official formats and `Earth-Orientation-Parameters/IAU-2000/finals2000A.all` layout, verify its provenance and checksums, set its path and a covered validation date, rerun the tests, and restart. Startup never downloads or fabricates data.

### How to Debug

If you encounter problems, check:

1. That the server is running
2. That the TLE data is valid
3. That the requested period isn't too long (try reducing it to 24-48 hours)
4. Server logs for indications of the error (increase log level to DEBUG for more details)
5. That the Orekit data files are correctly configured and accessible

## Important Notes

### Clipped Window Boundaries

The API reports eclipse intervals within the requested time window. The last interval may end at the requested `endDate`, which is a **clipped window boundary**, not necessarily the physical shadow exit time. Similarly, an interval already in progress at `startDate` is clipped at the start. The `durationMinutes` field describes only the returned portion and retains fractional seconds.

### Timing Accuracy

The eclipse timing accuracy is still under validation. The step parameter (`stepInSeconds`) is a fixed-step sampling setting and a resource-budget input. It does not set the event detector's timing accuracy. For more information about validation status, see the [scientific validation section](README.en.md#scientific-validation) in the README.
