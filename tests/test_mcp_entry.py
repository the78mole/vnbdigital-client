"""Tests for the ``vnbdigital-mcp`` entry point (runs without the ``mcp`` extra)."""

import builtins
from unittest.mock import patch

import pytest

from vnbdigital_client import mcp_server

_real_import = builtins.__import__


def _failing_import(missing: str):
    def fake_import(name, *args, **kwargs):
        if name == "vnbdigital_client.mcp_server.server":
            raise ModuleNotFoundError(f"No module named '{missing}'", name=missing)
        return _real_import(name, *args, **kwargs)

    return fake_import


def test_missing_extra_exits_with_install_hint():
    with patch("builtins.__import__", side_effect=_failing_import("mcp")):
        with pytest.raises(SystemExit) as exc:
            mcp_server.main()
    assert "vnbdigital-client[mcp]" in str(exc.value.code)


def test_other_import_errors_are_not_hidden():
    with patch("builtins.__import__", side_effect=_failing_import("pydantic")):
        with pytest.raises(ModuleNotFoundError):
            mcp_server.main()
