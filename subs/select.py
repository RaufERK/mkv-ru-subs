from __future__ import annotations

from . import AudioStream, SubtitleStream, VideoStream


class TrackSelectError(RuntimeError):
    pass


def select_main_video(streams: list[VideoStream]) -> VideoStream:
    mains = [stream for stream in streams if stream.is_main]
    if not mains:
        raise TrackSelectError("No video track found")
    return mains[0]


def select_english_audio(streams: list[AudioStream]) -> AudioStream:
    english = [stream for stream in streams if stream.is_english]
    if not english:
        raise TrackSelectError("No English audio track found")
    for stream in english:
        if stream.codec_name in {"eac3", "truehd", "dts", "flac"}:
            return stream
        if "original" in stream.title.lower():
            return stream
    untitled = [stream for stream in english if not stream.title]
    return untitled[-1] if untitled else english[-1]


def select_russian_subtitle(streams: list[SubtitleStream]) -> SubtitleStream:
    russian = [
        stream
        for stream in streams
        if stream.is_russian and not stream.is_forced_track and not stream.is_sdh
    ]
    if not russian:
        russian = [stream for stream in streams if stream.is_russian]
    if not russian:
        raise TrackSelectError("No Russian subtitle track found")
    return russian[-1]


def select_english_track(streams: list[SubtitleStream], override: int | None = None) -> SubtitleStream:
    if override is not None:
        for stream in streams:
            if stream.index == override:
                return stream
        available = ", ".join(str(item.index) for item in streams) or "none"
        raise TrackSelectError(f"Subtitle stream #{override} not found. Available: {available}")

    if not streams:
        raise TrackSelectError("No subtitle streams found in this file")

    full_english = [
        stream
        for stream in streams
        if stream.is_english and not stream.is_forced_track and not stream.is_sdh
    ]
    if len(full_english) == 1:
        return full_english[0]
    if len(full_english) > 1:
        untitled = [stream for stream in full_english if not stream.title]
        return untitled[0] if untitled else full_english[0]

    english = [stream for stream in streams if stream.is_english and not stream.is_forced_track]
    if english:
        return english[0]

    raise TrackSelectError(
        "Could not auto-detect a full English subtitle track. Pass --stream <index>."
    )
