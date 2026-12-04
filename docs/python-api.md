# Python API reference

Everything below is importable from the top-level package:

```python
from vnbdigital_client import (
    VNBDigitalClient,
    Operator, Region, Postcode, SearchResult,
    lookup_bdew_by_company_code,
    lookup_bdew_by_market_code,
    lookup_bdew_market_function_detail,
)
```

All sample output on this page comes from the live services, recorded on
**2026-12-04**.

## `VNBDigitalClient`

```python
client = VNBDigitalClient(api_url=None, timeout=30)
```

| Argument | Default | Meaning |
|---|---|---|
| `api_url` | `VNBDIGITAL_API_URL` env var, else `https://www.vnbdigital.de/gateway/graphql` | GraphQL endpoint. |
| `timeout` | `30` | HTTP timeout in seconds, per request. |

No API key or login is needed. Every method sends one or more `POST` requests
with a JSON GraphQL body.

**Errors** (all methods):

- `ConnectionError`: network problem or HTTP status ≥ 400.
- `RuntimeError("GraphQL errors: …")`: the API answered with an `errors` list,
  e.g. when the schema changed.
- `RuntimeError("Invalid JSON response …")`: the body is not JSON, e.g. an HTML
  error page with status 200.
- `RuntimeError("Invalid GraphQL response: missing 'data' object")`: the body is
  JSON but has no `data` object.

"Not found" is therefore never an error: it is `None`, `[]` or a result
without operators.

