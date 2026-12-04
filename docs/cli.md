# CLI reference

The package installs a `vnbdigital` command. Every example on this page was run
against the live vnbdigital.de and bdew-codes.de services on **2026-12-04**. The
data on those services changes over time, so your output may differ.

```bash
uv run vnbdigital --help      # from a source checkout
vnbdigital --help             # after pip install / uv tool install
```

| Command | What it does | Backing API |
|---|---|---|
| [`search`](#search) | Unified search (postcodes, places, addresses, operators) | `vnb_search` (+ `vnb_postcode` / `vnb_coordinates` for details) |
| [`operator`](#operator) | Basic data for one operator | `vnb_vnb` |
| [`details`](#details) | Full data for one operator (description, services, documents, …) | `vnb_vnb` |
| [`batch`](#batch) | Basic data for several operators | `vnb_vnb` (one request per ID) |
| [`coordinates`](#coordinates) | Operators for a `lat,lon` point | `vnb_coordinates` |
| [`nsp`](#nsp--msp) | Low-voltage (Niederspannung) operator for a postcode or point | `vnb_search` + `vnb_postcode`, or `vnb_coordinates` |
| [`msp`](#nsp--msp) | Medium-voltage (Mittelspannung) operator for a postcode or point | same as `nsp` |
| [`area`](areas.md) | Service area of an operator or postcode as GeoJSON polygon, or raw vector tiles | `vnb_vnb` / `vnb_postcode` + map tiles |
| [`bdew`](#bdew) | BDEW company / market-function lookup | bdew-codes.de (not vnbdigital) |

## Global options

```text
Usage: vnbdigital [OPTIONS] COMMAND [ARGS]...

Options:
  --api-url TEXT  GraphQL endpoint URL
  --help          Show this message and exit.
```

| Environment variable | Default | Used by |
|---|---|---|
| `VNBDIGITAL_API_URL` | `https://www.vnbdigital.de/gateway/graphql` | all commands except `bdew` (same as `--api-url`) |
| `BDEW_LOOKUP_URL` | `https://bdew-codes.de` | `bdew` (same as `--bdew-url`) |

Exit codes: `0` on success, `1` when nothing was found or a request failed,
`2` for an invalid `bdew` query.

| Case | Stream | Message |
|---|---|---|
| Request or API error (all commands) | stderr | `Error: …` |
| `operator` / `details`: unknown ID | stdout | `Operator '<id>' not found.` |
| `search`: no hits | stdout | `No results found for '<term>'.` |
| `bdew`: unknown code | stderr | `Nicht gefunden.` |
| `bdew`: invalid query | stderr | `Error: '<q>' is not a valid numeric BDEW identifier.` / `Error: '<q>' must be a 6-7-digit company code or a 13-digit market function code.` |

`batch`, `coordinates`, `nsp` and `msp` exit with `0` even when nothing was
found.

---

## `search`

```text
vnbdigital search [--format json|table] [-d/--details] [-j/--json] SEARCH_TERM
```

Runs the same full-text search as the search box on vnbdigital.de. A result has
a `type`:

| `type` | Meaning | How details are resolved |
|---|---|---|
| `POSTCODE` | A postal code area | `vnb_postcode(id)` with the result `_id` |
| `LOCATION` | A place, district or street address | `vnb_coordinates` with the `coordinates=` value from the result URL |
| `VNB` | A grid operator; `_id` is the operator ID | use `operator` / `details` with that ID |

`--details` resolves the operators for each `POSTCODE` and `LOCATION` result and
shows the first three. It is switched on automatically when the search term is a
5-digit postcode. `--json` implies `--details` and adds a `vnbs` list to those
results.

If one of these detail requests fails, the CLI skips it silently: the table
shows no `Netzbetreiber` line for that hit, the JSON entry has no `vnbs` key,
and the command still exits with `0`. A missing `vnbs` key therefore does not
mean "no operator"; an empty list does.

### Postcode

```console
$ vnbdigital search 91058

============================================================
  Suchergebnisse für: 91058
============================================================

  [POSTCODE] 91058
    Erlangen
    URL: /overview?postcodeId=soEbJkxB68ZM6Yvdt
    Netzbetreiber: 1
      - [179] ESTW - Erlanger Stadtwerke AG

  [LOCATION] 91058
    Bayern
    URL: /overview?coordinates=49.562773,11.004315&searchType=LOCATION
    Netzbetreiber: 1
      - [179] ESTW - Erlanger Stadtwerke AG

  [LOCATION] 91058 Erlangen - Bruck
    Erlangen, Bayern
    URL: /overview?coordinates=49.569764,10.99452&searchType=LOCATION
    Netzbetreiber: 1
      - [179] ESTW - Erlanger Stadtwerke AG

  [LOCATION] 91058 Erlangen - Eltersdorf
    Erlangen, Bayern
    URL: /overview?coordinates=49.550742,10.990045&searchType=LOCATION
    Netzbetreiber: 1
      - [179] ESTW - Erlanger Stadtwerke AG

  [LOCATION] 91058 Erlangen - Tennenlohe
    Erlangen, Bayern
    URL: /overview?coordinates=49.551338,11.023474&searchType=LOCATION
    Netzbetreiber: 1
      - [179] ESTW - Erlanger Stadtwerke AG

  [LOCATION] 91058 Erlangen - Erlangen-Süd
    Erlangen, Bayern
    URL: /overview?coordinates=49.577036,11.016866&searchType=LOCATION
    Netzbetreiber: 1
      - [179] ESTW - Erlanger Stadtwerke AG
```

### Operator name, with details

```console
$ vnbdigital search "Erlanger Stadtwerke" --details

============================================================
  Suchergebnisse für: Erlanger Stadtwerke
============================================================

  [VNB] ESTW - Erlanger Stadtwerke AG
    Niederspannung, Mittelspannung
    URL: /vnb/179

  [LOCATION] Erlanger Straße, 91080 Uttenreuth
    Uttenreuth, Bayern
    URL: /overview?coordinates=49.596306,11.06937&searchType=LOCATION
    Netzbetreiber: 1
      - [479] N-ERGIE Netz GmbH

  [LOCATION] Erlanger Straße, 91085 Weisendorf
    Weisendorf, Bayern
    URL: /overview?coordinates=49.625157,10.829115&searchType=LOCATION
    Netzbetreiber: 1
      - [1068] Bayernwerk Netz GmbH

  [LOCATION] Erlanger Straße, 91448 Emskirchen
    Emskirchen, Bayern
    URL: /overview?coordinates=49.552224,10.719114&searchType=LOCATION
    Netzbetreiber: 1
      - [479] N-ERGIE Netz GmbH

  [LOCATION] Erlanger Straße, 48529 Nordhorn
    Nordhorn, Niedersachsen
    URL: /overview?coordinates=52.416117,7.06249&searchType=LOCATION
    Netzbetreiber: 1
      - [7391] nvb Nordhorner Versorgungsbetriebe GmbH

  [LOCATION] Erlanger Straße, 91080 Spardorf
    Spardorf, Bayern
    URL: /overview?coordinates=49.608385,11.053973&searchType=LOCATION
    Netzbetreiber: 1
      - [479] N-ERGIE Netz GmbH
```

The `[VNB]` hit gives the operator ID (`179`) for `operator` and `details`.
Without `--details`, only the result lines are printed.

### Address, as JSON

```console
$ vnbdigital search "Nürnberg Hauptmarkt" --json
```

Shortened to the first of five results:

```json
[
  {
    "_id": "DEGAS00001117620",
    "title": "Hauptmarkt, 90403 Nürnberg, Mittelfranken - Sebald",
    "subtitle": "Nürnberg, Mittelfranken, Bayern",
    "logo": null,
    "url": "/overview?coordinates=49.453983,11.076645&searchType=LOCATION",
    "type": "LOCATION",
    "vnbs": [
      {
        "_id": "479",
        "name": "N-ERGIE Netz GmbH",
        "logo": {
          "url": "https://www.vnbdigital.de/gateway/files?serviceName=vnb&fileId=6390aafd28dbaf066e7cbb34"
        },
        "services": [
          { "type": { "name": "Netzanschluss", "type": "link" }, "activated": true },
          { "type": { "name": "Netzausbauplan", "type": "nap" }, "activated": true },
          { "type": { "name": "Regionalszenario", "type": "region" }, "activated": true },
          { "type": { "name": "Netzdienliche Steuerung", "type": "controlMeasures" }, "activated": false }
        ],
        "bbox": [9.80624007813378, 48.77158688738637, 11.81772451228231, 49.91584900760431],
        "layerUrl": "https://www.vnbdigital.de/mapproxy/geoserver?LAYERS=vnbdigital:VNBGeoFeatures&PROXY_PARAMS=eyJpZHMiOlsiakxZeFJIWG8yZmh0QVdZUG0iLCI4YkVmdDJqaHJIQWpBdzllWiJdLCJzdGF0ZXMiOlsiQUNUSVZFIl19",
        "types": ["Hochspannung", "Mittelspannung", "Niederspannung"],
        "voltageTypes": ["Mittelspannung", "Niederspannung"]
      }
    ]
  }
]
```

`types` lists every voltage level the operator runs anywhere. `voltageTypes`
lists the levels it serves **at this location** (after the voltage filter).

---

## `operator`

```text
vnbdigital operator [--format json|table] [-j/--json] OPERATOR_ID
```

`OPERATOR_ID` is the vnbdigital operator ID, e.g. the `_id` of a `VNB` search
result. Most IDs are short numbers (`179`, `479`, `1068`), a few are random
strings (e.g. `oaboR56jqSt8W4HXi`).

```console
$ vnbdigital operator 179

============================================================
  ESTW - Erlanger Stadtwerke AG
============================================================
  ID:       179
  Adresse:  Äußere Brucker Str. 33, 91052 Erlangen
  Telefon:  09131 / 8230
  Kontakt:  kundenservice@estw.de
  Website:  https://www.estw.de
  Regionen: Bayern
  BBox:     [10.91519122198381, 49.532714468930735, 11.05367485400273, 49.64562988740217]
```

```console
$ vnbdigital operator 179 --json
{
  "_id": "179",
  "name": "ESTW - Erlanger Stadtwerke AG",
  "address": "Äußere Brucker Str. 33",
  "postcode": "91052",
  "city": "Erlangen",
  "phone": "09131 / 8230",
  "contact": "kundenservice@estw.de",
  "website": "https://www.estw.de",
  "layerUrl": "https://www.vnbdigital.de/mapproxy/geoserver?LAYERS=vnbdigital:VNBGeoFeatures&PROXY_PARAMS=eyJpZHMiOlsiaWU4YkhUNllQWVRjd0JzZTYiXSwic3RhdGVzIjpbIkFDVElWRSJdfQ==",
  "bbox": [
    10.91519122198381,
    49.532714468930735,
    11.05367485400273,
    49.64562988740217
  ],
  "regions": [
    {
      "_id": "Tz66ydsjQMNE4pji6",
      "name": "Bayern"
    }
  ]
}
```

An unknown ID prints `Operator '<id>' not found.` and exits with `1`.

---

## `details`

```text
vnbdigital details [--format json|table] [-j/--json] OPERATOR_ID
```

Like `operator`, plus voltage types, description, image and logo, view count,
services and documents. The `publicRequired` flag is only in the `--json`
output; the table does not show it.

```console
$ vnbdigital details 179

============================================================
  ESTW - Erlanger Stadtwerke AG
============================================================
  ID:          179
  Typ:         Mittelspannung, Niederspannung
  Beschreibung: Die Erlanger Stadtwerke (ESTW) sind ein Wirtschaftsunternehmen der Stadt Erlangen. Unternehmensaufgabe ist die
Versorgung der Kunden mit Strom, Wärme, Erdgas und Wasser. Die ESTW sind verantwortlich für die Umsetzung des öffentlichen Personennahverkehrs in Erlangen, betreiben die Erlanger Bäder und erbringen Dienstleistungen im Bereich der Telekommunikation.
  Adresse:     Äußere Brucker Str. 33, 91052 Erlangen
  Telefon:     09131 / 8230
  Kontakt:     kundenservice@estw.de
  Website:     https://www.estw.de
  Bild:        https://www.vnbdigital.de/gateway/files?serviceName=vnb&fileId=63849887e4972bf4e0f2736b
  Logo:        https://www.vnbdigital.de/gateway/files?serviceName=vnb&fileId=6380ac5be4972bf4e0f26da0
  Regionen:    Bayern
  BBox:        [10.91519122198381, 49.532714468930735, 11.05367485400273, 49.64562988740217]

  Dienste (4):
    - Ihr Anschluss an das Erlanger Stromnetz
    - Netzausbauplan
    - Regionalszenario
    - Netzdienliche Steuerung
```

A service without its own `title` is listed by its type name
(`services[].type.name`).

`--json` prints the raw API object. The `services` list from that call, shortened:

```json
"publicRequired": false,
"clicks": null,
"services": [
  {
    "type": {
      "_id": "rrvhavFEtGPAg4uHA",
      "type": "link",
      "name": "Netzanschluss",
      "title": "Der Netzanschluss: Ihre Verbindung zum Stromnetz",
      "description": "Über Ihren Netzanschluss versorgen wir Sie mit Strom …"
    },
    "title": "Ihr Anschluss an das Erlanger Stromnetz"
  },
  {
    "type": {
      "_id": "dB5HCKwc89o9H68rk",
      "type": "nap",
      "name": "Netzausbauplan",
      "title": "Der Netzausbauplan: die Verteilnetze von morgen",
      "description": "Die Energiewende gelingt nur mit dem Ausbau der Stromnetze. …"
    },
    "title": null
  }
],
"documents": []
```

---

## `batch`

```text
vnbdigital batch [--format json|table] [-j/--json] OPERATOR_IDS...
```

Sends one `operator` request per ID. Unknown IDs are reported, not fatal.

```console
$ vnbdigital batch 179 999999999

Results: 1/2 operators found

  [179] ESTW - Erlanger Stadtwerke AG - 91052 Erlangen
  [999999999] not found
```

With `--json` the output is an object keyed by ID; unknown IDs map to `null`.
Repeated IDs are collapsed into one key.

---

## `coordinates`

```text
vnbdigital coordinates [--format json|table] [--voltage TEXT ...] [--nap] [-j/--json] COORDS
```

`COORDS` is `"lat,lon"` (latitude first), for example the value of
`coordinates=` in a `LOCATION` search result URL.

| Option | Effect |
|---|---|
| `--voltage` | Voltage levels to match, repeatable. Values: `Niederspannung`, `Mittelspannung`, `Hochspannung`. Default: `Niederspannung` + `Mittelspannung`. |
| `--nap` | Only operators that publish a Netzausbauplan (network expansion plan). |

The same point with three filters shows how the filter changes the result. The
point 49.5510,11.1101 is in open country between Erlangen and Nürnberg:

```console
$ vnbdigital coordinates "49.5510,11.1101"

============================================================
  Koordinaten: 49.5510,11.1101
============================================================
  Punkt:       lon=11.1101, lat=49.551
  Regionen:    Bayern
  Keine Netzbetreiber gefunden.
```

```console
$ vnbdigital coordinates "49.5510,11.1101" --voltage Hochspannung

============================================================
  Koordinaten: 49.5510,11.1101
============================================================
  Punkt:       lon=11.1101, lat=49.551
  Regionen:    Bayern

  Netzbetreiber (1):
    - N-ERGIE Netz GmbH  [Hochspannung, Mittelspannung, Niederspannung]  (Hochspannung)
```

```console
$ vnbdigital coordinates "49.5510,11.1101" --nap

============================================================
  Koordinaten: 49.5510,11.1101
============================================================
  Punkt:       lon=11.1101, lat=49.551
  Regionen:    Bayern

  Netzbetreiber (1):
    - N-ERGIE Netz GmbH  [Hochspannung, Mittelspannung, Niederspannung]  (Hochspannung)
```

So at this point only the high-voltage grid has an operator. With `--nap` the
API returned the high-voltage operator even though the default filter is
low + medium voltage.

`--json` prints `geometry`, `regions` and `vnbs` as returned by the API. The
`geometry` is only the point you asked for, as GeoJSON `[lon, lat]`:

```json
{
  "geometry": { "type": "Point", "coordinates": [11.1101, 49.551] },
  "regions": [
    {
      "_id": "Tz66ydsjQMNE4pji6",
      "name": "Bayern",
      "slug": "bayern",
      "bbox": [8.977158079631964, 47.270362326828426, 13.835042712163357, 50.56445293669403],
      "layerUrl": "https://www.vnbdigital.de/mapproxy/geoserver?LAYERS=vnbdigital:RegionGeoFeatures&PROXY_PARAMS=…",
      "logo": { "url": "https://www.vnbdigital.de/gateway/files?serviceName=vnb&fileId=638ed9e828dbaf066e7cb9c6" },
      "vnbs": [ { "_id": "7387" }, { "_id": "oaboR56jqSt8W4HXi" }, { "_id": "26" } ]
    }
  ],
  "vnbs": []
}
```

(`regions[].vnbs` is shortened here; for Bayern it lists 221 operator IDs.)

---

## `nsp` / `msp`

```text
vnbdigital nsp [--format json|table] [-j/--json] LOCATION
vnbdigital msp [--format json|table] [-j/--json] LOCATION
```

Shortcuts for "who runs the low-voltage (`nsp`) or medium-voltage (`msp`) grid
here?". `LOCATION` is a 5-digit postcode or a `"lat,lon"` string. For a postcode
the CLI first searches for it and then uses the `POSTCODE` result.

```console
$ vnbdigital nsp 91058

============================================================
  Niederspannung · 91058
============================================================
  [179] ESTW - Erlanger Stadtwerke AG  [Mittelspannung, Niederspannung]  (Niederspannung)
```

```console
$ vnbdigital msp 91058

============================================================
  Mittelspannung · 91058
============================================================
  [179] ESTW - Erlanger Stadtwerke AG  [Mittelspannung, Niederspannung]  (Mittelspannung)
```

```console
$ vnbdigital msp "49.5510,11.1101"

============================================================
  Mittelspannung · 49.5510,11.1101
============================================================
  Kein Netzbetreiber gefunden.
```

`--json` prints a slim list, `[{"id": "179", "name": "ESTW - Erlanger Stadtwerke AG"}]`,
or `[]` when nothing matches. Both cases exit with `0`.

---

## `area`

```text
vnbdigital area [OPTIONS] [OPERATOR_ID]
vnbdigital area --postcode PLZ [OPTIONS]
```

Service area as a GeoJSON polygon, built from the vnbdigital.de map tiles, or
the raw tiles themselves. Needs `pip install "vnbdigital-client[geo]"` (not for
`--raw`). Full description with picture and examples: **[areas.md](areas.md)**.

```console
$ vnbdigital area 179 -q | jq -c '.features[0].geometry.type, .features[0].properties.tiles'
"MultiPolygon"
2
$ vnbdigital area 179 --detail fine -o estw.geojson
$ vnbdigital area --postcode 91058 -o 91058.geojson
$ vnbdigital area 179 -a                       # rough ASCII art on the console
$ vnbdigital area 179 -a -o estw.geojson       # GeoJSON to file, ASCII art on stdout
$ vnbdigital area 179 --raw -o tiles/          # z/x/y.mvt files
$ vnbdigital area 179 --raw -q | tar t         # same as tar stream on stdout
$ vnbdigital area 179 --raw --tile 10/543/349 > tile.mvt
```

---

## `bdew`

```text
vnbdigital bdew [-j/--json] [-d/--details] [--bdew-url TEXT] QUERY
```

Looks up the BDEW code register on [bdew-codes.de](https://bdew-codes.de). This
is a separate service from vnbdigital.de. `QUERY` is either:

- a 6–7-digit **company code** (`CompanyUId`), which returns all market
  functions of the company, or
- a 13-digit **market function code** (BDEW-Code), which returns only that entry.

`--details` fetches address and contact data for each market function (one
extra request each). Personal contact data below is masked; the real output
contains the full name, phone number and e-mail of the contact person.

```console
$ vnbdigital bdew 660188
Suche Unternehmen 660188 …
Unternehmen : A&A Stromallianz GmbH
Code        : 660188
Marktfunktionen (2):
  9903445000000  Lieferant  – <Nachname>, <Vorname>
  9905828000003  Bilanzkreisverantwortlicher  – <Nachname>, <Vorname>
```

```console
$ vnbdigital bdew 9903445000000 --details
Suche BDEW-Code 9903445000000 …
Unternehmen : A&A Stromallianz GmbH
Code        : 660188
Marktfunktionen (1):
  9903445000000  Lieferant  – <Nachname>, <Vorname>
    Adresse : 10119 Berlin
    Website : http://www.stromallianz.de
    Kontakt : <Vorname> <Nachname> (Herr)
    Tel     : +49 30 …
    E-Mail  : …@stromallianz.de
```

```console
$ vnbdigital bdew 9903445000000 --details --json
Suche BDEW-Code 9903445000000 …
{
  "code": 660188,
  "name": "A&A Stromallianz GmbH",
  "market_functions": [
    {
      "id": 141,
      "bdew_code": "9903445000000",
      "function": "Lieferant",
      "contact": "<Nachname>, <Vorname>",
      "details": {
        "street": "",
        "zip": "10119",
        "city": "Berlin",
        "website": "http://www.stromallianz.de",
        "salutation": "Herr",
        "first_name": "<Vorname>",
        "last_name": "<Nachname>",
        "phone": "+49 30 …",
        "fax": "",
        "email": "…@stromallianz.de"
      }
    }
  ]
}
```

The `Suche …` progress line goes to stderr, so `vnbdigital bdew 660188 -j | jq`
works as expected.

How `QUERY` is handled:

| Input | Result |
|---|---|
| 13 digits | market-function lookup |
| 6–7 digits | company-code lookup |
| any other length, or not a number | `Error: …` on stderr, exit `2`, no request is sent |

A company-code lookup downloads the full company list from bdew-codes.de and
filters it locally, so it takes a few seconds.
