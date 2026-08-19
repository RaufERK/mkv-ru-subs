# TRANSLATE — agent notes

Local Python CLI for TV/VLC playback: **Russian subtitles must live inside the MKV as a subtitle track**, not as the primary delivery format. External `.srt` files are an intermediate artifact.

## Goal (do not drift)

End state of each episode file, **same filename**, **no video/audio re-encode**:

1. Existing video, audio, and English subtitle tracks stay in the MKV.
2. A new subtitle track is added: `language=rus`, `title=Russian`, **default**.
3. Default **audio** is the English original (typically `eac3` / `lang=eng`), not a Russian MVO dub.
4. Russian MVO audio tracks may remain selectable; they must not be default.

Do **not** transcode H.264. Use `ffmpeg -c copy`. Do **not** create a second `*.ru.mkv` as the main output. Mux to a temp file, verify, then atomically replace the original.

## Pipeline

```
MKV
  → ffprobe, pick full English subrip (not Forced, not SDH)
  → extract *.en.srt
  → translate text only, keep timestamps
  → write *.ru.srt (UTF-8)
  → mux *.ru.srt into the same MKV
  → set default audio = English, default subs = Russian
```

Whisper/ASR is out of scope unless English subtitle tracks are missing.

## Commands

From repo root, venv: `.venv/bin/python`.

```bash
.venv/bin/python make_ru_subs.py --check
.venv/bin/python make_ru_subs.py --list-tracks "FOLDER_OR_MKV"
.venv/bin/python make_ru_subs.py "FOLDER_OR_MKV" --glossary glossaries/house-of-david.yaml
.venv/bin/python make_ru_subs.py --embed-only "FOLDER_OR_MKV"
.venv/bin/python make_ru_subs.py --set-defaults "FOLDER_OR_MKV"
```

Translate + mux in one pass: `--embed`. Then still run `--set-defaults` if the file was muxed before audio-default logic existed.

`--force` overwrites existing `.ru.srt` / re-embeds. Skip work when outputs already exist unless `--force`.

Human-facing short Russian README: `README.md`.

## Layout

```
mkv-ru-subs/
  make_ru_subs.py
  subs/                    Python package
  glossaries/
  series/                  gitignored local library
    House.of.David.S01.../
      *.mkv
      subtitles/*.en.srt
      subtitles/*.ru.srt
      subtitles/work/
```

Never commit `series/`, `*.mkv`, or generated `*.srt`. Put every show under `series/<show-folder>/`. Keep artifacts inside that show folder, not at repo root.

Path argument is a `.mkv` or a folder (recursive). Ignore internal mkvs under `subtitles/`, `.subs_work/`, `*.mux-tmp.mkv`, and `_`-prefixed names.

## Translation

- Provider: OpenAI via Amsterdam proxy, **not** `api.openai.com`.
- Client env: `OPENAI_BASE_URL=https://spoken-word.info/openai-proxy/v1`
- `OPENAI_API_KEY` on the client is **PROXY_AUTH_TOKEN**, never the real `sk-proj-` key (that 401s on the proxy).
- Default model: `gpt-5.6-luna` (`TRANSLATION_MODEL`).
- Translate batches of cues as JSON `{id, text}`; never send timestamps to the model.
- Validate IDs/count; retry; checkpoint per batch so a crash can resume.
- Glossary YAML for series-specific names. House of David: biblical Russian names (David→Давид, Jesse→Иессей, not Джесси).

Do not add extra LLM providers unless asked. Do not log secrets.

## Mux / defaults details

- Mux temp file lives in `<series>/subtitles/<stem>.mux-tmp.mkv`, then atomically replaces the original MKV.
- Language metadata uses the **absolute output stream index** (`-metadata:s:{N}`), not the subtitle-only index.
- Disposition uses type-relative indexes: `-disposition:a:{i}`, `-disposition:s:{j}`.
- After mux: verify file size ≥ ~95% of original, Russian sub exists, then `Path.replace`.
- On ffmpeg failure: delete temp, leave original MKV untouched.

## Constraints

- Python 3.12 venv; system `ffmpeg` / `ffprobe` required.
- Do not commit `.env`, `.venv`, `*.mkv`, or `work/` dumps.
- Do not git-commit or push unless the user asks.
- User-facing replies: Russian. Code/identifiers: English.
