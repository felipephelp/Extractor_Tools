# Extraction Call Flow

This document explains the end-to-end logical call chain of `Extractor_Tools`.

## Mermaid flowchart

```mermaid
flowchart TD
    A["Input / Entry<br/>python -m extractor_tools ...<br/>or extractor-tools ..."]:::entry
    B["__main__.py<br/>raise SystemExit(main())"]:::module
    C["cli.py::main(argv)"]:::process
    C1["load_dotenv + argparse"]:::process
    C2{"mode is vlm/hybrid?"}:::decision
    C3{"GROQ_API_KEY available?"}:::decision
    C4["Build PipelineConfig"]:::process
    C5["ExtractionPipeline(config)"]:::process
    D["pipeline.run(max_files)"]:::process
    D1["_discover_files()"]:::process
    D2["for each file: process_file(file)"]:::process
    D3{"File extension"}:::decision

    T1["Read raw text (.txt/.md)"]:::process
    P1["Local PDF extraction<br/>pdfplumber, pypdf, pdfminer, pymupdf, pymupdf4llm"]:::module
    P2{"VLM enabled?"}:::decision
    I1["Local image OCR<br/>tesseract + easyocr"]:::module
    I2{"VLM enabled?"}:::decision
    V1["groq_vlm.py<br/>GroqVLMOCR.extract_pdf(...)"]:::module
    V2["groq_vlm.py<br/>GroqVLMOCR.extract_image_file(...)"]:::module
    R1["Merge results/errors"]:::process
    S1["Unsupported extension<br/>status=skipped"]:::error
    E1["parser.error(...) and exit"]:::error

    O1["_save_results()"]:::output
    O1A["Ferramenta_de_Extracao/<tool>/<file>/<file>.txt|.md"]:::output
    O2["_save_file_metadata()"]:::output
    O2A["metadata/<file>/<file>.json"]:::output
    O3["_save_run_summary(summary)"]:::output
    O3A["run_summary.json"]:::output
    F["Console summary<br/>processed / failed / skipped"]:::entry

    A --> B --> C --> C1 --> C2
    C2 -- "No (local)" --> C4
    C2 -- "Yes" --> C3
    C3 -- "No" --> E1
    C3 -- "Yes" --> C4
    C4 --> C5 --> D --> D1 --> D2 --> D3

    D3 -- ".txt/.md" --> T1 --> R1
    D3 -- ".pdf" --> P1 --> P2
    P2 -- "Yes" --> V1 --> R1
    P2 -- "No" --> R1

    D3 -- "image" --> I1 --> I2
    I2 -- "Yes" --> V2 --> R1
    I2 -- "No" --> R1

    D3 -- "other" --> S1
    S1 --> D2

    R1 --> O1 --> O1A
    R1 --> O2 --> O2A
    D2 --> O3 --> O3A --> F

    subgraph LEGEND["Legend"]
        L1["Input / Entry"]:::entry
        L2["Processing step"]:::process
        L3{"Decision"}:::decision
        L4["Module / Integration"]:::module
        L5["Output data artifact"]:::output
        L6["Error / Skip path"]:::error
    end

    classDef entry fill:#E3F2FD,stroke:#1E88E5,color:#0D47A1,stroke-width:2px;
    classDef process fill:#E8F5E9,stroke:#43A047,color:#1B5E20,stroke-width:2px;
    classDef decision fill:#FFF8E1,stroke:#F9A825,color:#E65100,stroke-width:2px;
    classDef module fill:#E0F7FA,stroke:#00838F,color:#004D40,stroke-width:2px;
    classDef output fill:#EDE7F6,stroke:#5E35B1,color:#311B92,stroke-width:2px;
    classDef error fill:#FFEBEE,stroke:#E53935,color:#B71C1C,stroke-width:2px;
```

## Notes

- Entry points:
  - `python -m extractor_tools ...`
  - `extractor-tools ...` (from `[project.scripts]` in `pyproject.toml`)
- Core orchestrator: `src/extractor_tools/pipeline.py`
- Main integrations:
  - Local extractors: `src/extractor_tools/extractors.py`
  - VLM OCR: `src/extractor_tools/groq_vlm.py`

