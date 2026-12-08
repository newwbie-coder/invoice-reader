# Bunty Toys - Invoice OCR → Review → Tally Automation

**Last updated:** December 2026

## Project Goal

Build a purchase automation system for Bunty Toys.

**Current manual process:**

Invoice → Employee Reads → Tally Purchase Entry → Price List Update → Tally Stock Update

**Target process:**

```
Invoice PDF
  → OCR Extraction
  → Review Screen
  → Export Stock Items → Tally import (step 1)
  → Export Purchase → Tally import (step 2)
```

**Future:** direct Tally XML push (no manual Excel import).

**Objective:** reduce purchase entry from 15–30 minutes to ~1–3 minutes per invoice.

---

# Where We Stand (March 2026)

## V1 core loop — DONE

The employee can run the full workflow today:

1. **Open Invoice** — pick PDF, OCR runs in background, saves `{pdf_name}.json`
2. **Review** — fix grid, supplier ledger, tax, godown
3. **Export Stock Items** — import new items in Tally first
4. **Export Purchase** — import purchase voucher in Tally

## What is working

| Area | Status | Notes |
|------|--------|-------|
| OCR (Gemini Flash + Pro) | Working | Via `ocr_providers/gemini_studio.py` |
| OCR provider abstraction | Done | Swap backends via `OCR_PROVIDER` in `.env` |
| Review UI (`review_app.py`) | Done | Header, grid, search, PDF preview |
| PDF preview (`pdf_viewer.py`) | Done | Pages, zoom, fit width |
| Strict line validation | Done | ✓ only if qty×rate = amount to the paisa |
| Raw OCR values in grid | Done | No auto-calculating qty/rate/amount |
| Two-step Tally export | Done | Stock items + purchase Excel |
| Stock group inference | Done | Editable **Stock Group** column |
| Unit normalization | Done | All units → **Pcs** (`tally_units.py`) |
| Auto Pro retry | Done | When invoice difference ≥ ₹100 |
| Manual Remake OCR / Remake with Pro | Done | Buttons in review app |
| API retry (503/429) | Done | Flash: 5 retries; Pro: 7 retries, up to ~2 min |
| JSON repair | Done | Fixes common Gemini JSON typos |
| Flash fallback | Done | If Pro busy on auto-retry, keeps Flash result |
| Image invoices | Done | JPG, PNG, WEBP, BMP, TIFF as well as PDF |
| Stock item Excel | Done | Single `Stock Item` sheet: Name, Group Name, Units |
| Master list hook | Done | `data/stock_items.csv` drives New Items and missing-only export |
| Open export files | Done | Excel opens after stock and purchase export |

## What is NOT done yet

| Area | Priority | Notes |
|------|----------|-------|
| Paid Gemini billing | **You** | Enable in Google AI Studio; same API key |
| Fill `data/stock_items.csv` | High | Copy `data/stock_items.csv.example` and add real Tally item names |
| Supplier master (`data/suppliers.csv`) | Medium | Optional validation |
| Stock groups in Tally | High | CARS, DOLLS, TOYS, etc. must exist before stock import |
| Tally XML direct push | Future | Replace Excel import |
| PDF row-click highlight | Future | Click grid row → scroll PDF to line |
| Vertex AI provider | Future | `OCR_PROVIDER=gemini_vertex` (stub exists) |
| Azure / Google Document AI | Future | Enterprise SLA option |
| Exception popups | Deferred V1 | User fixes in grid; export warns if difference/warnings |
| AI / fuzzy item matching | Not V1 | Human is final authority |

---

# How to Run

```powershell
cd "d:\invoice reader"
.\venv\Scripts\python.exe review_app.py
```

**OCR CLI:**

```powershell
.\venv\Scripts\python.exe ir_ocr.py "input_pdfs\invoice.pdf" output.json
```

**Required `.env`:**

```env
GEMINI_API_KEY=your_key
OCR_PROVIDER=gemini_studio
```

**Optional `.env`:**

```env
ENABLE_PRO_RETRY=false
AUTO_PRO_DIFFERENCE=100
OCR_FLASH_MAX_RETRIES=5
OCR_PRO_MAX_RETRIES=7
```

---

# Project Files

