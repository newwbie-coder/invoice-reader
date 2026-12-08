from .base import OcrProvider


class GeminiVertexProvider(OcrProvider):

    name = "gemini_vertex"
    MODEL_FLASH = "gemini-2.5-flash"
    MODEL_PRO = "gemini-2.5-pro"

    def extract(self, image_paths, model, on_status=None):

        raise NotImplementedError(
            "Vertex AI OCR is not wired yet. "
            "Set OCR_PROVIDER=gemini_studio in .env for now."
        )
