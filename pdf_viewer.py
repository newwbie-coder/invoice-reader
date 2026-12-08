import os

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtPdf import QPdfDocument
from PySide6.QtPdfWidgets import QPdfView
from PySide6.QtWidgets import (
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
)

from invoice_documents import is_image_file, is_pdf_file


class PdfPreviewPanel(QGroupBox):

    select_pdf_clicked = Signal()

    def __init__(self, parent=None):
        super().__init__("Invoice Preview", parent)

        self._document_path = None
        self._zoom_factor = 1.0
        self._zoom_step = 0.08
        self._image_pixmap = None
        self._image_zoom = 1.0
        self._image_mode = False

        self.document = QPdfDocument(self)
        self.document.pageCountChanged.connect(self._update_page_label)
        self.document.statusChanged.connect(self._on_document_status_changed)

        self.pdf_view = QPdfView(self)
        self.pdf_view.setDocument(self.document)
        self.pdf_view.setZoomMode(QPdfView.ZoomMode.FitToWidth)
        self.pdf_view.pageNavigator().currentPageChanged.connect(
            self._update_page_label
        )

        self.image_label = QLabel()
        self.image_label.setAlignment(Qt.AlignCenter)
        self.image_scroll = QScrollArea()
        self.image_scroll.setWidget(self.image_label)
        self.image_scroll.setWidgetResizable(True)

        self.placeholder = QLabel(
            "Click Open Invoice to select a PDF or image."
        )
        self.placeholder.setAlignment(Qt.AlignCenter)
        self.placeholder.setWordWrap(True)

        self.btn_select_pdf = QPushButton("Open Invoice")
        self.btn_select_pdf.clicked.connect(self.select_pdf_clicked.emit)
        self.btn_select_pdf.setVisible(False)

        self.btn_prev = QPushButton("◀ Prev")
        self.btn_next = QPushButton("Next ▶")
        self.lbl_page = QLabel("Page 1 / 1")
        self.lbl_page.setAlignment(Qt.AlignCenter)
        self.btn_zoom_out = QPushButton("−")
        self.btn_zoom_in = QPushButton("+")
        self.btn_fit = QPushButton("Fit Width")

        self.btn_prev.clicked.connect(self.previous_page)
        self.btn_next.clicked.connect(self.next_page)
        self.btn_zoom_out.clicked.connect(self.zoom_out)
        self.btn_zoom_in.clicked.connect(self.zoom_in)
        self.btn_fit.clicked.connect(self.fit_width)

        for button in (
            self.btn_prev,
            self.btn_next,
            self.btn_zoom_out,
            self.btn_zoom_in,
            self.btn_fit,
        ):
            button.setVisible(False)

        controls = QHBoxLayout()
        controls.addWidget(self.btn_prev)
        controls.addWidget(self.lbl_page)
        controls.addWidget(self.btn_next)
        controls.addStretch()
        controls.addWidget(self.btn_zoom_out)
        controls.addWidget(self.btn_zoom_in)
        controls.addWidget(self.btn_fit)

        self.stack = QStackedWidget()
        self.stack.addWidget(self.placeholder)
        self.stack.addWidget(self.pdf_view)
        self.stack.addWidget(self.image_scroll)

        layout = QVBoxLayout()
        layout.addWidget(self.stack, 1)
        layout.addLayout(controls)
        layout.addWidget(self.btn_select_pdf)
        self.setLayout(layout)

    def show_placeholder(self, message, show_select=False):

        self._document_path = None
        self._image_mode = False
        self._image_pixmap = None
        self.document.close()
        self.placeholder.setText(message)
        self.btn_select_pdf.setVisible(show_select)
        self._set_controls_visible(False)
        self.stack.setCurrentWidget(self.placeholder)

    def load_document(self, document_path):

        if not document_path or not os.path.isfile(document_path):
            self.show_placeholder(
                "Invoice file not found.\nSelect the PDF or image manually.",
                show_select=True,
            )
            return False

        if is_pdf_file(document_path):
            return self._load_pdf(document_path)
        if is_image_file(document_path):
            return self._load_image(document_path)

        self.show_placeholder(
            f"Unsupported file type:\n{os.path.basename(document_path)}",
            show_select=True,
        )
        return False

    def load_pdf(self, pdf_path):

        return self.load_document(pdf_path)

    def _load_pdf(self, pdf_path):

        self._image_mode = False
        self._image_pixmap = None

        error = self.document.load(pdf_path)
        if error != QPdfDocument.Error.None_:
            self.show_placeholder(
                f"Could not open PDF:\n{os.path.basename(pdf_path)}",
                show_select=True,
            )
            return False

        self._document_path = pdf_path
        self.btn_select_pdf.setVisible(False)
        self._set_controls_visible(True)
        self.btn_prev.setVisible(True)
        self.btn_next.setVisible(True)
        self.stack.setCurrentWidget(self.pdf_view)
        self.fit_width()
        self._update_page_label()
        return True

    def _load_image(self, image_path):

        self.document.close()
        pixmap = QPixmap(image_path)
        if pixmap.isNull():
            self.show_placeholder(
                f"Could not open image:\n{os.path.basename(image_path)}",
                show_select=True,
            )
            return False

        self._document_path = image_path
        self._image_mode = True
        self._image_pixmap = pixmap
        self._image_zoom = 1.0
        self.btn_select_pdf.setVisible(False)
        self._set_controls_visible(True)
        self.btn_prev.setVisible(False)
        self.btn_next.setVisible(False)
        self.lbl_page.setText("Image")
        self.stack.setCurrentWidget(self.image_scroll)
        self.fit_width()
        return True

    def previous_page(self):

        if self._image_mode:
            return

        navigator = self.pdf_view.pageNavigator()
        page = max(0, navigator.currentPage() - 1)
        navigator.jump(page, navigator.currentLocation())

    def next_page(self):

        if self._image_mode:
            return

        navigator = self.pdf_view.pageNavigator()
        page = min(self.document.pageCount() - 1, navigator.currentPage() + 1)
        navigator.jump(page, navigator.currentLocation())

    def zoom_in(self):

        if self._image_mode:
            self._image_zoom = min(2.5, self._image_zoom + self._zoom_step)
            self._apply_image_zoom()
            return

        self.pdf_view.setZoomMode(QPdfView.ZoomMode.Custom)
        self._zoom_factor = min(2.5, self.pdf_view.zoomFactor() + self._zoom_step)
        self.pdf_view.setZoomFactor(self._zoom_factor)

    def zoom_out(self):

        if self._image_mode:
            self._image_zoom = max(0.25, self._image_zoom - self._zoom_step)
            self._apply_image_zoom()
            return

        self.pdf_view.setZoomMode(QPdfView.ZoomMode.Custom)
        self._zoom_factor = max(0.5, self.pdf_view.zoomFactor() - self._zoom_step)
        self.pdf_view.setZoomFactor(self._zoom_factor)

    def fit_width(self):

        if self._image_mode and self._image_pixmap is not None:
            viewport_w = max(1, self.image_scroll.viewport().width())
            self._image_zoom = viewport_w / max(1, self._image_pixmap.width())
            self._apply_image_zoom()
            return

        self.pdf_view.setZoomMode(QPdfView.ZoomMode.FitToWidth)
        self._zoom_factor = self.pdf_view.zoomFactor()

    def _apply_image_zoom(self):

        if self._image_pixmap is None:
            return

        width = max(1, int(self._image_pixmap.width() * self._image_zoom))
        scaled = self._image_pixmap.scaledToWidth(
            width, Qt.TransformationMode.SmoothTransformation
        )
        self.image_label.setPixmap(scaled)

    def _set_controls_visible(self, visible):

        for button in (
            self.btn_prev,
            self.btn_next,
            self.btn_zoom_out,
            self.btn_zoom_in,
            self.btn_fit,
        ):
            button.setVisible(visible)
        self.lbl_page.setVisible(visible)

    def _update_page_label(self):

        if self._image_mode:
            self.lbl_page.setText("Image")
            return

        total = max(1, self.document.pageCount())
        current = self.pdf_view.pageNavigator().currentPage() + 1
        self.lbl_page.setText(f"Page {current} / {total}")

        self.btn_prev.setEnabled(current > 1)
        self.btn_next.setEnabled(current < total)

    def _on_document_status_changed(self, status):

        if status in (
            QPdfDocument.Status.Null,
            QPdfDocument.Status.Unloading,
        ):
            if not self._image_mode:
                self._set_controls_visible(False)
