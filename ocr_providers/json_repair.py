import json
import re


def repair_json_text(text):

    repaired = text.strip()

    if repaired.startswith("```json"):
        repaired = repaired.replace("```json", "", 1)
        repaired = repaired.replace("```", "")
        repaired = repaired.strip()

    # Missing "}" before the next item object in an array.
    repaired = re.sub(
        r'("amount"\s*:\s*-?[\d.]+)\s*,\s*\{',
        r"\1\n    },\n    {",
        repaired,
    )

    # Trailing commas before closing braces/brackets.
    repaired = re.sub(r",\s*}", "}", repaired)
    repaired = re.sub(r",\s*]", "]", repaired)

    return repaired


def parse_invoice_json(text):

    text = text.strip()

    if text.startswith("```json"):
        text = text.replace("```json", "", 1)
        text = text.replace("```", "")
        text = text.strip()

    try:
        return json.loads(text)
    except json.JSONDecodeError as first_error:
        repaired = repair_json_text(text)
        try:
            return json.loads(repaired)
        except json.JSONDecodeError:
            raise first_error
