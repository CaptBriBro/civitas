import pytest
from civitas_client.config import ClientConfig
from civitas_client.exceptions import CivitasClientError, ApiError, AuthenticationError, ValidationError
from civitas_client.raw.public import RawPublicClient

def test_client_config_defaults():
    cfg = ClientConfig(base_url="http://localhost:8000")
    assert cfg.base_url == "http://localhost:8000"
    assert cfg.timeout == 30

def test_client_exceptions_hierarchy():
    err = ApiError(404, "Not found")
    assert isinstance(err, CivitasClientError)
    assert err.status_code == 404

def test_raw_public_client_init():
    cfg = ClientConfig(base_url="http://localhost:8000")
    client = RawPublicClient(config=cfg)
    assert client.config.base_url == "http://localhost:8000"
