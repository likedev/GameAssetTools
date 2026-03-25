from __future__ import annotations

import os
import mimetypes

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse

router = APIRouter(tags=["local_file"])


@router.get("/local-file")
def get_local_file(path: str = Query(..., description="Absolute local file path on server")):
    """Stream a local file.

    Important:
    - This endpoint is meant for local/admin usage.
    - We intentionally require *absolute* paths for safety.

    If your DB stores relative cache paths (e.g. b4\\62\\xxx.jpg), you should configure
    IMG_CACHE_BASE_URL and let backend/path_map.py map those to a public URL instead
    of calling this endpoint.
    """

    path = os.path.normpath(path)
    if not os.path.isabs(path):
        raise HTTPException(status_code=400, detail="path must be absolute; configure IMG_CACHE_BASE_URL for relative cache paths")
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail="file not found")
    if not os.path.isfile(path):
        raise HTTPException(status_code=400, detail="not a file")

    media_type, _ = mimetypes.guess_type(path)
    return FileResponse(path, media_type=media_type or "application/octet-stream")
