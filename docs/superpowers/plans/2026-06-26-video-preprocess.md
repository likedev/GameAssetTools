# Video Preprocess Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a local batch video preprocessing tool that reduces FPS, size, and quality for faster UE5 MetaHuman Performance workflows.

**Architecture:** Add a small backend service module that owns video discovery, ffmpeg resolution, command generation, and batch execution. Expose it through a FastAPI router and connect it to a new Vue page in the existing Vite/Tailwind frontend.

**Tech Stack:** Python 3.11, FastAPI, Pydantic, `imageio-ffmpeg`, Vue 3, Vue Router, Tailwind, Axios, lucide-vue-next.

---

## File Structure

- Create `backend/video_preprocess.py`: pure processing functions and dataclasses/Pydantic-friendly models.
- Create `backend/routers/video_preprocess.py`: FastAPI request/response endpoint.
- Modify `backend/app.py`: include the new router.
- Modify `requirements.txt`: add `imageio-ffmpeg`.
- Create `tests/test_video_preprocess.py`: unit tests using `unittest`.
- Modify `fe/src/lib/api.js`: add API call.
- Create `fe/src/pages/VideoPreprocessPage.vue`: full UI.
- Modify `fe/src/main.js`: register route.
- Modify `fe/src/App.vue`: add navigation item.

## Task 1: Backend Processing Core

**Files:**
- Create: `backend/video_preprocess.py`
- Test: `tests/test_video_preprocess.py`

- [ ] **Step 1: Write failing tests for options, discovery, command building, and dry-run**

```python
import tempfile
import unittest
from pathlib import Path

from backend.video_preprocess import (
    VideoPreprocessOptions,
    build_ffmpeg_command,
    discover_videos,
    make_output_path,
    preprocess_directory,
)


class VideoPreprocessTests(unittest.TestCase):
    def test_discovers_supported_videos_non_recursive(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "take01.mp4").write_bytes(b"")
            (root / "take02.mov").write_bytes(b"")
            (root / "notes.txt").write_text("skip", encoding="utf-8")
            nested = root / "nested"
            nested.mkdir()
            (nested / "take03.mp4").write_bytes(b"")

            videos = discover_videos(root, recursive=False)

            self.assertEqual([p.name for p in videos], ["take01.mp4", "take02.mov"])

    def test_output_name_contains_fps_and_size(self):
        source = Path("D:/shots/take01.mov")
        output = make_output_path(source, Path("D:/out"), fps=15, max_height=720)

        self.assertEqual(output.name, "take01_mh15_720p.mp4")

    def test_build_command_drops_audio_and_preserves_aspect_ratio(self):
        opts = VideoPreprocessOptions(input_dir="D:/in", fps=15, max_width=1280, max_height=720, crf=30, keep_audio=False)

        cmd = build_ffmpeg_command(Path("D:/in/a.mov"), Path("D:/out/a.mp4"), opts, ffmpeg_path="ffmpeg")

        joined = " ".join(cmd)
        self.assertIn("-vf", cmd)
        self.assertIn("fps=15", joined)
        self.assertIn("scale='min(1280,iw)':'min(720,ih)':force_original_aspect_ratio=decrease", joined)
        self.assertIn("-an", cmd)
        self.assertIn("-crf", cmd)
        self.assertIn("30", cmd)

    def test_dry_run_returns_planned_files_without_running_ffmpeg(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "take01.mp4").write_bytes(b"")
            opts = VideoPreprocessOptions(input_dir=str(root), fps=15, max_height=720, dry_run=True)

            result = preprocess_directory(opts)

            self.assertEqual(result.total, 1)
            self.assertEqual(result.processed, 0)
            self.assertEqual(result.planned, 1)
            self.assertEqual(result.items[0].status, "planned")
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m unittest tests.test_video_preprocess -v`
Expected: import failure because `backend.video_preprocess` does not exist.

- [ ] **Step 3: Implement processing core**

Implement `VideoPreprocessOptions`, `discover_videos`, `make_output_path`, `build_ffmpeg_command`, and `preprocess_directory`. Resolve ffmpeg through PATH first, then `imageio_ffmpeg.get_ffmpeg_exe()`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m unittest tests.test_video_preprocess -v`
Expected: all tests pass.

## Task 2: FastAPI Endpoint

**Files:**
- Create: `backend/routers/video_preprocess.py`
- Modify: `backend/app.py`

- [ ] **Step 1: Add router**

Create `POST /api/video-preprocess/run` that accepts `VideoPreprocessOptions` and returns the batch result.

- [ ] **Step 2: Include router**

Import `video_preprocess` in `backend/app.py` and call `app.include_router(video_preprocess.router, prefix="/api")`.

- [ ] **Step 3: Smoke test OpenAPI**

Run: `python -c "from backend.app import app; print(any('/api/video-preprocess/run' in r.path for r in app.routes))"`
Expected: `True`.

## Task 3: Frontend API And Page

**Files:**
- Modify: `fe/src/lib/api.js`
- Create: `fe/src/pages/VideoPreprocessPage.vue`
- Modify: `fe/src/main.js`
- Modify: `fe/src/App.vue`

- [ ] **Step 1: Add API helper**

Add `runVideoPreprocess(payload)` that posts to `/api/video-preprocess/run`.

- [ ] **Step 2: Add route and nav item**

Register `/video-preprocess` and add a sidebar item labeled `视频预处理`.

- [ ] **Step 3: Build the page**

Create a two-column Vue tool page with presets, custom parameters, toggles, start button, summary cards, and result table.

- [ ] **Step 4: Build frontend**

Run: `npm run build` in `fe`.
Expected: Vite build succeeds.

## Task 4: Dependency And Verification

**Files:**
- Modify: `requirements.txt`

- [ ] **Step 1: Add dependency**

Add `imageio-ffmpeg==0.6.0` to backend requirements.

- [ ] **Step 2: Verify Python dependency is available**

Run: `python -c "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())"`
Expected: prints a local ffmpeg executable path.

- [ ] **Step 3: Run all available checks**

Run:

```powershell
python -m unittest tests.test_video_preprocess -v
python -c "from backend.app import app; print(any('/api/video-preprocess/run' in r.path for r in app.routes))"
cd fe; npm run build
```

Expected: tests pass, route exists, frontend builds.
