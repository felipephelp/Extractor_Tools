# Extractor_Tools

`Extractor_Tools` is a standalone extraction module ready to be versioned in GitHub.
It was refactored from `Extractor.ipynb`, keeping only the extraction pipeline and organizing it into reusable Python code.

## Goals

- Isolate extraction logic from notebook cells into maintainable modules
- Support local extraction for PDF/image/text files
- Add generic VLM OCR with Groq API using Maverick by default
- Keep output structured and auditable for any document batch

## Project structure

```text
Extractor_Tools/
  .gitignore
  README.md
  .env.example
  pyproject.toml
  requirements.txt
  samples/
    output_sample/
  src/
    extractor_tools/
      __init__.py
      __main__.py
      cli.py
      extractors.py
      groq_vlm.py
      pipeline.py
```

## Supported document types

- PDF: `.pdf`
- Images: `.png`, `.jpg`, `.jpeg`, `.tif`, `.tiff`, `.bmp`, `.webp`
- Text: `.txt`, `.md`

For unsupported extensions, the pipeline marks the file as skipped and logs the reason.

## Extraction modes

- `local`: local parsers + local OCR only
- `vlm`: Groq VLM OCR only
- `hybrid`: both local and VLM (recommended)

## Local extractors included

- `pdfplumber`
- `pypdf`
- `pdfminer.six`
- `PyMuPDF (fitz)`
- `pymupdf4llm`
- `pytesseract` (images)
- `easyocr` (images)

## Groq VLM OCR

Default model:

- `meta-llama/llama-4-maverick-17b-128e-instruct`

Default fallback:

- `meta-llama/llama-4-scout-17b-16e-instruct`

The VLM module accepts images directly and also renders PDF pages to PNG before OCR, so it works across different document layouts.

## Installation

From `Extractor_Tools` repo root:

```bash
python -m venv .venv
.\.venv\Scripts\python -m pip install --upgrade pip setuptools wheel
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m pip install -e .
```

Optional env file:

```bash
copy .env.example .env
```

Dependency validation:

```bash
.\.venv\Scripts\python -c "import importlib; [importlib.import_module(m) for m in ['pdfminer','pdfplumber','pytesseract','easyocr','cv2','openai']]; print('ALL_IMPORTS_OK')"
```

## Usage

Run with module entrypoint:

```bash
.\.venv\Scripts\python -m extractor_tools --input-dir dados --output-dir output --mode hybrid
```

Example with explicit OCR paths on Windows:

```bash
.\.venv\Scripts\python -m extractor_tools --input-dir dados --output-dir output --mode hybrid --tesseract-cmd "C:\Program Files\Tesseract-OCR\tesseract.exe" --tessdata-prefix "C:\Program Files\Tesseract-OCR\tessdata"
```

Useful flags:

```bash
--max-files 10
--groq-model meta-llama/llama-4-maverick-17b-128e-instruct
--groq-fallback-models meta-llama/llama-4-scout-17b-16e-instruct
--groq-max-pages 20
--easyocr-langs pt,en
--easyocr-gpu
```

## Output layout

```text
<output_dir>/
  Ferramenta_de_Extracao/
    <tool_name>/
      <file_stem>/
        <file_stem>.txt|.md
  metadata/
    <file_stem>/
      <file_stem>.json
  run_summary.json
```

`run_summary.json` contains global execution counters and per-file status.

## Included sample outputs

Versioned sample outputs are in `samples/output_sample` and include:

- PDF text extraction:
  - `pdfplumber`
  - `pypdf`
  - `pdfminer`
  - `pymupdf`
  - `pymupdf4llm`
- OCR on `nota2.png`:
  - `tesseract`
  - `easyocr`
  - `groq_vlm_ocr`
- VLM extraction on PDF pages:
  - `groq_vlm_ocr/relatorio_financeiro`

## Notes for GitHub publish

- Confirm remote: `git remote -v`
- Validate read access: `git ls-remote --heads origin`
- Validate push path (no write changes): `git push --dry-run origin main`

This was already validated in this workspace for `felipephelp/AgentScope_Examples`.
