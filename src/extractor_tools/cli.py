from __future__ import annotations

import argparse
import os
from pathlib import Path

from dotenv import load_dotenv

from .groq_vlm import DEFAULT_GROQ_FALLBACK_MODELS, DEFAULT_GROQ_MAVERICK_MODEL
from .pipeline import ExtractionPipeline, PipelineConfig


def _parse_comma_list(raw_value: str | None) -> tuple[str, ...]:
    if not raw_value:
        return tuple()
    return tuple(item.strip() for item in raw_value.split(",") if item.strip())


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="extractor-tools",
        description="Generic document extraction pipeline (local + Groq VLM OCR).",
    )
    parser.add_argument("--input-dir", required=True, type=Path, help="Input folder to scan recursively.")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("Extractor_Tools/output"),
        help="Output folder for extracted text.",
    )
    parser.add_argument(
        "--mode",
        choices=["local", "vlm", "hybrid"],
        default="hybrid",
        help="Extraction mode.",
    )
    parser.add_argument("--max-files", type=int, default=None, help="Process only first N files.")

    parser.add_argument("--tesseract-cmd", default=os.getenv("TESSERACT_CMD"))
    parser.add_argument("--tessdata-prefix", default=os.getenv("TESSDATA_PREFIX"))
    parser.add_argument("--tesseract-lang", default="por")
    parser.add_argument(
        "--easyocr-langs",
        default="pt",
        help="Comma-separated EasyOCR language codes (example: pt,en).",
    )
    parser.add_argument("--easyocr-gpu", action="store_true", help="Enable EasyOCR GPU mode.")

    parser.add_argument("--groq-api-key", default=os.getenv("GROQ_API_KEY"))
    parser.add_argument("--groq-model", default=os.getenv("GROQ_MODEL", DEFAULT_GROQ_MAVERICK_MODEL))
    parser.add_argument(
        "--groq-fallback-models",
        default=os.getenv("GROQ_FALLBACK_MODELS", ",".join(DEFAULT_GROQ_FALLBACK_MODELS)),
        help="Comma-separated fallback models.",
    )
    parser.add_argument("--groq-pdf-dpi", type=int, default=220)
    parser.add_argument("--groq-max-pages", type=int, default=None)

    return parser


def main(argv: list[str] | None = None) -> int:
    load_dotenv()
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.mode in {"vlm", "hybrid"} and not args.groq_api_key:
        parser.error("GROQ_API_KEY is required in VLM or hybrid mode.")

    easyocr_langs = _parse_comma_list(args.easyocr_langs) or ("pt",)
    fallback_models = _parse_comma_list(args.groq_fallback_models) or DEFAULT_GROQ_FALLBACK_MODELS

    config = PipelineConfig(
        input_dir=args.input_dir,
        output_dir=args.output_dir,
        mode=args.mode,
        tesseract_cmd=args.tesseract_cmd,
        tessdata_prefix=args.tessdata_prefix,
        tesseract_lang=args.tesseract_lang,
        easyocr_langs=tuple(easyocr_langs),
        easyocr_gpu=args.easyocr_gpu,
        groq_api_key=args.groq_api_key,
        groq_model=args.groq_model,
        groq_fallback_models=tuple(fallback_models),
        groq_pdf_dpi=args.groq_pdf_dpi,
        groq_max_pages=args.groq_max_pages,
    )

    pipeline = ExtractionPipeline(config)
    summary = pipeline.run(max_files=args.max_files)

    print(f"[SUMMARY] mode={summary['mode']}")
    print(f"[SUMMARY] total_files={summary['total_files']}")
    print(f"[SUMMARY] processed={summary['processed']}")
    print(f"[SUMMARY] failed={summary['failed']}")
    print(f"[SUMMARY] skipped={summary['skipped']}")
    print(f"[SUMMARY] output_dir={summary['output_dir']}")
    print("[SUMMARY] run_summary.json generated in output folder.")
    return 0
