"""Tests for service-area polygons from vector tiles."""

import io
import json
import tarfile
from typing import Any, List, Tuple
from unittest.mock import MagicMock, patch

import mapbox_vector_tile
import pytest
from click.testing import CliRunner

from vnbdigital_client import geo
from vnbdigital_client.cli import main
from vnbdigital_client.client import Operator, Postcode, VNBDigitalClient

LAYER_URL = (
    "https://www.vnbdigital.de/mapproxy/geoserver?LAYERS=vnbdigital:VNBGeoFeatures"
    "&PROXY_PARAMS=eyJpZHMiOlsiaWU4YkhUNllQWVRjd0JzZTYiXSwic3RhdGVzIjpbIkFDVElWRSJdfQ=="
)
# Small bbox inside one zoom-10 tile near Erlangen
BBOX = [10.95, 49.55, 11.0, 49.6]


def make_tile() -> bytes:
    """A tile with an NS square of operator 179, an HS square of 179 and one of operator 999."""
    return mapbox_vector_tile.encode(
        [
            {
                "name": "VNBGeoFeatures",
                "features": [
                    {
                        "geometry": "POLYGON ((1000 1000, 3000 1000, 3000 3000, 1000 3000, 1000 1000))",
                        "properties": {
                            "properties.vnbId": "179",
                            "properties.voltageTypes": "Niederspannung",
                        },
                    },
                    {
                        "geometry": "POLYGON ((0 0, 500 0, 500 500, 0 500, 0 0))",
                        "properties": {
                            "properties.vnbId": "179",
                            "properties.voltageTypes": "Hochspannung",
                        },
                    },
                    {
                        "geometry": "POLYGON ((3500 3500, 4000 3500, 4000 4000, 3500 4000, 3500 3500))",
                        "properties": {
                            "properties.vnbId": "999",
                            "properties.voltageTypes": "Niederspannung",
                        },
                    },
                ],
            }
        ]
    )


class FakeFetcher:
    def __init__(self) -> None:
        self.calls: List[Tuple[str, str, int, int, int]] = []
        self.tile = make_tile()

    def fetch(self, layer: str, proxy: str, x: int, y: int, z: int) -> bytes:
        self.calls.append((layer, proxy, x, y, z))
        return self.tile


def _bounds(feature: Any) -> Tuple[float, float, float, float]:
    from shapely.geometry import shape

    return shape(feature["geometry"]).bounds


class TestTileMath:
    def test_tile_index_and_bounds_roundtrip(self) -> None:
        x, y = geo.tile_index(49.57, 10.97, 10)
        assert (x, y) == (543, 349)
        w, s, e, n = geo.tile_bounds_wgs84(x, y, 10)
        assert w <= 10.97 <= e and s <= 49.57 <= n

    def test_tiles_for_bbox(self) -> None:
        assert geo.tiles_for_bbox(BBOX, 10) == [(543, 349)]
        assert len(geo.tiles_for_bbox([10.9, 49.5, 11.1, 49.7], 12)) > 4

    def test_parse_layer_url_and_proxy_params(self) -> None:
        layer, proxy = geo.parse_layer_url(LAYER_URL)
        assert layer == "vnbdigital:VNBGeoFeatures"
        assert geo.decode_proxy_params(proxy) == {
            "ids": ["ie8bHT6YPYTcwBse6"],
            "states": ["ACTIVE"],
        }

    def test_parse_layer_url_rejects_other_urls(self) -> None:
        with pytest.raises(ValueError):
            geo.parse_layer_url("https://example.com/")


