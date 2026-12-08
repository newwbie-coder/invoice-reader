import os
import shutil

from openpyxl import Workbook, load_workbook

from stock_group import DEFAULT_STOCK_GROUP, infer_stock_group
from stock_master import filter_new_stock_items, master_list_available
from tally_units import normalize_unit


STOCK_ITEM_HEADERS = [
    "Name",
    "Group Name",
    "Units",
]

SHEET_NAME = "Stock Item"

TEMPLATE_PATH = os.path.join(
    os.path.dirname(__file__),
    "input_pdfs",
    "Stock Item (1).xlsx",
)


def _unique_stock_items(items):

    seen = set()
    stock_items = []

    for item in items:
        name = str(item.get("name", "")).strip()
        if not name or name in seen:
            continue

        seen.add(name)
        stock_group = str(item.get("stock_group", "")).strip()
        if not stock_group:
            stock_group = infer_stock_group(name)

        stock_items.append({
            "name": name,
            "stock_group": stock_group,
            "unit": normalize_unit(item.get("unit", "")),
        })

    return stock_items


def build_stock_item_rows(items, master_names=None, only_missing=False):

    unique_items = _unique_stock_items(items)

    if only_missing and master_names is not None:
        unique_items = filter_new_stock_items(unique_items, master_names)

    rows = []
    for item in unique_items:
        if not item["unit"]:
            raise ValueError(
                f"Unit is missing for item: {item['name']}. "
                "Set unit in the review grid before export."
            )
        rows.append([
            item["name"],
            item["stock_group"],
            item["unit"],
        ])

    if not rows:
        if only_missing and master_names:
            raise ValueError(
                "No new stock items to export. "
                "All invoice items already exist in data/stock_items.csv."
            )
        raise ValueError("No stock items to export.")

    return rows


def _write_stock_workbook(rows, output_path, template_path=TEMPLATE_PATH):

    if os.path.isfile(template_path):
        if os.path.abspath(output_path) != os.path.abspath(template_path):
            shutil.copy2(template_path, output_path)
        workbook = load_workbook(output_path)
        if SHEET_NAME in workbook.sheetnames:
            worksheet = workbook[SHEET_NAME]
            for name in list(workbook.sheetnames):
                if name != SHEET_NAME:
                    del workbook[name]
        else:
            worksheet = workbook.create_sheet(SHEET_NAME)
            if workbook.sheetnames[0] != SHEET_NAME:
                default = workbook.active
                if default.title != SHEET_NAME:
                    workbook.remove(default)
    else:
        workbook = Workbook()
        worksheet = workbook.active
        worksheet.title = SHEET_NAME

    for col_index, header in enumerate(STOCK_ITEM_HEADERS, start=1):
        worksheet.cell(row=1, column=col_index, value=header)

    while worksheet.max_row > 1:
        worksheet.delete_rows(2)

    for row_values in rows:
        worksheet.append(row_values)

    output_dir = os.path.dirname(output_path)
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)

    workbook.save(output_path)
    return output_path


def export_stock_items_excel(
    items,
    output_path,
    template_path=TEMPLATE_PATH,
    master_names=None,
    only_missing=False,
):

    rows = build_stock_item_rows(
        items,
        master_names=master_names,
        only_missing=only_missing,
    )
    return _write_stock_workbook(rows, output_path, template_path=template_path)


def default_stock_group():

    return DEFAULT_STOCK_GROUP
