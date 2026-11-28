"""Translation service with Google Translate primary and MyMemory fallback."""

from __future__ import annotations

from dataclasses import dataclass

from deep_translator import GoogleTranslator, MyMemoryTranslator


class TranslationError(Exception):
    """Raised when all translation engines fail."""


@dataclass(frozen=True)
class TranslationResult:
    translated_text: str
    source_lang: str
    target_lang: str
    engine: str


class TranslationService:
    """Translates text using free online providers without API keys."""

    def translate(
        self,
        text: str,
        source_lang: str = "auto",
        target_lang: str = "ru",
    ) -> TranslationResult:
        """Translate text from source_lang to target_lang."""
        clean_text = text.strip()
        if not clean_text:
            return TranslationResult(
                translated_text="",
                source_lang=source_lang,
                target_lang=target_lang,
                engine="none",
            )

        if source_lang != "auto" and source_lang == target_lang:
            return TranslationResult(
                translated_text=clean_text,
                source_lang=source_lang,
                target_lang=target_lang,
                engine="direct",
            )

        errors: list[str] = []

        try:
            translated = GoogleTranslator(
                source=source_lang,
                target=target_lang,
            ).translate(clean_text)
            if translated:
                return TranslationResult(
                    translated_text=translated,
                    source_lang=source_lang,
                    target_lang=target_lang,
                    engine="Google Translate",
                )
        except Exception as exc:
            errors.append(f"Google Translate: {exc}")

        # MyMemory does not support 'auto' source detection directly.
        if source_lang != "auto":
            try:
                translated = MyMemoryTranslator(
                    source=source_lang,
                    target=target_lang,
                ).translate(clean_text)
                if translated:
                    return TranslationResult(
                        translated_text=translated,
                        source_lang=source_lang,
                        target_lang=target_lang,
                        engine="MyMemory",
                    )
            except Exception as exc:
                errors.append(f"MyMemory: {exc}")

        details = "; ".join(errors) if errors else "Неизвестная ошибка сервиса перевода"
        raise TranslationError(f"Не удалось выполнить перевод: {details}")
