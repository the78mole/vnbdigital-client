# Service-area polygons (`vnbdigital area`)

The GraphQL API only returns a **bounding box** for an operator or postcode.
The real outline is only in the map tiles the vnbdigital.de website draws. The
`area` command and `get_operator_area()` / `get_postcode_areas()` load those
tiles, cut out the area and return it as **GeoJSON** (WGS84, `[lon, lat]`).

All output on this page was recorded against the live service on 2026-12-04.

![ESTW grid area and PLZ 91058 as polygons, and the vector tiles they are built from](images/area-estw-179.png)

Left: the result for operator 179 (ESTW) and postcode 91058, compared with the
bbox the API returns. Right: how it is built. Two zoom-10 tiles give the area;
with `--detail fine`, 36 zoom-14 tiles along the border refine it.

The two example files are on GitHub as maps:
[`examples/estw-179.geojson`](examples/estw-179.geojson) and
[`examples/plz-91058.geojson`](examples/plz-91058.geojson).

## Install

Decoding the tiles needs `shapely` and `mapbox-vector-tile`, available as the
optional extra `geo`:

```bash
uv tool install "vnbdigital-client[geo]"   # CLI with uv
pipx install "vnbdigital-client[geo]"      # CLI with pipx
pip install "vnbdigital-client[geo]"       # library
uv add "vnbdigital-client[geo]"            # library in a uv project
uvx --from "vnbdigital-client[geo]" vnbdigital area 179 -a   # run once, no install
```

