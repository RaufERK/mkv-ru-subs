from __future__ import annotations

import subprocess
from pathlib import Path

from .defaults import ffmpeg_default_disposition_args
from .paths import mux_temp_path, output_paths
from .probe import format_stream, probe_audio_streams, probe_stream_count, probe_subtitle_streams, require_ffmpeg


class EmbedError(RuntimeError):
    pass


def has_russian_subtitles(mkv_path: Path) -> bool:
    return any(stream.is_russian for stream in probe_subtitle_streams(mkv_path))


def embed_russian_subtitles(mkv_path: Path, *, force: bool = False) -> str:
    require_ffmpeg()
    _en_path, ru_path = output_paths(mkv_path)
    if not ru_path.exists():
        raise EmbedError(f"Russian SRT not found: {ru_path.name}")

    streams = probe_subtitle_streams(mkv_path)
    if any(stream.is_russian for stream in streams) and not force:
        return f"skip (already has Russian track): {mkv_path.name}"

    existing_sub_count = len(streams)
    new_stream_index = probe_stream_count(mkv_path)
    temp_path = mux_temp_path(mkv_path)
    temp_path.parent.mkdir(parents=True, exist_ok=True)
    if temp_path.exists():
        temp_path.unlink()

    print(f"         muxing {ru_path.name} → {mkv_path.name} (copy, no re-encode)")
    command = [
        "ffmpeg",
        "-hide_banner",
        "-nostdin",
        "-y",
        "-i",
        str(mkv_path),
        "-i",
        str(ru_path),
        "-map",
        "0",
        "-map",
        "1:0",
        "-c",
        "copy",
        "-f",
        "matroska",
        f"-metadata:s:{new_stream_index}",
        "language=rus",
        f"-metadata:s:{new_stream_index}",
        "title=Russian",
        *ffmpeg_default_disposition_args(
            probe_audio_streams(mkv_path),
            existing_sub_count + 1,
            existing_sub_count,
        ),
        str(temp_path),
    ]

    try:
        subprocess.run(command, check=True, capture_output=True, text=True)
        _verify_mux(mkv_path, temp_path)
        temp_path.replace(mkv_path)
    except subprocess.CalledProcessError as exc:
        if temp_path.exists():
            temp_path.unlink(missing_ok=True)
        details = (exc.stderr or exc.stdout or "").strip()[-2000:]
        raise EmbedError(f"ffmpeg mux failed for {mkv_path.name}: {details}") from exc
    except Exception:
        if temp_path.exists():
            temp_path.unlink(missing_ok=True)
        raise

    final_streams = probe_subtitle_streams(mkv_path)
    russian = next((stream for stream in final_streams if stream.is_russian), None)
    if russian is None:
        raise EmbedError("Replacement succeeded, but Russian track is missing")
    print(f"         {format_stream(russian)}")
    return f"embedded: {mkv_path.name}"


def _verify_mux(original: Path, temp_path: Path) -> None:
    if not temp_path.exists():
        raise EmbedError("ffmpeg did not create a muxed file")
    min_size = int(original.stat().st_size * 0.95)
    if temp_path.stat().st_size < min_size:
        raise EmbedError(
            f"Muxed file looks truncated: {temp_path.stat().st_size} bytes "
            f"(original {original.stat().st_size})"
        )
    streams = probe_subtitle_streams(temp_path)
    if not any(stream.is_russian for stream in streams):
        raise EmbedError("Muxed file has no Russian subtitle track")
    if not any(stream.is_russian and stream.default for stream in streams):
        raise EmbedError("Russian subtitle track was muxed, but is not marked default")
