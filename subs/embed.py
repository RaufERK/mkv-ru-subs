from __future__ import annotations

from pathlib import Path

from .mux import MuxError, remux_keep_english_audio_russian_subs
from .paths import output_paths


class EmbedError(RuntimeError):
    pass


def embed_russian_subtitles(mkv_path: Path, *, force: bool = False) -> str:
    _en_path, ru_path = output_paths(mkv_path)
    if not ru_path.exists():
        raise EmbedError(f"Russian SRT not found: {ru_path.name}")
    try:
        return remux_keep_english_audio_russian_subs(mkv_path, russian_srt=ru_path, force=force)
    except MuxError as exc:
        raise EmbedError(str(exc)) from exc
