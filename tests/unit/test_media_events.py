from urllib.parse import parse_qs, urlsplit

import httpx
import pytest

from core_client import AsyncClient, Client
from core_client.base.api import _stream
from core_client.base.models.v3 import MediaEvent, MediaEventFile
from core_client.exceptions import CoreAPIError


class MediaStream(httpx.AsyncByteStream):
    def __init__(self, chunks):
        self.chunks = chunks
        self.closed = False

    async def __aiter__(self):
        for chunk in self.chunks:
            yield chunk

    async def aclose(self):
        self.closed = True


def mock_stream(monkeypatch, chunks, *, status=200):
    captured = {}
    stream = MediaStream(chunks)

    def handle(request):
        captured["request"] = request
        return httpx.Response(status, headers={"content-type": "application/x-json-stream"}, stream=stream)

    http_client = httpx.AsyncClient(transport=httpx.MockTransport(handle))
    monkeypatch.setattr(_stream, "_make_stream_client", lambda: http_client)
    return captured, stream


def test_media_event_files_and_legacy_payloads():
    event = MediaEvent.model_validate({
        "action": "list",
        "names": ["/live/a.ts"],
        "files": [{"name": "/live/a.ts", "ts": 1730000000123}],
        "ts": 1730000001000,
    })
    assert isinstance(event.files[0], MediaEventFile)
    assert event.files[0].name == "/live/a.ts"
    assert event.files[0].ts == 1730000000123
    assert event.model_dump()["files"] == [{"name": "/live/a.ts", "ts": 1730000000123}]
    assert MediaEvent.model_validate({"action": "list", "names": ["/old.ts"]}).files is None


def test_media_stream_is_async_only():
    assert hasattr(AsyncClient, "v3_events_media_stream")
    assert not hasattr(Client, "v3_events_media_stream")


async def test_media_stream_typed_events_and_encoded_filter(monkeypatch):
    captured, stream = mock_stream(monkeypatch, [
        b'{"action":"list","names":["/live/a.ts"],'
        b'"files":[{"name":"/live/a.ts","ts":1730000000123}],"ts":1730000001000}\n',
        b'{"action":"keepalive"}\n',
        b'{"action":"update","name":"/live/a.ts","ts":1730000000124}\n',
    ])
    client = AsyncClient(base_url="http://core", access_token="example-token")
    events = [event async for event in client.v3_events_media_stream(
        type="mem", glob="/live/a & b/**", model=MediaEvent
    )]

    request = captured["request"]
    assert request.method == "POST"
    assert request.url.path == "/api/v3/events/media/mem"
    assert parse_qs(urlsplit(str(request.url)).query) == {"glob": ["/live/a & b/**"]}
    assert request.content == b""
    assert request.headers["authorization"] == "Bearer example-token"
    assert request.headers["accept"] == "application/x-json-stream"
    assert [kind for kind, _ in events] == ["message", "message"]
    assert events[0][1].files[0].ts == 1730000000123
    assert events[1][1].action == "update"
    assert stream.closed


async def test_media_stream_raw_mode_retains_keepalive(monkeypatch):
    _, stream = mock_stream(monkeypatch, [b'{"action":"keepalive"}\n', b'{"action":"create"}\n'])
    client = AsyncClient(base_url="http://core")
    events = [event async for event in client.v3_events_media_stream(type="disk", frame=False)]
    assert events == ['{"action":"keepalive"}', '{"action":"create"}']
    assert stream.closed


async def test_media_stream_close_releases_connection(monkeypatch):
    _, stream = mock_stream(monkeypatch, [b'{"action":"list"}\n', b'{"action":"create"}\n'])
    client = AsyncClient(base_url="http://core")
    events = client.v3_events_media_stream(type="mem")
    assert await anext(events) == ("message", '{"action":"list"}')
    await events.aclose()
    assert stream.closed


async def test_media_stream_surfaces_connect_errors(monkeypatch):
    _, stream = mock_stream(monkeypatch, [b'{"code":403,"message":"Forbidden","details":[]}'], status=403)
    client = AsyncClient(base_url="http://core")
    with pytest.raises(CoreAPIError) as error:
        async for _ in client.v3_events_media_stream(type="mem"):
            pass
    assert error.value.code == 403
    assert stream.closed
