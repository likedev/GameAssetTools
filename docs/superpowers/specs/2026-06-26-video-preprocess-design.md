# Video Preprocess Design

## Goal

Add a local video preprocessing tool for MetaHuman Performance inputs. The tool reduces frame rate, resolution, and bitrate/quality so Unreal Engine 5 MetaHuman skeleton-animation generation can run faster on heavy source footage.

## User Flow

The user opens a new Video Preprocess page, enters an absolute input directory, optionally chooses an output directory, selects a preset or custom settings, and starts processing. The page shows a job summary, per-file results, errors, and output paths. Original videos are never overwritten.

## Backend

- Add a focused Python service module for video discovery, ffmpeg command construction, execution, and result reporting.
- Add a FastAPI router under `/api/video-preprocess`.
- Use `ffmpeg` from PATH when available; otherwise use the bundled executable from `imageio-ffmpeg`.
- Use `ffprobe` when available for richer metadata, but do not require it for processing.
- Keep processing synchronous for the first version. This keeps scope small and works well for small batches; the HTTP request stays open while ffmpeg runs.

## Processing Defaults

- Presets:
  - MetaHuman Fast: 15 fps, 720p max, CRF 30, no audio.
  - Balanced: 30 fps, 1080p max, CRF 26, no audio.
  - Preview Tiny: 15 fps, 480p max, CRF 34, no audio.
- Supported extensions: `.mp4`, `.mov`, `.mkv`, `.avi`, `.webm`, `.m4v`.
- Output directory defaults to `_metahuman_preprocessed` inside the input directory.
- Output filenames append a preset-style suffix, for example `take01_mh15_720p.mp4`.

## Frontend

Add a Vue page that matches the existing admin tool style: left navigation, white panels, compact controls, and Tailwind utility classes. The page should feel like an asset pipeline console rather than a marketing page.

Controls:

- Input directory.
- Output directory.
- Preset selector.
- FPS selector/input.
- Max width and height.
- CRF quality slider.
- Recursive scan toggle.
- Keep audio toggle.
- Dry-run toggle.

Results:

- Total found, processed, skipped, and failed.
- Per-file source, output, status, and message.
- Copyable or selectable output paths.

## Error Handling

- Return clear 400 errors for non-absolute paths, missing input directory, invalid FPS, invalid CRF, and invalid dimensions.
- Per-file ffmpeg failures should not stop the whole batch; collect failures in the result list.
- If no videos are found, return a successful empty summary with a user-facing message.

## Testing

- Unit-test path validation and option normalization.
- Unit-test video discovery, output naming, and ffmpeg command generation without running ffmpeg.
- Unit-test dry-run batch behavior.
- Build the frontend to catch Vue syntax and route integration issues.
