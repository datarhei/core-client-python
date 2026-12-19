from functools import partial

from ._http import endpoint_handlers
from ._playout import keyframe_request, keyframe_response as _build_response

_build_request = partial(keyframe_request, False)
sync, asyncio = endpoint_handlers(_build_request, _build_response)
