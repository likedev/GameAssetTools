"""New FastAPI entrypoint (keeps old PySide app intact).

Run:
  python -m uvicorn run_backend:app --reload --host 127.0.0.1 --port 8000
"""

from backend.app import app

