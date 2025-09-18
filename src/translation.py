from typing import Optional

try:
    from deep_translator import GoogleTranslator  # type: ignore
except Exception:  # pragma: no cover
    GoogleTranslator = None  # Fallback to identity translation if unavailable


SUPPORTED_LANGUAGES = {
    "en": "English",
    "hi": "Hindi",
    "te": "Telugu",
    "ta": "Tamil",
}


class TranslatorService:
    """Simple wrapper around deep-translator GoogleTranslator with fallbacks.

    If translation fails, returns the original text.
    """

    def __init__(self):
        self._available = GoogleTranslator is not None

    def translate(self, text: str, source: Optional[str] = None, target: Optional[str] = None) -> str:
        if not text:
            return text
        if source is None:
            source = "auto"
        if target is None:
            target = "en"
        if source == target:
            return text

        if not self._available:
            return text

        try:
            translator = GoogleTranslator(source=source, target=target)
            return translator.translate(text)
        except Exception:
            return text
