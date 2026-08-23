from __future__ import annotations

import subprocess
from pathlib import Path

from .paths import mux_temp_path
from .probe import (
    format_stream,
    probe_audio_streams,
    probe_duration_seconds,
    probe_subtitle_streams,
    probe_video_streams,
    require_ffmpeg,
)
from .select import select_english_audio, select_main_video, select_russian_subtitle


class MuxError(RuntimeError):
    pass


def already_has_desired_layout(mkv_path: Path) -> bool:
    videos = probe_video_streams(mkv_path)
    audios = probe_audio_streams(mkv_path)
    subs = probe_subtitle_streams(mkv_path)
    return (
        len(videos) == 1
        and videos[0].is_main
        and len(audios) == 1
        and audios[0].is_english
        and audios[0].default
        and len(subs) == 1
        and subs[0].is_russian
        and subs[0].default
    )


def remux_keep_english_audio_russian_subs(
    mkv_path: Path,
    *,
    russian_srt: Path | None = None,
    force: bool = False,
) -> str:
    require_ffmpeg()
    if already_has_desired_layout(mkv_path) and not force:
        return f"skip (already English audio + Russian subs only): {mkv_path.name}"
    if russian_srt is not None and not russian_srt.exists():
        raise MuxError(f"Russian SRT not found: {russian_srt.name}")

    video = select_main_video(probe_video_streams(mkv_path))
    audio = select_english_audio(probe_audio_streams(mkv_path))
    russian_sub = None if russian_srt is not None else select_russian_subtitle(probe_subtitle_streams(mkv_path))

    print(f"         keep video : {format_stream(video)}")
    print(f"         keep audio : {format_stream(audio)}")
    if russian_srt is not None:
        print(f"         keep subs  : {russian_srt.name} (only Russian)")
    else:
        assert russian_sub is not None
        print(f"         keep subs  : {format_stream(russian_sub)}")

    original_duration = probe_duration_seconds(mkv_path)
    temp_path = mux_temp_path(mkv_path)
    temp_path.parent.mkdir(parents=True, exist_ok=True)
    if temp_path.exists():
        temp_path.unlink()

    command = [
        "ffmpeg",
        "-hide_banner",
        "-nostdin",
        "-y",
        "-i",
        str(mkv_path),
    ]
    if russian_srt is not None:
        command.extend(["-i", str(russian_srt)])
    command.extend(
        [
            "-map",
            f"0:{video.index}",
            "-map",
            f"0:{audio.index}",
            "-map",
            "1:0" if russian_srt is not None else f"0:{russian_sub.index}",
            "-c",
            "copy",
            "-f",
            "matroska",
            "-metadata:s:s:0",
            "language=rus",
            "-metadata:s:s:0",
            "title=Russian",
            "-disposition:a:0",
            "default",
            "-disposition:s:0",
            "default",
            str(temp_path),
        ]
    )

    try:
        subprocess.run(command, check=True, capture_output=True, text=True)
        _verify_mux(temp_path, original_duration=original_duration)
        temp_path.replace(mkv_path)
    except subprocess.CalledProcessError as exc:
        if temp_path.exists():
            temp_path.unlink(missing_ok=True)
        details = (exc.stderr or exc.stdout or "").strip()[-2000:]
        raise MuxError(f"ffmpeg mux failed for {mkv_path.name}: {details}") from exc
    except Exception:
        if temp_path.exists():
            temp_path.unlink(missing_ok=True)
        raise

    print(f"         {format_stream(probe_audio_streams(mkv_path)[0])}")
    print(f"         {format_stream(probe_subtitle_streams(mkv_path)[0])}")
    return f"muxed (EN audio + RU subs only): {mkv_path.name}"


def _verify_mux(temp_path: Path, *, original_duration: float | None) -> None:
    if not temp_path.exists():
        raise MuxError("ffmpeg did not create a muxed file")
    if temp_path.stat().st_size < 1_000_000:
        raise MuxError(f"Muxed file looks truncated: {temp_path.stat().st_size} bytes")
    if not already_has_desired_layout(temp_path):
        raise MuxError("Muxed file is not English-audio + Russian-subs only with those defaults")
    if original_duration is None:
        return
    new_duration = probe_duration_seconds(temp_path)
    if new_duration is None:
        raise MuxError("Muxed file has no duration")
    allowed = max(1.0, original_duration * 0.01)
    if abs(new_duration - original_duration) > allowed:
        raise MuxError(
            f"Muxed duration mismatch: {new_duration:.3f}s vs original {original_duration:.3f}s"
        )
