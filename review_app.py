import os
import sys
import json
import subprocess

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
    QAbstractItemView,
)

from invoice_documents import INVOICE_FILE_FILTER
from ir_ocr import MODEL_FLASH, MODEL_PRO
from line_item_math import line_math_in_sync, normalize_item_fields
from pdf_viewer import PdfPreviewPanel
from purchase_export import export_purchase_excel
from stock_group import infer_stock_group
from stock_item_export import export_stock_items_excel
from stock_master import (
    count_new_items,
    load_stock_master,
    master_list_available,
)
from tally_units import normalize_unit


class OcrWorker(QThread):

    finished = Signal(dict, str, str)
    failed = Signal(str)
    progress = Signal(str)

    def __init__(self, pdf_path, json_path, model=None):
        super().__init__()
        self.pdf_path = pdf_path
        self.json_path = json_path
        self.model = model

    def run(self):

        try:
            from ir_ocr import (
                _configure_console_encoding,
                extract_invoice,
                save_invoice_json,
            )

            _configure_console_encoding()
            result = extract_invoice(
                self.pdf_path,
                model=self.model,
                on_status=self.progress.emit,
            )
            save_invoice_json(result, self.json_path)
            self.finished.emit(result, self.json_path, self.pdf_path)

        except Exception as e:
            self.failed.emit(str(e))


GODOWNS = [
    "NEW MAIN LOCATION",
    "0000 NEW  MAIN LOCATION",
    "MK TOYS",
]

COL_STATUS = 0
COL_NAME = 1
COL_GROUP = 2
COL_HSN = 3
COL_QTY = 4
COL_UNIT = 5
COL_RATE = 6
COL_AMOUNT = 7


