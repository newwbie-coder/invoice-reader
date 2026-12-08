import os
import shutil
from datetime import datetime

from openpyxl import load_workbook

from tally_units import normalize_unit


TEMPLATE_PATH = os.path.join(
    os.path.dirname(__file__),
    "input_pdfs",
    "Purchase (1).xlsx",
)

VOUCHER_TYPE = "purchase"
PURCHASE_LEDGER = "purchase"
TAX_LEDGER = "tax"
EXPENSES_LEDGER = "Additional Charges"
CHANGE_MODE_ITEM = "Item Invoice"

HEADERS = [
    "Voucher Date",
    "Voucher Type Name",
    "Ledger Name",
    "Ledger Amount",
    "Ledger Amount Dr/Cr",
    "Item Name",
    "Billed Quantity",
    "Item Rate",
    "Item Rate per",
    "Item Amount",
    "Item Allocations - Godown Name",
    "Change Mode ",
    "Actual Quantity",
    "Quantity UOM",
    "Item Allocations - Billed Quantity",
    "Item Allocations - UOM",
]


def _blank_row():

    return [None] * len(HEADERS)


def build_purchase_rows(invoice_data, items, godown, supplier_ledger=None):

    supplier = (supplier_ledger or invoice_data.get("supplier_name", "")).strip()
    if not supplier:
        raise ValueError(
            "Supplier ledger name is required. Enter the exact Tally ledger name."
        )

    godown = (godown or "").strip()
    if not godown:
        raise ValueError("Godown is required.")

    if not items:
        raise ValueError("No item lines to export.")

    invoice_total = float(invoice_data.get("invoice_total", 0) or 0)
    tax_amount = float(invoice_data.get("tax_amount", 0) or 0)
    extra_charges = float(invoice_data.get("extra_charges", 0) or 0)
    items_total = round(
        sum(float(item.get("amount", 0) or 0) for item in items),
        2,
    )

    voucher_date = datetime.today()

    rows = []

    supplier_row = _blank_row()
    supplier_row[0] = voucher_date
    supplier_row[1] = VOUCHER_TYPE
    supplier_row[2] = supplier
    supplier_row[3] = invoice_total
    supplier_row[4] = "cr"
    rows.append(supplier_row)

    if tax_amount > 0:
        tax_row = _blank_row()
        tax_row[2] = TAX_LEDGER
        tax_row[3] = tax_amount
        tax_row[4] = "dr"
        rows.append(tax_row)

    if extra_charges > 0:
        expense_row = _blank_row()
        expense_row[2] = EXPENSES_LEDGER
        expense_row[3] = extra_charges
        expense_row[4] = "dr"
        rows.append(expense_row)

    for index, item in enumerate(items):
        item_row = _blank_row()

        if index == 0:
            item_row[2] = PURCHASE_LEDGER
            item_row[3] = items_total
            item_row[4] = "dr"

        qty = float(item.get("qty", 0) or 0)
        rate = float(item.get("rate", 0) or 0)
        amount = float(item.get("amount", 0) or 0)
        unit = normalize_unit(item.get("unit", ""))

        item_row[5] = str(item.get("name", "")).strip()
        item_row[6] = qty
        item_row[7] = rate
        item_row[8] = unit
        item_row[9] = amount
        item_row[10] = godown
        if index == 0:
            item_row[11] = CHANGE_MODE_ITEM
        item_row[12] = qty
        item_row[13] = unit
        item_row[14] = qty
        item_row[15] = unit

        rows.append(item_row)

    return rows


def export_purchase_excel(
    invoice_data,
    items,
    godown,
    output_path,
    template_path=TEMPLATE_PATH,
    supplier_ledger=None,
):

    if not os.path.isfile(template_path):
        raise FileNotFoundError(f"Purchase template not found: {template_path}")

    rows = build_purchase_rows(
        invoice_data,
        items,
        godown,
        supplier_ledger=supplier_ledger,
    )

    if os.path.abspath(output_path) != os.path.abspath(template_path):
        shutil.copy2(template_path, output_path)

    workbook = load_workbook(output_path)
    worksheet = workbook["Accounting Voucher"]

    while worksheet.max_row > 1:
        worksheet.delete_rows(2)

    for col_index, header in enumerate(HEADERS, start=1):
        worksheet.cell(row=1, column=col_index, value=header)

    for row_values in rows:
        worksheet.append(row_values)

    workbook.save(output_path)
    return output_path
