"""Supported languages and fast language detection for WinTranslator."""

from dataclasses import dataclass
import re


@dataclass(frozen=True)
class Language:
    code: str
    name: str


AUTO_LANGUAGE = Language(code="auto", name="Автоопределение")

SUPPORTED_LANGUAGES: list[Language] = [
    Language(code="ru", name="Русский"),
    Language(code="en", name="Английский"),
    Language(code="tr", name="Турецкий"),
]

SOURCE_LANGUAGES: list[Language] = list(SUPPORTED_LANGUAGES)
TARGET_LANGUAGES: list[Language] = list(SUPPORTED_LANGUAGES)

_CODE_TO_NAME: dict[str, str] = {
    AUTO_LANGUAGE.code: AUTO_LANGUAGE.name,
    **{lang.code: lang.name for lang in SUPPORTED_LANGUAGES},
}

_CYRILLIC_RE = re.compile(r"[\u0400-\u04FF]")
_TURKISH_CHARS_RE = re.compile(r"[ğĞüÜşŞıİöÖçÇ]")
_WORD_RE = re.compile(r"[a-zA-Z]+")

_TURKISH_ASCII_WORDS: frozenset[str] = frozenset(
    {
        "merhaba",
        "selam",
        "evet",
        "hayir",
        "tamam",
        "nasil",
        "nasilsin",
        "nasilsiniz",
        "tesekkur",
        "tesekkurler",
        "gunaydin",
        "lutfen",
        "ozur",
        "dilerim",
        "bilmiyorum",
        "biliyorum",
        "seviyorum",
        "istiyorum",
        "nerede",
        "neden",
        "niye",
        "yok",
        "ama",
        "fakat",
        "cunku",
        "gibi",
        "kadar",
        "sonra",
        "simdi",
        "bugun",
        "yarin",
        "cok",
        "guzel",
        "kotu",
        "buyuk",
        "kucuk",
        "hos",
        "geldin",
        "geldiniz",
        "gule",
        "iyiyim",
        "geceler",
        "aksamlar",
    }
)


def get_language_name(code: str) -> str:
    """Return human-readable language name for a language code."""
    return _CODE_TO_NAME.get(code, code)


def detect_language(text: str) -> tuple[str, bool]:
    """Detect input language among supported languages (ru, en, tr).

    Returns a tuple of ``(language_code, is_confident)``.
    ``is_confident`` is True when the script or unambiguous markers uniquely
    identify the language without needing remote auto-detection.
    """
    clean = text.strip()
    if not clean:
        return SUPPORTED_LANGUAGES[0].code, False

    if _CYRILLIC_RE.search(clean):
        return "ru", True

    if _TURKISH_CHARS_RE.search(clean):
        return "tr", True

    words = [w.lower() for w in _WORD_RE.findall(clean)]
    if words and any(word in _TURKISH_ASCII_WORDS for word in words):
        return "tr", True

    if words:
        return "en", False

    return SUPPORTED_LANGUAGES[0].code, False


def get_target_languages(source_code: str) -> list[Language]:
    """Return the two target languages for the given source language code."""
    targets = [lang for lang in SUPPORTED_LANGUAGES if lang.code != source_code]
    if len(targets) == 2:
        return targets
    return SUPPORTED_LANGUAGES[:2]