| Method | Returns | GraphQL field |
|---|---|---|
| [`search(term)`](#searchsearch_term) | `list[SearchResult]` | `vnb_search` |
| [`get_operator(id)`](#get_operatoroperator_id) | `Operator \| None` | `vnb_vnb` |
| [`get_operator_details(id)`](#get_operator_detailsoperator_id) | `Operator \| None` | `vnb_vnb` |
| [`get_operators(ids)`](#get_operatorsoperator_ids) | `dict[str, Operator \| None]` | `vnb_vnb` × n |
| [`search_by_postcode(postcode_id, …)`](#search_by_postcodepostcode_id-only_napfalse-voltage_typesnone) | `dict` | `vnb_postcode` |
| [`search_by_coordinates(coords, …)`](#search_by_coordinatescoordinates-only_napfalse-voltage_typesnone) | `dict` | `vnb_coordinates` |
| [`search_postcode(code)`](#search_postcodepostcode) | `list[Postcode]` | `vnb_search` + `vnb_postcode` |
| [`get_operator_area(id, …)`](areas.md#python) | GeoJSON `Feature \| None` | `vnb_vnb` + map tiles (extra `geo`) |
| [`get_postcode_areas(code, …)`](areas.md#python) | `list` of GeoJSON `Feature` | `vnb_search` + `vnb_postcode` + map tiles (extra `geo`) |

---

### `search(search_term)`

Full-text search, the same as the search box on vnbdigital.de.

```python
for r in client.search("91058"):
    print(f"{r.type:9} {r.id:20} {r.title} | {r.subtitle} | {r.url}")
```

```text
POSTCODE  soEbJkxB68ZM6Yvdt    91058 | Erlangen | /overview?postcodeId=soEbJkxB68ZM6Yvdt
LOCATION  DEPLZ00000007053     91058 | Bayern | /overview?coordinates=49.562773,11.004315&searchType=LOCATION
LOCATION  DEGAC00000062880     91058 Erlangen - Bruck | Erlangen, Bayern | /overview?coordinates=49.569764,10.99452&searchType=LOCATION
LOCATION  DEGAC00000062881     91058 Erlangen - Eltersdorf | Erlangen, Bayern | /overview?coordinates=49.550742,10.990045&searchType=LOCATION
LOCATION  DEGAC00000062884     91058 Erlangen - Tennenlohe | Erlangen, Bayern | /overview?coordinates=49.551338,11.023474&searchType=LOCATION
LOCATION  DEGAC00000062882     91058 Erlangen - Erlangen-Süd | Erlangen, Bayern | /overview?coordinates=49.577036,11.016866&searchType=LOCATION
```

Searching for an operator name returns `VNB` hits; their `id` is the operator ID:

```python
>>> client.search("Erlanger Stadtwerke")[0].raw
{'_id': '179',
 'title': 'ESTW - Erlanger Stadtwerke AG',
 'subtitle': 'Niederspannung, Mittelspannung',
 'logo': {'url': 'https://www.vnbdigital.de/gateway/files?serviceName=vnb&fileId=6380ac5be4972bf4e0f26da0'},
 'url': '/vnb/179',
 'type': 'VNB'}
```

Result types seen: `POSTCODE`, `LOCATION`, `VNB`. The search returns at most a
handful of hits (six in the examples above). What to do next with a result:

| `type` | Next call |
|---|---|
| `POSTCODE` | `client.search_by_postcode(r.id)` |
| `LOCATION` | `client.search_by_coordinates(<coordinates from r.url>)` |
| `VNB` | `client.get_operator(r.id)` / `client.get_operator_details(r.id)` |

Extracting the coordinates from a `LOCATION` URL:

```python
from urllib.parse import parse_qs, urlparse

coords = parse_qs(urlparse(r.url).query)["coordinates"][0]   # "49.569764,10.99452"
```

---

### `get_operator(operator_id)`

Basic operator data. Returns `None` for an unknown ID.

```python
op = client.get_operator("179")
print(op.name, "|", op.address, op.postcode, op.city)
print(op.phone, op.contact, op.website)
print([r.name for r in op.regions], op.bbox)
```

```text
ESTW - Erlanger Stadtwerke AG | Äußere Brucker Str. 33 91052 Erlangen
09131 / 8230 kundenservice@estw.de https://www.estw.de
['Bayern'] [10.91519122198381, 49.532714468930735, 11.05367485400273, 49.64562988740217]
```

```python
>>> client.get_operator("999999999") is None
True
```

Fields filled by `get_operator`: `id`, `name`, `address`, `postcode`, `city`,
`phone`, `contact`, `website`, `layer_url`, `bbox`, `regions`. The other
fields stay at their defaults (`None` / `[]`); use `get_operator_details` for
them.

### `get_operator_details(operator_id)`

Same `Operator` type, with every field filled. Services and documents are only
in `op.raw`.

```python
op = client.get_operator_details("179")
print(op.types)            # ['Mittelspannung', 'Niederspannung']
print(op.public_required)  # False
print(op.clicks)           # None
print(op.logo_url)         # https://www.vnbdigital.de/gateway/files?serviceName=vnb&fileId=6380ac5be4972bf4e0f26da0
print(op.image_url)        # https://www.vnbdigital.de/gateway/files?serviceName=vnb&fileId=63849887e4972bf4e0f2736b
print(op.description[:60]) # Die Erlanger Stadtwerke (ESTW) sind ein Wirtschaftsunternehm

for s in op.raw["services"]:
    print(s["type"]["type"], "|", s["type"]["name"], "|", s["title"])
print(op.raw["documents"])
```

```text
link | Netzanschluss | Ihr Anschluss an das Erlanger Stromnetz
nap | Netzausbauplan | None
region | Regionalszenario | None
controlMeasures | Netzdienliche Steuerung | None
[]
```

`services[].type` also has `_id`, `title` and a German `description`.
`documents[]` entries have `_id`, `name`, `type` and `url`.

### `get_operators(operator_ids)`

Calls `get_operator` once per ID, one after the other.

```python
>>> {k: (v.name if v else None) for k, v in client.get_operators(["179", "999999999"]).items()}
{'179': 'ESTW - Erlanger Stadtwerke AG', '999999999': None}
```

---

### `search_by_postcode(postcode_id, only_nap=False, voltage_types=None)`

Operators for a postcode area. `postcode_id` is the internal ID of a `POSTCODE`
search result (`soEbJkxB68ZM6Yvdt` for 91058), **not** the postcode itself.

| Argument | Default | Meaning |
|---|---|---|
| `only_nap` | `False` | Only operators that publish a Netzausbauplan |
| `voltage_types` | `["Niederspannung", "Mittelspannung"]` | Any of `Niederspannung`, `Mittelspannung`, `Hochspannung` |

```python
hit = next(r for r in client.search("91058") if r.type == "POSTCODE")
res = client.search_by_postcode(hit.id)
print(res["_id"], res["code"], res["name"], res["bbox"])
for v in res["vnbs"]:
    print(v["_id"], v["name"], v["voltageTypes"])

res_hs = client.search_by_postcode(hit.id, voltage_types=["Hochspannung"])
for v in res_hs["vnbs"]:
    print(v["_id"], v["name"], v["voltageTypes"])
```

```text
soEbJkxB68ZM6Yvdt 91058 Erlangen [10.9734478, 49.5347825, 11.038938800000002, 49.5856132]
179 ESTW - Erlanger Stadtwerke AG ['Niederspannung', 'Mittelspannung']
1068 Bayernwerk Netz GmbH ['Hochspannung']
```

So in 91058 the ESTW runs the low- and medium-voltage grid and Bayernwerk the
high-voltage grid.

Returned keys: `_id`, `name`, `code`, `bbox`, `layerUrl`, `regions`, `vnbs`.
Each entry in `vnbs`:

```json
{
  "_id": "179",
  "name": "ESTW - Erlanger Stadtwerke AG",
  "logo": { "url": "https://www.vnbdigital.de/gateway/files?serviceName=vnb&fileId=6380ac5be4972bf4e0f26da0" },
  "services": [
    { "type": { "name": "Netzanschluss", "type": "link" }, "activated": true },
    { "type": { "name": "Netzausbauplan", "type": "nap" }, "activated": false },
    { "type": { "name": "Regionalszenario", "type": "region" }, "activated": true },
    { "type": { "name": "Netzdienliche Steuerung", "type": "controlMeasures" }, "activated": false }
  ],
  "bbox": [10.91519122198381, 49.532714468930735, 11.05367485400273, 49.64562988740217],
  "layerUrl": "https://www.vnbdigital.de/mapproxy/geoserver?LAYERS=vnbdigital:VNBGeoFeatures&PROXY_PARAMS=eyJpZHMiOlsiaWU4YkhUNllQWVRjd0JzZTYiXSwic3RhdGVzIjpbIkFDVElWRSJdfQ==",
  "types": ["Mittelspannung", "Niederspannung"],
  "voltageTypes": ["Niederspannung", "Mittelspannung"]
}
```

Each entry in `regions` has `_id`, `name`, `slug`, `logo`, `bbox`, `layerUrl`
and `vnbs` (a list of `{"_id": …}` for **every** operator in that region; 221
for Bayern).

### `search_by_coordinates(coordinates, only_nap=False, voltage_types=None)`

Operators at a point. `coordinates` is a `"lat,lon"` string. Same filter
arguments as `search_by_postcode`.

```python
res = client.search_by_coordinates("49.5510,11.1101")
print(res["geometry"], res["vnbs"])

res = client.search_by_coordinates("49.5510,11.1101", only_nap=True)
print([(v["_id"], v["name"], v["voltageTypes"]) for v in res["vnbs"]])
```

```text
{'type': 'Point', 'coordinates': [11.1101, 49.551]} []
[('479', 'N-ERGIE Netz GmbH', ['Hochspannung'])]
```

Returned keys: `geometry`, `regions`, `vnbs` (same shapes as above).
`geometry` is only the queried point as GeoJSON (`[lon, lat]`). It is **not**
the service-area polygon; see [Geodata](graphql-api.md#geodata).

### `search_postcode(postcode)`

Postcode areas whose code is exactly `postcode`. vnbdigital.de no longer has a
direct lookup by code, so the client runs `search(postcode)`, keeps the
`POSTCODE` hits with that exact title and fetches each with `vnb_postcode`
(one extra request per hit).

```python
for p in client.search_postcode("91058"):
    print(p.id, p.code, p.name, p.bbox)
    print(p.layer_url)
print(client.search_postcode("00000"))
```

```text
soEbJkxB68ZM6Yvdt 91058 Erlangen [10.9734478, 49.5347825, 11.038938800000002, 49.5856132]
https://www.vnbdigital.de/mapproxy/geoserver?LAYERS=vnbdigital:PostcodeGeoFeatures&PROXY_PARAMS=eyJpZHMiOlsic29FYkpreEI2OFpNNll2ZHQiXX0=
[]
```

Pass `p.id` to `search_by_postcode()` to get the operators.

---

### `get_operator_area(operator_id, voltage="Niederspannung", detail="coarse", progress=None, tile_delay=0.2)`

The operator's service area as a GeoJSON `Feature` with a `MultiPolygon`,
assembled from the map tiles. `None` for an unknown ID; `geometry` is `None` if
no area of that voltage level exists. `voltage=None` takes all levels.
Needs `pip install "vnbdigital-client[geo]"`.

### `get_postcode_areas(postcode, detail="coarse", progress=None, tile_delay=0.2)`

The area of a postcode as a list of GeoJSON `Feature` objects (usually one).

See **[areas.md](areas.md)** for the output format, the `coarse` / `fine`
trade-off, raw tiles and a picture.

```python
>>> f = client.get_operator_area("179")
>>> f["properties"]["tiles"], f["geometry"]["type"], len(f["geometry"]["coordinates"])
(2, 'MultiPolygon', 1)
>>> from vnbdigital_client.geo import ascii_map
>>> print(ascii_map([f], width=50))   # rough ASCII art, as in `vnbdigital area -a`
```

---

## Data classes

### `Operator`

| Field | Type | From API field | Filled by |
|---|---|---|---|
| `id` | `str` | `_id` | both |
| `name` | `str` | `name` | both |
| `address`, `postcode`, `city` | `str` | same names | both |
| `phone`, `contact`, `website` | `str \| None` | same names (`contact` is usually an e-mail address) | both |
| `regions` | `list[Region]` | `regions` | both |
| `bbox` | `list[float] \| None` | `bbox`, `[west, south, east, north]` | both |
| `layer_url` | `str \| None` | `layerUrl` | both |
| `types` | `list[str]` | `types` (voltage levels) | details |
| `description` | `str \| None` | `description` | details |
| `image_url`, `logo_url` | `str \| None` | `image.url`, `logo.url` | details |
| `public_required` | `bool \| None` | `publicRequired` | details |
| `clicks` | `int \| None` | `clicks` (`None` in all samples) | details |
| `raw` | `dict` | the whole API object as returned; `services` and `documents` are only in it after `get_operator_details()` | both |

### `Region`

`id: str`, `name: str`. Example: `Region(id='Tz66ydsjQMNE4pji6', name='Bayern')`.

### `SearchResult`

`id`, `title`, `subtitle`, `logo_url`, `url`, `type`, `raw`. See
[`search()`](#searchsearch_term).

### `Postcode`

`id`, `name`, `code`, `bbox`, `layer_url`, `raw`. Returned by
[`search_postcode()`](#search_postcodepostcode).

---

## BDEW functions (bdew-codes.de)

These functions do not use vnbdigital.de. They query the public BDEW code
register at [bdew-codes.de](https://bdew-codes.de). Each takes
`timeout=30` and `base_url=None` (falls back to the `BDEW_LOOKUP_URL`
environment variable, then to `https://bdew-codes.de`). They raise
`requests.HTTPError` on HTTP errors.

Personal contact data (name, phone, e-mail) is masked in the samples below.

### `lookup_bdew_by_company_code(company_uid)`

```python
>>> lookup_bdew_by_company_code(660188)
{'code': 660188,
 'name': 'A&A Stromallianz GmbH',
 'market_functions': [
   {'id': 141, 'bdew_code': '9903445000000', 'function': 'Lieferant', 'contact': '<Nachname>, <Vorname>'},
   {'id': 142, 'bdew_code': '9905828000003', 'function': 'Bilanzkreisverantwortlicher', 'contact': '<Nachname>, <Vorname>'}]}
```

Returns `None` if the company code is unknown. It downloads the full company
list (thousands of records) on every call, so cache the result if you call it
often.

### `lookup_bdew_by_market_code(bdew_code)`

`bdew_code` is a 13-digit string. Returns the company with only the matching
market function, or `None`.

```python
>>> lookup_bdew_by_market_code("9903445000000")
{'code': 660188,
 'name': 'A&A Stromallianz GmbH',
 'market_functions': [
   {'id': 141, 'bdew_code': '9903445000000', 'function': 'Lieferant', 'contact': '<Nachname>, <Vorname>'}]}
```

### `lookup_bdew_market_function_detail(bdew_id)`

`bdew_id` is the `id` of a market function from the two functions above (not
the 13-digit code). Fields that are missing on bdew-codes.de come back as `""`.

```python
>>> lookup_bdew_market_function_detail(141)
{'street': '', 'zip': '10119', 'city': 'Berlin',
 'website': 'http://www.stromallianz.de',
 'salutation': 'Herr', 'first_name': '<Vorname>', 'last_name': '<Nachname>',
 'phone': '+49 30 …', 'fax': '', 'email': '…@stromallianz.de'}
```
