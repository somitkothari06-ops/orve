"""A JSON response class that can never 500 on a stray NaN/Inf.

This is the structural version of the fix applied ad hoc to /api/analyze and
/api/valuation after the Tata Capital bug (a recently-listed stock's rolling-
window indicators are NaN for early rows; Starlette's default JSONResponse
has allow_nan=False and raises ValueError on any of those reaching the wire).

Setting this as the app's default_response_class makes the guarantee apply
to every endpoint automatically — including ones added later — instead of
relying on each route remembering to call a sanitizer by hand.
"""

import math

from starlette.responses import JSONResponse


def sanitize_for_json(obj):
    """Recursively replace NaN/Inf floats with None (missing, never faked —
    §4.9 of the ORVE data contract)."""
    if isinstance(obj, float):
        return None if (math.isnan(obj) or math.isinf(obj)) else obj
    if isinstance(obj, dict):
        return {k: sanitize_for_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [sanitize_for_json(v) for v in obj]
    return obj


class SafeJSONResponse(JSONResponse):
    def render(self, content) -> bytes:
        return super().render(sanitize_for_json(content))
