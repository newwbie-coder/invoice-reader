from tally_units import normalize_unit

LINE_MATH_TOLERANCE = 0.0


def parse_line_number(value):

    if value is None:
        return None

    if isinstance(value, str) and not value.strip():
        return None

    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def is_clear(value):

    number = parse_line_number(value)
    return number is not None and number > 0


def format_qty(value):

    if abs(value - round(value)) < 0.01:
        return int(round(value))
    return round(value, 2)


def format_rate(value):

    return round(value, 2)


def line_math_in_sync(qty, rate, amount):

    q = parse_line_number(qty)
    r = parse_line_number(rate)
    a = parse_line_number(amount)

    if not (is_clear(q) and is_clear(r) and is_clear(a)):
        return False

    return abs(round(q * r, 2) - round(a, 2)) <= LINE_MATH_TOLERANCE


def resolve_effective_rate(item, tolerance=1.0):

    qty = parse_line_number(item.get("qty"))
    rate = parse_line_number(item.get("rate"))
    amount = parse_line_number(item.get("amount"))

    if not is_clear(qty) or not is_clear(amount):
        return item

    effective_rate = format_rate(amount / qty)

    if not is_clear(rate):
        item["rate"] = effective_rate
        return item

    if abs(qty * rate - amount) > tolerance:
        item["rate"] = effective_rate

    return item


def normalize_item_fields(item):

    if item.get("unit") is not None:
        item["unit"] = normalize_unit(item.get("unit", ""))
    return item


def infer_line_item(item):

    item = normalize_item_fields(dict(item))

    qty = parse_line_number(item.get("qty"))
    rate = parse_line_number(item.get("rate"))
    amount = parse_line_number(item.get("amount"))

    qty_clear = is_clear(qty)
    rate_clear = is_clear(rate)
    amount_clear = is_clear(amount)

    if qty_clear and rate_clear and not amount_clear:
        item["amount"] = round(qty * rate, 2)

    elif amount_clear and qty_clear and not rate_clear:
        item["rate"] = format_rate(amount / qty)

    elif amount_clear and rate_clear and not qty_clear:
        item["qty"] = format_qty(amount / rate)

    return resolve_effective_rate(item)


def infer_all_items(items):

    return [infer_line_item(dict(item)) for item in items]
