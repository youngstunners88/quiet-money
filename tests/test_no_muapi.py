"""Muapi is removed completely (owner order, 2026-12-04). These tests keep it that way."""
from pathlib import Path

import pytest

from faceless import config
from faceless.providers import ProviderUnavailable, _NoMuapiSession

ROOT = Path(__file__).resolve().parent.parent


def test_http_refuses_muapi_hosts():
    with pytest.raises(ProviderUnavailable):
        _NoMuapiSession().get("https://api.muapi.ai/api/v1/models", timeout=1)


def test_the_muapi_module_is_gone():
    assert not (ROOT / "faceless" / "muapi.py").exists()
    with pytest.raises(ImportError):
        from faceless import muapi  # noqa: F401


def test_image_chain_has_no_muapi():
    assert "muapi" not in config.load()["images"]["chain"]
