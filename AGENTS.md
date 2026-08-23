# TRANSLATE — agent notes

Local Python CLI for TV/VLC playback: **Russian subtitles must live inside the MKV as a subtitle track**, not as the primary delivery format. External `.srt` files are an intermediate artifact.

## Goal (do not drift)

End state of each episode file, **same filename**, **no video/audio re-encode**:

1. Video stays (main video only; attached cover art is dropped).
2. **Only English original audio** remains (`lang=eng`, typically `eac3`, default). Russian MVO and other audio tracks are removed.
3. **Only Russian subtitles** remain: `language=rus`, `title=Russian`, **default**. English / Forced / SDH / other languages are removed.

Do **not** transcode H.264. Use `ffmpeg -c copy`. Do **not** create a second `*.ru.mkv` as the main output. Mux to a temp file, verify, then atomically replace the original.

## Pipeline

```
MKV
  → ffprobe, pick full English subrip (not Forced, not SDH)
  → extract *.en.srt
  → translate text only, keep timestamps
  → write *.ru.srt (UTF-8)
  → remux: video + English audio + *.ru.srt only
  → default audio = English, default subs = Russian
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

Translate + remux in one pass: `--embed`. `--set-defaults` remuxes files that already have a Russian track in the MKV (no SRT): same layout, extras stripped.

`--force` overwrites existing `.ru.srt` / re-muxes. Skip work when outputs already exist unless `--force`.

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
- Map only: main video, selected English audio, Russian subtitles (from `.ru.srt` on `--embed`, or the existing Russian track on `--set-defaults`).
- Subtitle metadata uses the subtitle stream specifier (`-metadata:s:s:0`).
- Disposition: `-disposition:a:0 default`, `-disposition:s:0 default`.
- After mux: verify exactly one English audio (default), one Russian sub (default), duration ≈ original, then `Path.replace`.
- On ffmpeg failure: delete temp, leave original MKV untouched.

## Constraints

- Python 3.12 venv; system `ffmpeg` / `ffprobe` required.
- Do not commit `.env`, `.venv`, `*.mkv`, or `work/` dumps.
- Do not git-commit or push unless the user asks.
- User-facing replies: Russian. Code/identifiers: English.
