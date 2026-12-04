# Underlying APIs

The client wraps two public services. Neither needs an API key.

| Service | URL | Used for |
|---|---|---|
| vnbdigital.de GraphQL gateway | `POST https://www.vnbdigital.de/gateway/graphql` | everything except `bdew` |
| bdew-codes.de (jTable endpoints) | `POST https://bdew-codes.de/Codenumbers/BDEWCodes/…` | `bdew` / `lookup_bdew_*` |

Samples recorded on **2026-12-04**. The vnbdigital schema is not documented by
its operator and has changed before (`vnb_postcodes` was removed, `vnb_vnb` now
returns an interface), so treat it as unstable.

## vnbdigital.de GraphQL

Request shape:

```bash
curl -s https://www.vnbdigital.de/gateway/graphql \
  -H 'Content-Type: application/json' \
  -d '{"query":"query($s:String!){ vnb_search(searchTerm:$s){ _id title subtitle url type } }","variables":{"s":"91058"}}'
```

### Root fields used by the client

| Field | Arguments | Returns | Client method |
|---|---|---|---|
| `vnb_search` | `searchTerm: String!` | list of `{_id, title, subtitle, logo{url}, url, type}` | `search()` |
| `vnb_vnb` | `id: ID!` | `vnb_Entity` interface; select `... on vnb_VNB { … }` | `get_operator()`, `get_operator_details()` |
| `vnb_postcode` | `id: ID` | postcode with `_id, name, code, bbox, layerUrl, regions(filter), vnbs(filter)` | `search_by_postcode()`, `search_postcode()` |
| `vnb_coordinates` | `coordinates: String` (`"lat,lon"`) | `{geometry, regions(filter), vnbs(filter)}` | `search_by_coordinates()` |
| `vnb_community` | `id: ID` | like `vnb_postcode` | in the query text, but no client method uses it yet |
| ~~`vnb_postcodes`~~ | ~~`code: String!`~~ | removed by vnbdigital.de | no longer used; `search_postcode()` now combines `vnb_search` and `vnb_postcode` |

`vnb_postcode`, `vnb_coordinates` and `vnb_community` share one query
(`DETAIL_QUERY` in `client.py`), switched with the `$withPostcode`,
`$withCoordinates` and `$withCommunity` flags.

### Filter (`vnb_FilterInput`)

Applied to `regions(filter:)` and `vnbs(filter:)`:

```json
{
  "onlyNap": false,
  "voltageTypes": ["Niederspannung", "Mittelspannung"],
  "withRegions": true
}
```

- `voltageTypes`: any of `Niederspannung`, `Mittelspannung`, `Hochspannung`.
  The operator's `voltageTypes` in the answer lists the levels it serves at that
  place, while `types` lists every level it runs anywhere.
- `onlyNap`: only operators with a Netzausbauplan. In our tests this returned a
  high-voltage operator although `voltageTypes` asked for low and medium voltage
  (see `vnbdigital coordinates "49.5510,11.1101" --nap` in the [CLI docs](cli.md#coordinates)).

### Operator fields (`vnb_VNB`)

`_id, name, types, voltageTypes, image{url}, logo{url}, layerUrl, bbox,
description, address, postcode, city, phone, contact, website, publicRequired,
clicks, regions{_id name}, services{type{_id type name title description} title activated},
documents{_id name type url}`.

Service types seen: `link` (Netzanschluss), `nap` (Netzausbauplan), `region`
(Regionalszenario), `controlMeasures` (Netzdienliche Steuerung, § 14a EnWG).

### Geodata

The API does **not** return service-area polygons.

| Field | Content | Example (ESTW, ID 179) |
|---|---|---|
| `bbox` | Bounding rectangle `[west, south, east, north]` in WGS84 degrees | `[10.9152, 49.5327, 11.0537, 49.6456]` |
| `geometry` (only `vnb_coordinates`) | The queried point as GeoJSON `Point`, `[lon, lat]`. Not an area. | `{"type":"Point","coordinates":[11.1101,49.551]}` |
| `layerUrl` | Map-tile URL on vnbdigital's GeoServer proxy, used by the website to draw the area | see below |

A `layerUrl` looks like this:

```text
https://www.vnbdigital.de/mapproxy/geoserver?LAYERS=vnbdigital:VNBGeoFeatures&PROXY_PARAMS=eyJpZHMiOlsiaWU4YkhUNllQWVRjd0JzZTYiXSwic3RhdGVzIjpbIkFDVElWRSJdfQ==
```

`LAYERS` is one of `vnbdigital:VNBGeoFeatures` (operators),
`vnbdigital:PostcodeGeoFeatures` (postcodes) or `vnbdigital:RegionGeoFeatures`
(regions). `PROXY_PARAMS` is base64-encoded JSON naming the features:

```console
$ echo eyJpZHMiOlsiaWU4YkhUNllQWVRjd0JzZTYiXSwic3RhdGVzIjpbIkFDVElWRSJdfQ== | base64 -d
{"ids":["ie8bHT6YPYTcwBse6"],"states":["ACTIVE"]}
```

The website loads Mapbox Vector Tiles from this URL: a WMS `GetMap` request with
`SRS=EPSG:900913`, `FORMAT=application/vnd.mapbox-vector-tile`, `WIDTH=HEIGHT=256`
and the XYZ tile's bounds as `BBOX`. Each feature carries `properties.vnbId`,
`properties.voltageTypes`, `properties.geometryArea` (m²), `state` and `_id`.

The client turns these tiles into GeoJSON polygons with `vnbdigital area` /
`get_operator_area()`, or hands them out raw. See [areas.md](areas.md).

## bdew-codes.de

| Endpoint | Body | Used by |
|---|---|---|
| `GetCompanyList` | form: `jtStartIndex`, `jtPageSize`, `jtSorting`, optional `filter` | both lookup functions |
| `GetBdewCodeListOfCompany?companyId=<Id>` | form: `jtStartIndex`, `jtPageSize` | both lookup functions |
| `BdewCodeDetailInfo` | JSON `{"bdewId": <id>}`, returns an HTML fragment | `lookup_bdew_market_function_detail()` |

All three are under `https://bdew-codes.de/Codenumbers/BDEWCodes/`. The detail
endpoint returns HTML, which the client parses by its German labels (`PLZ`,
`Stadt`, `Telefonnummer`, …).
