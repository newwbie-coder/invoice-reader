import os
import shutil

import fitz

IMAGE_EXTENSIONS = frozenset(
    {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}
)

INVOICE_FILE_FILTER = (
    "Invoice files (*.pdf *.jpg *.jpeg *.png *.webp *.bmp *.tif *.tiff);;"
    "PDF (*.pdf);;"
    "Images (*.jpg *.jpeg *.png *.webp *.bmp *.tif *.tiff)"
)


def is_image_file(path):

    return os.path.splitext(path)[1].lower() in IMAGE_EXTENSIONS


def is_pdf_file(path):

    return os.path.splitext(path)[1].lower() == ".pdf"


def is_supported_invoice_file(path):

    return is_pdf_file(path) or is_image_file(path)


def pdf_to_temp_images(pdf_path):

    image_paths = []
    doc = fitz.open(pdf_path)

    for page_num in range(len(doc)):
        page = doc[page_num]
        pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))
        temp_path = f"page_{page_num}.png"
        pix.save(temp_path)
        image_paths.append(temp_path)

    doc.close()
    return image_paths


def document_to_ocr_images(document_path):

    """
    Prepare page images for OCR.

    Returns (image_paths, temp_paths_to_delete).
    Original source files are never deleted.
    """

    if is_pdf_file(document_path):
        temp_paths = pdf_to_temp_images(document_path)
        return temp_paths, temp_paths

    if is_image_file(document_path):
        ext = os.path.splitext(document_path)[1].lower()
        temp_path = f"ocr_image{ext}"
        shutil.copy2(document_path, temp_path)
        return [temp_path], [temp_path]

    raise ValueError(
        f"Unsupported invoice file: {document_path}. "
        f"Use PDF or image ({', '.join(sorted(IMAGE_EXTENSIONS))})."
    )
