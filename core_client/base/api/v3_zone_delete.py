from functools import partial

from ._http import endpoint_handlers
from ._zone import detail_request, zone_response

_build_request = partial(detail_request, False, "delete")
_build_response = partial(zone_response, model=str)
sync, asyncio = endpoint_handlers(_build_request, _build_response)
