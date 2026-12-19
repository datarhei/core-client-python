from functools import partial

from ..models.v3 import Zone
from ._http import endpoint_handlers
from ._zone import add_request, zone_response

_build_request = partial(add_request, False)
_build_response = partial(zone_response, model=Zone)
sync, asyncio = endpoint_handlers(_build_request, _build_response)
