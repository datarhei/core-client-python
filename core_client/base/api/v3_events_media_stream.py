"""Async NDJSON stream from ``POST /api/v3/events/media/{type}``."""

from contextlib import aclosing
from urllib.parse import quote, urlencode

from ...models import Client
from ._stream import NDJSON, stream_events


def _build_request(client: Client, type: str, glob: str = ""):
    media_type = quote(type, safe="")
    query = urlencode({"glob": glob})
    return "POST", f"{client.base_url}/api/v3/events/media/{media_type}?{query}", None


async def asyncio_stream(client: Client, *, type: str, glob: str = "", frame: bool = True, model=None):
    """Yield media events as raw lines, framed tuples, or optionally typed tuples."""
    method, url, body = _build_request(client, type=type, glob=glob)
    async with aclosing(stream_events(client, method, url, json=body, frame=frame, accept=NDJSON)) as events:
        async for item in events:
            if model is not None and frame:
                event_type, data = item
                yield event_type, model.model_validate_json(data)
            else:
                yield item
