"""IndexTTS2 推理调用（standalone，在 IndexTTS .venv 中运行）。

Usage:
    python -m scripts.tts_infer_call --text "hello" --output out.wav --spk-prompt examples/voice_01.wav --emo angry,0.8 --temp 0.7
"""
from __future__ import annotations

import argparse
import os
import sys
import time

INDEXTTS_ROOT = r"F:\ai\index-tts"
if INDEXTTS_ROOT not in sys.path:
    sys.path.insert(0, INDEXTTS_ROOT)

# ---- 情感向量映射 ----
_EMO_MAP: dict[str, list[float]] = {
    # [happy, angry, sad, afraid, disgusted, melancholic, surprised, calm]
    "friendly":  [0.2, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.8],
    "confident": [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0],
    "excited":   [0.8, 0.0, 0.0, 0.0, 0.0, 0.0, 0.2, 0.0],
    "shocked":   [0.0, 0.0, 0.0, 0.2, 0.0, 0.0, 0.8, 0.0],
    "angry":     [0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
    "sad":       [0.0, 0.0, 0.8, 0.0, 0.0, 0.2, 0.0, 0.0],
    "panicked":  [0.0, 0.2, 0.2, 0.8, 0.0, 0.0, 0.2, 0.0],
    "scared":    [0.0, 0.0, 0.3, 1.0, 0.0, 0.0, 0.2, 0.0],
    "threatening":[0.0, 0.8, 0.0, 0.2, 0.2, 0.0, 0.0, 0.0],
    "nervous":   [0.0, 0.1, 0.2, 0.5, 0.0, 0.0, 0.2, 0.2],
}


def parse_emo(emo_str: str | None, temp_str: str | None) -> tuple[list[float] | None, float]:
    """解析情感向量，支持多情感混合。

    格式：emotion1,intensity1+emotion2,intensity2
    多个情感向量会相加混合。
    """
    t = float(temp_str) if temp_str else 0.85

    if not emo_str:
        return None, t

    emo_str = emo_str.strip()
    if not emo_str:
        return None, t

    emotion_tags = emo_str.split("+")
    result_vector = [0.0] * 8

    for tag in emotion_tags:
        tag = tag.strip()
        if not tag:
            continue

        parts = tag.split(",")
        key = parts[0].strip().lower()
        intensity = float(parts[1]) if len(parts) > 1 else 1.0

        if key in _EMO_MAP:
            emo_vec = _EMO_MAP[key]
            for i in range(8):
                result_vector[i] += emo_vec[i] * intensity

    if result_vector == [0.0] * 8:
        return None, t

    result_vector = [min(1.0, max(0.0, v)) for v in result_vector]
    return result_vector, t


def main():
    parser = argparse.ArgumentParser(description="IndexTTS2 推理调用")
    parser.add_argument("--text", type=str, required=True, help="要合成的文本")
    parser.add_argument("--output", type=str, required=True, help="输出 wav 路径")
    parser.add_argument("--spk-prompt", type=str, default="",
                       help="参考音色 wav 路径")
    parser.add_argument("--emo", type=str, default=None, help="情感标签，如 angry,0.8")
    parser.add_argument("--temp", type=str, default=None, help="temperature，如 0.7")
    parser.add_argument("--no-fp16", action="store_true", help="禁用 FP16")
    args = parser.parse_args()

    from indextts.infer_v2 import IndexTTS2

    tts = IndexTTS2(
        cfg_path=os.path.join(INDEXTTS_ROOT, "checkpoints", "config.yaml"),
        model_dir=os.path.join(INDEXTTS_ROOT, "checkpoints"),
        use_fp16=not args.no_fp16,
        use_cuda_kernel=False,
    )

    emo_vec, t_val = parse_emo(args.emo, args.temp)
    spk = args.spk_prompt.strip() or None

    print(f"[IndexTTS2] text={args.text[:50]!r}  emo={emo_vec}  temp={t_val}")

    t0 = time.time()
    result = tts.infer(
        spk_audio_prompt=spk,
        text=args.text,
        output_path=args.output,
        emo_vector=emo_vec,
        temperature=t_val,
        verbose=True,
    )
    elapsed = time.time() - t0
    print(f"[IndexTTS2] Done in {elapsed:.1f}s  -> {args.output}")


if __name__ == "__main__":
    main()