class TestAreaFeature:
    def test_filters_operator_and_voltage(self) -> None:
        fetcher = FakeFetcher()
        f = geo.area_feature(
            LAYER_URL,
            BBOX,
            {"id": "179"},
            operator_id="179",
            voltage="Niederspannung",
            fetcher=fetcher,  # type: ignore[arg-type]
        )
        assert f["type"] == "Feature"
        assert f["geometry"]["type"] == "MultiPolygon"
        assert len(f["geometry"]["coordinates"]) == 1  # only the NS square of 179
        w, s, e, n = _bounds(f)
        tw, ts, te, tn = geo.tile_bounds_wgs84(543, 349, 10)
        # the square covers the middle half of the tile
        assert tw < w < e < te and ts < s < n < tn
        assert f["properties"]["tiles"] == 1
        assert f["properties"]["voltage"] == "Niederspannung"
        assert fetcher.calls[0][:2] == (
            "vnbdigital:VNBGeoFeatures",
            geo.parse_layer_url(LAYER_URL)[1],
        )

    def test_all_voltages(self) -> None:
        f = geo.area_feature(
            LAYER_URL,
            BBOX,
            operator_id="179",
            voltage=None,
            fetcher=FakeFetcher(),  # type: ignore[arg-type]
        )
        assert len(f["geometry"]["coordinates"]) == 2

    def test_outer_ring_counter_clockwise_and_closed(self) -> None:
        from shapely.geometry import LinearRing

        f = geo.area_feature(
            LAYER_URL,
            BBOX,
            operator_id="179",
            voltage="Niederspannung",
            fetcher=FakeFetcher(),  # type: ignore[arg-type]
        )
        ring = f["geometry"]["coordinates"][0][0]
        assert ring[0] == ring[-1]
        assert LinearRing(ring).is_ccw

    def test_no_match_gives_null_geometry(self) -> None:
        f = geo.area_feature(
            LAYER_URL,
            BBOX,
            operator_id="12345",
            fetcher=FakeFetcher(),  # type: ignore[arg-type]
        )
        assert f["geometry"] is None

    def test_fine_loads_border_tiles(self) -> None:
        fetcher = FakeFetcher()
        f = geo.area_feature(
            LAYER_URL,
            BBOX,
            operator_id="179",
            voltage="Niederspannung",
            detail="fine",
            fetcher=fetcher,  # type: ignore[arg-type]
        )
        fine_calls = [c for c in fetcher.calls if c[4] == geo.FINE_ZOOM]
        assert fine_calls, "fine pass must load zoom-14 tiles along the border"
        assert f["properties"]["zoom"] == geo.FINE_ZOOM
        assert f["properties"]["tiles"] == 1 + len(fine_calls)
        assert f["geometry"] is not None

    def test_rejects_unknown_detail(self) -> None:
        with pytest.raises(ValueError):
            geo.area_feature(LAYER_URL, BBOX, detail="ultra")

    def test_raw_tiles(self) -> None:
        fetcher = FakeFetcher()
        tiles = list(geo.raw_tiles(LAYER_URL, BBOX, 10, fetcher))  # type: ignore[arg-type]
        assert [(z, x, y) for z, x, y, _ in tiles] == [(10, 543, 349)]
        assert tiles[0][3] == fetcher.tile