| File | Purpose |
|------|---------|
| `ir_ocr.py` | Public OCR API: `extract_invoice()`, `validate_invoice()`, `save_invoice_json()` |
| `ocr_providers/` | Pluggable OCR backends (see below) |
| `review_app.py` | PySide6 review UI (main app) |
| `pdf_viewer.py` | PDF preview panel |
| `line_item_math.py` | Line math validation (`line_math_in_sync`) |
| `purchase_export.py` | Tally Purchase Excel export |
| `stock_item_export.py` | Tally Stock Item Excel export |
| `stock_group.py` | Auto stock group from item name keywords |
| `tally_units.py` | Normalize all units to `Pcs` |
| `input_pdfs/Purchase (1).xlsx` | Tally purchase voucher template |
| `input_pdfs/AllAccountingMasters.xlsx` | Tally masters template |

### OCR provider layer

```
ocr_providers/
  base.py           — OcrProvider interface
  config.py         — env settings
  gemini_studio.py  — Gemini AI Studio (default)
  gemini_prompt.py  — extraction prompt
  gemini_vertex.py  — stub for future Vertex AI
  json_repair.py    — repair malformed AI JSON
```

**Switch provider later:** implement new class, register in `ocr_providers/__init__.py`, set `OCR_PROVIDER=...`.

---

# OCR Philosophy (V1)

**DO NOT implement:**

- AI item matching
- Embeddings / vector DB
- Fuzzy matching

**Workflow:**

```
OCR → Review → Human Confirmation → Tally export
```

Human remains final authority. Keep V1 simple.

### OCR rules (current)

- Extract **printed** qty, rate, amount — do not derive one from another in post-processing
- **Strict line math:** ✓ only when `qty × rate = amount` (0 paisa tolerance)
- **Invoice total** difference can be small at header level; line rows must be strict
- Multi-page: extract **every** product row on **all** pages
- Auto **Pro** retry when `|invoice_total − (items + tax + extras)| ≥ ₹100`
- On 503: retry with backoff; Pro failure on auto-retry → keep Flash result

### JSON schema

```json
{
  "document_type": "TAX_INVOICE",
  "supplier_name": "",
  "supplier_gstin": "",
  "invoice_no": "",
  "invoice_date": "",
  "invoice_total": 0,
  "tax_amount": 0,
  "extra_charges": 0,
  "items": [
    {
      "name": "",
      "hsn": "",
      "qty": 0,
      "unit": "Pcs",
      "rate": 0,
      "amount": 0
    }
  ],
  "source_pdf": "filename.pdf",
  "validation": {
    "passed": false,
    "ocr_provider": "gemini_studio",
    "model_used": "gemini-2.5-flash",
    "total_difference": 0,
    "warnings": []
  }
}
```

---

# Review Screen

**Technology:** PySide6

## Header

- Invoice File (shows OCR status while running)
- **Supplier Ledger** — editable (exact Tally name)
- Invoice Total (from OCR, read-only)
- Items Total, **Tax**, **Expenses** (tax/expenses editable)
- Calculated, **Difference** (color coded)
- Stats: Total Qty, Items Found, Warnings, New Items (0 until master list)
- **Godown** — editable combo (`NEW MAIN LOCATION`, etc.)

## Item grid

| Column | Editable | Notes |
|--------|----------|-------|
| Status | No | ✓ / ⚠ / ❌ |
| Item Name | Yes | |
| Stock Group | Yes | Auto-filled from `stock_group.py` |
| HSN | Yes | |
| Qty | Yes | |
| Unit | Yes | Normalized to Pcs on load |
| Rate | Yes | |
| Amount | Yes | |

**Search** filters item names in real time.

## PDF preview

- Page navigation, zoom +/-, fit width
- Linked via `source_pdf` in JSON

## Buttons

| Button | Action |
|--------|--------|
| Open Invoice | PDF → OCR → load JSON + preview |
| Remake OCR | Re-run Flash only |
| Remake with Pro | Re-run Pro only |
| Load JSON | Open saved JSON |
| Reload | Re-read current JSON file |
| Save JSON | Save grid edits to JSON |
| Export Stock Items | Step 1 — Tally stock item Excel |
| Export Purchase | Step 2 — Tally purchase Excel |
| Exit | |

---

# Status Validation Rules

**❌** — missing/invalid qty, rate, or amount; or any ≤ 0

**⚠** — qty×rate ≠ amount; or missing unit; or missing HSN  
(tooltip shows expected vs actual amount on math mismatch)

**✓** — all fields present, all > 0, unit + HSN present, qty×rate = amount exactly

No auto-recalc on grid edit (editing one field does not rewrite others).

---

# Difference Logic

```
Difference = Invoice Total − (Items Total + Tax + Expenses)
```

| Color | Condition |
|-------|-----------|
| Green | `abs(difference) < ₹1` |
| Yellow | `abs(difference) < ₹100` |
| Red | `abs(difference) ≥ ₹100` |

Export shows warning if `|difference| ≥ ₹1` or any row warnings.

