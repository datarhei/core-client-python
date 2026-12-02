from urllib.parse import parse_qs, urlsplit

import httpx
import pytest

from core_client.base.api import (
    v3_cluster_process_get_list,
    v3_cluster_process_post,
    v3_cluster_process_put,
    v3_process_get_list,
    v3_process_post,
    v3_process_put,
)
from core_client.base.models.v3 import Process, ProcessConfig, ProcessConfigIO
from core_client.models import Client


@pytest.fixture
def client():
    return Client(base_url="http://core", headers={}, retries=3, timeout=10.0)


@pytest.fixture
def config():
    return ProcessConfig(
        input=[ProcessConfigIO(address="input")],
        output=[ProcessConfigIO(address="output")],
        zone="vod-zone",
        metadata={"nullable": None, "nested": {"enabled": True}},
    )


@pytest.mark.parametrize("endpoint", [v3_process_post, v3_cluster_process_post])
def test_create_serializes_zone_and_allows_generated_ids(client, config, endpoint):
    request, _ = endpoint._build_request(client, config=config)

    assert request["json"]["zone"] == "vod-zone"
    assert request["json"]["id"] is None
    assert request["json"]["input"][0]["id"] == ""
    assert request["json"]["output"][0]["id"] == ""
    assert request["json"]["metadata"] == {"nullable": None, "nested": {"enabled": True}}


@pytest.mark.parametrize("endpoint", [v3_process_put, v3_cluster_process_put])
def test_update_serializes_zone(client, config, endpoint):
    request, _ = endpoint._build_request(client, id="process-1", config=config)
    assert request["json"]["zone"] == "vod-zone"


def test_response_preserves_zone_inside_config(config):
    payload = {
        "id": "process-1",
        "created_at": 1,
        "reference": "",
        "type": "ffmpeg",
        "config": {**config.model_dump(), "id": "process-1"},
    }
    process = Process.model_validate(payload)
    assert process.config.zone == "vod-zone"
    assert process.config.metadata["nullable"] is None
    assert "zone" not in process.model_dump()

    response = httpx.Response(200, json=payload["config"])
    assert v3_process_post._build_response(response).zone == "vod-zone"


@pytest.mark.parametrize("endpoint", [v3_process_get_list, v3_cluster_process_get_list])
@pytest.mark.parametrize("pattern", ["$default", "zone a&b*"])
def test_list_encodes_zone_filter(client, endpoint, pattern):
    request, _ = endpoint._build_request(client, zonepattern=pattern)
    assert parse_qs(urlsplit(request["url"]).query)["zonepattern"] == [pattern]


def test_config_without_zone_remains_compatible():
    config = ProcessConfig(input=[{"address": "input"}], output=[{"address": "output"}])
    assert config.zone is None
    assert config.input[0].id == ""
