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
  ACTION_PLAN.md
  README.md
  .env.example
  pyproject.toml
  requirements.txt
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

From repo root:

```bash
pip install -r Extractor_Tools/requirements.txt
pip install -e Extractor_Tools
```

Optional env file:

```bash
cp Extractor_Tools/.env.example .env
```

## Usage

Run with module entrypoint:

```bash
python -m extractor_tools --input-dir dados --output-dir Extractor_Tools/output --mode hybrid
```

Or with script entrypoint (after `pip install -e`):

```bash
extractor-tools --input-dir dados --output-dir Extractor_Tools/output --mode hybrid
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

## Notes for GitHub publish

- Confirm remote: `git remote -v`
- Validate read access: `git ls-remote --heads origin`
- Validate push path (no write changes): `git push --dry-run origin main`

This was already validated in this workspace for `felipephelp/AgentScope_Examples`.
