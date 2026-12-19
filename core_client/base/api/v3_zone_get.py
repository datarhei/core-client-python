from functools import partial

from ..models.v3 import ZoneInfo
from ._http import endpoint_handlers
from ._zone import detail_request, zone_response

_build_request = partial(detail_request, False, "get")
_build_response = partial(zone_response, model=ZoneInfo)
sync, asyncio = endpoint_handlers(_build_request, _build_response)
