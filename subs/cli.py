from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

from . import (
    DEFAULT_BASE_URL,
    DEFAULT_BATCH_SIZE,
    DEFAULT_GLOSSARY,
    DEFAULT_MODEL,
    DEFAULT_PROVIDER,
    AppConfig,
    PROJECT_ROOT,
)
from .defaults import DefaultsError, set_playback_defaults
from .embed import EmbedError, embed_russian_subtitles
from .glossary import load_glossary
from .paths import is_internal_mkv
from .pipeline import process_mkv
from .probe import format_stream, probe_audio_streams, probe_subtitle_streams
from .translate.base import TranslationError
from .translate.factory import create_provider


def main(argv: list[str] | None = None) -> int:
    load_dotenv(PROJECT_ROOT / ".env")
    args = parse_args(argv)

    if args.check:
        return run_check()

    targets = collect_mkv_paths(args.path)
    if not targets:
        print(f"No .mkv files found in {args.path}", file=sys.stderr)
        return 1

    if args.list_tracks:
        for mkv_path in targets:
            print(f"== {mkv_path.name} ==")
            print("  audio:")
            for stream in probe_audio_streams(mkv_path):
                print(f"    {format_stream(stream)}")
            print("  subs:")
            for stream in probe_subtitle_streams(mkv_path):
                print(f"    {format_stream(stream)}")
        return 0

    if args.set_defaults:
        return run_set_defaults(targets, force=args.force)

    if args.embed_only:
        return run_embed_only(targets, force=args.force)

    config = AppConfig(
        openai_api_key=os.getenv("OPENAI_API_KEY", "").strip(),
        openai_base_url=(os.getenv("OPENAI_BASE_URL") or DEFAULT_BASE_URL).strip(),
        provider=(args.provider or os.getenv("TRANSLATION_PROVIDER") or DEFAULT_PROVIDER).strip(),
        model=(args.model or os.getenv("TRANSLATION_MODEL") or DEFAULT_MODEL).strip(),
        glossary_path=_resolve_glossary(args.glossary, args.no_glossary),
        batch_size=args.batch_size,
        force=args.force,
        stream_index=args.stream,
        extract_only=args.extract_only,
        limit_cues=args.limit_cues,
    )
    glossary = load_glossary(config.glossary_path)
    provider = None
    if not config.extract_only:
        if not config.openai_api_key:
            print("OPENAI_API_KEY is missing in .env", file=sys.stderr)
            return 1
        provider = create_provider(
            config.provider,
            api_key=config.openai_api_key,
            base_url=config.openai_base_url,
            model=config.model,
        )
        print(f"Provider: {config.provider}")
        print(f"Model: {config.model}")
        print(f"Base URL: {config.openai_base_url}")
        if config.glossary_path:
            print(f"Glossary: {config.glossary_path}")

    failures = 0
    for index, mkv_path in enumerate(targets, start=1):
        print(f"\n=== [{index}/{len(targets)}] {mkv_path.name} ===")
        try:
            result = process_mkv(mkv_path, config, glossary, provider)
            print(result)
            if args.embed and not config.extract_only:
                print("[embed] Keeping only English audio + Russian subtitles...")
                print(embed_russian_subtitles(mkv_path, force=args.force))
        except KeyboardInterrupt:
            print("\nInterrupted.", file=sys.stderr)
            return 130
        except (TranslationError, EmbedError, DefaultsError, RuntimeError, OSError) as exc:
            failures += 1
            print(f"ERROR: {exc}", file=sys.stderr)
            continue

    if failures:
        print(f"\nFinished with {failures} error(s) out of {len(targets)} file(s).")
        return 1
    print(f"\nFinished {len(targets)} file(s).")
    return 0


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Extract English subtitles from MKV files and translate them to Russian SRT.",
    )
    parser.add_argument(
        "path",
        nargs="?",
        default=".",
        help="MKV file or folder with episodes",
    )
    parser.add_argument("--force", action="store_true", help="Redo even if .ru.srt already exists")
    parser.add_argument("--stream", type=int, help="Subtitle stream index from ffprobe")
    parser.add_argument("--model", help="OpenAI model, default TRANSLATION_MODEL or gpt-5.6-luna")
    parser.add_argument("--provider", help="Translation provider, default openai")
    parser.add_argument("--glossary", help="YAML glossary path")
    parser.add_argument("--no-glossary", action="store_true", help="Translate without a glossary file")
    parser.add_argument("--batch-size", type=int, default=DEFAULT_BATCH_SIZE)
    parser.add_argument("--extract-only", action="store_true", help="Extract .en.srt and stop")
    parser.add_argument(
        "--embed",
        action="store_true",
        help="After translation, keep only English audio + Russian subs in the MKV",
    )
    parser.add_argument(
        "--embed-only",
        action="store_true",
        help="Mux existing .ru.srt; drop other audio and subtitle tracks",
    )
    parser.add_argument(
        "--set-defaults",
        action="store_true",
        help="Keep only English audio and Russian subtitles already in the MKV",
    )
    parser.add_argument("--list-tracks", action="store_true", help="Show subtitle streams and exit")
    parser.add_argument("--limit-cues", type=int, help="Translate only the first N cues (debug)")
    parser.add_argument("--check", action="store_true", help="Check OpenAI proxy credentials and exit")
    args = parser.parse_args(argv)
    args.path = Path(args.path).expanduser().resolve()
    return args


