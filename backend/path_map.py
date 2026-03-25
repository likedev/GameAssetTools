from __future__ import annotations

import os

from backend.config_backend import settings


def _looks_like_windows_abs(p: str) -> bool:
    # C:\ or C:/
    return len(p) >= 3 and p[1] == ":" and p[2] in ("\\", "/")


def _is_url(p: str) -> bool:
    return p.startswith("http://") or p.startswith("https://")


def _looks_like_local_file_api_url(p: str) -> bool:
    # We only return relative URLs like /api/local-file?... from backend.
    return p.startswith("/api/local-file?") or p.startswith("api/local-file?")


def to_file_url(path: str | None) -> str | None:
    """Convert a path stored in DB to a browser-loadable URL.

    Rules (for local tool, no nginx):
    1) http(s)://...                 -> keep as is
    2) already /api/local-file?...   -> keep as is (avoid double-wrapping)
    3) Windows absolute path         -> /api/local-file?path=...
       - e.g. C:\\a\\b.png, F:/a/b.png
    4) No drive letter + not url     -> treat as relative cache path
       - join settings.IMG_CACHE_ROOT to form absolute path, then /api/local-file
       - e.g. ac\\ea\\xxx.jpg -> F:\\data\\img_cache\\ac\\ea\\xxx.jpg
    """
    if not path:
        return None

    p = str(path).strip()
    if not p:
        return None

    if _is_url(p):
        return p

    # Important: prevent nesting local-file endpoint into itself
    if _looks_like_local_file_api_url(p):
        return p if p.startswith("/") else "/" + p

    # If it's not an absolute windows path, treat as relative cached path.
    if not _looks_like_windows_abs(p) and not p.startswith("/"):
        root = (settings.IMG_CACHE_ROOT or "").strip()
        if root:
            rel = p.lstrip("/\\")
            p = os.path.normpath(os.path.join(root, rel))

    # Normalize for safety
    p = os.path.normpath(p)

    from urllib.parse import quote

    return f"/api/local-file?path={quote(p)}"
