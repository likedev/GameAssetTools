from __future__ import annotations

import os
import subprocess
from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from config import LOCAL_APP

router = APIRouter(tags=["shell_ops"])


def _norm_abs(p: str) -> str:
    p = os.path.normpath(str(p).strip().strip('"'))
    if not os.path.isabs(p):
        raise HTTPException(status_code=400, detail="path must be absolute")
    return p


def _ensure_exists(p: str) -> None:
    if not os.path.exists(p):
        raise HTTPException(status_code=404, detail="path not found")


class PathPayload(BaseModel):
    path: str


class OpenWithPayload(BaseModel):
    path: str
    app: str


@router.get("/fm/apps")
def list_apps():
    """Expose LOCAL_APP to frontend so it can build dynamic 'Open With' menu."""
    out = []
    for key, info in (LOCAL_APP or {}).items():
        out.append(
            {
                "key": key,
                "exe_path": info.get("exe_path"),
                "icon": info.get("icon_path"),
                "match_keywords": info.get("match_keywords") or [],
            }
        )
    return out


@router.post("/fm/open-in-explorer")
def open_in_explorer(payload: PathPayload):
    p = _norm_abs(payload.path)
    _ensure_exists(p)

    # If dir: open dir; if file: select it
    if os.path.isdir(p):
        subprocess.run(["explorer", p], check=False)
    else:
        subprocess.run(["explorer", "/select,", p], check=False)
    return {"ok": True}


@router.post("/fm/start")
def start_file(payload: PathPayload):
    p = _norm_abs(payload.path)
    _ensure_exists(p)
    if os.path.isdir(p):
        raise HTTPException(status_code=400, detail="path is a directory")

    os.startfile(p)  # Windows only
    return {"ok": True}


@router.post("/fm/open-with")
def open_with(payload: OpenWithPayload):
    p = _norm_abs(payload.path)
    _ensure_exists(p)

    app_key = (payload.app or "").strip()
    app_info = (LOCAL_APP or {}).get(app_key)
    if not app_info:
        raise HTTPException(status_code=404, detail=f"app not found: {app_key}")

    exe_path = app_info.get("exe_path")
    if not exe_path or not os.path.exists(exe_path):
        raise HTTPException(status_code=400, detail=f"exe not found: {exe_path}")

    # Keep parity with Qt: [exe, path]
    subprocess.Popen([exe_path, p], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return {"ok": True}

