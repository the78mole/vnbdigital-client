"""Checks against the live vnbdigital.de API.

Skipped unless ``VNBDIGITAL_LIVE=1`` is set, so the normal test run stays
offline. CI runs them in the separate "Live API" job.
"""

import os

import pytest

from vnbdigital_client import VNBDigitalClient

pytestmark = pytest.mark.skipif(
    os.environ.get("VNBDIGITAL_LIVE") != "1",
    reason="live API tests need VNBDIGITAL_LIVE=1",
)


@pytest.fixture(scope="module")
def client() -> VNBDigitalClient:
    return VNBDigitalClient()


def test_known_operator_exists(client: VNBDigitalClient) -> None:
    # Guards the next test: a broken API must not look like "no operator 51".
    op = client.get_operator("179")
    assert op is not None
    assert "Erlanger Stadtwerke" in op.name


def test_operator_51_does_not_exist(client: VNBDigitalClient) -> None:
    # `vnbdigital area 51` never asks the API. That is only safe while no
    # real operator has this ID.
    assert client.get_operator("51") is None
