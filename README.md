# mkv-ru-subs

Локальный CLI: берёт английские субтитры из MKV, переводит на русский и **вшивает только русскую дорожку в тот же файл**. Лишние дорожки вырезаются, чтобы телевизор/VLC не переключались «не туда»:

- аудио → **только английский оригинал** (русское MVO и прочее удаляются)
- субтитры → **только русские** (английские / Forced / SDH удаляются)

Видео не перекодируется (`ffmpeg -c copy`). Имя MKV не меняется.

## Структура

Сериалы **не в git**. Кладём их в `series/` (папка в `.gitignore`):

```
mkv-ru-subs/
  make_ru_subs.py
  subs/                 # код
  glossaries/
  series/               # локальная библиотека, не коммитится
    House.of.David.S01.../
      *.mkv
      subtitles/
        *.en.srt
        *.ru.srt
        work/
    Другой.Сериал.S01.../
      *.mkv
      subtitles/
```

## Быстрый старт

```bash
cd /Users/rauferk/Documents/WEB_PROJ/TRANSLATE
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env   # OPENAI_API_KEY = токен прокси, не sk-proj
```

Проверка прокси:

```bash
.venv/bin/python make_ru_subs.py --check
```

## Команды

Путь — файл `.mkv` или папка с сериалом.

```bash
# дорожки audio/subs
.venv/bin/python make_ru_subs.py --list-tracks "series/House.of.David.S01.1080p.AMZN.WEB-DL.H.264"

# 1) перевести EN → RU (файлы появятся в series/.../subtitles/)
.venv/bin/python make_ru_subs.py "series/Имя.Сериала" --glossary glossaries/house-of-david.yaml

# 2) вшить *.ru.srt как единственные субтитры, оставить только английское аудио
.venv/bin/python make_ru_subs.py --embed-only "series/Имя.Сериала"

# 3) то же для файлов, где русская дорожка уже внутри MKV (без .ru.srt)
.venv/bin/python make_ru_subs.py --set-defaults "series/Имя.Сериала"
```

Перевод и вырезание дорожек за один проход (для нового сериала):

```bash
.venv/bin/python make_ru_subs.py "series/Имя.Сериала" --embed --no-glossary
```

Для сериала со своим словарём имён:

```bash
.venv/bin/python make_ru_subs.py "series/Имя.Сериала" --embed --glossary glossaries/house-of-david.yaml
```

Служебное:

```bash
.venv/bin/python make_ru_subs.py --extract-only "файл.mkv"
.venv/bin/python make_ru_subs.py "файл.mkv" --stream 9
.venv/bin/python make_ru_subs.py "папка" --force
```

`--force` перезаписывает уже существующий `.ru.srt` / повторно делает remux.

## Окружение

`.env` (не коммитить):

```bash
OPENAI_BASE_URL=https://spoken-word.info/openai-proxy/v1
OPENAI_API_KEY=          # PROXY_AUTH_TOKEN прокси, не настоящий OpenAI key
TRANSLATION_PROVIDER=openai
TRANSLATION_MODEL=gpt-5.6-luna
```

Нужны `ffmpeg` и `ffprobe` в PATH.

## Замечания

- Исходный MKV подменяется атомарно после проверки; при ошибке mux оригинал остаётся.
- Внешние `.en.srt` / `.ru.srt` лежат в `series/Имя.Сериала/subtitles/`, не рядом с видео. Чекпоинты — `subtitles/work/`. Для телевизора важна **вшитая** русская дорожка.
- Глоссарий библейских имён: `glossaries/house-of-david.yaml`. Для другого сериала — свой YAML или `--no-glossary`.
