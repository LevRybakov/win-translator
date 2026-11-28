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


def test_google_primary_and_mymemory_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    class FailingGoogle:
        def __init__(self, source: str, target: str) -> None:
            pass

        def translate(self, text: str) -> str:
            raise RuntimeError("network error")

    class WorkingMyMemory:
        def __init__(self, source: str, target: str) -> None:
            pass

        def translate(self, text: str) -> str:
            return "Привет"

    monkeypatch.setattr(translator_module, "GoogleTranslator", FailingGoogle)
    monkeypatch.setattr(translator_module, "MyMemoryTranslator", WorkingMyMemory)

    service = TranslationService()
    res = service.translate("Hello", source_lang="en", target_lang="ru")
    assert res.translated_text == "Привет"
    assert res.engine == "MyMemory"


def test_all_engines_fail_raises_translation_error(monkeypatch: pytest.MonkeyPatch) -> None:
    class FailingProvider:
        def __init__(self, source: str, target: str) -> None:
            pass

        def translate(self, text: str) -> str:
            raise RuntimeError("offline")

    monkeypatch.setattr(translator_module, "GoogleTranslator", FailingProvider)
    monkeypatch.setattr(translator_module, "MyMemoryTranslator", FailingProvider)

    service = TranslationService()
    with pytest.raises(TranslationError):
        service.translate("Hello", source_lang="en", target_lang="ru")
