"""Tests for vnbdigital_client module."""

from unittest.mock import MagicMock, patch

import pytest

from vnbdigital_client import Operator, Postcode, Region, VNBDigitalClient

SAMPLE_VNB_BASIC = {
    "_id": "179",
    "name": "Netz Lübeck GmbH",
    "address": "Geniner Str. 80",
    "postcode": "23560",
    "city": "Lübeck",
    "phone": "+49 451 888-0",
    "contact": "info@netz-luebeck.de",
    "website": "https://www.netz-luebeck.de",
    "layerUrl": "https://www.vnbdigital.de/geoserver/vnb_179/wms",
    "bbox": [10.6, 53.7, 10.9, 54.0],
    "regions": [
        {"_id": "r1", "name": "Schleswig-Holstein"},
    ],
}

SAMPLE_VNB_DETAILED = {
    **SAMPLE_VNB_BASIC,
    "types": ["Strom"],
    "description": "Netzbetreiber in Lübeck",
    "image": {"url": "https://example.com/image.jpg"},
    "logo": {"url": "https://example.com/logo.png"},
    "publicRequired": True,
    "clicks": 42,
    "services": [
        {
            "type": {
                "_id": "s1",
                "type": "strom",
                "name": "Strom",
                "title": "Stromversorgung",
                "description": "Netzanschluss",
            },
            "title": "Stromversorgung",
        }
    ],
    "documents": [
        {"_id": "d1", "name": "Preisblatt", "type": "pdf", "url": "https://example.com/doc.pdf"}
    ],
}


