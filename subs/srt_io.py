from __future__ import annotations

import re

from . import Cue

INDEX_RE = re.compile(r"^\d+$")
TIME_RE = re.compile(r"^(\d{2}:\d{2}:\d{2}[,.]\d{3})\s*-->\s*(\d{2}:\d{2}:\d{2}[,.]\d{3})")
ASS_TAG_RE = re.compile(r"\{\\[^}]*\}")
HTML_TAG_RE = re.compile(r"</?([biu])>", re.IGNORECASE)


def parse_srt(text: str) -> list[Cue]:
    chunks = re.split(r"\n\s*\n", text.replace("\r\n", "\n").replace("\r", "\n").strip())
    cues: list[Cue] = []
    for chunk in chunks:
        lines = [line for line in chunk.split("\n") if line.strip() != ""]
        if len(lines) < 2:
            continue
        if INDEX_RE.match(lines[0]) and TIME_RE.match(lines[1]):
            time_line = lines[1]
            body_lines = lines[2:]
        elif TIME_RE.match(lines[0]):
            time_line = lines[0]
            body_lines = lines[1:]
        else:
            continue
        match = TIME_RE.match(time_line)
        if not match or not body_lines:
            continue
        start = match.group(1).replace(".", ",")
        end = match.group(2).replace(".", ",")
        raw_text = "\n".join(body_lines).strip()
        italic = _is_fully_italic(raw_text)
        plain = strip_markup(raw_text)
        if not plain:
            continue
        cues.append(
            Cue(
                cue_id=len(cues) + 1,
                start=start,
                end=end,
                text=raw_text,
                plain=plain,
                italic=italic,
            )
        )
    return cues


def strip_markup(text: str) -> str:
    cleaned = ASS_TAG_RE.sub("", text)
    cleaned = HTML_TAG_RE.sub("", cleaned)
    cleaned = cleaned.replace("&nbsp;", " ")
    lines = [" ".join(line.split()) for line in cleaned.split("\n")]
    return "\n".join(line for line in lines if line).strip()


def _is_fully_italic(text: str) -> bool:
    stripped = ASS_TAG_RE.sub("", text).strip()
    return bool(re.match(r"^<i>[\s\S]*</i>$", stripped, re.IGNORECASE))


def restore_markup(plain: str, italic: bool) -> str:
    text = plain.strip()
    if italic and text:
        return f"<i>{text}</i>"
    return text


def write_srt(cues: list[Cue], translations: dict[int, str]) -> str:
    blocks: list[str] = []
    for index, cue in enumerate(cues, start=1):
        ru = translations.get(cue.cue_id)
        if ru is None:
            raise ValueError(f"Missing translation for cue {cue.cue_id}")
        body = restore_markup(ru, cue.italic)
        blocks.append(f"{index}\n{cue.start} --> {cue.end}\n{body}")
    return "\n\n".join(blocks) + "\n"


def read_srt_file(path) -> list[Cue]:
    return parse_srt(path.read_text(encoding="utf-8"))
