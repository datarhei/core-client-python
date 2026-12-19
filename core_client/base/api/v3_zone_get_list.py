from functools import partial

from ..models.v3 import ZoneInfo
from ._http import endpoint_handlers
from ._zone import list_request, zone_response

_build_request = partial(list_request, False)
_build_response = partial(zone_response, model=list[ZoneInfo])
sync, asyncio = endpoint_handlers(_build_request, _build_response)
