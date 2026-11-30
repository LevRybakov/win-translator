"""Unit tests for TranslationService."""

import pytest

from win_translator import translator as translator_module
from win_translator.languages import detect_language, get_target_languages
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


def test_google_gtx_primary_and_cache(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = 0

    def working_gtx(text: str, source_lang: str, target_lang: str, timeout: float = 4.0) -> str:
        nonlocal calls
        calls += 1
        assert source_lang == "en"
        assert target_lang == "ru"
        return "Привет"

    class FailingGoogle:
        def __init__(self, source: str, target: str) -> None:
            raise AssertionError("GoogleTranslator scraper must not be called when GTX succeeds")

    monkeypatch.setattr(translator_module, "_translate_google_gtx", working_gtx)
    monkeypatch.setattr(translator_module, "GoogleTranslator", FailingGoogle)

    service = TranslationService()
    res1 = service.translate("Hello", source_lang="en", target_lang="ru")
    res2 = service.translate("Hello", source_lang="en", target_lang="ru")
    assert res1.translated_text == "Привет"
    assert res1.engine == "Google Translate"
    assert res2 == res1
    assert calls == 1


def test_google_scraper_fallback_when_gtx_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def failing_gtx(text: str, source_lang: str, target_lang: str, timeout: float = 4.0) -> str:
        raise RuntimeError("gtx timeout")

    class WorkingGoogle:
        def __init__(self, source: str, target: str) -> None:
            assert source == "en"
            assert target == "ru"

        def translate(self, text: str) -> str:
            return "Привет"

    monkeypatch.setattr(translator_module, "_translate_google_gtx", failing_gtx)
    monkeypatch.setattr(translator_module, "GoogleTranslator", WorkingGoogle)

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


def test_detect_language_and_targets() -> None:
    assert detect_language("Привет мир") == ("ru", True)
    assert detect_language("Günaydın, teşekkürler") == ("tr", True)
    assert detect_language("merhaba nasilsin") == ("tr", True)
    assert detect_language("Hello world") == ("en", False)
    assert detect_language("   ") == ("ru", False)

    assert [lang.code for lang in get_target_languages("ru")] == ["en", "tr"]
    assert [lang.code for lang in get_target_languages("en")] == ["ru", "tr"]
    assert [lang.code for lang in get_target_languages("tr")] == ["ru", "en"]
    assert [lang.code for lang in get_target_languages("de")] == ["ru", "en"]


def test_google_gtx_detailed_auto_detect(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_detailed(
        text: str,
        source_lang: str,
        target_lang: str,
        timeout: float = 4.0,
    ) -> tuple[str, str | None]:
        assert source_lang == "auto"
        assert target_lang == "ru"
        return "Карандаш", "tr"

    monkeypatch.setattr(translator_module, "_translate_google_gtx_detailed", fake_detailed)

    service = TranslationService()
    res = service.translate("kalem", source_lang="auto", target_lang="ru")
    assert res.translated_text == "Карандаш"
    assert res.source_lang == "tr"
    assert res.detected_source_lang == "tr"
