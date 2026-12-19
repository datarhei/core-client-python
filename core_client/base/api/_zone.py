from urllib.parse import quote

import httpx
from pydantic import TypeAdapter, validate_call

from ...models import Client
from ..models import Error
from ..models.v3 import Zone


def _request(client, method, cluster, retries, timeout, *, id=None, zone=None):
    prefix = "/api/v3/cluster" if cluster else "/api/v3"
    url = f"{client.base_url}{prefix}/zone"
    if id is not None:
        url += "/" + quote(id, safe="")
    return {
        "method": method,
        "url": url,
        "headers": client.headers,
        "timeout": timeout or client.timeout,
        "json": zone.model_dump(mode="json") if zone is not None else None,
    }, retries or client.retries


@validate_call
def list_request(
    cluster: bool, /, client: Client, *, retries: int | None = None, timeout: float | None = None
):
    return _request(client, "get", cluster, retries, timeout)


@validate_call
def detail_request(
    cluster: bool,
    method: str,
    /,
    client: Client,
    id: str,
    *,
    retries: int | None = None,
    timeout: float | None = None,
):
    return _request(client, method, cluster, retries, timeout, id=id)


@validate_call
def add_request(
    cluster: bool,
    /,
    client: Client,
    zone: Zone,
    *,
    retries: int | None = None,
    timeout: float | None = None,
):
    return _request(client, "post", cluster, retries, timeout, zone=zone)


@validate_call
def update_request(
    cluster: bool,
    /,
    client: Client,
    id: str,
    zone: Zone,
    *,
    retries: int | None = None,
    timeout: float | None = None,
):
    return _request(client, "put", cluster, retries, timeout, id=id, zone=zone)


def zone_response(response: httpx.Response, *, model):
    adapter = TypeAdapter(model if response.status_code == 200 else Error)
    return adapter.validate_json(response.content)
