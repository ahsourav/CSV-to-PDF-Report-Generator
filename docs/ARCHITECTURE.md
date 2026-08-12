# Application Architecture

```mermaid
flowchart LR
    A[CSV Source Data] --> B[DataEngine]
    B --> C[Validated Temporary Batch Store]
    C --> D[ReportSelector]
    D --> E[ReportGenerator]
    E --> F[PDF Report]
    G[CustomTkinter UI] --> B
    G --> D
    G --> E
```

## Modules

- `src/DataEngine.py` — validates the source datasets and prepares the selected batch.
- `src/ReportSelector.py` — applies optional report-section selections and cycle-period filtering.
- `src/ReportGenerator.py` — validates output settings and generates the PDF report.
- `src/ReportUI.py` — branded CustomTkinter desktop workflow.
- `src/app_paths.py` — centralizes source/EXE paths so the repository layout stays stable after packaging.

## Runtime Folders

- `Data/` contains sample/source CSV data.
- `Temp/` is regenerated during batch preparation and is excluded from Git except for `.gitkeep`.
- `GeneratedReports/` contains local report outputs and is excluded from Git except for `.gitkeep`.
- `SampleReports/` contains a deliberately committed example PDF.
