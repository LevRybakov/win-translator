"""Unit tests for TranslationService."""

import pytest

from win_translator import translator as translator_module
from win_translator.translator import TranslationError, TranslationService


def test_empty_text_returns_empty_result() -> None:
    service = TranslationService()
    res = service.translate("   ", source_lang="en", target_lang="ru")
    assert res.translated_text == ""
    assert res.engine == "none"


def test_same_language_returns_direct() -> None:
    service = TranslationService()
    res = service.translate("Привет", source_lang="ru", target_lang="ru")
    assert res.translated_text == "Привет"
    assert res.engine == "direct"


def test_google_gtx_fallback_when_google_scraper_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FailingGoogle:
        def __init__(self, source: str, target: str) -> None:
            pass

        def translate(self, text: str) -> str:
            raise RuntimeError("too many requests")

    def working_gtx(text: str, source_lang: str, target_lang: str, timeout: float = 8.0) -> str:
        assert source_lang == "en"
        assert target_lang == "ru"
        return "Привет"

    monkeypatch.setattr(translator_module, "GoogleTranslator", FailingGoogle)
    monkeypatch.setattr(translator_module, "_translate_google_gtx", working_gtx)

    service = TranslationService()
    res = service.translate("Hello", source_lang="en", target_lang="ru")
    assert res.translated_text == "Привет"
    assert res.engine == "Google Translate"


def test_google_primary_and_mymemory_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    seen_codes: list[tuple[str, str]] = []

    class FailingGoogle:
        def __init__(self, source: str, target: str) -> None:
            pass

        def translate(self, text: str) -> str:
            raise RuntimeError("network error")

    def failing_gtx(text: str, source_lang: str, target_lang: str, timeout: float = 8.0) -> str:
        raise RuntimeError("gtx error")

    class WorkingMyMemory:
        def __init__(self, source: str, target: str) -> None:
            seen_codes.append((source, target))

        def translate(self, text: str) -> str:
            return "Привет"

    monkeypatch.setattr(translator_module, "GoogleTranslator", FailingGoogle)
    monkeypatch.setattr(translator_module, "_translate_google_gtx", failing_gtx)
    monkeypatch.setattr(translator_module, "MyMemoryTranslator", WorkingMyMemory)

    service = TranslationService()
    res = service.translate("Hello", source_lang="en", target_lang="ru")
    assert seen_codes == [("en-GB", "ru-RU")]
    assert res.translated_text == "Привет"
    assert res.source_lang == "en"
    assert res.target_lang == "ru"
    assert res.engine == "MyMemory"


def test_all_engines_fail_raises_translation_error(monkeypatch: pytest.MonkeyPatch) -> None:
    class FailingProvider:
        def __init__(self, source: str, target: str) -> None:
            pass

        def translate(self, text: str) -> str:
            raise RuntimeError("offline\nlong details omitted")

    def failing_gtx(text: str, source_lang: str, target_lang: str, timeout: float = 8.0) -> str:
        raise RuntimeError("gtx offline")

    monkeypatch.setattr(translator_module, "GoogleTranslator", FailingProvider)
    monkeypatch.setattr(translator_module, "_translate_google_gtx", failing_gtx)
    monkeypatch.setattr(translator_module, "MyMemoryTranslator", FailingProvider)

    service = TranslationService()
    with pytest.raises(TranslationError, match="offline") as exc_info:
        service.translate("Hello", source_lang="en", target_lang="ru")
    assert "long details omitted" not in str(exc_info.value)
