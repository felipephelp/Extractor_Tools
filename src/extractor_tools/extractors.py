from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Callable

try:
    import cv2
except ModuleNotFoundError:  # pragma: no cover
    cv2 = None

try:
    import easyocr
except ModuleNotFoundError:  # pragma: no cover
    easyocr = None

try:
    import fitz
except ModuleNotFoundError:  # pragma: no cover
    fitz = None

try:
    import numpy as np
except ModuleNotFoundError:  # pragma: no cover
    np = None

try:
    import pdfplumber
except ModuleNotFoundError:  # pragma: no cover
    pdfplumber = None

try:
    import pytesseract
except ModuleNotFoundError:  # pragma: no cover
    pytesseract = None

try:
    from pdfminer.high_level import extract_text as pdfminer_extract
except ModuleNotFoundError:  # pragma: no cover
    pdfminer_extract = None

try:
    from PIL import Image
except ModuleNotFoundError:  # pragma: no cover
    Image = None

try:
    from pypdf import PdfReader
except ModuleNotFoundError:  # pragma: no cover
    PdfReader = None

PDF_EXTENSIONS = {".pdf"}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp"}
TEXT_EXTENSIONS = {".txt", ".md"}


def _require(module_obj: Any, package_name: str) -> None:
    if module_obj is None:
        raise ImportError(f"Missing dependency '{package_name}'. Install it from requirements.")


def render_pdf_pages_to_png(
    pdf_path: str | Path,
    *,
    dpi: int = 220,
    max_pages: int | None = None,
) -> list[tuple[int, bytes]]:
    """Render each PDF page into PNG bytes."""
    _require(fitz, "PyMuPDF")
    doc = fitz.open(str(pdf_path))
    try:
        limit = doc.page_count if max_pages is None else min(max_pages, doc.page_count)
        pages: list[tuple[int, bytes]] = []
        for i in range(limit):
            pix = doc.load_page(i).get_pixmap(dpi=dpi)
            pages.append((i + 1, pix.tobytes("png")))
        return pages
    finally:
        doc.close()


