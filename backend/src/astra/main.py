from __future__ import annotations

from astra.api.app import create_app
from astra.services.runtime import build_runtime

runtime = build_runtime()
app = create_app(runtime)
