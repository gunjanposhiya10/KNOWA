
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


DetectorFactory.seed = 0


# ==========================================
# OCR LANGUAGE CONFIGURATION
# ==========================================

def get_ocr_languages():

    available = pytesseract.get_languages(config="")

    supported = ["eng", "guj", "hin"]

    languages = [
        language for language in supported
        if language in available
    ]

    if not languages:
        raise RuntimeError(
            "No supported Tesseract language is installed."
        )

    return "+".join(languages)


# ==========================================
# HELPER: COMBINE EXTRACTED SECTIONS
# ==========================================

def combine_sections(sections):

    return "\n\n".join(
        section["text"]
        for section in sections
        if section["text"].strip()
    ).strip()


# ==========================================
# HELPER: CONVERT OFFICE FILE TO PDF
# ==========================================

def convert_office_to_pdf(file_path, output_dir):

    file_path = Path(file_path)
    output_dir = Path(output_dir)

    try:

        subprocess.run(
            [
                r"C:\Program Files\LibreOffice\program\soffice.exe",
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

        return pdf_path

    except FileNotFoundError as error:

        raise RuntimeError(
            "LibreOffice is not installed or soffice is not in PATH."
        ) from error

    except subprocess.TimeoutExpired as error:

        raise RuntimeError(
            "LibreOffice conversion timed out."
        ) from error

    except Exception as error:

        print("Office to PDF conversion error:", error)
        raise


# ==========================================
# 1. PDF EXTRACTION
# ==========================================

def extract_pdf_sections(pdf_path):

    extracted_sections = []

    try:

        with pymupdf.open(pdf_path) as pdf_document:

            for page_number, page in enumerate(
                pdf_document,
                start=1
            ):

                page_text = page.get_text("text").strip()

                # Use OCR if the page has little selectable text
                if len(page_text) < 30:

                    print(
                        f"Using OCR for PDF page {page_number}"
                    )

                    pix = page.get_pixmap(
                        matrix=pymupdf.Matrix(
                            300 / 72,
                            300 / 72
                        ),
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
                        f"Normal extraction for PDF page {page_number}"
                    )

                if page_text:

                    extracted_sections.append({
                        "source_type": "page",
                        "source_number": page_number,
                        "text": page_text
                    })

        return extracted_sections

    except Exception as error:

        print("PDF extraction error:", error)
        raise


def extract_pdf_text(pdf_path):

    sections = extract_pdf_sections(pdf_path)

    return combine_sections(sections)


# ==========================================
# 2. DOCX EXTRACTION WITH PAGE NUMBERS
# ==========================================

def extract_docx_sections(docx_path):

    try:

        docx_path = Path(docx_path)

        print("\nConverting DOCX to PDF for page-wise extraction...")

        with tempfile.TemporaryDirectory() as temp_dir:

            output_dir = Path(temp_dir)

            # Convert DOCX to PDF using LibreOffice
            pdf_path = convert_office_to_pdf(
                docx_path,
                output_dir
            )

            print("DOCX converted successfully.")

            # Extract each PDF page separately
            extracted_sections = extract_pdf_sections(pdf_path)

            print(
                f"DOCX extraction completed. "
                f"Pages extracted: {len(extracted_sections)}"
            )

            return extracted_sections

    except Exception as error:

        print("DOCX extraction error:", error)
        raise


def extract_docx_text(docx_path):

    return combine_sections(
        extract_docx_sections(docx_path)
    )


# ==========================================
# 3. PPTX EXTRACTION
# ==========================================

def extract_pptx_sections(pptx_path):

    try:

        presentation = Presentation(pptx_path)

        extracted_sections = []

        for slide_number, slide in enumerate(
            presentation.slides,
            start=1
        ):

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

                        slide_text.append(
                            " | ".join(row_text)
                        )

            if slide_text:

                extracted_sections.append({
                    "source_type": "slide",
                    "source_number": slide_number,
                    "text": "\n\n".join(slide_text)
                })

        return extracted_sections

    except Exception as error:

        print("PPTX extraction error:", error)
        raise


def extract_pptx_text(pptx_path):

    return combine_sections(
        extract_pptx_sections(pptx_path)
    )


# ==========================================
# 4. TXT EXTRACTION
# ==========================================

def extract_txt_sections(txt_path):

    try:

        encodings = [
            "utf-8-sig",
            "utf-16",
            "cp1252"
        ]

        extracted_text = None

        for encoding in encodings:

            try:

                with open(
                    txt_path,
                    "r",
                    encoding=encoding
                ) as file:

                    extracted_text = file.read().strip()

                break

            except UnicodeError:
                continue

        # Final fallback
        if extracted_text is None:

            with open(
                txt_path,
                "r",
                encoding="utf-8",
                errors="replace"
            ) as file:

                extracted_text = file.read().strip()

        if not extracted_text:
            return []

        return [{
            "source_type": "document",
            "source_number": None,
            "text": extracted_text
        }]

    except Exception as error:

        print("TXT extraction error:", error)
        raise


def extract_txt_text(txt_path):

    return combine_sections(
        extract_txt_sections(txt_path)
    )


# ==========================================
# 5. IMAGE EXTRACTION
# ==========================================

def extract_image_sections(image_path):

    try:

        image = Image.open(image_path)

        extracted_text = pytesseract.image_to_string(
            image,
            lang=get_ocr_languages()
        ).strip()

        if not extracted_text:
            return []

        return [{
            "source_type": "document",
            "source_number": None,
            "text": extracted_text
        }]

    except Exception as error:

        print("Image extraction error:", error)
        raise


def extract_image_text(image_path):

    return combine_sections(
        extract_image_sections(image_path)
    )


# ==========================================
# 6. LEGACY DOC AND PPT EXTRACTION
# ==========================================

def extract_legacy_sections(file_path):

    try:

        file_path = Path(file_path)

        with tempfile.TemporaryDirectory() as temp_dir:

            output_dir = Path(temp_dir)

            # Convert DOC or PPT to PDF
            pdf_path = convert_office_to_pdf(
                file_path,
                output_dir
            )

            return extract_pdf_sections(pdf_path)

    except Exception as error:

        print("Legacy document extraction error:", error)
        raise


def extract_legacy_text(file_path):

    return combine_sections(
        extract_legacy_sections(file_path)
    )


# ==========================================
# 7. MAIN STRUCTURED EXTRACTION FUNCTION
# ==========================================

def extract_document_content(file_path):

    file_path = Path(file_path)

    extension = file_path.suffix.lower()

    if extension == ".pdf":

        sections = extract_pdf_sections(file_path)

    elif extension == ".docx":

        sections = extract_docx_sections(file_path)

    elif extension == ".pptx":

        sections = extract_pptx_sections(file_path)

    elif extension == ".txt":

        sections = extract_txt_sections(file_path)

    elif extension in [".jpg", ".jpeg", ".png"]:

        sections = extract_image_sections(file_path)

    elif extension in [".doc", ".ppt"]:

        sections = extract_legacy_sections(file_path)

    else:

        raise ValueError(
            f"Unsupported file format: {extension}"
        )

    return {
        "text": combine_sections(sections),
        "sections": sections
    }


# ==========================================
# 8. BACKWARD-COMPATIBLE EXTRACTION FUNCTION
# ==========================================

def extract_document_text(file_path):

    content = extract_document_content(file_path)

    return content["text"]


# ==========================================
# 9. DOCUMENT LANGUAGE DETECTION
# ==========================================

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
