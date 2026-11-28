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
    Language(code="de", name="Немецкий"),
    Language(code="fr", name="Французский"),
    Language(code="es", name="Испанский"),
    Language(code="it", name="Итальянский"),
    Language(code="pt", name="Португальский"),
    Language(code="zh-CN", name="Китайский (упр.)"),
    Language(code="ja", name="Японский"),
    Language(code="ko", name="Корейский"),
    Language(code="uk", name="Украинский"),
    Language(code="pl", name="Польский"),
    Language(code="tr", name="Турецкий"),
    Language(code="ar", name="Арабский"),
    Language(code="nl", name="Нидерландский"),
    Language(code="cs", name="Чешский"),
    Language(code="sv", name="Шведский"),
    Language(code="fi", name="Финский"),
    Language(code="hi", name="Хинди"),
]

SOURCE_LANGUAGES: list[Language] = [AUTO_LANGUAGE, *SUPPORTED_LANGUAGES]
TARGET_LANGUAGES: list[Language] = list(SUPPORTED_LANGUAGES)

_CODE_TO_NAME: dict[str, str] = {lang.code: lang.name for lang in SOURCE_LANGUAGES}


def get_language_name(code: str) -> str:
    """Return human-readable language name for a language code."""
    return _CODE_TO_NAME.get(code, code)
