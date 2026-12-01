#!/usr/bin/env python3
"""Transcribe one stereo channel and save atomic JSON checkpoints."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import tempfile
from pathlib import Path

from faster_whisper import WhisperModel


def atomic_write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temp, path)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("audio", type=Path)
    parser.add_argument("channel", choices=("left", "right"))
    parser.add_argument("output", type=Path)
    parser.add_argument("--model", default="small")
    parser.add_argument("--model-cache", default="/home/user/workspace/.models")
    args = parser.parse_args()

    pan = "c0=c0" if args.channel == "left" else "c0=c1"
    with tempfile.TemporaryDirectory(prefix="call-channel-") as temp_dir:
        wav = Path(temp_dir) / f"{args.channel}.wav"
        subprocess.run(
            [
                "ffmpeg", "-v", "error", "-y", "-i", str(args.audio),
                "-af", f"pan=mono|{pan}", "-ar", "16000", "-ac", "1", str(wav),
            ],
            check=True,
        )

        model = WhisperModel(
            args.model,
            device="cpu",
            compute_type="int8",
            cpu_threads=max(2, (os.cpu_count() or 4) // 2),
            download_root=args.model_cache,
        )
        segments_iter, info = model.transcribe(
            str(wav),
            language="ru",
            beam_size=3,
            vad_filter=True,
            condition_on_previous_text=True,
        )

        result = {
            "source": args.audio.name,
            "channel": args.channel,
            "language": info.language,
            "duration": info.duration,
            "complete": False,
            "segments": [],
        }

        for index, segment in enumerate(segments_iter, start=1):
            result["segments"].append(
                {
                    "start": round(segment.start, 3),
                    "end": round(segment.end, 3),
                    "text": segment.text.strip(),
                }
            )
            if index % 20 == 0:
                atomic_write(args.output, result)
                print(
                    f"CHECKPOINT {args.channel} segments={index} "
                    f"time={segment.end:.1f}s",
                    flush=True,
                )

        result["complete"] = True
        atomic_write(args.output, result)
        print(
            f"DONE {args.channel} segments={len(result['segments'])}",
            flush=True,
        )


if __name__ == "__main__":
    main()
