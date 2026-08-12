<p align="center">
  <img src="Assets/app_logo.png" width="76" alt="Autoclave Report Generator logo">
</p>

<h1 align="center">Autoclave Report Generator</h1>

<p align="center">
  <strong>Validated batch reporting from time-series, alarm and audit data</strong><br>
  A Windows desktop application that prepares a selected autoclave batch and generates a structured PDF report from CSV datasets.
</p>

<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white">
  <img alt="Platform" src="https://img.shields.io/badge/Platform-Windows-0078D4?logo=windows11&logoColor=white">
  <img alt="UI" src="https://img.shields.io/badge/UI-CustomTkinter-0F4C6E">
  <img alt="Output" src="https://img.shields.io/badge/Output-PDF-B30B00?logo=adobeacrobatreader&logoColor=white">
  <img alt="Data" src="https://img.shields.io/badge/Data-CSV-16856B">
</p>

---

## Overview

The application provides a controlled workflow for selecting a completed sterilization batch, validating its cycle period, choosing optional report sections, confirming the output location, and generating a professional PDF report.

### Key capabilities

- Completed-batch selection and cycle-period validation
- Mandatory **Summary** and **Cycle Data** sections
- Optional **Temperature & Pressure Graph**, **Alarm History**, and **Audit Trail**
- Time-window filtering for alarms and audit events
- Four temperature channels and two pressure channels
- Confirmation step before PDF generation
- Duplicate-output protection
- Clear status, validation, and error feedback
- Source mode and optional Windows executable mode

## Application Preview

<p align="center">
  <img src="docs/images/01-home.png" width="92%" alt="Autoclave Report Generator home screen">
</p>

<p align="center"><strong>Batch selection and validated cycle information</strong></p>
<p align="center">
  <img src="docs/images/02-batch-selected.png" width="92%" alt="Selected batch and cycle details">
</p>

<table>
<tr>
<td width="50%"><img src="docs/images/05-report-content-output.png" alt="Report content and output settings"></td>
<td width="50%"><img src="docs/images/06-confirm-generation.png" alt="Confirmation dialog"></td>
</tr>
<tr>
<td align="center"><strong>Report content & output settings</strong></td>
<td align="center"><strong>Final confirmation</strong></td>
</tr>
</table>

<p align="center">
  <img src="docs/images/07-report-generated.png" width="82%" alt="Report generated successfully">
</p>

## Demonstration Video

A compressed browser-friendly demonstration video is included in the repository:

<p align="center">
  <a href="DemonstrationVideo.mp4"><strong>▶ Watch Demonstration Video</strong></a>
</p>

`DemonstrationVideo.mp4` — H.264/AAC, approximately **22 MB**, stored directly in the repository root for immediate customer access.

A separate compression helper is supplied with the developer tools package for future video updates.

## Data Flow

```mermaid
flowchart LR
    CSV[CSV Data] --> DE[DataEngine]
    DE --> TEMP[Validated Batch Data]
    TEMP --> RS[ReportSelector]
    RS --> RG[ReportGenerator]
    UI[CustomTkinter UI] --> DE
    UI --> RS
    UI --> RG
    RG --> PDF[Professional PDF Report]
```

## Repository Structure

```text
Autoclave_Report_Generator/
├── app.py
├── ReportGenerator.bat
├── README.md
├── requirements.txt
├── .gitignore
│
├── src/
│   ├── __init__.py
│   ├── app_paths.py
│   ├── DataEngine.py
│   ├── ReportSelector.py
│   ├── ReportGenerator.py
│   └── ReportUI.py
│
├── Assets/
│   ├── app_icon.ico
│   └── app_logo.png
│
├── Data/
│   ├── BatchSummary.csv
│   ├── BatchData.csv
│   ├── Alarm.csv
│   └── AuditTrail.csv
│
├── DemonstrationVideo.mp4
├── AutoclaveReportGenerator.exe   # add after portable build
│
├── docs/
│   ├── ARCHITECTURE.md
│   ├── GITHUB_PUBLISHING.md
│   └── images/
│
├── SampleReports/
│   └── Autoclave_Report_Sample.pdf
│
├── GeneratedReports/
└── Temp/
```

## Quick Start — Source Mode

### 1. Requirements

- Windows 10/11
- Python 3.10 or newer

### 2. Start the application

Double-click:

```text
ReportGenerator.bat
```

The launcher checks the required Python packages and installs missing dependencies from `requirements.txt`.

Alternatively:

```bash
python -m pip install -r requirements.txt
python app.py
```

## Workflow

1. Select a completed batch.
2. Click **Select Batch** to validate and prepare the cycle period.
3. Keep the required sections and enable/disable optional sections as needed.
4. Confirm the suggested PDF name and save directory.
5. Click **Generate Report**.
6. Review the confirmation dialog.
7. Click **Confirm and Generate**.

## Input Data

| File | Purpose |
|---|---|
| `Data/BatchSummary.csv` | Batch identity, cycle number, operator, setpoints and cycle period |
| `Data/BatchData.csv` | Time-series temperature, pressure, phase and F0 data |
| `Data/Alarm.csv` | Alarm events used for cycle-period history |
| `Data/AuditTrail.csv` | Operator/system actions used for cycle-period audit reporting |

The included CSV files are sample datasets intended for demonstration and testing.

## Output

Generated reports are saved to `GeneratedReports/` by default. Runtime output is intentionally ignored by Git, while `SampleReports/Autoclave_Report_Sample.pdf` is committed as a reviewable example.

## Windows Executable

The optional portable Windows executable should be placed directly in the repository root:

`AutoclaveReportGenerator.exe`

This keeps the customer-facing package simple: the README, source launcher, demonstration video and portable executable are immediately visible when the repository is opened. The EXE builder is supplied **separately** and is intentionally not part of this repository.

## Technical Notes

- Timestamps use `YYYY-MM-DD HH:MM:SS`.
- Source batch names must be unique in `BatchSummary.csv`.
- `Temp/` is rebuilt as report data is prepared.
- Existing output PDFs are not overwritten automatically.
- Application errors are written to `ReportGenerator_Error.log` at repository level.

## Documentation

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for module responsibilities and runtime data flow.

See [`docs/GITHUB_PUBLISHING.md`](docs/GITHUB_PUBLISHING.md) for the pre-push checklist and publishing workflow.

---

<p align="center">
  <strong>Autoclave Report Generator</strong><br>
  Desktop reporting prototype for validated batch, alarm and audit data.
</p>
