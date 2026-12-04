"""
Service-area polygons from the vnbdigital.de map tiles.

The GraphQL API only returns a bounding box (``bbox``) and a map URL
(``layerUrl``) for an operator or postcode, never the area itself. The map on
vnbdigital.de draws the areas from Mapbox Vector Tiles that its GeoServer proxy
serves for that ``layerUrl``. This module loads those tiles for the bounding
box, cuts out the matching features, merges them and returns a GeoJSON
``Feature`` with a ``MultiPolygon`` in WGS84 (``[lon, lat]``).

Two levels of detail:

* ``coarse`` (default): all tiles over the bbox on zoom level 10. Few requests,
  but the tile server thins out the borders on that level (deviations of a few
  tens of metres are possible).
* ``fine``: additionally loads the zoom-14 tiles along the border and replaces
  the coarse geometry there. Practically full detail (sub-metre), but needs many
  more requests for large operators.

Needs the optional dependencies ``shapely`` and ``mapbox-vector-tile``::

    pip install "vnbdigital-client[geo]"
"""

from __future__ import annotations

import base64
import json
import math
import time
from typing import Any, Callable, Dict, Iterator, List, Optional, Sequence, Tuple
from urllib.parse import parse_qs, urlparse

import requests

TILE_URL = "https://www.vnbdigital.de/mapproxy/geoserver"
TILE_FORMAT = "application/vnd.mapbox-vector-tile"
COARSE_ZOOM = 10
FINE_ZOOM = 14
EXTENT = 4096
EARTH_RADIUS = 6378137.0
WORLD = 2 * math.pi * EARTH_RADIUS
BORDER_BUFFER_M = 30.0
DECIMALS = 6  # about 0.1 m
DETAIL_LEVELS = ("coarse", "fine")

Box = Tuple[float, float, float, float]
Progress = Callable[[int, int, str], None]


class GeoDependencyError(ImportError):
    """Raised when the optional geo dependencies are missing."""


def _require_geo() -> Tuple[Any, Any]:
    try:
        import mapbox_vector_tile
        import shapely
    except ImportError as exc:  # pragma: no cover - depends on the environment
        raise GeoDependencyError(
            "Polygon support needs the optional dependencies: "
            'pip install "vnbdigital-client[geo]"'
        ) from exc
    return mapbox_vector_tile, shapely


# ---------------------------------------------------------------------------
# Tile geometry (Web Mercator, XYZ)
# ---------------------------------------------------------------------------


