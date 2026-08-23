from __future__ import annotations

from pathlib import Path

from .mux import MuxError, already_has_desired_layout, remux_keep_english_audio_russian_subs


class DefaultsError(RuntimeError):
    pass


def already_has_desired_defaults(mkv_path: Path) -> bool:
    return already_has_desired_layout(mkv_path)


def set_playback_defaults(mkv_path: Path, *, force: bool = False) -> str:
    try:
        return remux_keep_english_audio_russian_subs(mkv_path, russian_srt=None, force=force)
    except MuxError as exc:
        raise DefaultsError(str(exc)) from exc