class TestAsciiMap:
    def _square(self, w: float, s: float, e: float, n: float) -> Any:
        ring = [[w, s], [e, s], [e, n], [w, n], [w, s]]
        return {"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [ring]}}

    def test_full_square(self) -> None:
        # 0.1 deg lat ~ 0.1 deg lon * cos(0) -> square, 20 wide -> 10 rows
        art = geo.ascii_map([self._square(0, 0, 0.1, 0.1)], width=20)
        lines = art.splitlines()
        assert lines[0] == lines[11] == "+" + "-" * 20 + "+"
        assert all(line == "|" + "#" * 20 + "|" for line in lines[1:11])
        assert lines[12].startswith("North up")

    def test_shades_and_gaps(self) -> None:
        feats = [self._square(0, 0, 0.1, 0.1), self._square(0.2, 0, 0.3, 0.1)]
        art = geo.ascii_map(feats, width=30)
        row = art.splitlines()[5]
        assert row.startswith("|#") and row.endswith("#|")
        assert " " * 5 in row  # the gap between the two squares

    def test_no_geometry(self) -> None:
        assert geo.ascii_map([{"type": "Feature", "geometry": None}]) == ""
        empty = {"type": "MultiPolygon", "coordinates": []}
        assert geo.ascii_map([{"type": "Feature", "geometry": empty}]) == ""

    def test_shade_thresholds(self) -> None:
        # One row of 8 cells, 0.1 deg each. The first cell is half covered
        # (8 of 16 samples inside) and must show ":", not "+".
        half = self._square(0, 0, 0.05, 0.1)
        strip = self._square(0, 0, 0.8, 0.0001)  # widens the bounds, hits no sample
        row = geo.ascii_map([half, strip], width=8).splitlines()[1]
        assert row == "|:       |"

    def test_tall_narrow_area_is_capped(self) -> None:
        art = geo.ascii_map([self._square(0, 0, 0.00001, 1.0)], width=80)
        assert len(art.splitlines()) == geo.ASCII_MAX_HEIGHT + 3


class TestTileFetcher:
    @patch("vnbdigital_client.geo.requests.Session")
    def test_fetch_builds_wms_request(self, session_cls: MagicMock) -> None:
        resp = MagicMock(status_code=200, content=b"abc")
        resp.headers = {"Content-Type": geo.TILE_FORMAT}
        session_cls.return_value.get.return_value = resp
        fetcher = geo.TileFetcher(delay=0)
        assert fetcher.fetch("vnbdigital:VNBGeoFeatures", "P", 543, 349, 10) == b"abc"
        params = session_cls.return_value.get.call_args.kwargs["params"]
        assert params["FORMAT"] == geo.TILE_FORMAT
        assert params["SRS"] == "EPSG:900913"
        assert params["PROXY_PARAMS"] == "P"

    @patch("vnbdigital_client.geo.requests.Session")
    def test_fetch_rejects_non_tile(self, session_cls: MagicMock) -> None:
        resp = MagicMock(status_code=200, content=b"<html>")
        resp.headers = {"Content-Type": "text/html"}
        session_cls.return_value.get.return_value = resp
        with pytest.raises(RuntimeError, match="content type"):
            geo.TileFetcher(delay=0).fetch("L", "P", 1, 1, 1)


OPERATOR = Operator(id="179", name="ESTW", layer_url=LAYER_URL, bbox=BBOX)


class TestClientArea:
    @patch("vnbdigital_client.geo.TileFetcher")
    @patch.object(VNBDigitalClient, "get_operator", return_value=OPERATOR)
    def test_get_operator_area(self, _op: MagicMock, fetcher_cls: MagicMock) -> None:
        fetcher_cls.return_value = FakeFetcher()
        f = VNBDigitalClient().get_operator_area("179")
        assert f is not None
        assert f["properties"]["name"] == "ESTW"
        assert len(f["geometry"]["coordinates"]) == 1

    @patch.object(VNBDigitalClient, "get_operator", return_value=None)
    def test_get_operator_area_unknown(self, _op: MagicMock) -> None:
        assert VNBDigitalClient().get_operator_area("0") is None

    @patch("vnbdigital_client.geo.TileFetcher")
    @patch.object(
        VNBDigitalClient,
        "search_postcode",
        return_value=[
            Postcode(id="pc", name="Erlangen", code="91058", bbox=BBOX, layer_url=LAYER_URL)
        ],
    )
    def test_get_postcode_areas(self, _pc: MagicMock, fetcher_cls: MagicMock) -> None:
        fetcher_cls.return_value = FakeFetcher()
        feats = VNBDigitalClient().get_postcode_areas("91058")
        assert len(feats) == 1
        assert feats[0]["properties"]["code"] == "91058"
        # postcode areas are not filtered by operator or voltage: all three squares
        assert len(feats[0]["geometry"]["coordinates"]) == 3


class TestAreaCommand:
    def _client(self, cls: MagicMock) -> MagicMock:
        client = MagicMock()
        client.timeout = 30
        client.get_operator.return_value = OPERATOR
        cls.return_value = client
        return client

    @patch("vnbdigital_client.geo.TileFetcher", return_value=FakeFetcher())
    @patch("vnbdigital_client.cli.VNBDigitalClient")
    def test_area_geojson_stdout(self, cls: MagicMock, _f: MagicMock) -> None:
        self._client(cls)
        result = CliRunner().invoke(main, ["area", "179", "-q"])
        assert result.exit_code == 0, result.output
        fc = json.loads(result.stdout)
        assert fc["type"] == "FeatureCollection"
        assert fc["features"][0]["geometry"]["type"] == "MultiPolygon"

    @patch("vnbdigital_client.geo.TileFetcher", return_value=FakeFetcher())
    @patch("vnbdigital_client.cli.VNBDigitalClient")
    def test_area_file_output(self, cls: MagicMock, _f: MagicMock, tmp_path: Any) -> None:
        self._client(cls)
        out = tmp_path / "estw.geojson"
        result = CliRunner().invoke(main, ["area", "179", "-o", str(out)])
        assert result.exit_code == 0, result.output
        assert json.loads(out.read_text())["features"][0]["properties"]["id"] == "179"
        assert "Kacheln (coarse): 1/1" in result.output

    @patch("vnbdigital_client.geo.TileFetcher", return_value=FakeFetcher())
    @patch("vnbdigital_client.cli.VNBDigitalClient")
    def test_area_raw_tar_stdout(self, cls: MagicMock, _f: MagicMock) -> None:
        self._client(cls)
        result = CliRunner().invoke(main, ["area", "179", "--raw", "-q"])
        assert result.exit_code == 0
        with tarfile.open(fileobj=io.BytesIO(result.stdout_bytes)) as tar:
            names = tar.getnames()
            assert names == ["10/543/349.mvt"]
            data = tar.extractfile(names[0]).read()  # type: ignore[union-attr]
        assert data == make_tile()

    @patch("vnbdigital_client.geo.TileFetcher", return_value=FakeFetcher())
    @patch("vnbdigital_client.cli.VNBDigitalClient")
    def test_area_raw_directory(self, cls: MagicMock, _f: MagicMock, tmp_path: Any) -> None:
        self._client(cls)
        result = CliRunner().invoke(main, ["area", "179", "--raw", "-o", str(tmp_path / "t")])
        assert result.exit_code == 0
        assert (tmp_path / "t" / "10" / "543" / "349.mvt").read_bytes() == make_tile()

    @patch("vnbdigital_client.geo.TileFetcher", return_value=FakeFetcher())
    @patch("vnbdigital_client.cli.VNBDigitalClient")
    def test_area_raw_single_tile(self, cls: MagicMock, _f: MagicMock) -> None:
        self._client(cls)
        result = CliRunner().invoke(main, ["area", "179", "--raw", "--tile", "10/543/349"])
        assert result.exit_code == 0
        assert result.stdout_bytes == make_tile()

    @patch("vnbdigital_client.geo.TileFetcher", return_value=FakeFetcher())
    @patch("vnbdigital_client.cli.VNBDigitalClient")
    def test_area_ascii_stdout(self, cls: MagicMock, _f: MagicMock) -> None:
        self._client(cls)
        result = CliRunner().invoke(main, ["area", "179", "-a", "-w", "20", "-q"])
        assert result.exit_code == 0, result.output
        lines = result.stdout.splitlines()
        assert lines[0] == "ESTW"
        assert lines[1] == "+" + "-" * 20 + "+"
        assert "#" in result.stdout
        assert "FeatureCollection" not in result.stdout

    @patch("vnbdigital_client.geo.TileFetcher", return_value=FakeFetcher())
    @patch("vnbdigital_client.cli.VNBDigitalClient")
    def test_area_ascii_with_file(self, cls: MagicMock, _f: MagicMock, tmp_path: Any) -> None:
        self._client(cls)
        out = tmp_path / "estw.geojson"
        result = CliRunner().invoke(main, ["area", "179", "--ascii", "-o", str(out), "-q"])
        assert result.exit_code == 0, result.output
        assert json.loads(out.read_text())["type"] == "FeatureCollection"
        assert "#" in result.stdout

    @patch("vnbdigital_client.cli.VNBDigitalClient")
    def test_area_argument_errors(self, cls: MagicMock) -> None:
        self._client(cls)
        runner = CliRunner()
        assert runner.invoke(main, ["area"]).exit_code == 2
        assert runner.invoke(main, ["area", "179", "--postcode", "91058"]).exit_code == 2
        assert runner.invoke(main, ["area", "179", "--tile", "10/1/1"]).exit_code == 2
        assert runner.invoke(main, ["area", "179", "--raw", "-a"]).exit_code == 2

    @patch("vnbdigital_client.cli.VNBDigitalClient")
    def test_area_unknown_operator(self, cls: MagicMock) -> None:
        self._client(cls).get_operator.return_value = None
        result = CliRunner().invoke(main, ["area", "0"])
        assert result.exit_code == 1
        assert "not found" in result.output


def test_printable_strips_control_characters() -> None:
    from vnbdigital_client.cli import _printable

    assert _printable("\x1b[31mESTW\x1b[0m\n") == "[31mESTW[0m"
    assert _printable("Stadtwerke Fürth") == "Stadtwerke Fürth"


@patch("vnbdigital_client.cli.VNBDigitalClient")
def test_area_51(cls: MagicMock) -> None:
    result = CliRunner().invoke(main, ["area", "51"])
    assert result.exit_code == 1
    assert "####" in result.output
    assert "not found" in result.output
    cls.return_value.get_operator.assert_not_called()


@patch.dict("sys.modules", {"shapely": None, "mapbox_vector_tile": None, "numpy": None})
@patch("vnbdigital_client.cli.VNBDigitalClient")
def test_restricted_area_without_geo_extra(cls: MagicMock) -> None:
    result = CliRunner().invoke(main, ["area", "51", "-a"])
    assert result.exit_code == 1, result.output
    assert result.exception is None or isinstance(result.exception, SystemExit)
    assert "####" in result.output
    assert "not found" in result.output


@patch.dict("sys.modules", {"shapely": None, "mapbox_vector_tile": None})
@patch("vnbdigital_client.geo.TileFetcher", return_value=FakeFetcher())
@patch("vnbdigital_client.cli.VNBDigitalClient")
def test_area_ascii_without_geo_extra(cls: MagicMock, _f: MagicMock) -> None:
    cls.return_value.get_operator.return_value = OPERATOR
    cls.return_value.timeout = 30
    result = CliRunner().invoke(main, ["area", "179", "-a", "-q"])
    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit)
    assert 'pip install "vnbdigital-client[geo]"' in result.output


def test_restricted_area_output_unchanged() -> None:
    # Snapshot taken from the former shapely-based rendering.
    from pathlib import Path

    from vnbdigital_client.cli import _restricted_area

    expected = (Path(__file__).parent / "data" / "restricted-area-w40.txt").read_text()
    assert _restricted_area(40) == expected


def test_restricted_area_height_is_capped(monkeypatch: pytest.MonkeyPatch) -> None:
    from vnbdigital_client.cli import _restricted_area

    monkeypatch.setattr(geo, "ASCII_MAX_HEIGHT", 10)
    lines = _restricted_area(1000).splitlines()
    assert len(lines) == 10 + 3
    assert len(lines[0]) < 1000
