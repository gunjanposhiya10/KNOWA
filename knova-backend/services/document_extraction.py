
import pymupdf
import pytesseract
import io
import subprocess
import tempfile

from pathlib import Path
from PIL import Image
from docx import Document
from pptx import Presentation
from langdetect import detect_langs, DetectorFactory
DetectorFactory.seed = 0  #This makes language detection results more consistent.
# Automatically use the OCR languages installed on this computer.
def get_ocr_languages():

    available = pytesseract.get_languages(config="")

    supported = ["eng", "guj", "hin"]

    languages = [
        language for language in supported
        if language in available
    ]

    if not languages:
        raise RuntimeError("No supported Tesseract language is installed.")

    return "+".join(languages)


# --------------------------------------------------
# 1. PDF EXTRACTION
# --------------------------------------------------

def extract_pdf_text(pdf_path):

    extracted_pages = []

    try:
        with fitz.open(pdf_path) as pdf_document:

            for page_number, page in enumerate(pdf_document):

                page_text = page.get_text("text").strip()

                # Use OCR if the page has little selectable text
                if len(page_text) < 30:

                    print(f"Using OCR for PDF page {page_number + 1}")

                    pix = page.get_pixmap(
                        matrix=fitz.Matrix(300 / 72, 300 / 72),
                        alpha=False
                    )

                    image = Image.open(
                        io.BytesIO(pix.tobytes("png"))
                    )

                    page_text = pytesseract.image_to_string(
                        image,
                        lang=get_ocr_languages()
                    ).strip()

                else:
                    print(
                        f"Normal extraction for PDF page {page_number + 1}"
                    )

                extracted_pages.append(page_text)

        return "\n\n".join(extracted_pages).strip()

    except Exception as error:
        print("PDF extraction error:", error)
        raise


# --------------------------------------------------
# 2. DOCX EXTRACTION
# --------------------------------------------------

def extract_docx_text(docx_path):

    try:
        document = Document(docx_path)

        extracted_text = []

        # Extract paragraphs
        for paragraph in document.paragraphs:

            text = paragraph.text.strip()

            if text:
                extracted_text.append(text)

        # Extract tables
        for table in document.tables:

            for row in table.rows:

                row_text = [
                    cell.text.strip()
                    for cell in row.cells
                ]

                extracted_text.append(" | ".join(row_text))

        return "\n\n".join(extracted_text).strip()

    except Exception as error:
        print("DOCX extraction error:", error)
        raise


# --------------------------------------------------
# 3. PPTX EXTRACTION
# --------------------------------------------------

def extract_pptx_text(pptx_path):

    try:
        presentation = Presentation(pptx_path)

        extracted_slides = []

        for slide_number, slide in enumerate(presentation.slides):

            slide_text = []

            for shape in slide.shapes:

                # Extract normal text
                if shape.has_text_frame:

                    text = shape.text.strip()

                    if text:
                        slide_text.append(text)

                # Extract text from tables
                if shape.has_table:

                    for row in shape.table.rows:

                        row_text = [
                            cell.text.strip()
                            for cell in row.cells
                        ]

                        slide_text.append(" | ".join(row_text))

            if slide_text:

                extracted_slides.append(
                    f"Slide {slide_number + 1}\n"
                    + "\n".join(slide_text)
                )

        return "\n\n".join(extracted_slides).strip()

    except Exception as error:
        print("PPTX extraction error:", error)
        raise


# --------------------------------------------------
# 4. TXT EXTRACTION
# --------------------------------------------------

def extract_txt_text(txt_path):

    try:
        encodings = ["utf-8-sig", "utf-16", "cp1252"]

        for encoding in encodings:

            try:
                with open(
                    txt_path,
                    "r",
                    encoding=encoding
                ) as file:

                    return file.read().strip()

            except UnicodeError:
                continue

        # Final fallback
        with open(
            txt_path,
            "r",
            encoding="utf-8",
            errors="replace"
        ) as file:

            return file.read().strip()

    except Exception as error:
        print("TXT extraction error:", error)
        raise


# --------------------------------------------------
# 5. IMAGE EXTRACTION
# --------------------------------------------------

def extract_image_text(image_path):

    try:
        image = Image.open(image_path)

        text = pytesseract.image_to_string(
            image,
            lang=get_ocr_languages()
        )

        return text.strip()

    except Exception as error:
        print("Image extraction error:", error)
        raise


# --------------------------------------------------
# 6. LEGACY DOC AND PPT EXTRACTION
# --------------------------------------------------

def extract_legacy_text(file_path):

    try:
        file_path = Path(file_path)

        # Create a temporary folder for converted PDF
        with tempfile.TemporaryDirectory() as temp_dir:

            output_dir = Path(temp_dir)

            # Convert DOC or PPT to PDF using LibreOffice
            subprocess.run(
                [
                    "soffice",
                    "--headless",
                    "--convert-to",
                    "pdf",
                    "--outdir",
                    str(output_dir),
                    str(file_path)
                ],
                check=True,
                capture_output=True,
                text=True,
                timeout=120
            )

            pdf_path = output_dir / f"{file_path.stem}.pdf"

            if not pdf_path.exists():
                raise RuntimeError(
                    "LibreOffice did not create the converted PDF."
                )

            # Extract text from the converted PDF
            return extract_pdf_text(pdf_path)

    except FileNotFoundError as error:
        raise RuntimeError(
            "LibreOffice is not installed or soffice is not in PATH."
        ) from error

    except Exception as error:
        print("Legacy document extraction error:", error)
        raise


# --------------------------------------------------
# 7. MAIN DOCUMENT EXTRACTION FUNCTION
# --------------------------------------------------

def extract_document_text(file_path):

    file_path = Path(file_path)

    extension = file_path.suffix.lower()

    if extension == ".pdf":
        return extract_pdf_text(file_path)

    elif extension == ".docx":
        return extract_docx_text(file_path)

    elif extension == ".pptx":
        return extract_pptx_text(file_path)

    elif extension == ".txt":
        return extract_txt_text(file_path)

    elif extension in [".jpg", ".jpeg", ".png"]:
        return extract_image_text(file_path)

    elif extension in [".doc", ".ppt"]:
        return extract_legacy_text(file_path)

    else:
        raise ValueError(
            f"Unsupported file format: {extension}"
        )


def detect_document_language(text):
    if not text or len(text.strip()) < 20:
        return "unknown"

    try:
        languages = detect_langs(text)

        if languages:
            return languages[0].lang

        return "unknown"

    except Exception:
        return "unknown"