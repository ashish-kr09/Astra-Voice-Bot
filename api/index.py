from __future__ import annotations

import os
import sys
from pathlib import Path

# Vercel serverless functions have writable storage only under /tmp.
# Local files (notes, reminders, audit log) are ephemeral there by design.
os.environ.setdefault("ASTRA_DATA_DIR", "/tmp")
os.environ.setdefault("ASTRA_BUS_BACKEND", "memory")

# Make the backend package importable inside the serverless function bundle.
_BACKEND_SRC = Path(__file__).resolve().parents[1] / "backend" / "src"
sys.path.insert(0, str(_BACKEND_SRC))

from astra.api.app import create_app
from astra.services.runtime import build_runtime

runtime = build_runtime()
app = create_app(runtime)
