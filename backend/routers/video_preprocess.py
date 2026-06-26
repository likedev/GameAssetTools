from __future__ import annotations

from fastapi import APIRouter, HTTPException

from backend.video_preprocess import (
    VideoPreprocessOptions,
    VideoPreprocessResult,
    preprocess_directory,
)


router = APIRouter(tags=["video_preprocess"])


@router.post("/video-preprocess/run", response_model=VideoPreprocessResult)
def run_video_preprocess(payload: VideoPreprocessOptions):
    try:
        return preprocess_directory(payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
