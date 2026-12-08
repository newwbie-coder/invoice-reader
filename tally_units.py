import os

STANDARD_UNIT = os.getenv("TALLY_STANDARD_UNIT", "Pcs").strip() or "Pcs"

UNIT_ALIASES = {
    "pcs": STANDARD_UNIT,
    "pc": STANDARD_UNIT,
    "piece": STANDARD_UNIT,
    "pieces": STANDARD_UNIT,
    "nos": STANDARD_UNIT,
    "no": STANDARD_UNIT,
    "no.": STANDARD_UNIT,
    "pac": STANDARD_UNIT,
    "pack": STANDARD_UNIT,
    "pkt": STANDARD_UNIT,
    "box": STANDARD_UNIT,
    "set": STANDARD_UNIT,
    "doz": STANDARD_UNIT,
    "dz": STANDARD_UNIT,
    "unit": STANDARD_UNIT,
    "units": STANDARD_UNIT,
}


def normalize_unit(value):

    text = str(value or "").strip()
    if not text:
        return STANDARD_UNIT

    key = text.lower()
    if key in UNIT_ALIASES:
        return UNIT_ALIASES[key]

    if text == STANDARD_UNIT:
        return STANDARD_UNIT

    return STANDARD_UNIT
