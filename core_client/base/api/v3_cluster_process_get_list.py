import httpx
from urllib.parse import quote_plus
from ._http import execute_async, execute_sync
from pydantic import TypeAdapter, validate_call

from ...models import Client
from ..models import Error
from ..models.v3 import Process


@validate_call()
def _build_request(
    client: Client,
    domain: str = "",
    filter: str = "",
    reference: str = "",
    id: str = "",
    idpattern: str = "",
    refpattern: str = "",
    ownerpattern: str = "",
    domainpattern: str = "",
    retries: int = None,
    timeout: float = None,
    zonepattern: str = "",
):
    """_summary_
    Args:
        domain: (str): domain to act on
        filter (str): config, state, report, metadata
        reference (str): reference value
        id (str): Comma separated of ids
        idpattern (str): Glob pattern for ids
        refpattern (str): Glob pattern for references
        ownerpattern (str): Glob pattern for owners
        domainpattern (str): Glob pattern for domains
        zonepattern (str): Glob pattern for zones; $default selects the default zone
    """
    if not retries:
        retries = client.retries
    if not timeout:
        timeout = client.timeout
    zone_query = f"&zonepattern={quote_plus(zonepattern)}" if zonepattern else ""
    return {
        "method": "get",
        "url": f"{client.base_url}/api/v3/cluster/process?domain={domain}&filter={filter}&reference={reference}&id={id}&idpattern={idpattern}&refpattern={refpattern}&ownerpattern={ownerpattern}&domainpattern={domainpattern}{zone_query}",
        "headers": client.headers,
        "timeout": timeout,
        "data": None,
        "json": None,
    }, retries


def _build_response(response: httpx.Response):
    if response.status_code == 200:
        response_200 = TypeAdapter(list[Process]).validate_python(response.json())
        return response_200
    else:
        response_error = TypeAdapter(Error).validate_python(response.json())
        return response_error


def sync(client: Client, **kwargs):
    request, retries = _build_request(client, **kwargs)
    response = execute_sync(client, request, retries)
    return _build_response(response=response)


async def asyncio(client: Client, **kwargs):
    request, retries = _build_request(client, **kwargs)
    response = await execute_async(client, request, retries)
    return _build_response(response=response)
