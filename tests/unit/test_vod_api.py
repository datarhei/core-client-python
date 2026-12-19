import json

import httpx
import pytest

from core_client import AsyncClient, Client
from core_client.base.models import Error
from core_client.base.models.v3 import PlayoutLoopCommand, PlayoutStatus, Zone, ZoneInfo


@pytest.mark.parametrize("cluster", [False, True])
async def test_zone_crud(cluster):
    base_path = "/api/v3/cluster/zone" if cluster else "/api/v3/zone"
    prefix = "v3_cluster_zone_" if cluster else "v3_zone_"
    zone = {"id": "$default", "limits": {"memory_mbytes": 1024}}
    info = {**zone, "usage": {"cpu_usage": 20.5}, "processes": 2}
    calls = []

    def handle(request):
        body = json.loads(request.content) if request.content else None
        calls.append((request.method, request.url.path, body))
        if request.method == "GET":
            return httpx.Response(200, json=[info] if request.url.path == base_path else info)
        if request.method == "DELETE":
            return httpx.Response(200, json="OK")
        return httpx.Response(200, json=zone)

    async with AsyncClient(base_url="http://core") as client:
        client._async_http_client = httpx.AsyncClient(transport=httpx.MockTransport(handle))
        items = await getattr(client, prefix + "get_list")()
        item = await getattr(client, prefix + "get")(id="$default")
        added = await getattr(client, prefix + "post")(zone=zone)
        updated = await getattr(client, prefix + "put")(id="$default", zone={"limits": zone["limits"]})
        deleted = await getattr(client, prefix + "delete")(id="$default")

    assert len(items) == 1 and items[0] == item
    assert isinstance(item, ZoneInfo)
    assert item.processes == 2 and item.usage.cpu_usage == 20.5
    assert isinstance(added, Zone) and updated == added
    assert deleted == "OK"
    assert [(method, path) for method, path, _ in calls] == [
        ("GET", base_path),
        ("GET", base_path + "/$default"),
        ("POST", base_path),
        ("PUT", base_path + "/$default"),
        ("DELETE", base_path + "/$default"),
    ]
    assert calls[2][2]["id"] == "$default"
    assert calls[3][2]["id"] == ""
    assert calls[3][2]["limits"]["memory_mbytes"] == 1024


@pytest.mark.parametrize("method", ["v3_process_put", "v3_cluster_process_put"])
def test_process_update_preserves_cleanup_filesystem(method):
    rules = [
        {"filesystem": "mem", "pattern": "/a:*.ts", "max_files": 2},
        {"pattern": "mem:/legacy.ts"},
    ]
    config = {"id": "p1", "input": [], "output": [{"address": "-", "cleanup": rules}]}

    def handle(request):
        body = json.loads(request.content)
        first, legacy = body["output"][0]["cleanup"]
        assert first["filesystem"] == "mem"
        assert first["pattern"] == "/a:*.ts"
        assert first["max_files"] == 2
        assert legacy["pattern"] == "mem:/legacy.ts"
        # Current Core sends the combined form in its response.
        first.pop("filesystem")
        first["pattern"] = "mem:/a:*.ts"
        return httpx.Response(200, json=body)

    with Client(base_url="http://core") as client:
        client._http_client = httpx.Client(transport=httpx.MockTransport(handle))
        update = getattr(client, method)
        result = update(id="p1", config=config)
    assert result.output[0].cleanup[0].filesystem is None
    assert result.output[0].cleanup[0].pattern == "mem:/a:*.ts"


@pytest.mark.parametrize("cluster", [False, True])
def test_playout_requests_and_responses(cluster):
    base_path = "/api/v3/cluster/process/" if cluster else "/api/v3/process/"
    prefix = "v3_cluster_process_" if cluster else "v3_process_"
    image = b"\x89PNG\r\n\x1a\n"
    expiry = 1790000000
    calls = []

    def handle(request):
        assert request.url.params["domain"] == "domain&a"
        assert request.url.path.startswith(base_path + "process:main/playout/in 1/")
        action = request.url.path.rsplit("/playout/in 1/", 1)[1]
        calls.append((request.method, action))
        if action == "status":
            return httpx.Response(200, json={"loop_requested": True, "loop_end": expiry})
        if action.startswith("keyframe/"):
            return httpx.Response(200, headers={"content-type": "image/png"}, content=image)
        if action == "loop":
            assert json.loads(request.content) == {"command": "start", "timeout": 30}
        if action == "errorframe/test #.png":
            assert request.headers["content-type"] == "application/octet-stream"
            assert request.content == image
        if action == "reopen" and not cluster:
            return httpx.Response(200, text="OK")
        return httpx.Response(204)

    with Client(base_url="http://core") as client:
        client._http_client = httpx.Client(transport=httpx.MockTransport(handle))
        kwargs = {"id": "process:main", "input_id": "in 1", "domain": "domain&a"}
        status = getattr(client, prefix + "get_playout_input_status")(**kwargs)
        assert (
            getattr(client, prefix + "get_playout_input_keyframe")(**kwargs, input_name="test #.png") == image
        )
        assert (
            getattr(client, prefix + "post_playout_input_errorframe_name")(
                **kwargs, input_name="test #.png", image=image
            )
            is None
        )
        assert getattr(client, prefix + "get_playout_input_errorframe_encode")(**kwargs) is None
        assert getattr(client, prefix + "get_playout_input_reopen")(**kwargs) == (None if cluster else "OK")
        assert (
            getattr(client, prefix + "put_playout_input_loop")(
                **kwargs, command=PlayoutLoopCommand(command="start", timeout=30)
            )
            is None
        )

    assert isinstance(status, PlayoutStatus)
    assert status.loop_requested is True and status.loop_end == expiry
    assert calls == [
        ("GET", "status"),
        ("GET", "keyframe/test #.png"),
        ("POST", "errorframe/test #.png"),
        ("GET", "errorframe/encode"),
        ("GET", "reopen"),
        ("PUT", "loop"),
    ]


def test_playout_plain_text_error():
    with Client(base_url="http://core") as client:
        client._http_client = httpx.Client(
            transport=httpx.MockTransport(lambda request: httpx.Response(503, text="playout unavailable"))
        )
        result = client.v3_process_put_playout_input_loop(id="p1", input_id="i1", command={"command": "stop"})
    assert isinstance(result, Error)
    assert result.code == 503 and result.details == ["playout unavailable"]


def test_node_zone_filter_and_download_filename():
    filename = "München & Berlin.ts"
    disposition = "attachment; filename=stream.ts"

    def handle(request):
        if request.url.path == "/api/v3/cluster/node/node-1/process":
            assert request.url.params["zonepattern"] == "$default & other*"
            return httpx.Response(200, json=[])
        assert request.url.path == "/api/v3/fs/mem/stream.ts"
        assert request.url.params["filename"] == filename
        content = b"file data" if request.method == "GET" else b""
        return httpx.Response(200, headers={"content-disposition": disposition}, content=content)

    with Client(base_url="http://core") as client:
        client._http_client = httpx.Client(transport=httpx.MockTransport(handle))
        assert client.v3_cluster_node_get_process_list(id="node-1", zonepattern="$default & other*") == []
        assert client.v3_fs_get_file(storage="mem", path="stream.ts", filename=filename) == b"file data"
        headers = client.v3_fs_get_file_exists(storage="mem", path="stream.ts", filename=filename)
    assert headers["content-disposition"] == disposition
