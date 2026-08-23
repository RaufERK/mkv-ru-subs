from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_BATCH_SIZE = 40
DEFAULT_CONTEXT_CUES = 5
DEFAULT_MAX_RETRIES = 3
DEFAULT_MODEL = "gpt-5.6-luna"
DEFAULT_PROVIDER = "openai"
DEFAULT_BASE_URL = "https://spoken-word.info/openai-proxy/v1"
DEFAULT_GLOSSARY = PROJECT_ROOT / "glossaries" / "house-of-david.yaml"


@dataclass
class SubtitleStream:
    index: int
    codec_name: str
    language: str
    title: str
    default: bool
    forced: bool
    hearing_impaired: bool

    @property
    def is_english(self) -> bool:
        lang = self.language.lower()
        return lang in {"eng", "en", "english"} or lang == ""

    @property
    def is_russian(self) -> bool:
        return self.language.lower() in {"rus", "ru", "russian"}

    @property
    def is_forced_track(self) -> bool:
        return self.forced or "forced" in self.title.lower()

    @property
    def is_sdh(self) -> bool:
        return self.hearing_impaired or "sdh" in self.title.lower()


@dataclass
class AudioStream:
    index: int
    codec_name: str
    language: str
    title: str
    default: bool

    @property
    def is_english(self) -> bool:
        return self.language.lower() in {"eng", "en", "english"}

    @property
    def is_russian(self) -> bool:
        return self.language.lower() in {"rus", "ru", "russian"}


_IMAGE_CODECS = {"mjpeg", "png", "bmp", "gif", "webp"}


@dataclass
class VideoStream:
    index: int
    codec_name: str
    language: str
    title: str
    default: bool
    attached_pic: bool

    @property
    def is_main(self) -> bool:
        if self.attached_pic:
            return False
        return self.codec_name.lower() not in _IMAGE_CODECS


@dataclass
class Cue:
    cue_id: int
    start: str
    end: str
    text: str
    plain: str
    italic: bool = False


@dataclass
class Glossary:
    series: str = ""
    context: str = ""
    names: dict[str, str] = field(default_factory=dict)
    terms: dict[str, str] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)


@dataclass
class AppConfig:
    openai_api_key: str
    openai_base_url: str
    provider: str
    model: str
    glossary_path: Path | None
    batch_size: int = DEFAULT_BATCH_SIZE
    context_cues: int = DEFAULT_CONTEXT_CUES
    max_retries: int = DEFAULT_MAX_RETRIES
    force: bool = False
    stream_index: int | None = None
    extract_only: bool = False
    limit_cues: int | None = None
