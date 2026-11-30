"""Translation service with Google GTX primary (Keep-Alive), Google scraper fallback, and MyMemory fallback."""

from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass
import threading

import requests
from deep_translator import GoogleTranslator, MyMemoryTranslator

_MYMEMORY_LANG_MAP: dict[str, str] = {
    "ru": "ru-RU",
    "en": "en-GB",
    "tr": "tr-TR",
}

_GTX_URL = "https://translate.googleapis.com/translate_a/single"
_CACHE_MAX_SIZE = 512
_thread_local = threading.local()


def _get_session() -> requests.Session:
    """Return a thread-local requests.Session for HTTP Keep-Alive connection reuse."""
    session = getattr(_thread_local, "session", None)
    if session is None:
        session = requests.Session()
        session.headers.update({"User-Agent": "Mozilla/5.0"})
        _thread_local.session = session
    return session


class TranslationError(Exception):
    """Raised when all translation engines fail."""


@dataclass(frozen=True)
class TranslationResult:
    translated_text: str
    source_lang: str
    target_lang: str
    engine: str
    detected_source_lang: str | None = None


def _format_error(exc: Exception, max_len: int = 140) -> str:
    """Return a concise single-line error message for UI display."""
    first_line = str(exc).strip().splitlines()[0] if str(exc).strip() else type(exc).__name__
    if len(first_line) > max_len:
        return first_line[: max_len - 3].rstrip() + "..."
    return first_line


def _translate_google_gtx_detailed(
    text: str,
    source_lang: str,
    target_lang: str,
    timeout: float = 4.0,
) -> tuple[str, str | None]:
    """Translate text via Google Translate's public GTX JSON endpoint and return detected language."""
    session = _get_session()
    resp = session.get(
        _GTX_URL,
        params={
            "client": "gtx",
            "sl": source_lang,
            "tl": target_lang,
            "dt": "t",
            "q": text,
        },
        timeout=timeout,
    )
    resp.raise_for_status()
    payload = resp.json()

    if not isinstance(payload, list) or not payload or not isinstance(payload[0], list):
        return "", None
    parts = [
        seg[0]
        for seg in payload[0]
        if isinstance(seg, list) and seg and isinstance(seg[0], str)
    ]
    detected: str | None = None
    if len(payload) > 2 and isinstance(payload[2], str) and payload[2].strip():
        detected = payload[2].split("-")[0].strip().lower()
    return "".join(parts).strip(), detected


def _translate_google_gtx(
    text: str,
    source_lang: str,
    target_lang: str,
    timeout: float = 4.0,
) -> str:
    """Translate text via Google Translate's public GTX JSON endpoint."""
    translated, _ = _translate_google_gtx_detailed(
        text=text,
        source_lang=source_lang,
        target_lang=target_lang,
        timeout=timeout,
    )
    return translated


_DEFAULT_GTX_FN = _translate_google_gtx


class TranslationService:
    """Translates text using free online providers without API keys."""

    def __init__(self, cache_size: int = _CACHE_MAX_SIZE) -> None:
        self._cache_size = max(0, cache_size)
        self._cache: OrderedDict[tuple[str, str, str], TranslationResult] = OrderedDict()
        self._cache_lock = threading.Lock()

    def get_cached(
        self,
        text: str,
        source_lang: str = "auto",
        target_lang: str = "ru",
    ) -> TranslationResult | None:
        """Return a cached translation if available, without network I/O."""
        clean_text = text.strip()
        if not clean_text or self._cache_size == 0:
            return None
        key = (source_lang, target_lang, clean_text)
        with self._cache_lock:
            result = self._cache.get(key)
            if result is not None:
                self._cache.move_to_end(key)
            return result

    def _put_cached(self, key: tuple[str, str, str], result: TranslationResult) -> None:
        if self._cache_size == 0:
            return
        with self._cache_lock:
            self._cache[key] = result
            self._cache.move_to_end(key)
            while len(self._cache) > self._cache_size:
                self._cache.popitem(last=False)

    def prewarm(self) -> None:
        """Warm up TLS/HTTP connection to Google GTX in the background."""
        try:
            _translate_google_gtx("hi", source_lang="en", target_lang="ru", timeout=3.0)
        except Exception:
            pass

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

        cache_key = (source_lang, target_lang, clean_text)
        cached = self.get_cached(clean_text, source_lang=source_lang, target_lang=target_lang)
        if cached is not None:
            return cached

        errors: list[str] = []

        # Primary: fast JSON endpoint with HTTP Keep-Alive
        try:
            if _translate_google_gtx is _DEFAULT_GTX_FN:
                translated, detected = _translate_google_gtx_detailed(
                    text=clean_text,
                    source_lang=source_lang,
                    target_lang=target_lang,
                )
            else:
                translated = _translate_google_gtx(
                    text=clean_text,
                    source_lang=source_lang,
                    target_lang=target_lang,
                )
                detected = None
            if translated:
                resolved_source = (
                    detected if source_lang == "auto" and detected else source_lang
                )
                result = TranslationResult(
                    translated_text=translated,
                    source_lang=resolved_source,
                    target_lang=target_lang,
                    engine="Google Translate",
                    detected_source_lang=detected,
                )
                self._put_cached(cache_key, result)
                return result
        except Exception as exc:
            errors.append(f"Google GTX: {_format_error(exc)}")

        # Fallback 1: deep_translator Google HTML scraper
        try:
            translated = GoogleTranslator(
                source=source_lang,
                target=target_lang,
            ).translate(clean_text)
            if translated:
                result = TranslationResult(
                    translated_text=translated,
                    source_lang=source_lang,
                    target_lang=target_lang,
                    engine="Google Translate",
                )
                self._put_cached(cache_key, result)
                return result
        except Exception as exc:
            errors.append(f"Google Translate: {_format_error(exc)}")

        # Fallback 2: MyMemory (does not support 'auto' source detection)
        if source_lang != "auto":
            mm_source = _MYMEMORY_LANG_MAP.get(source_lang, source_lang)
            mm_target = _MYMEMORY_LANG_MAP.get(target_lang, target_lang)
            try:
                translated = MyMemoryTranslator(
                    source=mm_source,
                    target=mm_target,
                ).translate(clean_text)
                if translated:
                    result = TranslationResult(
                        translated_text=translated,
                        source_lang=source_lang,
                        target_lang=target_lang,
                        engine="MyMemory",
                    )
                    self._put_cached(cache_key, result)
                    return result
            except Exception as exc:
                errors.append(f"MyMemory: {_format_error(exc)}")

        details = "; ".join(errors) if errors else "Неизвестная ошибка сервиса перевода"
        raise TranslationError(f"Не удалось выполнить перевод: {details}")
