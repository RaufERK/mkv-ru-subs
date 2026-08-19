from __future__ import annotations

import subprocess
from pathlib import Path

from .probe import ProbeError, require_ffmpeg


def extract_subtitles(mkv_path: Path, stream_index: int, output_path: Path) -> None:
    require_ffmpeg()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    command = [
        "ffmpeg",
        "-y",
        "-i",
        str(mkv_path),
        "-map",
        f"0:{stream_index}",
        "-c:s",
        "srt",
        str(output_path),
    ]
    try:
        subprocess.run(command, check=True, capture_output=True, text=True)
    except subprocess.CalledProcessError as exc:
        details = (exc.stderr or exc.stdout or "").strip()
        raise ProbeError(
            f"ffmpeg failed to extract stream #{stream_index} from {mkv_path.name}: {details}"
        ) from exc