def tile_index(lat: float, lon: float, z: int) -> Tuple[int, int]:
    """XYZ tile containing the point."""
    n = 2**z
    lat = max(min(lat, 85.0511), -85.0511)
    x = int((lon + 180.0) / 360.0 * n)
    y = int((1.0 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2.0 * n)
    return min(max(x, 0), n - 1), min(max(y, 0), n - 1)


def tile_bounds_mercator(x: int, y: int, z: int) -> Box:
    """``(west, south, east, north)`` of a tile in metres (EPSG:900913)."""
    size = WORLD / 2**z
    west = -WORLD / 2 + x * size
    north = WORLD / 2 - y * size
    return west, north - size, west + size, north


def mercator_to_wgs84(mx: float, my: float) -> Tuple[float, float]:
    """Web Mercator metres to ``(lon, lat)`` degrees."""
    lon = math.degrees(mx / EARTH_RADIUS)
    lat = math.degrees(2 * math.atan(math.exp(my / EARTH_RADIUS)) - math.pi / 2)
    return lon, lat


def tile_bounds_wgs84(x: int, y: int, z: int) -> Box:
    """``(west, south, east, north)`` of a tile in degrees."""
    w, s, e, n = tile_bounds_mercator(x, y, z)
    lw, ls = mercator_to_wgs84(w, s)
    le, ln = mercator_to_wgs84(e, n)
    return lw, ls, le, ln


def tiles_for_bbox(bbox: Sequence[float], z: int) -> List[Tuple[int, int]]:
    """All tiles on zoom ``z`` that cover ``bbox`` = ``[west, south, east, north]``."""
    w, s, e, n = bbox
    x0, y0 = tile_index(n, w, z)
    x1, y1 = tile_index(s, e, z)
    return [(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)]


# ---------------------------------------------------------------------------
# layerUrl handling
# ---------------------------------------------------------------------------


def parse_layer_url(layer_url: str) -> Tuple[str, str]:
    """Split a ``layerUrl`` into ``(layer_name, proxy_params)``.

    Example: ``("vnbdigital:VNBGeoFeatures", "eyJpZHMiOls...")``.
    """
    query = parse_qs(urlparse(layer_url).query)
    layers = query.get("LAYERS")
    proxy = query.get("PROXY_PARAMS")
    if not layers or not proxy:
        raise ValueError(f"Not a vnbdigital layer URL: {layer_url}")
    return layers[0], proxy[0]


def decode_proxy_params(proxy_params: str) -> Dict[str, Any]:
    """Decode the base64 JSON in ``PROXY_PARAMS``, e.g. ``{"ids": [...], "states": ["ACTIVE"]}``."""
    padded = proxy_params + "=" * (-len(proxy_params) % 4)
    result: Dict[str, Any] = json.loads(base64.b64decode(padded).decode("utf-8"))
    return result


# ---------------------------------------------------------------------------
# Tile download and decoding
# ---------------------------------------------------------------------------


class TileFetcher:
    """Loads vector tiles from the vnbdigital GeoServer proxy, one at a time.

    Args:
        tile_url: Base URL of the tile proxy.
        timeout: HTTP timeout per tile in seconds.
        delay: Minimum pause between two tile requests in seconds.
        retries: Attempts per tile on network errors, HTTP 429 or 5xx.
    """

    def __init__(
        self,
        tile_url: str = TILE_URL,
        timeout: int = 30,
        delay: float = 0.2,
        retries: int = 3,
    ) -> None:
        self.tile_url = tile_url
        self.timeout = timeout
        self.delay = delay
        self.retries = retries
        self.requests = 0
        self._last = 0.0
        self._session = requests.Session()

    def _wait(self) -> None:
        rest = self._last + self.delay - time.monotonic()
        if rest > 0:
            time.sleep(rest)
        self._last = time.monotonic()

    def fetch(self, layer: str, proxy_params: str, x: int, y: int, z: int) -> bytes:
        """Return the raw Mapbox Vector Tile for one XYZ tile."""
        w, s, e, n = tile_bounds_mercator(x, y, z)
        params = {
            "LAYERS": layer,
            "PROXY_PARAMS": proxy_params,
            "SERVICE": "WMS",
            "VERSION": "1.1.1",
            "REQUEST": "GetMap",
            "STYLES": "",
            "FORMAT": TILE_FORMAT,
            "TRANSPARENT": "true",
            "SRS": "EPSG:900913",
            "BBOX": f"{w!r},{s!r},{e!r},{n!r}",
            "WIDTH": "256",
            "HEIGHT": "256",
        }
        last_error: Optional[Exception] = None
        for attempt in range(self.retries):
            self._wait()
            self.requests += 1
            try:
                resp = self._session.get(self.tile_url, params=params, timeout=self.timeout)
                if resp.status_code == 429 or resp.status_code >= 500:
                    raise requests.HTTPError(f"HTTP {resp.status_code}")
                resp.raise_for_status()
            except requests.RequestException as exc:
                last_error = exc
                if attempt < self.retries - 1:
                    time.sleep(2 * 2**attempt)
                continue
            content_type = resp.headers.get("Content-Type", "")
            if not content_type.startswith(TILE_FORMAT):
                raise RuntimeError(f"Unexpected tile content type: {content_type or 'none'}")
            return resp.content
        raise ConnectionError(f"Tile request failed: {last_error}") from last_error


def _to_wgs84(coords: Any, bounds: Box, extent: int) -> Any:
    if isinstance(coords[0], (int, float)):
        w, s, e, n = bounds
        x, y = coords
        return mercator_to_wgs84(w + x / extent * (e - w), s + y / extent * (n - s))
    return [_to_wgs84(c, bounds, extent) for c in coords]


def _matches(props: Dict[str, Any], operator_id: Optional[str], voltage: Optional[str]) -> bool:
    if operator_id is not None:
        vnb_id = props.get("properties.vnbId", props.get("vnbId"))
        if vnb_id is not None and str(vnb_id) != operator_id:
            return False
    if voltage is not None:
        types = props.get("properties.voltageTypes", props.get("voltageTypes"))
        if types is not None and voltage not in str(types):
            return False
    return True


def tile_polygons(
    tile: bytes,
    x: int,
    y: int,
    z: int,
    operator_id: Optional[str] = None,
    voltage: Optional[str] = None,
) -> List[Any]:
    """Decode one tile and return its (multi)polygons in WGS84, clipped to the tile.

    Features whose ``vnbId`` or ``voltageTypes`` properties do not match are
    skipped. Features without these properties (e.g. postcode areas) are kept.
    """
    mvt, shapely = _require_geo()
    from shapely.geometry import shape

    bounds = tile_bounds_mercator(x, y, z)
    box = tile_bounds_wgs84(x, y, z)
    result = []
    for layer in mvt.decode(tile).values():
        extent = layer.get("extent", EXTENT)
        for feature in layer.get("features", []):
            if not _matches(feature.get("properties") or {}, operator_id, voltage):
                continue
            geom = feature.get("geometry") or {}
            if geom.get("type") not in ("Polygon", "MultiPolygon"):
                continue
            g = shape(
                {
                    "type": geom["type"],
                    "coordinates": _to_wgs84(geom["coordinates"], bounds, extent),
                }
            )
            if not g.is_valid:
                g = shapely.make_valid(g)
            g = shapely.clip_by_rect(g, *box)
            if not g.is_empty:
                result.append(g)
    return result


# ---------------------------------------------------------------------------
# Assembling an area
# ---------------------------------------------------------------------------


def _load(
    fetcher: TileFetcher,
    layer: str,
    proxy: str,
    tiles: List[Tuple[int, int]],
    z: int,
    operator_id: Optional[str],
    voltage: Optional[str],
    progress: Optional[Progress],
    label: str,
) -> List[Any]:
    parts: List[Any] = []
    for i, (x, y) in enumerate(tiles, 1):
        parts += tile_polygons(fetcher.fetch(layer, proxy, x, y, z), x, y, z, operator_id, voltage)
        if progress:
            progress(i, len(tiles), label)
    return parts


def _metres_to_degrees(m: float, lat: float) -> float:
    return m / (111320.0 * max(math.cos(math.radians(lat)), 0.1))


def border_tiles(geometry: Any, z: int = FINE_ZOOM) -> List[Tuple[int, int]]:
    """Tiles on zoom ``z`` that a border (outer ring or hole) of ``geometry`` runs through."""
    _, shapely = _require_geo()
    from shapely.geometry import box as rect

    if geometry is None or geometry.is_empty:
        return []
    w, s, e, n = geometry.bounds
    border = geometry.boundary.buffer(_metres_to_degrees(BORDER_BUFFER_M, (s + n) / 2))
    shapely.prepare(border)
    return [
        (x, y)
        for x, y in tiles_for_bbox(border.bounds, z)
        if border.intersects(rect(*tile_bounds_wgs84(x, y, z)))
    ]


def _replace_tiles(coarse: Any, fine_parts: List[Any], tiles: List[Tuple[int, int]], z: int) -> Any:
    from shapely.geometry import box as rect
    from shapely.ops import unary_union

    if not tiles:
        return coarse
    boxes = unary_union([rect(*tile_bounds_wgs84(x, y, z)) for x, y in tiles])
    outside = coarse.difference(boxes)
    parts = [*fine_parts, *([outside] if not outside.is_empty else [])]
    return unary_union(parts) if parts else coarse


def _rounded_ring(coords: Any) -> List[List[float]]:
    points: List[List[float]] = []
    for x, y in coords:
        p = [round(x, DECIMALS), round(y, DECIMALS)]
        if not points or points[-1] != p:
            points.append(p)
    if len(points) > 1 and points[0] == points[-1]:
        points.pop()
    if len(points) < 3:
        return []
    return [*points, points[0]]


def to_multipolygon_coordinates(geometry: Any) -> List[Any]:
    """GeoJSON ``MultiPolygon`` coordinates: outer rings counter-clockwise, holes clockwise."""
    _, shapely = _require_geo()
    from shapely.geometry import Polygon
    from shapely.geometry.polygon import orient

    if geometry is None or geometry.is_empty:
        return []
    if not geometry.is_valid:
        geometry = shapely.make_valid(geometry)
    polygons = []
    for poly in getattr(geometry, "geoms", [geometry]):
        if not isinstance(poly, Polygon) or poly.is_empty:
            continue
        poly = orient(poly, 1.0)
        outer = _rounded_ring(poly.exterior.coords)
        if not outer:
            continue
        holes = [r for r in (_rounded_ring(i.coords) for i in poly.interiors) if r]
        polygons.append([outer, *holes])
    return polygons


def area_feature(
    layer_url: str,
    bbox: Sequence[float],
    properties: Optional[Dict[str, Any]] = None,
    operator_id: Optional[str] = None,
    voltage: Optional[str] = None,
    detail: str = "coarse",
    fetcher: Optional[TileFetcher] = None,
    progress: Optional[Progress] = None,
) -> Dict[str, Any]:
    """Build a GeoJSON ``Feature`` for the area behind ``layer_url``.

    Args:
        layer_url: ``layerUrl`` from the API (operator, postcode or region).
        bbox: ``bbox`` from the API, ``[west, south, east, north]``.
        properties: Extra GeoJSON properties.
        operator_id: Keep only tile features of this operator.
        voltage: Keep only tile features with this voltage level
            (``Niederspannung``, ``Mittelspannung``, ``Hochspannung``).
        detail: ``"coarse"`` (zoom 10) or ``"fine"`` (zoom 10 + zoom 14 along the border).
        fetcher: Tile loader (default: a new :class:`TileFetcher`).
        progress: Callback ``(done, total, label)`` after every tile.

    Returns:
        A GeoJSON ``Feature``. ``geometry`` is ``None`` if no matching area was found.
    """
    if detail not in DETAIL_LEVELS:
        raise ValueError(f"detail must be one of {DETAIL_LEVELS}, not {detail!r}")
    _require_geo()
    from shapely.ops import unary_union

    fetcher = fetcher or TileFetcher()
    layer, proxy = parse_layer_url(layer_url)
    bbox = [float(b) for b in bbox]

    coarse_tiles = tiles_for_bbox(bbox, COARSE_ZOOM)
    parts = _load(
        fetcher, layer, proxy, coarse_tiles, COARSE_ZOOM, operator_id, voltage, progress, "coarse"
    )
    geometry = unary_union(parts) if parts else None
    fine_tiles: List[Tuple[int, int]] = []
    if detail == "fine" and geometry is not None and not geometry.is_empty:
        fine_tiles = border_tiles(geometry, FINE_ZOOM)
        fine = _load(
            fetcher, layer, proxy, fine_tiles, FINE_ZOOM, operator_id, voltage, progress, "fine"
        )
        geometry = _replace_tiles(geometry, fine, fine_tiles, FINE_ZOOM)

    coords = to_multipolygon_coordinates(geometry)
    props: Dict[str, Any] = dict(properties or {})
    props.update(
        {
            "layer": layer,
            "detail": detail,
            "zoom": FINE_ZOOM if detail == "fine" else COARSE_ZOOM,
            "tiles": len(coarse_tiles) + len(fine_tiles),
            "source": "vnbdigital.de vector tiles",
        }
    )
    if voltage:
        props["voltage"] = voltage
    return {
        "type": "Feature",
        "properties": props,
        "bbox": [round(b, DECIMALS) for b in bbox],
        "geometry": {"type": "MultiPolygon", "coordinates": coords} if coords else None,
    }


# ---------------------------------------------------------------------------
# Raw tiles
# ---------------------------------------------------------------------------


def raw_tiles(
    layer_url: str,
    bbox: Sequence[float],
    zoom: int = COARSE_ZOOM,
    fetcher: Optional[TileFetcher] = None,
    progress: Optional[Progress] = None,
) -> Iterator[Tuple[int, int, int, bytes]]:
    """Yield ``(z, x, y, tile_bytes)`` for every tile over ``bbox``, undecoded.

    The bytes are the Mapbox Vector Tiles exactly as the server sends them
    (EPSG:900913 / Web Mercator, 4096 units per tile). This needs no optional
    dependencies.
    """
    fetcher = fetcher or TileFetcher()
    layer, proxy = parse_layer_url(layer_url)
    tiles = tiles_for_bbox([float(b) for b in bbox], zoom)
    for i, (x, y) in enumerate(tiles, 1):
        data = fetcher.fetch(layer, proxy, x, y, zoom)
        if progress:
            progress(i, len(tiles), f"zoom {zoom}")
        yield zoom, x, y, data


# ---------------------------------------------------------------------------
# ASCII preview
# ---------------------------------------------------------------------------

ASCII_SHADES = " .:+#"
ASCII_SAMPLES = 4  # sample points per cell and axis (4 x 4 = 16 per character)
CHAR_ASPECT = 2.0  # a terminal character is about twice as high as wide
ASCII_MAX_HEIGHT = 200  # rows; taller maps are scaled down


def ascii_map(features: Sequence[Dict[str, Any]], width: int = 72) -> str:
    """Render GeoJSON features as a rough ASCII map for the terminal.

    Every character stands for a small rectangle of the area. Its shade says
    how much of that rectangle lies inside the area: ``#`` full, ``+`` mostly,
    ``:`` half, ``.`` a little, blank none. The map keeps the real proportions
    (longitude is scaled by ``cos(latitude)``, and characters are assumed to be
    twice as high as wide). North is up.

    Args:
        features: GeoJSON ``Feature`` dicts, as returned by :func:`area_feature`.
            Features without a geometry are skipped.
        width: Width of the map in characters, without the frame.

    Returns:
        The framed map with a scale line, ending in a newline. An empty string
        if no feature has a geometry.
    """
    _require_geo()
    import numpy as np
    import shapely
    from shapely.geometry import shape
    from shapely.ops import unary_union

    geoms = [shape(f["geometry"]) for f in features if f.get("geometry")]
    geoms = [g for g in geoms if not g.is_empty]
    if not geoms:
        return ""
    geom = unary_union(geoms)
    if geom.is_empty:
        return ""
    west, south, east, north = geom.bounds
    mid_lat = math.radians((south + north) / 2)
    kx = math.cos(mid_lat)
    width = max(int(width), 8)
    span_x = max((east - west) * kx, 1e-9)
    span_y = max(north - south, 1e-9)
    height = max(1, round(width * span_y / span_x / CHAR_ASPECT))
    if height > ASCII_MAX_HEIGHT:
        # Very tall, narrow areas: keep the proportions, shrink the width instead.
        width = max(1, round(width * ASCII_MAX_HEIGHT / height))
        height = ASCII_MAX_HEIGHT

    shapely.prepare(geom)
    n = ASCII_SAMPLES
    cell_w = (east - west) / width
    cell_h = (north - south) / height
    offs = (np.arange(n) + 0.5) / n
    # Sample point grid: rows from north to south, columns from west to east.
    xs = west + (np.arange(width)[:, None] + offs[None, :]).ravel() * cell_w
    ys = north - (np.arange(height)[:, None] + offs[None, :]).ravel() * cell_h
    gx, gy = np.meshgrid(xs, ys)
    inside = shapely.contains_xy(geom, gx, gy).reshape(height, n, width, n)
    share = inside.mean(axis=(1, 3))

    return render_shares(share, width, span_x * 111.32, span_y * 111.32)


def render_shares(share: Sequence[Sequence[float]], width: int, km_x: float, km_y: float) -> str:
    """Frame rows of coverage shares (0..1 per character) as ASCII art.

    Pure Python, so it works without the optional ``geo`` dependencies.
    """
    last = len(ASCII_SHADES) - 1
    lines = []
    for row in share:
        chars = []
        for s in row:
            if s <= 0:
                chars.append(ASCII_SHADES[0])
            elif s >= 1:
                chars.append(ASCII_SHADES[last])
            else:
                chars.append(ASCII_SHADES[min(last - 1, 1 + int(s * (last - 1)))])
        lines.append("|" + "".join(chars).rstrip().ljust(width) + "|")
    border = "+" + "-" * width + "+"
    caption = f"North up, {km_x:.1f} x {km_y:.1f} km, 1 char = {km_x / width:.2f} km wide"
    return "\n".join([border, *lines, border, caption]) + "\n"
