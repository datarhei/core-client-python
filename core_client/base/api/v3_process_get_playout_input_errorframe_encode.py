from functools import partial

from ._http import endpoint_handlers
from ._playout import read_request, command_response as _build_response

_build_request = partial(read_request, False, 'errorframe/encode')
sync, asyncio = endpoint_handlers(_build_request, _build_response)
