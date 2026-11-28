"""Translation service with Google Translate primary, GTX fallback, and MyMemory fallback."""

from __future__ import annotations

import json
import urllib.parse
import urllib.request
from dataclasses import dataclass

from deep_translator import GoogleTranslator, MyMemoryTranslator

_MYMEMORY_LANG_MAP: dict[str, str] = {
    "ru": "ru-RU",
    "en": "en-GB",
    "tr": "tr-TR",
}


class TranslationError(Exception):
    """Raised when all translation engines fail."""


@dataclass(frozen=True)
class TranslationResult:
    translated_text: str
    source_lang: str
    target_lang: str
    engine: str


def _format_error(exc: Exception, max_len: int = 140) -> str:
    """Return a concise single-line error message for UI display."""
    first_line = str(exc).strip().splitlines()[0] if str(exc).strip() else type(exc).__name__
    if len(first_line) > max_len:
        return first_line[: max_len - 3].rstrip() + "..."
    return first_line


def _translate_google_gtx(
    text: str,
    source_lang: str,
    target_lang: str,
    timeout: float = 8.0,
) -> str:
    """Translate text via Google Translate's public GTX JSON endpoint."""
    params = urllib.parse.urlencode(
        {
            "client": "gtx",
            "sl": source_lang,
            "tl": target_lang,
            "dt": "t",
            "q": text,
        }
    )
    url = f"https://translate.googleapis.com/translate_a/single?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        payload = json.loads(resp.read().decode("utf-8"))

    if not isinstance(payload, list) or not payload or not isinstance(payload[0], list):
        return ""
    parts = [
        seg[0]
        for seg in payload[0]
        if isinstance(seg, list) and seg and isinstance(seg[0], str)
    ]
    return "".join(parts).strip()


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
            errors.append(f"Google Translate: {_format_error(exc)}")

        try:
            translated = _translate_google_gtx(
                text=clean_text,
                source_lang=source_lang,
                target_lang=target_lang,
            )
            if translated:
                return TranslationResult(
                    translated_text=translated,
                    source_lang=source_lang,
                    target_lang=target_lang,
                    engine="Google Translate",
                )
        except Exception as exc:
            errors.append(f"Google GTX: {_format_error(exc)}")

        # MyMemory does not support 'auto' source detection and expects locale codes.
        if source_lang != "auto":
            mm_source = _MYMEMORY_LANG_MAP.get(source_lang, source_lang)
            mm_target = _MYMEMORY_LANG_MAP.get(target_lang, target_lang)
            try:
                translated = MyMemoryTranslator(
                    source=mm_source,
                    target=mm_target,
                ).translate(clean_text)
                if translated:
                    return TranslationResult(
                        translated_text=translated,
                        source_lang=source_lang,
                        target_lang=target_lang,
                        engine="MyMemory",
                    )
            except Exception as exc:
                errors.append(f"MyMemory: {_format_error(exc)}")

        details = "; ".join(errors) if errors else "Неизвестная ошибка сервиса перевода"
        raise TranslationError(f"Не удалось выполнить перевод: {details}")
