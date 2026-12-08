from .base import OcrProvider
from .config import OCR_PROVIDER
from .gemini_studio import GeminiStudioProvider
from .gemini_vertex import GeminiVertexProvider
from .logutil import configure_console_encoding, log

_PROVIDERS = {
    "gemini_studio": GeminiStudioProvider,
    "gemini_vertex": GeminiVertexProvider,
}


def get_ocr_provider(name=None):

    provider_name = (name or OCR_PROVIDER).strip().lower()
    provider_cls = _PROVIDERS.get(provider_name)

    if provider_cls is None:
        supported = ", ".join(sorted(_PROVIDERS))
        raise ValueError(
            f"Unknown OCR_PROVIDER '{provider_name}'. Supported: {supported}"
        )

    return provider_cls()


__all__ = [
    "OcrProvider",
    "OCR_PROVIDER",
    "GeminiStudioProvider",
    "GeminiVertexProvider",
    "configure_console_encoding",
    "get_ocr_provider",
    "log",
]