class LocalDocumentExtractor:
    """Extract text from PDFs and images using local libraries."""

    def __init__(
        self,
        *,
        tesseract_cmd: str | None = None,
        tessdata_prefix: str | None = None,
    ) -> None:
        self._easyocr_readers: dict[tuple[tuple[str, ...], bool], Any] = {}
        self.configure_tesseract(tesseract_cmd=tesseract_cmd, tessdata_prefix=tessdata_prefix)

    @staticmethod
    def _page_sep(page_num: int) -> str:
        return f"\n\n===== PAGE {page_num} =====\n"

    @staticmethod
    def configure_tesseract(
        *,
        tesseract_cmd: str | None = None,
        tessdata_prefix: str | None = None,
    ) -> None:
        """Configure local Tesseract binary paths when provided."""
        if pytesseract is None:
            return

        if tesseract_cmd:
            cmd_path = Path(tesseract_cmd)
            if cmd_path.exists():
                pytesseract.pytesseract.tesseract_cmd = str(cmd_path)

        if tessdata_prefix:
            tessdata_path = Path(tessdata_prefix)
            if tessdata_path.exists():
                os.environ["TESSDATA_PREFIX"] = str(tessdata_path)

    def is_pdf_textual(
        self,
        pdf_path: str | Path,
        *,
        min_chars: int = 50,
        max_pages: int = 2,
    ) -> bool:
        """Quickly detect if a PDF has extractable text."""
        _require(fitz, "PyMuPDF")
        doc = fitz.open(str(pdf_path))
        try:
            limit = min(doc.page_count, max_pages)
            parts: list[str] = []
            for i in range(limit):
                text = (doc.load_page(i).get_text("text") or "").strip()
                if text:
                    parts.append(text)
            return len("\n".join(parts)) >= min_chars
        finally:
            doc.close()

    def pdf_pdfplumber(self, pdf_path: str | Path) -> str:
        _require(pdfplumber, "pdfplumber")
        parts: list[str] = []
        with pdfplumber.open(str(pdf_path)) as pdf:
            for i, page in enumerate(pdf.pages, start=1):
                parts.append(self._page_sep(i) + (page.extract_text() or ""))
        return "\n".join(parts)

    def pdf_pypdf(self, pdf_path: str | Path) -> str:
        _require(PdfReader, "pypdf")
        reader = PdfReader(str(pdf_path))
        parts: list[str] = []
        for i, page in enumerate(reader.pages, start=1):
            parts.append(self._page_sep(i) + (page.extract_text() or ""))
        return "\n".join(parts)

    def pdf_pdfminer(self, pdf_path: str | Path) -> str:
        _require(pdfminer_extract, "pdfminer.six")
        return pdfminer_extract(str(pdf_path)) or ""

    def pdf_pymupdf(self, pdf_path: str | Path) -> str:
        _require(fitz, "PyMuPDF")
        doc = fitz.open(str(pdf_path))
        try:
            parts: list[str] = []
            for i in range(doc.page_count):
                text = doc.load_page(i).get_text("text") or ""
                parts.append(self._page_sep(i + 1) + text)
            return "\n".join(parts)
        finally:
            doc.close()

    def pdf_pymupdf4llm(self, pdf_path: str | Path) -> str:
        try:
            import pymupdf4llm as pymupdf4llm_module
        except ModuleNotFoundError as exc:  # pragma: no cover
            raise ImportError("Missing dependency 'pymupdf4llm'. Install it from requirements.") from exc
        return pymupdf4llm_module.to_markdown(str(pdf_path))

    def extract_pdf_all(
        self,
        pdf_path: str | Path,
        *,
        tools: tuple[str, ...] = (
            "pdfplumber",
            "pypdf",
            "pdfminer",
            "pymupdf",
            "pymupdf4llm",
        ),
    ) -> dict[str, str]:
        """Run selected local PDF text extractors."""
        methods: dict[str, Callable[[str | Path], str]] = {
            "pdfplumber": self.pdf_pdfplumber,
            "pypdf": self.pdf_pypdf,
            "pdfminer": self.pdf_pdfminer,
            "pymupdf": self.pdf_pymupdf,
            "pymupdf4llm": self.pdf_pymupdf4llm,
        }
        results: dict[str, str] = {}
        for tool_name in tools:
            method = methods.get(tool_name)
            if method is None:
                continue
            try:
                results[tool_name] = method(pdf_path)
            except Exception as exc:  # noqa: BLE001
                results[tool_name] = f"[ERROR] {exc}"
        return results

    def _get_easyocr_reader(self, langs: tuple[str, ...], gpu: bool) -> Any:
        _require(easyocr, "easyocr")
        key = (langs, gpu)
        reader = self._easyocr_readers.get(key)
        if reader is None:
            reader = easyocr.Reader(list(langs), gpu=gpu)
            self._easyocr_readers[key] = reader
        return reader

    def img_tesseract(self, img_path: str | Path, *, lang: str = "por") -> str:
        _require(Image, "Pillow")
        _require(pytesseract, "pytesseract")
        image = Image.open(str(img_path))
        return pytesseract.image_to_string(image, lang=lang)

    def img_easyocr(
        self,
        img_path: str | Path,
        *,
        langs: tuple[str, ...] = ("pt",),
        gpu: bool = False,
    ) -> str:
        _require(cv2, "opencv-python")
        _require(np, "numpy")
        reader = self._get_easyocr_reader(langs=langs, gpu=gpu)
        img_cv = cv2.imread(str(img_path), cv2.IMREAD_GRAYSCALE)
        if img_cv is None:
            raise ValueError(f"Could not read image: {img_path}")

        img_cv = cv2.convertScaleAbs(img_cv, alpha=1.5, beta=30)
        img_cv = cv2.GaussianBlur(img_cv, (1, 1), 0)
        lines = reader.readtext(np.array(img_cv), detail=0, paragraph=True)
        return "\n".join(lines)

    def extract_img_all(
        self,
        img_path: str | Path,
        *,
        tesseract_lang: str = "por",
        easyocr_langs: tuple[str, ...] = ("pt",),
        easyocr_gpu: bool = False,
    ) -> dict[str, str]:
        """Run Tesseract + EasyOCR on an image."""
        results: dict[str, str] = {}

        try:
            results["tesseract"] = self.img_tesseract(img_path, lang=tesseract_lang)
        except Exception as exc:  # noqa: BLE001
            results["tesseract"] = f"[ERROR] {exc}"

        try:
            results["easyocr"] = self.img_easyocr(
                img_path,
                langs=easyocr_langs,
                gpu=easyocr_gpu,
            )
        except Exception as exc:  # noqa: BLE001
            results["easyocr"] = f"[ERROR] {exc}"

        return results

    @staticmethod
    def extract_text_file(text_path: str | Path) -> str:
        return Path(text_path).read_text(encoding="utf-8", errors="ignore")
