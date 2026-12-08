import csv
import os


DEFAULT_MASTER_PATH = os.path.join(
    os.path.dirname(__file__),
    "data",
    "stock_items.csv",
)


def _normalize_master_name(name):

    return str(name or "").strip()


def load_stock_master(path=None):

    master_path = path or DEFAULT_MASTER_PATH
    names = set()

    if not os.path.isfile(master_path):
        return names

    with open(master_path, "r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            name = _normalize_master_name(
                row.get("Name") or row.get("name") or row.get("Item Name")
            )
            if name:
                names.add(name)

    return names


def master_list_available(path=None):

    return os.path.isfile(path or DEFAULT_MASTER_PATH)


def count_new_items(items, master_names):

    if not master_names:
        return 0

    seen = set()
    new_count = 0

    for item in items:
        name = _normalize_master_name(item.get("name"))
        if not name or name in seen:
            continue
        seen.add(name)
        if name not in master_names:
            new_count += 1

    return new_count


def filter_new_stock_items(items, master_names):

    if not master_names:
        return list(items)

    seen = set()
    filtered = []

    for item in items:
        name = _normalize_master_name(item.get("name"))
        if not name or name in seen:
            continue
        seen.add(name)
        if name not in master_names:
            filtered.append(item)

    return filtered
