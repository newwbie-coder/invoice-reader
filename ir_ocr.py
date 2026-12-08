import json
import os
import sys

from invoice_documents import document_to_ocr_images, is_supported_invoice_file
from line_item_math import line_math_in_sync, normalize_item_fields
from ocr_providers import configure_console_encoding, get_ocr_provider, log
from ocr_providers.config import (
    AUTO_PRO_DIFFERENCE,
    ENABLE_PRO_RETRY,
    OCR_PROVIDER,
    TOTAL_TOLERANCE,
)

configure_console_encoding()

_provider = get_ocr_provider()
MODEL_FLASH = _provider.MODEL_FLASH
MODEL_PRO = _provider.MODEL_PRO


def validate_invoice(data):

    warnings = []
    items = data.get("items", [])

    items_total = sum(float(item.get("amount", 0) or 0) for item in items)
    tax = float(data.get("tax_amount", 0) or 0)
    extra = float(data.get("extra_charges", 0) or 0)
    invoice_total = float(data.get("invoice_total", 0) or 0)
    calculated_total = items_total + tax + extra
    total_difference = invoice_total - calculated_total

    if abs(total_difference) >= TOTAL_TOLERANCE:
        warnings.append(
            f"Invoice total mismatch: difference ₹{total_difference:,.2f} "
            f"(invoice ₹{invoice_total:,.2f} vs calculated ₹{calculated_total:,.2f})"
        )

    for index, item in enumerate(items, start=1):
        name = item.get("name", f"Row {index}")
        try:
            qty = float(item.get("qty", 0) or 0)
            rate = float(item.get("rate", 0) or 0)
            amount = float(item.get("amount", 0) or 0)
        except (TypeError, ValueError):
            warnings.append(f"Line {index} ({name}): invalid numeric values")
            continue

        if amount <= 0 or rate <= 0:
            warnings.append(
                f"Line {index} ({name}): rate or amount is zero/negative"
            )

        if not line_math_in_sync(qty, rate, amount):
            warnings.append(
                f"Line {index} ({name}): qty×rate ≠ amount "
                f"({qty}×{rate}={qty * rate:.2f}, amount={amount:.2f})"
            )

        if not str(item.get("unit", "")).strip():
            warnings.append(f"Line {index} ({name}): missing unit")

        if not str(item.get("hsn", "")).strip():
            warnings.append(f"Line {index} ({name}): missing HSN")

    return {
        "passed": len(warnings) == 0,
        "items_total": round(items_total, 2),
        "calculated_total": round(calculated_total, 2),
        "total_difference": round(total_difference, 2),
        "warnings": warnings,
    }


def _normalize_invoice(result):

    if "items" in result:
        result["items"] = [
            normalize_item_fields(dict(item)) for item in result["items"]
        ]
    return result


def _finalize_result(result, document_path, validation, model_used, provider):

    result["source_pdf"] = os.path.basename(document_path)
    _normalize_invoice(result)
    validation = dict(validation)
    validation["model_used"] = model_used
    validation["ocr_provider"] = provider.name
    validation["item_count"] = len(result.get("items", []))
    result["validation"] = validation
    return result


def _should_auto_pro_retry(validation):

    diff = abs(float(validation.get("total_difference", 0) or 0))
    if diff >= AUTO_PRO_DIFFERENCE:
        return True, f"total difference ₹{diff:,.2f}"

    if ENABLE_PRO_RETRY and not validation.get("passed"):
        return True, "validation warnings"

    return False, ""


def _pick_better_result(flash_result, pro_result, provider):

    flash_validation = validate_invoice(flash_result)
    pro_validation = validate_invoice(pro_result)

    flash_items = len(flash_result.get("items", []))
    pro_items = len(pro_result.get("items", []))
    flash_diff = abs(float(flash_validation.get("total_difference", 0) or 0))
    pro_diff = abs(float(pro_validation.get("total_difference", 0) or 0))

    if pro_diff < flash_diff:
        return pro_result, pro_validation, provider.MODEL_PRO
    if flash_diff < pro_diff:
        return flash_result, flash_validation, provider.MODEL_FLASH
    if pro_items > flash_items:
        return pro_result, pro_validation, provider.MODEL_PRO
    if flash_items > pro_items:
        return flash_result, flash_validation, provider.MODEL_FLASH
    return pro_result, pro_validation, provider.MODEL_PRO


def _flash_result_with_pro_failure(flash_validation, error_message):

    validation = dict(flash_validation)
    warnings = list(validation.get("warnings", []))
    warnings.insert(
        0,
        "Pro OCR unavailable (API busy) — kept Flash result. "
        "Try Remake with Pro later.",
    )
    validation["warnings"] = warnings
    validation["passed"] = False
    validation["pro_retry_failed"] = True
    validation["pro_retry_error"] = error_message
    return validation


