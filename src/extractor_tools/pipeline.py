from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from .extractors import (
    IMAGE_EXTENSIONS,
    PDF_EXTENSIONS,
    TEXT_EXTENSIONS,
    LocalDocumentExtractor,
)
from .groq_vlm import (
    DEFAULT_GROQ_FALLBACK_MODELS,
    DEFAULT_GROQ_MAVERICK_MODEL,
    GroqVLMOCR,
)

PipelineMode = Literal["local", "vlm", "hybrid"]


@dataclass(slots=True)
class PipelineConfig:
    input_dir: Path
    output_dir: Path = Path("Extractor_Tools/output")
    mode: PipelineMode = "hybrid"

    tesseract_cmd: str | None = None
    tessdata_prefix: str | None = None
    tesseract_lang: str = "por"
    easyocr_langs: tuple[str, ...] = ("pt",)
    easyocr_gpu: bool = False

    groq_api_key: str | None = None
    groq_model: str = DEFAULT_GROQ_MAVERICK_MODEL
    groq_fallback_models: tuple[str, ...] = DEFAULT_GROQ_FALLBACK_MODELS
    groq_pdf_dpi: int = 220
    groq_max_pages: int | None = None


class ExtractionPipeline:
    """Main orchestrator for local extraction and VLM OCR."""

    def __init__(self, config: PipelineConfig) -> None:
        self.config = config
        self.config.input_dir = self.config.input_dir.resolve()
        self.config.output_dir = self.config.output_dir.resolve()
        self.config.output_dir.mkdir(parents=True, exist_ok=True)

        self.local_extractor: LocalDocumentExtractor | None = None
        if self.config.mode in {"local", "hybrid"}:
            self.local_extractor = LocalDocumentExtractor(
                tesseract_cmd=self.config.tesseract_cmd,
                tessdata_prefix=self.config.tessdata_prefix,
            )

        self.vlm_extractor: GroqVLMOCR | None = None
        if self.config.mode in {"vlm", "hybrid"}:
            self.vlm_extractor = GroqVLMOCR(
                api_key=self.config.groq_api_key,
                model=self.config.groq_model,
                fallback_models=self.config.groq_fallback_models,
            )

    def run(self, *, max_files: int | None = None) -> dict[str, Any]:
        files = self._discover_files()
        if max_files is not None:
            files = files[:max_files]

        summary: dict[str, Any] = {
            "mode": self.config.mode,
            "input_dir": str(self.config.input_dir),
            "output_dir": str(self.config.output_dir),
            "total_files": len(files),
            "processed": 0,
            "skipped": 0,
            "failed": 0,
            "results": [],
        }

        for file_path in files:
            result = self.process_file(file_path)
            summary["results"].append(result)

            status = result["status"]
            if status == "processed":
                summary["processed"] += 1
            elif status == "failed":
                summary["failed"] += 1
            else:
                summary["skipped"] += 1

        self._save_run_summary(summary)
        return summary

    def _discover_files(self) -> list[Path]:
        if not self.config.input_dir.exists():
            raise FileNotFoundError(f"Input directory not found: {self.config.input_dir}")

        files: list[Path] = []
        for file_path in self.config.input_dir.rglob("*"):
            if not file_path.is_file():
                continue
            if self._is_inside_output(file_path):
                continue
            files.append(file_path)
        return files

    def _is_inside_output(self, path: Path) -> bool:
        try:
            path.resolve().relative_to(self.config.output_dir)
            return True
        except ValueError:
            return False

    def process_file(self, file_path: Path) -> dict[str, Any]:
        suffix = file_path.suffix.lower()
        rel_path = str(file_path.relative_to(self.config.input_dir))
        results: dict[str, str] = {}
        errors: list[str] = []

        if suffix in TEXT_EXTENSIONS:
            try:
                results["raw_text"] = file_path.read_text(encoding="utf-8", errors="ignore")
            except Exception as exc:  # noqa: BLE001
                errors.append(f"raw_text: {exc}")

        elif suffix in PDF_EXTENSIONS:
            if self.local_extractor is not None:
                try:
                    if self.local_extractor.is_pdf_textual(file_path):
                        results.update(self.local_extractor.extract_pdf_all(file_path))
                    else:
                        results["local_pdf_detection"] = (
                            "[SKIP] PDF appears scanned/no extractable text for local text parsers."
                        )
                except Exception as exc:  # noqa: BLE001
                    errors.append(f"local_pdf: {exc}")

            if self.vlm_extractor is not None:
                try:
                    results["groq_vlm_ocr"] = self.vlm_extractor.extract_pdf(
                        file_path,
                        dpi=self.config.groq_pdf_dpi,
                        max_pages=self.config.groq_max_pages,
                    )
                except Exception as exc:  # noqa: BLE001
                    errors.append(f"groq_vlm_ocr: {exc}")

        elif suffix in IMAGE_EXTENSIONS:
            if self.local_extractor is not None:
                try:
                    results.update(
                        self.local_extractor.extract_img_all(
                            file_path,
                            tesseract_lang=self.config.tesseract_lang,
                            easyocr_langs=self.config.easyocr_langs,
                            easyocr_gpu=self.config.easyocr_gpu,
                        )
                    )
                except Exception as exc:  # noqa: BLE001
                    errors.append(f"local_image: {exc}")

            if self.vlm_extractor is not None:
                try:
                    results["groq_vlm_ocr"] = self.vlm_extractor.extract_image_file(file_path)
                except Exception as exc:  # noqa: BLE001
                    errors.append(f"groq_vlm_ocr: {exc}")

        else:
            return {
                "file": rel_path,
                "status": "skipped",
                "reason": f"Unsupported extension: {suffix or '<none>'}",
                "saved_files": [],
            }

        if not results and errors:
            return {
                "file": rel_path,
                "status": "failed",
                "errors": errors,
                "saved_files": [],
            }

        saved_files = self._save_results(file_path, results)
        metadata_path = self._save_file_metadata(file_path, results, errors, saved_files)

        status = "processed" if results else "failed"
        return {
            "file": rel_path,
            "status": status,
            "errors": errors,
            "saved_files": [str(p) for p in saved_files],
            "metadata_file": str(metadata_path),
        }

    def _save_results(self, source_file: Path, results: dict[str, str]) -> list[Path]:
        output_paths: list[Path] = []
        file_stem = source_file.stem

        for tool_name, text in results.items():
            clean_tool = tool_name.replace(" ", "_")
            tool_dir = self.config.output_dir / "Ferramenta_de_Extracao" / clean_tool / file_stem
            tool_dir.mkdir(parents=True, exist_ok=True)

            extension = ".md" if "4llm" in clean_tool else ".txt"
            out_path = tool_dir / f"{file_stem}{extension}"
            out_path.write_text(text or "", encoding="utf-8", errors="ignore")
            output_paths.append(out_path)

        return output_paths

    def _save_file_metadata(
        self,
        source_file: Path,
        results: dict[str, str],
        errors: list[str],
        saved_files: list[Path],
    ) -> Path:
        metadata = {
            "source_file": str(source_file),
            "source_name": source_file.name,
            "tools_run": list(results.keys()),
            "errors": errors,
            "saved_files": [str(path) for path in saved_files],
        }
        file_stem = source_file.stem
        metadata_dir = self.config.output_dir / "metadata" / file_stem
        metadata_dir.mkdir(parents=True, exist_ok=True)

        metadata_path = metadata_dir / f"{file_stem}.json"
        metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
        return metadata_path

    def _save_run_summary(self, summary: dict[str, Any]) -> Path:
        summary_path = self.config.output_dir / "run_summary.json"
        summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
        return summary_path