class ReviewApp(QMainWindow):

    def __init__(self):
        super().__init__()

        self.invoice_data = {}
        self.current_file = None
        self.pdf_path = None
        self._updating_table = False
        self.item_originals = {}
        self.ocr_worker = None
        self._last_ocr_model = None
        self.stock_master_names = load_stock_master()

        self.setWindowTitle("Invoice Review System")
        self.resize(1400, 800)

        self.init_ui()

    def init_ui(self):

        central = QWidget()
        self.setCentralWidget(central)

        main_layout = QVBoxLayout(central)

        # =====================================================
        # HEADER
        # =====================================================

        header_box = QGroupBox("Invoice Summary")

        header_layout = QHBoxLayout()

        left_layout = QVBoxLayout()
        right_layout = QVBoxLayout()

        self.lbl_file = QLabel("Invoice File : -")

        supplier_row = QHBoxLayout()
        supplier_row.addWidget(QLabel("Supplier Ledger"))
        self.supplier_ledger = QLineEdit()
        self.supplier_ledger.setPlaceholderText(
            "Exact Tally ledger name (new or existing supplier)"
        )
        supplier_row.addWidget(self.supplier_ledger)

        self.lbl_invoice_total = QLabel("Invoice Total : ₹0.00")

        self.lbl_items_total = QLabel("Items Total : ₹0.00")

        tax_row = QHBoxLayout()
        tax_row.addWidget(QLabel("Tax"))
        self.tax_amount = QLineEdit()
        self.tax_amount.setPlaceholderText("0.00")
        self.tax_amount.textChanged.connect(self.recalculate_summary)
        tax_row.addWidget(self.tax_amount)

        expenses_row = QHBoxLayout()
        expenses_row.addWidget(QLabel("Expenses"))
        self.expenses_amount = QLineEdit()
        self.expenses_amount.setPlaceholderText("0.00")
        self.expenses_amount.textChanged.connect(self.recalculate_summary)
        expenses_row.addWidget(self.expenses_amount)

        self.lbl_calculated_total = QLabel("Calculated : ₹0.00")
        self.lbl_difference = QLabel("Difference : ₹0.00")
        self.lbl_difference.setStyleSheet(
            "font-weight: bold; font-size: 14px; padding: 4px;"
        )

        left_layout.addWidget(self.lbl_file)
        left_layout.addLayout(supplier_row)

        left_layout.addWidget(self.lbl_invoice_total)

        left_layout.addWidget(self.lbl_items_total)
        left_layout.addLayout(tax_row)
        left_layout.addLayout(expenses_row)

        left_layout.addWidget(self.lbl_calculated_total)
        left_layout.addWidget(self.lbl_difference)

        self.lbl_total_qty = QLabel("Total Qty : 0")
        self.lbl_items_found = QLabel("Items Found : 0")
        self.lbl_warnings = QLabel("Warnings : 0")
        self.lbl_new_items = QLabel("New Items : 0")

        right_layout.addWidget(self.lbl_total_qty)
        right_layout.addWidget(self.lbl_items_found)
        right_layout.addWidget(self.lbl_warnings)
        right_layout.addWidget(self.lbl_new_items)

        self.godown_combo = QComboBox()
        self.godown_combo.setEditable(True)
        self.godown_combo.addItems(GODOWNS)

        right_layout.addWidget(QLabel("Godown (Tally name)"))
        right_layout.addWidget(self.godown_combo)

        header_layout.addLayout(left_layout)
        header_layout.addStretch()
        header_layout.addLayout(right_layout)

        header_box.setLayout(header_layout)

        main_layout.addWidget(header_box)

        # =====================================================
        # MAIN AREA
        # =====================================================

        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText("Search Item...")
        self.search_box.textChanged.connect(self.filter_table)

        main_layout.addWidget(self.search_box)

        content_layout = QHBoxLayout()

        # -------------------------
        # TABLE
        # -------------------------

        self.table = QTableWidget()
        self.table.setColumnCount(8)
        self.table.setHorizontalHeaderLabels([
            "Status",
            "Item Name",
            "Stock Group",
            "HSN",
            "Qty",
            "Unit",
            "Rate",
            "Amount",
        ])
        self._configure_table()
        self.table.itemChanged.connect(self.on_item_changed)

        content_layout.addWidget(self.table, 3)

        # -------------------------
        # PDF PREVIEW
        # -------------------------

        self.pdf_preview = PdfPreviewPanel()
        self.pdf_preview.select_pdf_clicked.connect(self.open_invoice)

        content_layout.addWidget(self.pdf_preview, 2)

        main_layout.addLayout(content_layout)

        # =====================================================
        # BUTTONS
        # =====================================================

        button_layout = QHBoxLayout()

        self.btn_open = QPushButton("Open Invoice")
        self.btn_remake = QPushButton("Remake OCR")
        self.btn_remake_pro = QPushButton("Remake with Pro")
        self.btn_load = QPushButton("Load JSON")
        self.btn_reload = QPushButton("Reload")
        self.btn_save = QPushButton("Save JSON")
        self.btn_export_stock = QPushButton("Export Stock Items")
        self.btn_export = QPushButton("Export Purchase")
        self.btn_exit = QPushButton("Exit")

        self.btn_open.clicked.connect(self.open_invoice)
        self.btn_remake.clicked.connect(self.remake_ocr)
        self.btn_remake_pro.clicked.connect(self.remake_ocr_pro)
        self.btn_load.clicked.connect(self.load_json)
        self.btn_reload.clicked.connect(self.reload_json)
        self.btn_save.clicked.connect(self.save_json)
        self.btn_export_stock.clicked.connect(self.export_stock_items)
        self.btn_export.clicked.connect(self.export_purchase)
        self.btn_exit.clicked.connect(self.close)

        button_layout.addWidget(self.btn_open)
        button_layout.addWidget(self.btn_remake)
        button_layout.addWidget(self.btn_remake_pro)
        button_layout.addWidget(self.btn_load)
        button_layout.addWidget(self.btn_reload)
        button_layout.addWidget(self.btn_save)
        button_layout.addWidget(self.btn_export_stock)
        button_layout.addWidget(self.btn_export)
        button_layout.addStretch()
        button_layout.addWidget(self.btn_exit)

        main_layout.addLayout(button_layout)

        self.pdf_preview.show_placeholder(
            "Click Open Invoice to select a PDF or image.\n"
            "OCR will run automatically.",
            show_select=True,
        )

    def _configure_table(self):

        self.table.setWordWrap(True)
        self.table.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.table.verticalHeader().setSectionResizeMode(
            QHeaderView.ResizeToContents
        )

        header = self.table.horizontalHeader()
        header.setStretchLastSection(False)
        header.setMinimumSectionSize(48)
        header.setSectionResizeMode(COL_STATUS, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(COL_NAME, QHeaderView.Stretch)
        header.setSectionResizeMode(COL_GROUP, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(COL_HSN, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(COL_QTY, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(COL_UNIT, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(COL_RATE, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(COL_AMOUNT, QHeaderView.ResizeToContents)

    def _table_text_item(self, text, editable=True):

        item = QTableWidgetItem(str(text))
        item.setToolTip(str(text))
        item.setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        if not editable:
            item.setFlags(item.flags() & ~Qt.ItemIsEditable)
        return item

    # =========================================================
    # OPEN INVOICE (PDF → OCR → REVIEW)
    # =========================================================

    def open_invoice(self):

        if self.ocr_worker and self.ocr_worker.isRunning():
            QMessageBox.warning(
                self,
                "OCR In Progress",
                "Please wait for the current invoice to finish processing.",
            )
            return

        start_dir = os.path.dirname(self.pdf_path or self.current_file or "")
        document_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Invoice (PDF or Image)",
            start_dir,
            INVOICE_FILE_FILTER,
        )

        if not document_path:
            return

        self._run_ocr(document_path)

    def remake_ocr(self):

        if not self.pdf_path or not os.path.isfile(self.pdf_path):
            QMessageBox.warning(
                self,
                "Remake OCR",
                "No invoice file loaded. Open a PDF or image first.",
            )
            return

        self._run_ocr(self.pdf_path, model=MODEL_FLASH)

    def remake_ocr_pro(self):

        if not self.pdf_path or not os.path.isfile(self.pdf_path):
            QMessageBox.warning(
                self,
                "Remake with Pro",
                "No invoice file loaded. Open a PDF or image first.",
            )
            return

        self._run_ocr(self.pdf_path, model=MODEL_PRO)

    def _json_path_for_pdf(self, pdf_path):

        pdf_dir = os.path.dirname(pdf_path) or "."
        stem = os.path.splitext(os.path.basename(pdf_path))[0]
        return os.path.join(pdf_dir, f"{stem}.json")

    def _run_ocr(self, pdf_path, model=None):

        json_path = self._json_path_for_pdf(pdf_path)
        self.pdf_path = pdf_path

        if model == MODEL_PRO:
            status = "Pro OCR running..."
        elif model == MODEL_FLASH:
            status = "OCR remaking..."
        else:
            status = "OCR running..."

        self._last_ocr_model = model
        self._set_busy(True)
        self.lbl_file.setText(
            f"Invoice File : {os.path.basename(pdf_path)} ({status})"
        )
        self.pdf_preview.load_document(pdf_path)

        self.ocr_worker = OcrWorker(pdf_path, json_path, model=model)
        self.ocr_worker.finished.connect(self._on_ocr_finished)
        self.ocr_worker.failed.connect(self._on_ocr_failed)
        self.ocr_worker.progress.connect(self._on_ocr_progress)
        self.ocr_worker.start()

    def _on_ocr_progress(self, message):

        if not self.pdf_path:
            return
        self.lbl_file.setText(
            f"Invoice File : {os.path.basename(self.pdf_path)} ({message})"
        )

    def _on_ocr_finished(self, result, json_path, pdf_path):

        self._set_busy(False)
        self.invoice_data = result
        self.current_file = json_path
        self.pdf_path = pdf_path
        self.populate_ui()
        self.pdf_preview.load_document(pdf_path)

        validation = result.get("validation", {})
        model_used = validation.get("model_used", MODEL_FLASH)
        diff = abs(float(validation.get("total_difference", 0) or 0))
        item_count = validation.get("item_count", len(result.get("items", [])))

        if validation.get("pro_retry_failed"):
            retry_note = (
                "\n\nPro OCR was busy — kept Flash result.\n"
                "Try Remake with Pro when API is less loaded."
            )
        elif validation.get("auto_pro_retry"):
            retry_note = (
                f"\n\nAuto Pro retry: {validation.get('pro_retry_reason', '')}\n"
                f"Flash items: {validation.get('flash_item_count', '?')} | "
                f"Pro items: {validation.get('pro_item_count', '?')}\n"
                f"Using: {model_used}"
            )
        else:
            retry_note = f"\n\nModel: {model_used} | Items: {item_count}"

        if validation.get("passed"):
            QMessageBox.information(
                self,
                "OCR Complete",
                f"Invoice extracted successfully.\nSaved to:\n{json_path}"
                f"{retry_note}",
            )
        else:
            warnings = validation.get("warnings", [])
            preview = "\n".join(f"• {w}" for w in warnings[:8])
            extra = ""
            if len(warnings) > 8:
                extra = f"\n\n...and {len(warnings) - 8} more warning(s)."
            body = (
                f"Extraction finished with warnings.\nSaved to:\n{json_path}\n\n"
                f"Difference: ₹{validation.get('total_difference', 0):,.2f}"
                f"{retry_note}\n\n{preview}{extra}"
            )

            if diff >= 100 and model_used == MODEL_FLASH:
                body += (
                    "\n\nLarge difference — an item may be missing. "
                    "Click Remake with Pro for a deeper read."
                )

            QMessageBox.warning(
                self,
                "OCR Complete — Review Required",
                body,
            )

    def _friendly_ocr_error(self, error):

        message = str(error).lower()
        if "expecting property name" in message or "jsondecodeerror" in message:
            return (
                "OCR returned broken JSON (a formatting glitch from the AI).\n\n"
                "This usually fixes itself on Retry.\n"
                "Click Retry, or try Remake with Pro."
            )
        if any(
            marker in message
            for marker in ("503", "429", "unavailable", "high demand", "overloaded")
        ):
            return (
                "Gemini OCR is temporarily busy (503).\n\n"
                "The app retried with longer waits (up to ~2 min for Pro).\n"
                "Wait a minute, then click Retry or Remake with Pro."
            )
        return str(error)

    def _on_ocr_failed(self, error):

        self._set_busy(False)
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Critical)
        box.setWindowTitle("OCR Failed")
        box.setText(self._friendly_ocr_error(error))
        retry_btn = box.addButton("Retry", QMessageBox.AcceptRole)
        box.addButton("OK", QMessageBox.RejectRole)
        box.exec()

        if box.clickedButton() == retry_btn and self.pdf_path:
            self._run_ocr(self.pdf_path, model=self._last_ocr_model)
            return
        if self.pdf_path:
            self.pdf_preview.load_document(self.pdf_path)
        else:
            self.pdf_preview.show_placeholder(
                "OCR failed.\nClick Open Invoice to try again.",
                show_select=True,
            )

    def _open_file(self, path):

        if not path or not os.path.isfile(path):
            return

        try:
            os.startfile(path)
        except OSError:
            try:
                subprocess.run(["xdg-open", path], check=False)
            except OSError:
                pass

    def _set_busy(self, busy):

        for button in (
            self.btn_open,
            self.btn_remake,
            self.btn_remake_pro,
            self.btn_load,
            self.btn_reload,
            self.btn_save,
            self.btn_export_stock,
            self.btn_export,
        ):
            button.setEnabled(not busy)

    # =========================================================
    # LOAD / RELOAD JSON
    # =========================================================

    def load_json(self):

        file_name, _ = QFileDialog.getOpenFileName(
            self,
            "Select OCR JSON",
            "",
            "JSON Files (*.json)",
        )

        if not file_name:
            return

        self._read_json_file(file_name)

    def reload_json(self):

        if not self.current_file:
            QMessageBox.warning(
                self,
                "Reload",
                "No JSON file loaded yet. Use Open Invoice or Load JSON first.",
            )
            return

        self._read_json_file(self.current_file)

    def _read_json_file(self, file_name):

        try:
            with open(file_name, "r", encoding="utf-8") as f:
                self.invoice_data = json.load(f)

            self.current_file = file_name
            self.pdf_path = None
            self.populate_ui()

        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))

    # =========================================================
    # POPULATE UI
    # =========================================================

    def populate_ui(self):

        source_pdf = self.invoice_data.get("source_pdf", "")
        if source_pdf:
            self.lbl_file.setText(f"Invoice File : {source_pdf}")
        elif self.pdf_path:
            self.lbl_file.setText(
                f"Invoice File : {os.path.basename(self.pdf_path)}"
            )
        else:
            self.lbl_file.setText(
                f"Invoice File : {os.path.basename(self.current_file)}"
            )

        self._resolve_pdf_path()

        supplier = self.invoice_data.get("supplier_ledger") or self.invoice_data.get(
            "supplier_name", ""
        )
        invoice_total = float(self.invoice_data.get("invoice_total", 0))
        items = self.invoice_data.get("items", [])

        self.supplier_ledger.setText(str(supplier))
        self.lbl_invoice_total.setText(
            f"Invoice Total : ₹{invoice_total:,.2f}"
        )
        self.lbl_new_items.setText(
            f"New Items : {self._count_new_items_from_table()}"
        )

        self.tax_amount.blockSignals(True)
        self.expenses_amount.blockSignals(True)
        self.tax_amount.setText(str(float(self.invoice_data.get("tax_amount", 0) or 0)))
        self.expenses_amount.setText(
            str(float(self.invoice_data.get("extra_charges", 0) or 0))
        )
        self.tax_amount.blockSignals(False)
        self.expenses_amount.blockSignals(False)

        self.item_originals = {}
        self.table.blockSignals(True)
        self.table.setRowCount(len(items))

        for row, item in enumerate(items):
            item = normalize_item_fields(dict(item))

            qty = float(item.get("qty", 0) or 0)
            rate = float(item.get("rate", 0) or 0)
            amount = float(item.get("amount", 0) or 0)

            self.item_originals[row] = {
                "original_qty": qty,
                "original_rate": rate,
                "original_amount": amount,
            }

            status_item = self._table_text_item("", editable=False)
            self.table.setItem(row, COL_STATUS, status_item)

            name_item = self._table_text_item(item.get("name", ""))
            self.table.setItem(row, COL_NAME, name_item)

            stock_group = item.get("stock_group") or infer_stock_group(item.get("name", ""))
            self.table.setItem(
                row, COL_GROUP, self._table_text_item(stock_group)
            )

            unit = normalize_unit(item.get("unit", ""))
            self.table.setItem(
                row, COL_HSN, self._table_text_item(item.get("hsn", ""))
            )
            self.table.setItem(
                row, COL_QTY, self._table_text_item(item.get("qty", 0))
            )
            self.table.setItem(
                row, COL_UNIT, self._table_text_item(unit)
            )
            self.table.setItem(
                row, COL_RATE, self._table_text_item(item.get("rate", 0))
            )
            self.table.setItem(
                row, COL_AMOUNT, self._table_text_item(item.get("amount", 0))
            )

        self.table.blockSignals(False)
        self.table.resizeRowsToContents()

        self.search_box.clear()
        self.recalculate_summary()

    def _resolve_pdf_path(self):

        if self.pdf_path and os.path.isfile(self.pdf_path):
            self.pdf_preview.load_document(self.pdf_path)
            return

        source_pdf = self.invoice_data.get("source_pdf", "")

        if source_pdf:
            json_dir = os.path.dirname(self.current_file) or "."
            candidate = os.path.join(json_dir, source_pdf)
            if os.path.isfile(candidate):
                self.pdf_path = candidate
                self.pdf_preview.load_document(candidate)
            elif os.path.isfile(source_pdf):
                self.pdf_path = source_pdf
                self.pdf_preview.load_document(source_pdf)
            else:
                self.pdf_path = None
                self.pdf_preview.show_placeholder(
                    f"Invoice file not found:\n{source_pdf}\n\n"
                    "Use Open Invoice to re-scan.",
                    show_select=True,
                )
            return

        self.pdf_path = None
        self.pdf_preview.show_placeholder(
            "No invoice file linked.\nUse Open Invoice to scan a PDF or image.",
            show_select=True,
        )

    # =========================================================
    # TABLE EDITING & VALIDATION
    # =========================================================

    def on_item_changed(self, item):

        if self._updating_table:
            return

        row = item.row()
        col = item.column()

        if col == COL_STATUS:
            return

        self._updating_table = True
        try:
            item.setToolTip(item.text())
            self.table.resizeRowToContents(row)

            self._update_row_status(row)
            self.recalculate_summary()
        finally:
            self._updating_table = False

    def _get_cell_float(self, row, col):

        cell = self.table.item(row, col)
        if cell is None or not cell.text().strip():
            return None

        try:
            return float(cell.text().strip())
        except ValueError:
            return None

    def _validate_row(self, row):

        qty = self._get_cell_float(row, COL_QTY)
        rate = self._get_cell_float(row, COL_RATE)
        amount = self._get_cell_float(row, COL_AMOUNT)

        unit_item = self.table.item(row, COL_UNIT)
        hsn_item = self.table.item(row, COL_HSN)
        unit = unit_item.text().strip() if unit_item else ""
        hsn = hsn_item.text().strip() if hsn_item else ""

        if qty is None or rate is None or amount is None:
            return "❌", "Missing qty, rate, or amount"

        if qty <= 0 or amount <= 0 or rate <= 0:
            return "❌", "Qty, rate, and amount must all be greater than zero"

        if not line_math_in_sync(qty, rate, amount):
            expected = round(qty * rate, 2)
            actual = round(amount, 2)
            return (
                "⚠",
                f"qty × rate = ₹{expected:,.2f} but amount = ₹{actual:,.2f}",
            )

        if not unit:
            return "⚠", "Missing unit"

        if not hsn:
            return "⚠", "Missing HSN"

        return "✓", ""

    def _update_row_status(self, row):

        status_item = self.table.item(row, COL_STATUS)
        if status_item is None:
            status_item = QTableWidgetItem()
            status_item.setFlags(status_item.flags() & ~Qt.ItemIsEditable)
            self.table.setItem(row, COL_STATUS, status_item)

        status, tooltip = self._validate_row(row)
        status_item.setText(status)
        status_item.setToolTip(tooltip)

    def _update_all_row_statuses(self):

        for row in range(self.table.rowCount()):
            self._update_row_status(row)

    # =========================================================
    # SEARCH
    # =========================================================

    def filter_table(self, text):

        query = text.strip().lower()

        for row in range(self.table.rowCount()):
            name_item = self.table.item(row, COL_NAME)
            name = name_item.text().lower() if name_item else ""
            self.table.setRowHidden(row, query not in name if query else False)

    # =========================================================
    # CALCULATIONS
    # =========================================================

    def _parse_header_amount(self, field):

        text = field.text().strip()
        if not text:
            return 0.0

        try:
            return float(text)
        except ValueError:
            return 0.0

    def recalculate_summary(self):

        self._update_all_row_statuses()

        items_total = 0.0
        total_qty = 0.0
        warnings = 0

        for row in range(self.table.rowCount()):
            status_item = self.table.item(row, COL_STATUS)
            status = status_item.text() if status_item else ""
            if status in ("⚠", "❌"):
                warnings += 1

            qty = self._get_cell_float(row, COL_QTY)
            amount = self._get_cell_float(row, COL_AMOUNT)

            if qty is not None:
                total_qty += qty
            if amount is not None:
                items_total += amount

        tax = self._parse_header_amount(self.tax_amount)
        expenses = self._parse_header_amount(self.expenses_amount)
        calculated_total = items_total + tax + expenses

        invoice_total = float(self.invoice_data.get("invoice_total", 0) or 0)
        difference = invoice_total - calculated_total

        self.lbl_items_total.setText(
            f"Items Total : ₹{items_total:,.2f}"
        )
        self.lbl_calculated_total.setText(
            f"Calculated : ₹{calculated_total:,.2f}"
        )
        self.lbl_difference.setText(
            f"Difference : ₹{difference:,.2f}"
        )
        self._apply_difference_color(difference)

        self.lbl_total_qty.setText(f"Total Qty : {int(total_qty)}")
        self.lbl_items_found.setText(
            f"Items Found : {self.table.rowCount()}"
        )
        self.lbl_warnings.setText(f"Warnings : {warnings}")
        self.lbl_new_items.setText(
            f"New Items : {self._count_new_items_from_table()}"
        )

    def _collect_item_names_from_table(self):

        names = []
        for row in range(self.table.rowCount()):
            name_item = self.table.item(row, COL_NAME)
            name = name_item.text().strip() if name_item else ""
            if name:
                names.append({"name": name})
        return names

    def _count_new_items_from_table(self):

        if not master_list_available():
            return 0
        return count_new_items(
            self._collect_item_names_from_table(),
            self.stock_master_names,
        )

    def _apply_difference_color(self, difference):

        abs_diff = abs(difference)

        if abs_diff < 1:
            color = "#1b5e20"
            background = "#c8e6c9"
        elif abs_diff < 100:
            color = "#e65100"
            background = "#ffe0b2"
        else:
            color = "#b71c1c"
            background = "#ffcdd2"

        self.lbl_difference.setStyleSheet(
            f"font-weight: bold; font-size: 14px; padding: 6px; "
            f"color: {color}; background-color: {background}; "
            f"border-radius: 4px;"
        )

    # =========================================================
    # SAVE / EXPORT
    # =========================================================

    def _collect_items_from_table(self):

        items = []

        for row in range(self.table.rowCount()):
            items.append({
                "name": self.table.item(row, COL_NAME).text(),
                "stock_group": self.table.item(row, COL_GROUP).text(),
                "hsn": self.table.item(row, COL_HSN).text(),
                "qty": float(self.table.item(row, COL_QTY).text()),
                "unit": normalize_unit(self.table.item(row, COL_UNIT).text()),
                "rate": float(self.table.item(row, COL_RATE).text()),
                "amount": float(self.table.item(row, COL_AMOUNT).text()),
            })

        return items

    def _build_export_snapshot(self):

        items = self._collect_items_from_table()
        supplier_ledger = self.supplier_ledger.text().strip()
        godown = self.godown_combo.currentText().strip()

        snapshot = dict(self.invoice_data)
        snapshot["items"] = items
        snapshot["supplier_ledger"] = supplier_ledger
        snapshot["supplier_name"] = supplier_ledger or snapshot.get("supplier_name", "")
        snapshot["tax_amount"] = self._parse_header_amount(self.tax_amount)
        snapshot["extra_charges"] = self._parse_header_amount(self.expenses_amount)

        return snapshot, items, supplier_ledger, godown

    def save_json(self):

        if not self.invoice_data:
            QMessageBox.warning(
                self,
                "Save",
                "Nothing to save. Load a JSON file first.",
            )
            return

        try:
            snapshot, items, supplier_ledger, _ = self._build_export_snapshot()

            self.invoice_data = snapshot
            self.invoice_data["items"] = items

            if self.pdf_path:
                self.invoice_data["source_pdf"] = os.path.basename(self.pdf_path)

            default_name = os.path.basename(self.current_file or "output.json")
            file_name, _ = QFileDialog.getSaveFileName(
                self,
                "Save Corrected JSON",
                default_name,
                "JSON Files (*.json)",
            )

            if not file_name:
                return

            with open(file_name, "w", encoding="utf-8") as f:
                json.dump(
                    self.invoice_data,
                    f,
                    indent=4,
                    ensure_ascii=False,
                )

            QMessageBox.information(
                self,
                "Success",
                "JSON saved successfully",
            )

        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))

    def export_stock_items(self):

        if not self.invoice_data or self.table.rowCount() == 0:
            QMessageBox.warning(
                self,
                "Export Stock Items",
                "Nothing to export. Open or load an invoice first.",
            )
            return

        try:
            _, items, _, _ = self._build_export_snapshot()
        except Exception as e:
            QMessageBox.critical(self, "Export Failed", str(e))
            return

        missing_unit = [
            item["name"] for item in items if not str(item.get("unit", "")).strip()
        ]
        if missing_unit:
            QMessageBox.warning(
                self,
                "Export Stock Items",
                "These items are missing Unit:\n"
                + "\n".join(f"- {name}" for name in missing_unit[:10]),
            )
            return

        default_name = "StockItems_Export.xlsx"
        if self.current_file:
            stem = os.path.splitext(os.path.basename(self.current_file))[0]
            default_name = f"{stem}_stock_items.xlsx"

        start_dir = os.path.dirname(self.current_file or "")
        output_path, _ = QFileDialog.getSaveFileName(
            self,
            "Export Tally Stock Items Excel",
            os.path.join(start_dir, default_name),
            "Excel Files (*.xlsx)",
        )

        if not output_path:
            return

        try:
            only_missing = master_list_available()
            saved_path = export_stock_items_excel(
                items,
                output_path,
                master_names=self.stock_master_names if only_missing else None,
                only_missing=only_missing,
            )
            self._open_file(saved_path)

            if only_missing:
                new_count = count_new_items(items, self.stock_master_names)
                step_note = (
                    f"Exported {new_count} new item(s) not in master list.\n"
                    "Items already in Tally master were skipped.\n\n"
                )
            else:
                step_note = (
                    "Tip: add data/stock_items.csv to export only new items.\n\n"
                )

            QMessageBox.information(
                self,
                "Stock Items Exported",
                "Step 1 complete.\n\n"
                f"{step_note}"
                f"File saved to:\n{saved_path}\n\n"
                "Import this in Tally first (Stock Item master).\n"
                "Then use Export Purchase for step 2.",
            )
        except Exception as e:
            QMessageBox.critical(self, "Export Failed", str(e))

    def export_purchase(self):

        if not self.invoice_data or self.table.rowCount() == 0:
            QMessageBox.warning(
                self,
                "Export Purchase",
                "Nothing to export. Open or load an invoice first.",
            )
            return

        try:
            snapshot, items, supplier_ledger, godown = self._build_export_snapshot()
        except Exception as e:
            QMessageBox.critical(self, "Export Failed", str(e))
            return

        if not supplier_ledger:
            QMessageBox.warning(
                self,
                "Export Purchase",
                "Enter the supplier ledger name exactly as it should appear in Tally.",
            )
            self.supplier_ledger.setFocus()
            return

        if not godown:
            QMessageBox.warning(
                self,
                "Export Purchase",
                "Enter the godown name exactly as it appears in Tally.",
            )
            self.godown_combo.setFocus()
            return

        invoice_total = float(snapshot.get("invoice_total", 0) or 0)
        tax = float(snapshot.get("tax_amount", 0) or 0)
        expenses = float(snapshot.get("extra_charges", 0) or 0)
        items_total = round(sum(item["amount"] for item in items), 2)
        difference = invoice_total - (items_total + tax + expenses)

        warnings = 0
        for row in range(self.table.rowCount()):
            status_item = self.table.item(row, COL_STATUS)
            if status_item and status_item.text() in ("⚠", "❌"):
                warnings += 1

        if abs(difference) >= 1 or warnings > 0:
            reply = QMessageBox.warning(
                self,
                "Review Before Export",
                f"Difference: ₹{difference:,.2f}\n"
                f"Row warnings: {warnings}\n\n"
                "Export anyway?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if reply != QMessageBox.Yes:
                return

        default_name = "Purchase_Export.xlsx"
        if self.current_file:
            stem = os.path.splitext(os.path.basename(self.current_file))[0]
            default_name = f"{stem}_purchase.xlsx"

        start_dir = os.path.dirname(self.current_file or "")
        output_path, _ = QFileDialog.getSaveFileName(
            self,
            "Export Tally Purchase Excel",
            os.path.join(start_dir, default_name),
            "Excel Files (*.xlsx)",
        )

        if not output_path:
            return

        try:
            saved_path = export_purchase_excel(
                snapshot,
                items,
                godown,
                output_path,
                supplier_ledger=supplier_ledger,
            )

            self.invoice_data = snapshot
            self._open_file(saved_path)

            QMessageBox.information(
                self,
                "Export Complete",
                "Step 2 complete.\n\n"
                f"Tally purchase file saved to:\n{saved_path}\n\n"
                "Import in Tally after stock items are already imported.\n\n"
                "Two-step workflow:\n"
                "  1. Export Stock Items → Tally import\n"
                "  2. Export Purchase → Tally import",
            )

        except Exception as e:
            QMessageBox.critical(self, "Export Failed", str(e))


if __name__ == "__main__":

    app = QApplication(sys.argv)

    window = ReviewApp()

    window.show()

    sys.exit(app.exec())
