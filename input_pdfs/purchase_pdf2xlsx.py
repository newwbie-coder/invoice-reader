import pdfplumber
import pandas as pd
from datetime import datetime
import re
import os
from decimal import Decimal, getcontext

# High precision for accounting safety
getcontext().prec = 28

# -------------------------------------------------
# Utility
# -------------------------------------------------

def is_number(val):
    try:
        Decimal(val)
        return True
    except:
        return False


# -------------------------------------------------
# PDF Extraction Logic
# -------------------------------------------------

def extract_items_from_pdf(pdf_path):
    """
    Extracts item name, quantity and amount from PDF.
    Rate is NOT trusted; it is derived later as amount / qty.
    """
    items = []

    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            text = page.extract_text()
            if not text:
                continue

            lines = text.split("\n")

            for line in lines:
                line = line.strip()
                lower = line.lower()

                if not line:
                    continue
                if "packing" in lower:
                    continue
                if "round" in lower:
                    continue
                if "total" in lower:
                    continue

                parts = re.split(r"\s{2,}", line)
                numeric = [p for p in parts if is_number(p)]

                # Need at least qty and amount
                if len(numeric) < 2:
                    continue

                try:
                    amount = Decimal(numeric[-1])
                    qty = Decimal(numeric[-2])

                    if qty <= 0 or amount <= 0:
                        continue

                    item_name = parts[0].strip()

                    items.append({
                        "name": item_name,
                        "qty": qty,
                        "amount": amount
                    })

                except:
                    continue

    return items


# -------------------------------------------------
# Excel Generation Logic (EXPLICIT ROW ORDER)
# -------------------------------------------------

def generate_purchase_excel(items, supplier_name, output_path):
    today = datetime.today().strftime("%d/%m/%Y")

    rows = []
    total_amount = Decimal("0")

    # ---- Calculate total amount ----
    for item in items:
        total_amount += item["amount"]

    # ---- Row 1: Supplier Ledger (CR) ----
    rows.append({
        "Voucher Date": today,
        "Voucher Type Name": "purchase",
        "Voucher Number": "",
        "Buyer/Supplier - Address": supplier_name,
        "Buyer/Supplier - Pincode": "",
        "Ledger Name": supplier_name,
        "Ledger Amount": total_amount,
        "Ledger Amount Dr/Cr": "cr",
        "Item Name": "",
        "Billed Quantity": "",
        "Item Rate": "",
        "Item Rate Unit": "",
        "Item Amount": ""
    })

    # ---- Row 2: Purchase Ledger (DR) ----
    rows.append({
        "Voucher Date": today,
        "Voucher Type Name": "purchase",
        "Voucher Number": "",
        "Buyer/Supplier - Address": supplier_name,
        "Buyer/Supplier - Pincode": "",
        "Ledger Name": "purchase",
        "Ledger Amount": total_amount,
        "Ledger Amount Dr/Cr": "dr",
        "Item Name": "",
        "Billed Quantity": "",
        "Item Rate": "",
        "Item Rate Unit": "",
        "Item Amount": ""
    })

    # ---- Row 3 onwards: Item rows ONLY ----
    for item in items:
        rate = item["amount"] / item["qty"]

        rows.append({
            "Voucher Date": today,
            "Voucher Type Name": "purchase",
            "Voucher Number": "",
            "Buyer/Supplier - Address": supplier_name,
            "Buyer/Supplier - Pincode": "",
            "Ledger Name": "",
            "Ledger Amount": "",
            "Ledger Amount Dr/Cr": "",
            "Item Name": item["name"],
            "Billed Quantity": item["qty"],
            "Item Rate": rate,
            "Item Rate Unit": "pcs",
            "Item Amount": item["amount"]
        })

    df = pd.DataFrame(rows)
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    df.to_excel(output_path, index=False)


# -------------------------------------------------
# Main
# -------------------------------------------------

def main():
    print("\n--- PURCHASE PDF → EXCEL TOOL ---\n")

    pdf_path = input("Enter PDF bill path: ").strip()
    supplier_name = input("Enter supplier name (exact Tally ledger name): ").strip()

    if not os.path.exists(pdf_path):
        print("❌ PDF not found.")
        return

    items = extract_items_from_pdf(pdf_path)

    if not items:
        print("❌ No valid items detected.")
        return

    output_file = "output_excel/PURCHASE_VOUCHER.xlsx"
    generate_purchase_excel(items, supplier_name, output_file)

    print("\n✅ Purchase voucher Excel generated successfully.")
    print(f"📄 File: {output_file}")


if __name__ == "__main__":
    main()
