"""Supported languages for WinTranslator."""

from dataclasses import dataclass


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


def get_language_name(code: str) -> str:
    """Return human-readable language name for a language code."""
    return _CODE_TO_NAME.get(code, code)