Already installed without it? Run the same command again (pipx needs
`--force`). All variants, including source checkouts, are in the
[README](https://github.com/the78mole/vnbdigital-client#installation).

`--raw` (undecoded tiles) works without the extra.

## Quick start

```console
$ vnbdigital area 179 > estw.geojson
  Kacheln (coarse): 2/2

$ vnbdigital area 179 --detail fine -o estw.geojson
  Kacheln (coarse): 2/2
  Kacheln (fine): 10/36
  Kacheln (fine): 20/36
  Kacheln (fine): 30/36
  Kacheln (fine): 36/36
Geschrieben: estw.geojson

$ vnbdigital area --postcode 91058 -o 91058.geojson
$ vnbdigital area 479 --voltage Hochspannung -o n-ergie-hs.geojson
```

Progress goes to **stderr** and the GeoJSON to **stdout**, so piping works:

```console
$ vnbdigital area 179 -q | jq '.features[0].properties'
{
  "id": "179",
  "name": "ESTW - Erlanger Stadtwerke AG",
  "kind": "operator",
  "layer": "vnbdigital:VNBGeoFeatures",
  "detail": "coarse",
  "zoom": 10,
  "tiles": 2,
  "source": "vnbdigital.de vector tiles",
  "voltage": "Niederspannung"
}
```

Open the file in [geojson.io](https://geojson.io), QGIS, or any GIS tool, or
load it with `geopandas.read_file("estw.geojson")`.

## Output format

A `FeatureCollection` with one `Feature` per area (one for an operator; one per
matching postcode area for `--postcode`). Shortened:

```json
{
  "type": "FeatureCollection",
  "features": [
    {
      "type": "Feature",
      "properties": {
        "id": "179",
        "name": "ESTW - Erlanger Stadtwerke AG",
        "kind": "operator",
        "layer": "vnbdigital:VNBGeoFeatures",
        "detail": "fine",
        "zoom": 14,
        "tiles": 38,
        "source": "vnbdigital.de vector tiles",
        "voltage": "Niederspannung"
      },
      "bbox": [10.915191, 49.532714, 11.053675, 49.64563],
      "geometry": {
        "type": "MultiPolygon",
        "coordinates": [[[[10.934537, 49.539469], [10.934969, 49.538407], [10.934964, 49.538052], "…"]]]
      }
    }
  ]
}
```

- `geometry` is always a `MultiPolygon`, or `null` if no matching area was found
  (a warning goes to stderr).
- Outer rings run counter-clockwise, holes clockwise (RFC 7946).
- Coordinates have 6 decimals (about 0.1 m).
- For postcodes, `properties` has `code` instead of `voltage`.

## Options

| Option | Default | Meaning |
|---|---|---|
| `OPERATOR_ID` | | Operator ID (e.g. `179`). Either this or `--postcode`. |
| `-p, --postcode PLZ` | | Area of a postcode instead of an operator. |
| `--voltage` | `Niederspannung` | `Niederspannung`, `Mittelspannung`, `Hochspannung` or `all`. Operators only. |
| `--detail` | `coarse` | `coarse`: zoom 10 only. `fine`: plus zoom 14 along the border. |
| `-o, --output` | `-` (stdout) | Output file. With `--raw`: a directory, or `-` for a tar stream. |
| `--raw` | | Undecoded vector tiles instead of GeoJSON. |
| `--zoom` | `10` | Zoom level for `--raw`. |
| `--tile Z/X/Y` | | With `--raw`: only this tile. |
| `-a, --ascii` | | Rough ASCII art of the area on stdout (see below). |
| `-w, --width` | terminal, max. 100 | Width of the ASCII art in characters. |
| `-q, --quiet` | | No progress on stderr. |
| `--delay` | `0.2` | Pause between tile requests in seconds. |

Exit codes: `0` success, `1` unknown operator/postcode or request failure,
`2` invalid arguments.

### `coarse` or `fine`?

| | Operator 179 (ESTW) | |
|---|---|---|
| `--detail coarse` | 2 tiles, 1.6 s, 1 329 points | the tile server thins the border on zoom 10 |
| `--detail fine` | 38 tiles, 8.2 s, 1 935 points | practically full detail |
| Largest deviation | about 5 m (Hausdorff distance 0.00005°) | |

`coarse` is enough for maps and overviews. Use `fine` when you need to decide
for addresses near a border which operator is responsible. For large operators
`fine` needs many more tiles: N-ERGIE (ID 479) already needs 42 tiles on zoom
10 alone.

### Voltage levels

An operator's tiles contain one feature per voltage combination, with a
`properties.voltageTypes` value such as `[Niederspannung, Mittelspannung]`.
`--voltage` keeps only features that contain that level. Example: N-ERGIE high
voltage (`vnbdigital area 479 --voltage Hochspannung`) gave 31 polygons with
25 107 points in 9 s.

## ASCII preview (`-a`, `--ascii`)

A quick look at the area without a map viewer. Without `-o`, the ASCII art
replaces the GeoJSON on stdout. With `-o FILE`, the GeoJSON goes to the file
and the ASCII art to stdout.

```console
$ vnbdigital area 179 -a -w 50 -q
ESTW - Erlanger Stadtwerke AG
+--------------------------------------------------+
|    ::.                                           |
|   :###++:                                        |
|:.:#######.. .                                    |
|.#############+:                                  |
| :++::+########.                                  |
| .:::+#########+.                                 |
| .++###############+.                             |
|  .+#################.     ..:+.                  |
|  .+#################+:::.++###:     .++::+:.     |
|   .############################++++:######+:::.  |
|    +##########################################+. |
|    :##########################################+. |
|    +##########################################+. |
|    ###########################################+:.|
|   .##########################################:.  |
|   .#######################################+..    |
|    +######################################.      |
|   .+#####################################+       |
|   :######################################:       |
| .:+######################################.       |
|.+########################################        |
|:#########################################.       |
|.+#####+##################################:       |
|  .. ...##################################+.      |
|       :##################################:       |
|      .###################################.       |
|       :##################################+.      |
|      .+###################################+.     |
|       +#############+####++++############::.     |
|      :#############+. .::+    ..::+#::+#+.       |
|      ::..::++##++++.               .   ..        |
+--------------------------------------------------+
North up, 10.0 x 12.6 km, 1 char = 0.20 km wide
```

The shade of a character shows how much of its rectangle lies inside the
area: `#` all of it, `+` most, `:` about half, `.` a little, blank nothing.
The proportions are true to scale (north up, characters counted twice as high
as wide), and the last line gives the size and the scale. Several features,
such as `--voltage all` or a postcode with several areas, are drawn as one.

```console
$ vnbdigital area --postcode 91058 -a            # terminal width
$ vnbdigital area 179 -a -o estw.geojson         # GeoJSON to file, preview on screen
```

`--ascii` cannot be combined with `--raw`.

## Raw tiles (`--raw`)

`--raw` writes the Mapbox Vector Tiles exactly as the server sends them,
without decoding. Tiles use Web Mercator (EPSG:900913) and 4096 units per tile;
the file names follow the XYZ scheme.

To a directory:

```console
$ vnbdigital area 179 --raw -o tiles/
  Kacheln (zoom 10): 2/2
2 Kacheln geschrieben nach tiles/<z>/<x>/<y>.mvt
```

As a tar stream to stdout:

```console
$ vnbdigital area 179 --raw -q | tar t
10/543/348.mvt
10/543/349.mvt

$ vnbdigital area 179 --raw -q | tar x -C tiles/
```

A single tile, byte for byte:

```console
$ vnbdigital area 179 --raw --tile 10/543/349 > tile.mvt
$ wc -c tile.mvt
2093 tile.mvt
```

Other zoom levels: `--raw --zoom 14` loads every zoom-14 tile over the bbox
(many more than the `fine` mode, which only takes the border).

What is inside such a tile (decoded with `mapbox-vector-tile`):

```python
>>> import mapbox_vector_tile
>>> tile = mapbox_vector_tile.decode(open("tile.mvt", "rb").read())
>>> layer = tile["VNBGeoFeatures"]
>>> layer["extent"], len(layer["features"])
(4096, 1)
>>> layer["features"][0]["properties"]
{'properties.vnbId': '179', 'properties.geometryArea': 76881561.46779206,
 'state': 'ACTIVE', '_id': 'ie8bHT6YPYTcwBse6', 'type': 'Feature',
 'properties.voltageTypes': '[Niederspannung, Mittelspannung]'}
>>> layer["features"][0]["geometry"]["coordinates"][0][:3]
[[282, 4204], [890, 4204], [892, 4197]]
```

Coordinates are tile units (0–4096, the tile has a buffer beyond that edge). The
`_id` is the feature ID from `PROXY_PARAMS` in the operator's `layerUrl`.
`geometryArea` is the area in m² (here 76.9 km²).

## Python

```python
from vnbdigital_client import VNBDigitalClient
import json

client = VNBDigitalClient()

feature = client.get_operator_area("179", detail="fine")
print(feature["properties"]["name"], feature["geometry"]["type"])
# ESTW - Erlanger Stadtwerke AG MultiPolygon

with open("estw.geojson", "w") as f:
    json.dump(feature, f)

# Postcode areas (list, usually one feature)
areas = client.get_postcode_areas("91058")

# With shapely: area check, point-in-polygon
from shapely.geometry import shape, Point
estw = shape(feature["geometry"])
print(estw.contains(Point(11.0049, 49.5897)))   # Erlangen, Schlossplatz
# True
print(estw.contains(Point(11.0767, 49.4540)))   # Nürnberg, Hauptmarkt
# False
```

Lower-level building blocks are in `vnbdigital_client.geo`:

| Function | Purpose |
|---|---|
| `area_feature(layer_url, bbox, …)` | Any `layerUrl` (operator, postcode, region) to a GeoJSON Feature |
| `raw_tiles(layer_url, bbox, zoom)` | Iterator of `(z, x, y, bytes)`; no extra needed |
| `TileFetcher(delay=0.2).fetch(layer, proxy, x, y, z)` | One raw tile |
| `parse_layer_url(url)` / `decode_proxy_params(p)` | Split and decode a `layerUrl` |
| `tiles_for_bbox(bbox, z)`, `tile_bounds_wgs84(x, y, z)` | Tile math (Web Mercator, XYZ) |

## Notes

- These tiles are an internal part of the vnbdigital.de map, not a documented
  API. They can change without notice.
- Requests run one after another with a 0.2 s pause (`--delay`). Please keep it
  that way for large batches.
- The areas are what vnbdigital.de shows. They are not a legally binding
  statement of which operator is responsible for an address.
