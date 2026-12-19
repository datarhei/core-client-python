from urllib.parse import quote, urlencode

import httpx
from pydantic import ValidationError, validate_call

from ...models import Client
from ..models import Error
from ..models.v3 import PlayoutLoopCommand, PlayoutStatus


def _request(
    client, cluster, method, id, input_id, action, domain, retries, timeout, *, body=None, image=None
):
    prefix = "/api/v3/cluster" if cluster else "/api/v3"
    process_path = f"{prefix}/process/{quote(id, safe='')}/playout/{quote(input_id, safe='')}"
    url = f"{client.base_url}{process_path}/{action}"
    if domain:
        url += "?" + urlencode({"domain": domain})
    headers = client.headers
    if image is not None:
        headers = httpx.Headers(headers)
        headers["content-type"] = "application/octet-stream"
    return {
        "method": method,
        "url": url,
        "headers": headers,
        "timeout": timeout or client.timeout,
        "json": body,
        "content": image,
    }, retries or client.retries


@validate_call
def read_request(
    cluster: bool,
    action: str,
    /,
    client: Client,
    id: str,
    input_id: str,
    retries: int | None = None,
    timeout: float | None = None,
    *,
    domain: str = "",
):
    return _request(client, cluster, "get", id, input_id, action, domain, retries, timeout)


@validate_call
def keyframe_request(
    cluster: bool,
    /,
    client: Client,
    id: str,
    input_id: str,
    input_name: str,
    retries: int | None = None,
    timeout: float | None = None,
    *,
    domain: str = "",
):
    action = "keyframe/" + quote(input_name, safe="/")
    return _request(client, cluster, "get", id, input_id, action, domain, retries, timeout)


@validate_call
def errorframe_request(
    cluster: bool,
    /,
    client: Client,
    id: str,
    input_id: str,
    input_name: str,
    image: bytes,
    retries: int | None = None,
    timeout: float | None = None,
    *,
    domain: str = "",
):
    action = "errorframe/" + quote(input_name, safe="/")
    return _request(client, cluster, "post", id, input_id, action, domain, retries, timeout, image=image)


@validate_call
def loop_request(
    cluster: bool,
    /,
    client: Client,
    id: str,
    input_id: str,
    command: PlayoutLoopCommand,
    retries: int | None = None,
    timeout: float | None = None,
    *,
    domain: str = "",
):
    return _request(
        client,
        cluster,
        "put",
        id,
        input_id,
        "loop",
        domain,
        retries,
        timeout,
        body=command.model_dump(mode="json"),
    )


def _error(response: httpx.Response) -> Error:
    # Local Core can forward plain-text errors from the playout service.
    try:
        return Error.model_validate_json(response.content)
    except ValidationError:
        reason = response.reason_phrase
        return Error(code=response.status_code, message=reason, details=[response.text or reason])


def status_response(response: httpx.Response) -> PlayoutStatus | Error:
    if response.status_code == 200:
        return PlayoutStatus.model_validate_json(response.content)
    return _error(response)


def keyframe_response(response: httpx.Response) -> bytes | Error:
    if response.status_code == 200:
        return response.content
    return _error(response)


def command_response(response: httpx.Response):
    if not response.is_success:
        return _error(response)
    if response.status_code == 204 or not response.content:
        return None
    try:
        return response.json()
    except ValueError:
        return response.text