def collect_mkv_paths(path: Path) -> list[Path]:
    if path.is_file():
        if path.suffix.lower() != ".mkv":
            raise SystemExit(f"Not an MKV file: {path}")
        return [path]
    if not path.exists():
        raise SystemExit(f"Path not found: {path}")
    return sorted(
        item
        for item in path.rglob("*.mkv")
        if item.is_file() and not is_internal_mkv(item)
    )


def _resolve_glossary(value: str | None, no_glossary: bool) -> Path | None:
    if no_glossary:
        return None
    if value:
        return Path(value).expanduser().resolve()
    return DEFAULT_GLOSSARY


def run_set_defaults(targets: list[Path], *, force: bool) -> int:
    failures = 0
    for index, mkv_path in enumerate(targets, start=1):
        print(f"\n=== [{index}/{len(targets)}] {mkv_path.name} ===")
        try:
            print(set_playback_defaults(mkv_path, force=force))
        except KeyboardInterrupt:
            print("\nInterrupted.", file=sys.stderr)
            return 130
        except (DefaultsError, RuntimeError, OSError) as exc:
            failures += 1
            print(f"ERROR: {exc}", file=sys.stderr)
            continue
    if failures:
        print(f"\nFinished with {failures} error(s) out of {len(targets)} file(s).")
        return 1
    print(f"\nFinished {len(targets)} file(s).")
    return 0


def run_embed_only(targets: list[Path], *, force: bool) -> int:
    failures = 0
    for index, mkv_path in enumerate(targets, start=1):
        print(f"\n=== [{index}/{len(targets)}] {mkv_path.name} ===")
        try:
            print(embed_russian_subtitles(mkv_path, force=force))
        except KeyboardInterrupt:
            print("\nInterrupted.", file=sys.stderr)
            return 130
        except (EmbedError, DefaultsError, RuntimeError, OSError) as exc:
            failures += 1
            print(f"ERROR: {exc}", file=sys.stderr)
            continue
    if failures:
        print(f"\nFinished with {failures} error(s) out of {len(targets)} file(s).")
        return 1
    print(f"\nFinished {len(targets)} file(s).")
    return 0


def run_check() -> int:
    from openai import OpenAI

    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    base_url = (os.getenv("OPENAI_BASE_URL") or DEFAULT_BASE_URL).strip()
    if not api_key:
        print("OPENAI_API_KEY is missing", file=sys.stderr)
        return 1
    client = OpenAI(api_key=api_key, base_url=base_url.rstrip("/"), timeout=30.0)
    try:
        models = client.models.list()
    except Exception as exc:
        print(f"Proxy check failed: {exc}", file=sys.stderr)
        return 1
    ids = [item.id for item in models.data][:12]
    print(f"Proxy OK: {base_url}")
    print("Models:", ", ".join(ids) if ids else "(none listed)")
    return 0