class TestVNBDigitalClient:
    """Test cases for VNBDigitalClient."""

    def test_client_initialization(self) -> None:
        """Test that client initialises with default URL."""
        client = VNBDigitalClient()
        assert client.api_url == VNBDigitalClient.DEFAULT_API_URL
        assert client.timeout == 30

    def test_client_with_custom_url(self) -> None:
        """Test that client can be initialised with a custom URL."""
        custom_url = "https://custom.api/graphql"
        client = VNBDigitalClient(api_url=custom_url)
        assert client.api_url == custom_url

    def test_client_with_custom_timeout(self) -> None:
        """Test that client can be initialised with a custom timeout."""
        client = VNBDigitalClient(timeout=60)
        assert client.timeout == 60

    @patch("vnbdigital_client.client.requests.post")
    def test_get_operator(self, mock_post: MagicMock) -> None:
        """Test get_operator returns an Operator."""
        mock_response = MagicMock()
        mock_response.json.return_value = {"data": {"vnb_vnb": SAMPLE_VNB_BASIC}}
        mock_response.raise_for_status = MagicMock()
        mock_post.return_value = mock_response

        client = VNBDigitalClient()
        op = client.get_operator("179")

        assert op is not None
        assert isinstance(op, Operator)
        assert op.id == "179"
        assert op.name == "Netz Lübeck GmbH"
        assert op.city == "Lübeck"
        assert op.postcode == "23560"
        assert op.website == "https://www.netz-luebeck.de"
        assert len(op.regions) == 1
        assert op.regions[0].name == "Schleswig-Holstein"

    @patch("vnbdigital_client.client.requests.post")
    def test_get_operator_not_found(self, mock_post: MagicMock) -> None:
        """Test get_operator returns None for unknown ID."""
        mock_response = MagicMock()
        mock_response.json.return_value = {"data": {"vnb_vnb": None}}
        mock_response.raise_for_status = MagicMock()
        mock_post.return_value = mock_response

        client = VNBDigitalClient()
        op = client.get_operator("99999")
        assert op is None

    @patch("vnbdigital_client.client.requests.post")
    def test_get_operator_details(self, mock_post: MagicMock) -> None:
        """Test get_operator_details returns detailed Operator."""
        mock_response = MagicMock()
        mock_response.json.return_value = {"data": {"vnb_vnb": SAMPLE_VNB_DETAILED}}
        mock_response.raise_for_status = MagicMock()
        mock_post.return_value = mock_response

        client = VNBDigitalClient()
        op = client.get_operator_details("179")

        assert op is not None
        assert op.types == ["Strom"]
        assert op.description == "Netzbetreiber in Lübeck"
        assert op.image_url == "https://example.com/image.jpg"
        assert op.logo_url == "https://example.com/logo.png"
        assert op.clicks == 42
        assert op.public_required is True
        assert "services" in op.raw
        assert "documents" in op.raw

    @patch("vnbdigital_client.client.requests.post")
    def test_get_operators_batch(self, mock_post: MagicMock) -> None:
        """Test get_operators looks up multiple IDs."""
        mock_response = MagicMock()
        mock_response.raise_for_status = MagicMock()
        # First call returns operator, second returns None
        mock_response.json.side_effect = [
            {"data": {"vnb_vnb": SAMPLE_VNB_BASIC}},
            {"data": {"vnb_vnb": None}},
        ]
        mock_post.return_value = mock_response

        client = VNBDigitalClient()
        results = client.get_operators(["179", "00000"])

        assert results["179"] is not None
        assert results["179"].name == "Netz Lübeck GmbH"
        assert results["00000"] is None

    @patch("vnbdigital_client.client.requests.post")
    def test_graphql_error_raises(self, mock_post: MagicMock) -> None:
        """Test that GraphQL errors raise RuntimeError."""
        mock_response = MagicMock()
        mock_response.json.return_value = {"errors": [{"message": "Something went wrong"}]}
        mock_response.raise_for_status = MagicMock()
        mock_post.return_value = mock_response

        client = VNBDigitalClient()
        with pytest.raises(RuntimeError, match="GraphQL errors"):
            client.get_operator("179")

    @patch("vnbdigital_client.client.requests.post")
    def test_connection_error_raises(self, mock_post: MagicMock) -> None:
        """Test that HTTP errors raise ConnectionError."""
        import requests as req

        mock_post.side_effect = req.ConnectionError("No route to host")

        client = VNBDigitalClient()
        with pytest.raises(ConnectionError, match="HTTP request failed"):
            client.get_operator("179")

    @patch("vnbdigital_client.client.requests.post")
    def test_search_postcode(self, mock_post: MagicMock) -> None:
        """search_postcode uses vnb_search, keeps exact POSTCODE hits, then vnb_postcode."""
        search_resp = MagicMock()
        search_resp.json.return_value = {
            "data": {
                "vnb_search": [
                    {
                        "_id": "soEbJkxB68ZM6Yvdt",
                        "title": "91058",
                        "subtitle": "Erlangen",
                        "logo": None,
                        "url": "/overview?postcodeId=soEbJkxB68ZM6Yvdt",
                        "type": "POSTCODE",
                    },
                    {
                        "_id": "DEPLZ00000007053",
                        "title": "91058",
                        "subtitle": "Bayern",
                        "logo": None,
                        "url": "/overview?coordinates=49.56,11.0",
                        "type": "LOCATION",
                    },
                    {
                        "_id": "other",
                        "title": "91059",
                        "subtitle": "X",
                        "logo": None,
                        "url": "/overview?postcodeId=other",
                        "type": "POSTCODE",
                    },
                ]
            }
        }
        detail_resp = MagicMock()
        detail_resp.json.return_value = {
            "data": {
                "vnb_postcode": {
                    "_id": "soEbJkxB68ZM6Yvdt",
                    "name": "Erlangen",
                    "code": "91058",
                    "bbox": [10.97, 49.53, 11.04, 49.59],
                    "layerUrl": "https://www.vnbdigital.de/mapproxy/geoserver?LAYERS=x",
                }
            }
        }
        mock_post.side_effect = [search_resp, detail_resp]

        client = VNBDigitalClient()
        postcodes = client.search_postcode("91058")

        assert len(postcodes) == 1
        assert postcodes[0].id == "soEbJkxB68ZM6Yvdt"
        assert postcodes[0].code == "91058"
        assert postcodes[0].name == "Erlangen"
        assert postcodes[0].bbox == [10.97, 49.53, 11.04, 49.59]
        assert mock_post.call_count == 2
        second = mock_post.call_args_list[1].kwargs["json"]
        assert "vnb_postcode(" in second["query"]
        assert "vnb_postcodes" not in second["query"]
        assert second["variables"] == {"id": "soEbJkxB68ZM6Yvdt"}

    @patch("vnbdigital_client.client.requests.post")
    def test_search_postcode_not_found(self, mock_post: MagicMock) -> None:
        """search_postcode returns an empty list when no POSTCODE hit matches."""
        mock_response = MagicMock()
        mock_response.json.return_value = {"data": {"vnb_search": []}}
        mock_post.return_value = mock_response

        client = VNBDigitalClient()
        assert client.search_postcode("99999") == []
        assert mock_post.call_count == 1

    def test_client_reads_api_url_from_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """VNBDIGITAL_API_URL is used when no api_url is passed."""
        monkeypatch.setenv("VNBDIGITAL_API_URL", "https://example.test/graphql")
        assert VNBDigitalClient().api_url == "https://example.test/graphql"
        assert VNBDigitalClient(api_url="https://x.test/g").api_url == "https://x.test/g"

    @patch("vnbdigital_client.client.requests.post")
    def test_invalid_json_raises_runtime_error(self, mock_post: MagicMock) -> None:
        """A non-JSON body raises RuntimeError instead of a raw decode error."""
        mock_response = MagicMock()
        mock_response.json.side_effect = ValueError("Expecting value")
        mock_post.return_value = mock_response

        with pytest.raises(RuntimeError, match="Invalid JSON response"):
            VNBDigitalClient().get_operator("179")

    @patch("vnbdigital_client.client.requests.post")
    def test_missing_data_raises_runtime_error(self, mock_post: MagicMock) -> None:
        """A JSON body without a data object is not mistaken for 'not found'."""
        mock_response = MagicMock()
        mock_response.json.return_value = {"message": "gateway timeout"}
        mock_post.return_value = mock_response

        with pytest.raises(RuntimeError, match="missing 'data'"):
            VNBDigitalClient().search("91058")

    @patch("vnbdigital_client.client.requests.post")
    def test_search_by_postcode(self, mock_post: MagicMock) -> None:
        """Test search_by_postcode returns operators in postcode area."""
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "data": {
                "vnb_postcode": {
                    "_id": "soEbJkxB68ZM6Yvdt",
                    "name": "Erlangen",
                    "code": "90158",
                    "bbox": [10.9, 49.5, 11.1, 49.6],
                    "layerUrl": "https://www.vnbdigital.de/geoserver/postcode_90158/wms",
                    "regions": [
                        {
                            "_id": "r1",
                            "name": "Bayern",
                            "logo": {"url": "https://example.com/logo.png"},
                            "bbox": [10.0, 49.0, 12.0, 50.0],
                            "layerUrl": "https://www.vnbdigital.de/geoserver/region_r1/wms",
                            "slug": "bayern",
                            "vnbs": [{"_id": "179"}],
                        }
                    ],
                    "vnbs": [
                        {
                            "_id": "179",
                            "name": "Stadtwerke Erlangen",
                            "logo": {"url": "https://example.com/vnb_logo.png"},
                            "services": [],
                            "bbox": [10.9, 49.5, 11.1, 49.6],
                            "layerUrl": "https://www.vnbdigital.de/geoserver/vnb_179/wms",
                            "types": ["Strom"],
                            "voltageTypes": ["Niederspannung", "Mittelspannung"],
                        }
                    ],
                }
            }
        }
        mock_response.raise_for_status = MagicMock()
        mock_post.return_value = mock_response

        client = VNBDigitalClient()
        result = client.search_by_postcode("soEbJkxB68ZM6Yvdt")

        assert result["_id"] == "soEbJkxB68ZM6Yvdt"
        assert result["code"] == "90158"
        assert len(result["regions"]) == 1
        assert result["regions"][0]["name"] == "Bayern"
        assert len(result["vnbs"]) == 1
        assert result["vnbs"][0]["name"] == "Stadtwerke Erlangen"
        assert result["vnbs"][0]["types"] == ["Strom"]

    @patch("vnbdigital_client.client.requests.post")
    def test_search(self, mock_post: MagicMock) -> None:
        """Test search returns list of SearchResult objects."""
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "data": {
                "vnb_search": [
                    {
                        "_id": "soEbJkxB68ZM6Yvdt",
                        "title": "90158",
                        "subtitle": "Erlangen",
                        "logo": {"url": "https://example.com/logo.png"},
                        "url": "/postcode/soEbJkxB68ZM6Yvdt",
                        "type": "postcode",
                    },
                    {
                        "_id": "vnb123",
                        "title": "Stadtwerke Erlangen",
                        "subtitle": "Strom, Gas",
                        "logo": None,
                        "url": "/vnb/vnb123",
                        "type": "vnb",
                    },
                ]
            }
        }
        mock_response.raise_for_status = MagicMock()
        mock_post.return_value = mock_response

        client = VNBDigitalClient()
        results = client.search("90158")

        assert len(results) == 2
        assert results[0].id == "soEbJkxB68ZM6Yvdt"
        assert results[0].title == "90158"
        assert results[0].subtitle == "Erlangen"
        assert results[0].type == "postcode"
        assert results[0].logo_url == "https://example.com/logo.png"
        assert results[1].id == "vnb123"
        assert results[1].title == "Stadtwerke Erlangen"
        assert results[1].type == "vnb"

    @patch("vnbdigital_client.client.requests.post")
    def test_search_by_coordinates(self, mock_post: MagicMock) -> None:
        """Test search_by_coordinates returns operators for a coordinate pair."""
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "data": {
                "vnb_coordinates": {
                    "geometry": "POINT(11.0 49.5)",
                    "regions": [
                        {
                            "_id": "r1",
                            "name": "Bayern",
                            "logo": None,
                            "bbox": [10.0, 49.0, 12.0, 50.0],
                            "layerUrl": "https://www.vnbdigital.de/geoserver/region_r1/wms",
                            "slug": "bayern",
                            "vnbs": [{"_id": "179"}],
                        }
                    ],
                    "vnbs": [
                        {
                            "_id": "179",
                            "name": "N-ERGIE Netz GmbH",
                            "logo": None,
                            "services": [],
                            "bbox": [10.9, 49.5, 11.1, 49.6],
                            "layerUrl": "https://www.vnbdigital.de/geoserver/vnb_179/wms",
                            "types": ["Strom"],
                            "voltageTypes": ["Niederspannung", "Mittelspannung"],
                        }
                    ],
                }
            }
        }
        mock_response.raise_for_status = MagicMock()
        mock_post.return_value = mock_response

        client = VNBDigitalClient()
        result = client.search_by_coordinates("49.550954,11.110085")

        assert result["geometry"] == "POINT(11.0 49.5)"
        assert len(result["regions"]) == 1
        assert result["regions"][0]["name"] == "Bayern"
        assert len(result["vnbs"]) == 1
        assert result["vnbs"][0]["name"] == "N-ERGIE Netz GmbH"
        assert result["vnbs"][0]["types"] == ["Strom"]

        # Verify the query was called with coordinates + withCoordinates=True
        call_kwargs = mock_post.call_args
        sent_payload = call_kwargs[1]["json"]
        assert sent_payload["variables"]["coordinates"] == "49.550954,11.110085"
        assert sent_payload["variables"]["withCoordinates"] is True
        """Test search returns empty list when no results found."""
        mock_response = MagicMock()
        mock_response.json.return_value = {"data": {"vnb_search": []}}
        mock_response.raise_for_status = MagicMock()
        mock_post.return_value = mock_response

        client = VNBDigitalClient()
        results = client.search("99999")
        assert results == []


class TestOperatorDataclass:
    """Test Operator and Region dataclasses."""

    def test_region_creation(self) -> None:
        r = Region(id="r1", name="Bayern")
        assert r.id == "r1"
        assert r.name == "Bayern"

    def test_postcode_creation(self) -> None:
        pc = Postcode(id="pc1", name="Erlangen", code="90158")
        assert pc.id == "pc1"
        assert pc.name == "Erlangen"
        assert pc.code == "90158"
        assert pc.bbox is None
        assert pc.raw == {}

    def test_search_result_creation(self) -> None:
        from vnbdigital_client.client import SearchResult

        sr = SearchResult(id="sr1", title="Test Result", type="postcode")
        assert sr.id == "sr1"
        assert sr.title == "Test Result"
        assert sr.type == "postcode"
        assert sr.subtitle == ""
        assert sr.logo_url is None
        assert sr.raw == {}

    def test_operator_defaults(self) -> None:
        op = Operator(id="1", name="Test")
        assert op.address == ""
        assert op.types == []
        assert op.regions == []
        assert op.raw == {}
        assert op.bbox is None
