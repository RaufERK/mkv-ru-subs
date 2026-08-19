from __future__ import annotations

from pathlib import Path

SUBTITLES_DIRNAME = "subtitles"
WORK_DIRNAME = "work"


def subtitles_dir(mkv_path: Path) -> Path:
    return mkv_path.parent / SUBTITLES_DIRNAME


def output_paths(mkv_path: Path) -> tuple[Path, Path]:
    folder = subtitles_dir(mkv_path)
    stem = mkv_path.stem
    return folder / f"{stem}.en.srt", folder / f"{stem}.ru.srt"


def work_dir_for(mkv_path: Path) -> Path:
    return subtitles_dir(mkv_path) / WORK_DIRNAME / mkv_path.stem


def mux_temp_path(mkv_path: Path) -> Path:
    return subtitles_dir(mkv_path) / f"{mkv_path.stem}.mux-tmp.mkv"


def is_internal_mkv(path: Path) -> bool:
    if path.name.endswith(".mux-tmp.mkv") or path.name.startswith("_"):
        return True
    parts = set(path.parts)
    if ".subs_work" in parts or SUBTITLES_DIRNAME in parts:
        return True
    return False
