import json
import os
import time

from google import genai
from PIL import Image

from .base import OcrProvider
from .config import (
    OCR_FLASH_MAX_RETRIES,
    OCR_FLASH_RETRY_DELAYS,
    OCR_PRO_MAX_RETRIES,
    OCR_PRO_RETRY_DELAYS,
)
from .gemini_prompt import PROMPT
from .json_repair import parse_invoice_json
from .logutil import log


class GeminiStudioProvider(OcrProvider):

    name = "gemini_studio"
    MODEL_FLASH = "gemini-2.5-flash"
    MODEL_PRO = "gemini-2.5-pro"

    def __init__(self):

        api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        if not api_key:
            raise ValueError(
                "Missing API key. Set GEMINI_API_KEY (or GOOGLE_API_KEY) in .env"
            )
        self._client = genai.Client(api_key=api_key)

    def is_retryable_error(self, error):

        return self._is_retryable_api_error(error)

    def extract(self, image_paths, model, on_status=None):

        contents = [PROMPT]

        for path in image_paths:
            contents.append(Image.open(path))

        max_retries, retry_delays = self._retry_settings(model)
        last_error = None

        for attempt in range(max_retries + 1):
            try:
                response = self._client.models.generate_content(
                    model=model,
                    contents=contents,
                )

                text = response.text.strip()

                with open("raw_response.txt", "w", encoding="utf-8") as handle:
                    handle.write(text)

                return parse_invoice_json(text)

            except json.JSONDecodeError as error:
                log("\nJSON PARSE ERROR\n")
                log(text)
                raise error

            except Exception as error:
                last_error = error
                if attempt >= max_retries or not self._is_retryable_api_error(error):
                    raise

                delay = retry_delays[min(attempt, len(retry_delays) - 1)]
                status = (
                    f"API busy — retry {attempt + 1}/{max_retries + 1} "
                    f"in {delay}s ({model})..."
                )
                log(status)
                if on_status:
                    on_status(status)
                time.sleep(delay)

        raise last_error

    def _retry_settings(self, model):

        if model == self.MODEL_PRO:
            return OCR_PRO_MAX_RETRIES, OCR_PRO_RETRY_DELAYS
        return OCR_FLASH_MAX_RETRIES, OCR_FLASH_RETRY_DELAYS

    @staticmethod
    def _is_retryable_api_error(error):

        message = str(error).lower()
        retry_markers = (
            "503",
            "429",
            "unavailable",
            "high demand",
            "overloaded",
            "resource exhausted",
            "rate limit",
            "temporarily",
        )
        return any(marker in message for marker in retry_markers)
