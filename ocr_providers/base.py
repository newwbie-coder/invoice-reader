from abc import ABC, abstractmethod


class OcrProvider(ABC):

    name: str
    MODEL_FLASH: str
    MODEL_PRO: str

    @abstractmethod
    def extract(self, image_paths, model, on_status=None):

        """
        Run OCR on rendered PDF page images.

        Returns a raw invoice dict matching the shared JSON schema
        (before normalization and validation).
        """

    def is_retryable_error(self, error):

        return False
