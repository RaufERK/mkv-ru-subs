from __future__ import annotations

from pathlib import Path

from . import AppConfig, Cue, Glossary
from .checkpoint import batch_path, load_done_translations, load_json, save_json
from .extract import extract_subtitles
from .glossary import glossary_prompt_block, leftover_english_names
from .paths import output_paths, work_dir_for
from .probe import format_stream, probe_subtitle_streams
from .select import select_english_track
from .srt_io import parse_srt, write_srt
from .translate.base import TranslationError, TranslationProvider


SYSTEM_PROMPT = """You are a professional subtitle translator.

Translate English subtitle cues into natural Russian.
Keep each cue separate. Never merge, split, drop, or add cues.
Preserve the original meaning, tone, and speaker turns.
Preserve line breaks inside a cue when the source has two lines.
Preserve leading dialogue dashes like "- " when present.
Do not translate or invent timestamps.
Do not explain. Return only the structured translations.

If a cue is narrator voice-over, keep a slightly elevated literary tone.
If a cue is ordinary dialogue, keep it spoken and natural.
Do not leave English proper names untranslated when a glossary mapping exists.
"""


def process_mkv(
    mkv_path: Path,
    config: AppConfig,
    glossary: Glossary | None,
    provider: TranslationProvider | None,
) -> str:
    en_path, ru_path = output_paths(mkv_path)
    if ru_path.exists() and not config.force:
        return f"skip (exists): {ru_path.parent.name}/{ru_path.name}"

    print("[1/8] Probing streams...")
    streams = probe_subtitle_streams(mkv_path)
    if not streams:
        raise RuntimeError("No subtitle streams found")
    for stream in streams:
        print(f"         {format_stream(stream)}")

    print("[2/8] Selecting English subtitle track...")
    selected = select_english_track(streams, config.stream_index)
    print(f"         using {format_stream(selected)}")

    print("[3/8] Extracting English subtitles...")
    extract_subtitles(mkv_path, selected.index, en_path)
    print(f"         wrote {en_path.parent.name}/{en_path.name}")

    print("[4/8] Parsing cues...")
    cues = parse_srt(en_path.read_text(encoding="utf-8"))
    if config.limit_cues is not None:
        cues = cues[: config.limit_cues]
    print(f"         {len(cues)} cues")

    if config.extract_only:
        print("[5/8] Extract-only: skipping translation")
        print("[6/8] -")
        print("[7/8] -")
        print("[8/8] Done (extract only)")
        return f"extracted: {en_path.name}"

    if provider is None:
        raise TranslationError("Translation provider is not configured")

    print("[5/8] Translating...")
    translations = translate_cues(mkv_path, cues, config, glossary, provider)

    print("[6/8] Validating translations...")
    missing = [cue.cue_id for cue in cues if cue.cue_id not in translations]
    if missing:
        raise TranslationError(f"Missing translations for cue ids: {missing[:12]}")
    warnings = []
    for cue in cues:
        leftovers = leftover_english_names(translations[cue.cue_id], glossary)
        if leftovers:
            warnings.append(f"cue {cue.cue_id}: leftover {', '.join(leftovers)}")
    if warnings:
        print(f"         glossary warnings: {len(warnings)}")
        for line in warnings[:8]:
            print(f"         - {line}")

    print("[7/8] Writing Russian SRT...")
    ru_path.parent.mkdir(parents=True, exist_ok=True)
    ru_path.write_text(write_srt(cues, translations), encoding="utf-8")
    print(f"         wrote {ru_path.parent.name}/{ru_path.name}")

    print("[8/8] Done")
    return f"ok: {ru_path.name}"


def translate_cues(
    mkv_path: Path,
    cues: list[Cue],
    config: AppConfig,
    glossary: Glossary | None,
    provider: TranslationProvider,
) -> dict[int, str]:
    work_dir = work_dir_for(mkv_path)
    work_dir.mkdir(parents=True, exist_ok=True)
    save_json(
        work_dir / "meta.json",
        {
            "mkv": str(mkv_path),
            "model": config.model,
            "cue_count": len(cues),
        },
    )

    translations = load_done_translations(work_dir) if not config.force else {}
    batches = _split_batches(cues, config.batch_size)
    system_prompt = _build_system_prompt(glossary)

    for batch_index, batch in enumerate(batches):
        batch_ids = [cue.cue_id for cue in batch]
        existing_path = batch_path(work_dir, batch_index)
        existing = load_json(existing_path)
        if existing and existing.get("ok") and not config.force:
            print(f"         batch {batch_index + 1}/{len(batches)} cached")
            continue

        items = [{"id": cue.cue_id, "text": cue.plain} for cue in batch]
        previous = _previous_context(cues, translations, batch[0].cue_id, config.context_cues)
        print(
            f"         batch {batch_index + 1}/{len(batches)} "
            f"(cues {batch_ids[0]}-{batch_ids[-1]})"
        )

        translated: list[dict[str, str | int]] | None = None
        last_error: Exception | None = None
        for attempt in range(1, config.max_retries + 1):
            try:
                raw = provider.translate_batch(items, previous=previous, system_prompt=system_prompt)
                translated = _validate_batch(batch_ids, raw)
                break
            except Exception as exc:
                last_error = exc
                print(f"         retry {attempt}/{config.max_retries}: {exc}")

        if translated is None:
            save_json(
                existing_path,
                {"ok": False, "cue_ids": batch_ids, "error": str(last_error)},
            )
            raise TranslationError(
                f"Batch {batch_index + 1} failed after {config.max_retries} retries: {last_error}"
            )

        save_json(
            existing_path,
            {
                "ok": True,
                "cue_ids": batch_ids,
                "source": items,
                "translated": translated,
            },
        )
        for item in translated:
            translations[int(item["id"])] = str(item["text"])

    return translations


def _split_batches(cues: list[Cue], batch_size: int) -> list[list[Cue]]:
    return [cues[index : index + batch_size] for index in range(0, len(cues), batch_size)]


def _previous_context(
    cues: list[Cue],
    translations: dict[int, str],
    first_id: int,
    context_cues: int,
) -> list[dict[str, str | int]]:
    previous: list[dict[str, str | int]] = []
    for cue in cues:
        if cue.cue_id >= first_id:
            break
        ru = translations.get(cue.cue_id)
        if ru is None:
            continue
        previous.append({"id": cue.cue_id, "en": cue.plain, "ru": ru})
    return previous[-context_cues:]


def _validate_batch(expected_ids: list[int], raw: list[dict[str, object]]) -> list[dict[str, str | int]]:
    got: dict[int, str] = {}
    for item in raw:
        cue_id = int(item["id"])
        text = str(item.get("text") or "").strip()
        if not text:
            raise TranslationError(f"Empty translation for id {cue_id}")
        got[cue_id] = text

    missing = [cue_id for cue_id in expected_ids if cue_id not in got]
    extra = [cue_id for cue_id in got if cue_id not in expected_ids]
    if missing or extra:
        raise TranslationError(f"ID mismatch: missing={missing[:12]} extra={extra[:12]}")
    return [{"id": cue_id, "text": got[cue_id]} for cue_id in expected_ids]


def _build_system_prompt(glossary: Glossary | None) -> str:
    block = glossary_prompt_block(glossary)
    if not block:
        return SYSTEM_PROMPT
    return SYSTEM_PROMPT + "\n\nGlossary and context:\n" + block