---

# Supplier Handling (V1)

- Use **exact** supplier ledger name in editable header field
- Works for new suppliers (no master check yet)
- No exception popup — employee enters correct name before export

---

# Item Handling (V1)

- Use exact OCR item names (editable in grid)
- **Two-step Tally import** avoids exception-create posting amount-only without qty:
  1. Export Stock Items → Tally import
  2. Export Purchase → Tally import
- Stock groups (CARS, DOLLS, BALLS, GUNS, CARDS, TOYS, etc.) must **already exist** in Tally
- No automatic matching, aliases, or fuzzy logic

---

# Tally Export Rules

### Purchase export (`purchase_export.py`)

- **Voucher Date** = today (not invoice date)
- **Change Mode** = `Item Invoice` on **first item row only**
- Supplier row (cr), tax/expense rows (dr), item rows with godown
- Extra columns: Actual Quantity, Quantity UOM, Item Allocations qty/UOM
- All units exported as **Pcs**
- Godown from UI (not hardcoded)

### Stock item export (`stock_item_export.py`)

- Deduped items: Name, Group Name, Units
- Uses `AllAccountingMasters.xlsx` template

---

# Tally Workflow (Future)

**Goal:** employee does not manually import Excel files.

```
Review Screen → Generate Purchase Voucher → Send directly to Tally
```

**Technology:** Tally XML API — not implemented.

---

# Employee Workflow (Current)

```
Open Invoice
  → wait for OCR (watch header for retries)
  → fix ⚠ / ❌ rows against PDF
  → set Supplier Ledger + Godown
  → Export Stock Items → Tally import
  → Export Purchase → Tally import
```

If **Difference** is red or rows have warnings, fix before export (or confirm export anyway).

**OCR reliability tips:**

- Enable **paid** Gemini billing
- Run heavy invoices **morning IST** (5–10 AM best)
- Large difference → **Remake with Pro**
- 503 error → click **Retry** or wait 1–2 minutes

---

# Remaining Tasks (Ordered)

## Phase 1 — Production hardening (next)

- [ ] User enables **paid Gemini** billing
- [ ] Daily testing on real supplier PDFs (DANG TRADING, PRIME TOYS, OBSO, etc.)
- [ ] Confirm stock groups exist in Tally before stock item import
- [ ] Provide / load `data/stock_items.csv` master list
- [ ] Wire **New Items** counter + export only missing stock items

## Phase 2 — Quality of life

- [ ] `data/suppliers.csv` optional validation
- [ ] PDF row-click → highlight line on preview
- [ ] Save supplier_ledger back into JSON on export
- [ ] Batch folder: process multiple PDFs in queue

## Phase 3 — Infrastructure

- [ ] Implement `gemini_vertex.py` (Vertex AI Gemini)
- [ ] Evaluate Azure Document Intelligence / Google Document AI for SLA
- [ ] Hybrid: Document AI primary + Gemini fallback on large difference

## Phase 4 — Tally automation

- [ ] Tally XML direct push (no Excel import)
- [ ] Price list update automation
- [ ] Stock update automation

## Not V1 (explicitly deferred)

- [ ] AI item matching / embeddings / fuzzy logic
- [ ] Exception popups for missing supplier/item
- [ ] Alias learning from corrections
- [ ] Part Number / category dependency in Tally exports

---

# Future Matching Roadmap (NOT V1)

Possible future workflow:

```
Supplier + OCR Item Name + Historical Corrections → Suggested Match
```

Gemini only as fallback when deterministic matching fails.

---

# Known Issues / Lessons

| Issue | Mitigation |
|-------|------------|
| Gemini 503 (API busy) | Retries, Retry button, morning runs, paid billing |
| OCR missed item | Auto Pro on ₹100+ difference; Remake with Pro |
| Broken JSON from AI | `json_repair.py` auto-fixes common typos |
| Windows ₹ in console | UTF-8 console + safe logging |
| Tally exception-create missing qty | Two-step stock + purchase import |
| MRP vs net rate on invoice | Strict line validation flags mismatch |

---

# Decisions Log

| Decision | Choice |
|----------|--------|
| V1 matching | None — human confirms all |
| Unit standard | `Pcs` everywhere |
| Line math tolerance | 0 paisa for ✓ |
| Header difference tolerance | Green < ₹1, yellow < ₹100 |
| OCR values vs calculated | Display OCR only; no infer on load |
| Tally new items | Two-step import, not exception-create |
| Voucher date on export | Today |
| OCR backend | `gemini_studio` default; abstraction for future |
| Pro retry trigger | Auto when difference ≥ ₹100 |
