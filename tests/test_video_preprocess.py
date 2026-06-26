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
        opts = VideoPreprocessOptions(
            input_dir="D:/in",
            fps=15,
            max_width=1280,
            max_height=720,
            crf=30,
            keep_audio=False,
        )

        cmd = build_ffmpeg_command(
            Path("D:/in/a.mov"),
            Path("D:/out/a.mp4"),
            opts,
            ffmpeg_path="ffmpeg",
        )

        joined = " ".join(cmd)
        self.assertIn("-vf", cmd)
        self.assertIn("fps=15", joined)
        self.assertIn(
            "scale='min(1280,iw)':'min(720,ih)':force_original_aspect_ratio=decrease",
            joined,
        )
        self.assertIn("-an", cmd)
        self.assertIn("-crf", cmd)
        self.assertIn("30", cmd)

    def test_dry_run_returns_planned_files_without_running_ffmpeg(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "take01.mp4").write_bytes(b"")
            opts = VideoPreprocessOptions(
                input_dir=str(root),
                fps=15,
                max_height=720,
                dry_run=True,
            )

            result = preprocess_directory(opts)

            self.assertEqual(result.total, 1)
            self.assertEqual(result.processed, 0)
            self.assertEqual(result.planned, 1)
            self.assertEqual(result.items[0].status, "planned")
            self.assertFalse((root / "_metahuman_preprocessed").exists())
