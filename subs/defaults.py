from __future__ import annotations

import subprocess
from pathlib import Path

from . import AudioStream, SubtitleStream
from .paths import mux_temp_path
from .probe import format_stream, probe_audio_streams, probe_subtitle_streams, require_ffmpeg


class DefaultsError(RuntimeError):
    pass


def english_audio_position(audio_streams: list[AudioStream]) -> int:
    english = [index for index, stream in enumerate(audio_streams) if stream.is_english]
    if not english:
        raise DefaultsError("No English audio track found")
    for index in english:
        stream = audio_streams[index]
        if stream.codec_name in {"eac3", "truehd", "dts", "flac"}:
            return index
        if "original" in stream.title.lower():
            return index
    untitled = [index for index in english if not audio_streams[index].title]
    return untitled[-1] if untitled else english[-1]


def russian_subtitle_position(subtitle_streams: list[SubtitleStream]) -> int:
    russian = [
        index
        for index, stream in enumerate(subtitle_streams)
        if stream.is_russian and not stream.is_forced_track and not stream.is_sdh
    ]
    if not russian:
        russian = [index for index, stream in enumerate(subtitle_streams) if stream.is_russian]
    if not russian:
        raise DefaultsError("No Russian subtitle track found")
    return russian[-1]


def already_has_desired_defaults(mkv_path: Path) -> bool:
    audio_streams = probe_audio_streams(mkv_path)
    subtitle_streams = probe_subtitle_streams(mkv_path)
    default_audio = [stream for stream in audio_streams if stream.default]
    default_subs = [stream for stream in subtitle_streams if stream.default]
    return (
        len(default_audio) == 1
        and default_audio[0].is_english
        and len(default_subs) == 1
        and default_subs[0].is_russian
    )


def ffmpeg_default_disposition_args(
    audio_streams: list[AudioStream],
    subtitle_count: int,
    russian_sub_position: int,
) -> list[str]:
    english_audio = english_audio_position(audio_streams)
    args: list[str] = []
    for index, _stream in enumerate(audio_streams):
        args.extend([f"-disposition:a:{index}", "default" if index == english_audio else "0"])
    for index in range(subtitle_count):
        args.extend([f"-disposition:s:{index}", "default" if index == russian_sub_position else "0"])
    return args


def set_playback_defaults(mkv_path: Path, *, force: bool = False) -> str:
    require_ffmpeg()
    if already_has_desired_defaults(mkv_path) and not force:
        return f"skip (defaults already set): {mkv_path.name}"

    audio_streams = probe_audio_streams(mkv_path)
    subtitle_streams = probe_subtitle_streams(mkv_path)
    russian_sub = russian_subtitle_position(subtitle_streams)
    english_audio = english_audio_position(audio_streams)
    print(f"         default audio: {format_stream(audio_streams[english_audio])}")
    print(f"         default subs : {format_stream(subtitle_streams[russian_sub])}")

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
        "-map",
        "0",
        "-c",
        "copy",
        "-f",
        "matroska",
        *ffmpeg_default_disposition_args(audio_streams, len(subtitle_streams), russian_sub),
        str(temp_path),
    ]
    try:
        subprocess.run(command, check=True, capture_output=True, text=True)
        if not temp_path.exists() or temp_path.stat().st_size < int(mkv_path.stat().st_size * 0.95):
            raise DefaultsError("Defaults remux produced a truncated file")
        if not _defaults_ok(temp_path):
            raise DefaultsError("Defaults remux did not set English audio + Russian subtitles")
        temp_path.replace(mkv_path)
    except subprocess.CalledProcessError as exc:
        if temp_path.exists():
            temp_path.unlink(missing_ok=True)
        details = (exc.stderr or exc.stdout or "").strip()[-2000:]
        raise DefaultsError(f"ffmpeg defaults mux failed for {mkv_path.name}: {details}") from exc
    except Exception:
        if temp_path.exists():
            temp_path.unlink(missing_ok=True)
        raise

    return f"defaults set: {mkv_path.name}"


def _defaults_ok(mkv_path: Path) -> bool:
    return already_has_desired_defaults(mkv_path)
