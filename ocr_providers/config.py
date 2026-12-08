import os

from dotenv import load_dotenv

load_dotenv()

OCR_PROVIDER = os.getenv("OCR_PROVIDER", "gemini_studio").strip().lower()

ENABLE_PRO_RETRY = os.getenv(
    "ENABLE_PRO_RETRY", "false"
).lower() in ("1", "true", "yes")

AUTO_PRO_DIFFERENCE = float(os.getenv("AUTO_PRO_DIFFERENCE", "100"))

TOTAL_TOLERANCE = 1.0

OCR_FLASH_MAX_RETRIES = int(os.getenv("OCR_FLASH_MAX_RETRIES", "5"))
OCR_PRO_MAX_RETRIES = int(os.getenv("OCR_PRO_MAX_RETRIES", "7"))
OCR_FLASH_RETRY_DELAYS = (5, 10, 20, 30, 45)
OCR_PRO_RETRY_DELAYS = (10, 20, 30, 45, 60, 90, 120)
