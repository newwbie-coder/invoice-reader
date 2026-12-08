"""Create default Tally import templates if missing."""

import os

from openpyxl import Workbook

ROOT = os.path.dirname(os.path.dirname(__file__))
INPUT_PDFS = os.path.join(ROOT, "input_pdfs")


def ensure_stock_item_template():

    path = os.path.join(INPUT_PDFS, "Stock Item (1).xlsx")
    if os.path.isfile(path):
        return path

    os.makedirs(INPUT_PDFS, exist_ok=True)
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = "Stock Item"
    for col, header in enumerate(["Name", "Group Name", "Units"], start=1):
        worksheet.cell(row=1, column=col, value=header)
    workbook.save(path)
    return path


if __name__ == "__main__":
    created = ensure_stock_item_template()
    print(f"Stock item template ready: {created}")
