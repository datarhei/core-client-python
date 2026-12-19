from functools import partial

from ._http import endpoint_handlers
from ._playout import errorframe_request, command_response as _build_response

_build_request = partial(errorframe_request, False)
sync, asyncio = endpoint_handlers(_build_request, _build_response)