def extract_invoice(document_path, model=None, on_status=None):

    """
    document_path: PDF or image file (jpg, png, etc.)

    model: None — Flash first, auto-Pro if difference is large
           MODEL_FLASH — Flash only (manual remake)
           MODEL_PRO — Pro only (manual remake with Pro)
    """

    if not is_supported_invoice_file(document_path):
        raise ValueError(f"Unsupported invoice file: {document_path}")

    provider = get_ocr_provider()
    image_paths, temp_paths = document_to_ocr_images(document_path)

    try:
        if model == provider.MODEL_PRO:
            result = provider.extract(image_paths, provider.MODEL_PRO, on_status)
            validation = validate_invoice(result)
            validation["pro_retry_enabled"] = ENABLE_PRO_RETRY
            return _finalize_result(
                result, document_path, validation, provider.MODEL_PRO, provider
            )

        flash_result = provider.extract(
            image_paths, provider.MODEL_FLASH, on_status
        )
        flash_validation = validate_invoice(flash_result)
        flash_validation["pro_retry_enabled"] = ENABLE_PRO_RETRY

        if model == provider.MODEL_FLASH:
            return _finalize_result(
                flash_result,
                document_path,
                flash_validation,
                provider.MODEL_FLASH,
                provider,
            )

        should_retry, retry_reason = _should_auto_pro_retry(flash_validation)
        if not should_retry:
            return _finalize_result(
                flash_result,
                document_path,
                flash_validation,
                provider.MODEL_FLASH,
                provider,
            )

        log(f"Auto Pro retry triggered: {retry_reason}")
        if on_status:
            on_status("Auto Pro retry running...")
        try:
            pro_result = provider.extract(
                image_paths, provider.MODEL_PRO, on_status
            )
        except Exception as error:
            if provider.is_retryable_error(error):
                validation = _flash_result_with_pro_failure(
                    flash_validation, str(error)
                )
                return _finalize_result(
                    flash_result,
                    document_path,
                    validation,
                    provider.MODEL_FLASH,
                    provider,
                )
            raise

        result, validation, model_used = _pick_better_result(
            flash_result, pro_result, provider
        )
        validation["auto_pro_retry"] = True
        validation["pro_retry_reason"] = retry_reason
        validation["retried_with_pro"] = model_used == provider.MODEL_PRO
        validation["flash_item_count"] = len(flash_result.get("items", []))
        validation["pro_item_count"] = len(pro_result.get("items", []))
        validation["flash_total_difference"] = flash_validation["total_difference"]
        validation["pro_total_difference"] = validate_invoice(pro_result)[
            "total_difference"
        ]
        validation["pro_retry_enabled"] = ENABLE_PRO_RETRY
        return _finalize_result(result, document_path, validation, model_used, provider)

    finally:
        for path in temp_paths:
            try:
                os.remove(path)
            except OSError:
                pass


def save_invoice_json(result, output_path="output.json"):

    with open(output_path, "w", encoding="utf-8") as handle:
        json.dump(result, handle, indent=4, ensure_ascii=False)


def _configure_console_encoding():

    configure_console_encoding()


if __name__ == "__main__":

    document_file = (
        sys.argv[1] if len(sys.argv) > 1 else "M.S.ENTERPRISES (MADURAI).pdf"
    )
    output_path = sys.argv[2] if len(sys.argv) > 2 else "output.json"

    if not os.path.isfile(document_file):
        print(f"File not found: {document_file}")
        sys.exit(1)

    result = extract_invoice(document_file)

    print(json.dumps(result, indent=4, ensure_ascii=False))
    save_invoice_json(result, output_path)

    print(f"\nSaved to {output_path}")
    print(f"source_pdf: {result['source_pdf']}")

    validation = result.get("validation", {})
    print(f"ocr_provider: {validation.get('ocr_provider', OCR_PROVIDER)}")
    print(f"model: {validation.get('model_used', MODEL_FLASH)}")
    print(f"validation: {'PASSED' if validation.get('passed') else 'FAILED'}")

    if validation.get("warnings"):
        print("\nWarnings:")
        for warning in validation["warnings"]:
            print(f"  - {warning}")

    if validation.get("auto_pro_retry"):
        print(
            f"\nAuto Pro retry: {validation.get('pro_retry_reason', '')} "
            f"(flash items={validation.get('flash_item_count')}, "
            f"pro items={validation.get('pro_item_count')})"
        )
