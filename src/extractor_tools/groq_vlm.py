from __future__ import annotations

import base64
import mimetypes
import os
from pathlib import Path
from typing import Any

try:
    from openai import OpenAI
except ModuleNotFoundError:  # pragma: no cover
    OpenAI = None

from .extractors import IMAGE_EXTENSIONS, PDF_EXTENSIONS, TEXT_EXTENSIONS, render_pdf_pages_to_png

DEFAULT_GROQ_BASE_URL = "https://api.groq.com/openai/v1"
DEFAULT_GROQ_MAVERICK_MODEL = "meta-llama/llama-4-maverick-17b-128e-instruct"
DEFAULT_GROQ_FALLBACK_MODELS = ("meta-llama/llama-4-scout-17b-16e-instruct",)

DEFAULT_OCR_PROMPT = (
    "You are an OCR extraction engine. Read the document image and return only the extracted text.\n"
    "Rules:\n"
    "1) Preserve reading order.\n"
    "2) Preserve headings, lists, and table layout when possible (markdown tables are allowed).\n"
    "3) Do not summarize or translate.\n"
    "4) If a span is unreadable, write [unclear].\n"
    "5) Return plain text only."
)


def _to_data_url(image_bytes: bytes, mime_type: str) -> str:
    encoded = base64.b64encode(image_bytes).decode("ascii")
    return f"data:{mime_type};base64,{encoded}"


def _extract_response_text(response: Any) -> str:
    """Extract text from a Groq/OpenAI responses payload."""
    output_text = getattr(response, "output_text", None)
    if output_text:
        return str(output_text).strip()

    raw = response.model_dump() if hasattr(response, "model_dump") else response
    if not isinstance(raw, dict):
        return str(raw).strip()

    texts: list[str] = []
    for item in raw.get("output", []):
        for content in item.get("content", []):
            ctype = content.get("type", "")
            if ctype in {"output_text", "text"}:
                text_value = content.get("text", "")
                if text_value:
                    texts.append(str(text_value))

    if texts:
        return "\n".join(texts).strip()

    return str(raw).strip()


class GroqVLMOCR:
    """VLM OCR using Groq OpenAI-compatible API."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        model: str = DEFAULT_GROQ_MAVERICK_MODEL,
        fallback_models: tuple[str, ...] = DEFAULT_GROQ_FALLBACK_MODELS,
        base_url: str = DEFAULT_GROQ_BASE_URL,
        temperature: float = 0.0,
        max_output_tokens: int = 4096,
    ) -> None:
        if OpenAI is None:
            raise ImportError("Missing dependency 'openai'. Install it from requirements.")

        key = api_key or os.getenv("GROQ_API_KEY")
        if not key:
            raise ValueError("Missing GROQ_API_KEY. Set env var or pass api_key.")

        self.client = OpenAI(api_key=key, base_url=base_url)
        self.model = model
        self.fallback_models = tuple(m for m in fallback_models if m and m != model)
        self.temperature = temperature
        self.max_output_tokens = max_output_tokens

    def _call_with_fallback(self, image_data_url: str, prompt: str) -> str:
        model_candidates = (self.model, *self.fallback_models)
        errors: list[str] = []

        for candidate in model_candidates:
            try:
                response = self.client.responses.create(
                    model=candidate,
                    input=[
                        {
                            "role": "user",
                            "content": [
                                {"type": "input_text", "text": prompt},
                                {"type": "input_image", "image_url": image_data_url},
                            ],
                        }
                    ],
                    temperature=self.temperature,
                    max_output_tokens=self.max_output_tokens,
                )
                return _extract_response_text(response)
            except Exception as exc:  # noqa: BLE001
                message = str(exc)
                lowered = message.lower()
                if "model" in lowered and (
                    "not found" in lowered
                    or "deprecated" in lowered
                    or "decommission" in lowered
                    or "unsupported" in lowered
                ):
                    errors.append(f"{candidate}: {message}")
                    continue
                raise

        joined = " | ".join(errors) if errors else "unknown error"
        raise RuntimeError(f"Could not run OCR with any configured model: {joined}")

    def extract_image_bytes(
        self,
        image_bytes: bytes,
        *,
        mime_type: str = "image/png",
        prompt: str = DEFAULT_OCR_PROMPT,
    ) -> str:
        return self._call_with_fallback(_to_data_url(image_bytes, mime_type), prompt)

    def extract_image_file(
        self,
        image_path: str | Path,
        *,
        prompt: str = DEFAULT_OCR_PROMPT,
    ) -> str:
        image_path = Path(image_path)
        mime_type = mimetypes.guess_type(image_path.name)[0] or "image/png"
        return self.extract_image_bytes(
            image_path.read_bytes(),
            mime_type=mime_type,
            prompt=prompt,
        )

    def extract_pdf(
        self,
        pdf_path: str | Path,
        *,
        prompt: str = DEFAULT_OCR_PROMPT,
        dpi: int = 220,
        max_pages: int | None = None,
    ) -> str:
        pages = render_pdf_pages_to_png(pdf_path, dpi=dpi, max_pages=max_pages)
        parts: list[str] = []
        for page_num, png_bytes in pages:
            page_prompt = (
                f"{prompt}\n"
                f"Document: {Path(pdf_path).name}\n"
                f"Page: {page_num}\n"
                "Return the page text only."
            )
            page_text = self.extract_image_bytes(
                png_bytes,
                mime_type="image/png",
                prompt=page_prompt,
            )
            parts.append(f"\n\n===== PAGE {page_num} =====\n{page_text}")
        return "\n".join(parts).strip()

    def extract_document(
        self,
        doc_path: str | Path,
        *,
        prompt: str = DEFAULT_OCR_PROMPT,
        pdf_dpi: int = 220,
        max_pages: int | None = None,
    ) -> str:
        doc_path = Path(doc_path)
        suffix = doc_path.suffix.lower()

        if suffix in PDF_EXTENSIONS:
            return self.extract_pdf(doc_path, prompt=prompt, dpi=pdf_dpi, max_pages=max_pages)

        if suffix in IMAGE_EXTENSIONS:
            return self.extract_image_file(doc_path, prompt=prompt)

        if suffix in TEXT_EXTENSIONS:
            return doc_path.read_text(encoding="utf-8", errors="ignore")

        raise ValueError(f"Unsupported file type for VLM OCR: {doc_path}")
