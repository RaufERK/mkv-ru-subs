from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

from . import AudioStream, SubtitleStream, VideoStream


class ProbeError(RuntimeError):
    pass


def require_ffmpeg() -> None:
    missing = [name for name in ("ffprobe", "ffmpeg") if shutil.which(name) is None]
    if missing:
        raise ProbeError(f"Required tools not found in PATH: {', '.join(missing)}")


def probe_subtitle_streams(mkv_path: Path) -> list[SubtitleStream]:
    require_ffmpeg()
    command = [
        "ffprobe",
        "-v",
        "error",
        "-select_streams",
        "s",
        "-show_entries",
        "stream=index,codec_name,codec_type:stream_tags=language,title:stream_disposition=default,forced,hearing_impaired",
        "-of",
        "json",
        str(mkv_path),
    ]
    try:
        raw = subprocess.check_output(command, stderr=subprocess.STDOUT)
    except subprocess.CalledProcessError as exc:
        raise ProbeError(f"ffprobe failed for {mkv_path.name}: {exc.output.decode('utf-8', 'replace')}") from exc

    payload = json.loads(raw.decode("utf-8"))
    streams: list[SubtitleStream] = []
    for item in payload.get("streams") or []:
        tags = item.get("tags") or {}
        disposition = item.get("disposition") or {}
        streams.append(
            SubtitleStream(
                index=int(item["index"]),
                codec_name=str(item.get("codec_name") or ""),
                language=str(tags.get("language") or ""),
                title=str(tags.get("title") or ""),
                default=bool(disposition.get("default")),
                forced=bool(disposition.get("forced")),
                hearing_impaired=bool(disposition.get("hearing_impaired")),
            )
        )
    return streams


def probe_audio_streams(mkv_path: Path) -> list[AudioStream]:
    require_ffmpeg()
    command = [
        "ffprobe",
        "-v",
        "error",
        "-select_streams",
        "a",
        "-show_entries",
        "stream=index,codec_name,codec_type:stream_tags=language,title:stream_disposition=default",
        "-of",
        "json",
        str(mkv_path),
    ]
    try:
        raw = subprocess.check_output(command, stderr=subprocess.STDOUT)
    except subprocess.CalledProcessError as exc:
        raise ProbeError(f"ffprobe failed for {mkv_path.name}: {exc.output.decode('utf-8', 'replace')}") from exc

    payload = json.loads(raw.decode("utf-8"))
    streams: list[AudioStream] = []
    for item in payload.get("streams") or []:
        tags = item.get("tags") or {}
        disposition = item.get("disposition") or {}
        streams.append(
            AudioStream(
                index=int(item["index"]),
                codec_name=str(item.get("codec_name") or ""),
                language=str(tags.get("language") or ""),
                title=str(tags.get("title") or ""),
                default=bool(disposition.get("default")),
            )
        )
    return streams


def probe_video_streams(mkv_path: Path) -> list[VideoStream]:
    require_ffmpeg()
    command = [
        "ffprobe",
        "-v",
        "error",
        "-select_streams",
        "v",
        "-show_entries",
        "stream=index,codec_name,codec_type:stream_tags=language,title:stream_disposition=default,attached_pic",
        "-of",
        "json",
        str(mkv_path),
    ]
    try:
        raw = subprocess.check_output(command, stderr=subprocess.STDOUT)
    except subprocess.CalledProcessError as exc:
        raise ProbeError(f"ffprobe failed for {mkv_path.name}: {exc.output.decode('utf-8', 'replace')}") from exc

    payload = json.loads(raw.decode("utf-8"))
    streams: list[VideoStream] = []
    for item in payload.get("streams") or []:
        tags = item.get("tags") or {}
        disposition = item.get("disposition") or {}
        streams.append(
            VideoStream(
                index=int(item["index"]),
                codec_name=str(item.get("codec_name") or ""),
                language=str(tags.get("language") or ""),
                title=str(tags.get("title") or ""),
                default=bool(disposition.get("default")),
                attached_pic=bool(disposition.get("attached_pic")),
            )
        )
    return streams


def probe_duration_seconds(mkv_path: Path) -> float | None:
    require_ffmpeg()
    command = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "json",
        str(mkv_path),
    ]
    try:
        raw = subprocess.check_output(command, stderr=subprocess.STDOUT)
    except subprocess.CalledProcessError as exc:
        raise ProbeError(f"ffprobe failed for {mkv_path.name}: {exc.output.decode('utf-8', 'replace')}") from exc
    payload = json.loads(raw.decode("utf-8"))
    value = (payload.get("format") or {}).get("duration")
    if value in (None, "", "N/A"):
        return None
    try:
        duration = float(value)
    except (TypeError, ValueError):
        return None
    if duration <= 0:
        return None
    return duration


def format_stream(stream: SubtitleStream | AudioStream | VideoStream) -> str:
    flags: list[str] = []
    if stream.default:
        flags.append("default")
    if isinstance(stream, SubtitleStream):
        if stream.is_forced_track:
            flags.append("forced")
        if stream.is_sdh:
            flags.append("SDH")
    if isinstance(stream, VideoStream) and stream.attached_pic:
        flags.append("attached_pic")
    flag_text = f" [{', '.join(flags)}]" if flags else ""
    title = f' title="{stream.title}"' if stream.title else ""
    lang = stream.language or "?"
    return f"#{stream.index} {stream.codec_name} lang={lang}{title}{flag_text}"
