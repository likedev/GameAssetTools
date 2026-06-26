from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

from pydantic import BaseModel, Field, field_validator


SUPPORTED_VIDEO_EXTENSIONS = {".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v"}
DEFAULT_OUTPUT_DIR_NAME = "_metahuman_preprocessed"


class VideoPreprocessOptions(BaseModel):
    input_dir: str
    output_dir: str | None = None
    fps: int = Field(default=15, ge=1, le=120)
    max_width: int | None = Field(default=1280, ge=16, le=7680)
    max_height: int | None = Field(default=720, ge=16, le=4320)
    crf: int = Field(default=30, ge=0, le=51)
    recursive: bool = False
    keep_audio: bool = False
    dry_run: bool = False
    overwrite: bool = False

    @field_validator("input_dir", "output_dir")
    @classmethod
    def strip_path(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip().strip('"')


class VideoPreprocessItem(BaseModel):
    source: str
    output: str
    status: str
    message: str = ""
    command: list[str] = Field(default_factory=list)


class VideoPreprocessResult(BaseModel):
    input_dir: str
    output_dir: str
    total: int
    processed: int = 0
    planned: int = 0
    skipped: int = 0
    failed: int = 0
    items: list[VideoPreprocessItem] = Field(default_factory=list)
    message: str = ""


def ensure_absolute_dir(path: str, *, must_exist: bool) -> Path:
    normalized = Path(os.path.normpath(path))
    if not normalized.is_absolute():
        raise ValueError("path must be absolute")
    if must_exist and not normalized.exists():
        raise ValueError(f"directory not found: {normalized}")
    if must_exist and not normalized.is_dir():
        raise ValueError(f"path is not a directory: {normalized}")
    return normalized


def discover_videos(input_dir: Path, *, recursive: bool) -> list[Path]:
    pattern = "**/*" if recursive else "*"
    videos = [
        path
        for path in input_dir.glob(pattern)
        if path.is_file() and path.suffix.lower() in SUPPORTED_VIDEO_EXTENSIONS
    ]
    return sorted(videos, key=lambda p: str(p).lower())


def make_output_path(source: Path, output_dir: Path, *, fps: int, max_height: int | None) -> Path:
    height_part = f"{max_height}p" if max_height else "native"
    return output_dir / f"{source.stem}_mh{fps}_{height_part}.mp4"


def build_video_filter(options: VideoPreprocessOptions) -> str:
    filters = [f"fps={options.fps}"]
    if options.max_width and options.max_height:
        filters.append(
            "scale='min({width},iw)':'min({height},ih)':force_original_aspect_ratio=decrease".format(
                width=options.max_width,
                height=options.max_height,
            )
        )
    elif options.max_width:
        filters.append(f"scale='min({options.max_width},iw)':-2")
    elif options.max_height:
        filters.append(f"scale=-2:'min({options.max_height},ih)'")
    return ",".join(filters)


def build_ffmpeg_command(
    source: Path,
    output: Path,
    options: VideoPreprocessOptions,
    *,
    ffmpeg_path: str,
) -> list[str]:
    command = [
        ffmpeg_path,
        "-hide_banner",
        "-loglevel",
        "error",
        "-y" if options.overwrite else "-n",
        "-i",
        str(source),
        "-vf",
        build_video_filter(options),
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        str(options.crf),
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
    ]
    if options.keep_audio:
        command.extend(["-c:a", "aac", "-b:a", "96k"])
    else:
        command.append("-an")
    command.append(str(output))
    return command


def resolve_ffmpeg() -> str:
    path_ffmpeg = shutil.which("ffmpeg")
    if path_ffmpeg:
        return path_ffmpeg

    try:
        import imageio_ffmpeg
    except ImportError as exc:
        raise RuntimeError(
            "ffmpeg not found on PATH and imageio-ffmpeg is not installed"
        ) from exc

    return imageio_ffmpeg.get_ffmpeg_exe()


def preprocess_directory(options: VideoPreprocessOptions) -> VideoPreprocessResult:
    input_dir = ensure_absolute_dir(options.input_dir, must_exist=True)
    output_dir = (
        ensure_absolute_dir(options.output_dir, must_exist=False)
        if options.output_dir
        else input_dir / DEFAULT_OUTPUT_DIR_NAME
    )
    videos = discover_videos(input_dir, recursive=options.recursive)

    result = VideoPreprocessResult(
        input_dir=str(input_dir),
        output_dir=str(output_dir),
        total=len(videos),
        message="No supported videos found." if not videos else "",
    )
    if not videos:
        return result

    ffmpeg_path = "ffmpeg" if options.dry_run else resolve_ffmpeg()
    if not options.dry_run:
        output_dir.mkdir(parents=True, exist_ok=True)

    for source in videos:
        output = make_output_path(
            source,
            output_dir,
            fps=options.fps,
            max_height=options.max_height,
        )
        command = build_ffmpeg_command(source, output, options, ffmpeg_path=ffmpeg_path)

        if output.exists() and not options.overwrite and not options.dry_run:
            result.skipped += 1
            result.items.append(
                VideoPreprocessItem(
                    source=str(source),
                    output=str(output),
                    status="skipped",
                    message="Output already exists.",
                    command=command,
                )
            )
            continue

        if options.dry_run:
            result.planned += 1
            result.items.append(
                VideoPreprocessItem(
                    source=str(source),
                    output=str(output),
                    status="planned",
                    message="Dry run only.",
                    command=command,
                )
            )
            continue

        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        if completed.returncode == 0:
            result.processed += 1
            result.items.append(
                VideoPreprocessItem(
                    source=str(source),
                    output=str(output),
                    status="processed",
                    message="OK",
                    command=command,
                )
            )
        else:
            result.failed += 1
            result.items.append(
                VideoPreprocessItem(
                    source=str(source),
                    output=str(output),
                    status="failed",
                    message=(completed.stderr or completed.stdout or "ffmpeg failed").strip(),
                    command=command,
                )
            )

    return result
