# Forwarding package to maintain compatibility with tests expecting an "app" package.
# This module re-exports the FastAPI instance defined in backend.app.main.

from backend.app.main import app
