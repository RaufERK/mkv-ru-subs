# TRANSLATE

Локальный CLI: берёт английские субтитры из MKV, переводит на русский, **вшивает русскую дорожку в тот же файл** (не отдельный `.srt` как основной результат) и ставит воспроизведение по умолчанию:

- аудио → **английский оригинал**
- субтитры → **русские**

Видео не перекодируется (`ffmpeg -c copy`). Имя MKV не меняется.

## Структура сериала

Каждый сериал — отдельная папка рядом с другими. Внутри только видео и одна служебная подпапка:

```
House.of.David.S01.../
  *.mkv
  subtitles/
    *.en.srt
    *.ru.srt
    work/          # чекпоинты перевода, можно не трогать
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
.venv/bin/python make_ru_subs.py --list-tracks "папка"

# 1) перевести EN → RU (файлы появятся в папке сериала: subtitles/*.srt)
.venv/bin/python make_ru_subs.py "папка" --glossary glossaries/house-of-david.yaml

# 2) вшить *.ru.srt в MKV без перекодирования
.venv/bin/python make_ru_subs.py --embed-only "папка"

# 3) default audio = English, default subs = Russian
.venv/bin/python make_ru_subs.py --set-defaults "папка"
```

Перевод и вшивание за один проход (для нового сериала):

```bash
.venv/bin/python make_ru_subs.py "папка" --embed --glossary glossaries/house-of-david.yaml
.venv/bin/python make_ru_subs.py --set-defaults "папка"
```

Служебное:

```bash
.venv/bin/python make_ru_subs.py --extract-only "файл.mkv"
.venv/bin/python make_ru_subs.py "файл.mkv" --stream 9
.venv/bin/python make_ru_subs.py "папка" --force
```

`--force` перезаписывает уже существующий `.ru.srt` / повторно вшивает дорожку.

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
- Внешние `.en.srt` / `.ru.srt` лежат в `папка-сериала/subtitles/`, не рядом с видео. Чекпоинты перевода — `subtitles/work/`. Для телевизора важна **вшитая** русская дорожка.
- Каждый сериал — своя папка рядом с другими: `House.of.David.../`, `Другой.Сериал.../`. Артефакты не вылезают в корень проекта.
- Глоссарий библейских имён: `glossaries/house-of-david.yaml`. Для другого сериала — свой YAML и `--glossary`.
# mkv-ru-subs
