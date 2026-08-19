from __future__ import annotations

from . import SubtitleStream


class TrackSelectError(RuntimeError):
    pass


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
