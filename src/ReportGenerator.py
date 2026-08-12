from __future__ import annotations

import os
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Iterable

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Image,
    LongTable,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.pdfgen import canvas

from .app_paths import asset_path, project_root


class ReportGenerationError(RuntimeError):
    """Raised when report validation or generation fails."""


@dataclass(frozen=True)
class ReportRequest:
    file_name: str
    save_directory: Path
    include_graph: bool = True
    include_alarm_history: bool = True
    include_audit_trail: bool = True


class NumberedCanvas(canvas.Canvas):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        page_count = len(self._saved_page_states)
        for page_state in self._saved_page_states:
            self.__dict__.update(page_state)
            self._draw_page_number(page_count)
            super().showPage()
        super().save()

    def _draw_page_number(self, page_count: int):
        width, _ = landscape(A4)
        self.saveState()
        self.setFont("Helvetica", 8)
        self.setFillColor(colors.HexColor("#4B5563"))
        self.drawRightString(width - 15 * mm, 10 * mm, f"Page {self._pageNumber} of {page_count}")
        self.restoreState()


class ReportGenerator:
    INVALID_FILENAME_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1F]')

    def __init__(self, root_dir: str | Path | None = None) -> None:
        self.root_dir = Path(root_dir) if root_dir is not None else project_root()
        self.temp_dir = self.root_dir / "Temp"
        self.logo_file = asset_path("app_logo.png")

    @staticmethod
    def suggested_file_name(batch_no: str) -> str:
        safe = re.sub(r"[^A-Za-z0-9_.-]+", "_", str(batch_no).strip())
        return f"Autoclave_Report_{safe}.pdf"

    def output_path(self, request: ReportRequest) -> Path:
        return request.save_directory / request.file_name

    def validate(self, request: ReportRequest) -> list[str]:
        errors: list[str] = []
        file_name = request.file_name.strip()

        if not file_name:
            errors.append("A report file name is required.")
        elif self.INVALID_FILENAME_CHARS.search(file_name):
            errors.append("The file name contains invalid Windows filename characters.")
        elif file_name in {".", ".."}:
            errors.append("The report file name is invalid.")
        elif not file_name.lower().endswith(".pdf"):
            errors.append("The report file name must end with .pdf.")

        if not request.save_directory.exists():
            errors.append("The selected save directory does not exist.")
        elif not request.save_directory.is_dir():
            errors.append("The selected save location is not a directory.")
        elif not os.access(request.save_directory, os.W_OK):
            errors.append("The selected save directory is not writable.")

        required_files = ["Summary.csv", "CycleData.csv"]
        if request.include_graph:
            required_files.append("TemperaturePressure.csv")
        if request.include_alarm_history:
            required_files.append("Alarm.csv")
        if request.include_audit_trail:
            required_files.append("AuditTrail.csv")

        for name in required_files:
            if not (self.temp_dir / name).exists():
                errors.append(f"Required temporary data is missing: {name}")

        return errors

    def confirmation_details(self, request: ReportRequest) -> dict[str, object]:
        summary = pd.read_csv(self.temp_dir / "Summary.csv")
        if summary.empty:
            raise ReportGenerationError("Temporary summary data is empty.")
        row = summary.iloc[0]
        sections = ["Summary", "Cycle Data"]
        if request.include_graph:
            sections.append("Temperature and Pressure Graph")
        if request.include_alarm_history:
            sections.append("Alarm History (Within Cycle Period)")
        if request.include_audit_trail:
            sections.append("Audit Trail (Within Cycle Period)")
        output = self.output_path(request)
        return {
            "BatchName": str(row["BatchName"]),
            "BatchNo": str(row["BatchNo"]),
            "StartTime": str(row["StartTime"]),
            "EndTime": str(row["EndTime"]),
            "Sections": sections,
            "OutputPath": str(output),
            "Exists": output.exists(),
        }

    @staticmethod
    def _paragraph(value: object, style: ParagraphStyle) -> Paragraph:
        text = "" if pd.isna(value) else str(value)
        text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        return Paragraph(text, style)

    def _header_footer(self, canvas_obj, doc) -> None:
        width, height = landscape(A4)
        canvas_obj.saveState()
        canvas_obj.setStrokeColor(colors.HexColor("#0F4C6E"))
        canvas_obj.setLineWidth(1)
        canvas_obj.line(15 * mm, height - 14 * mm, width - 15 * mm, height - 14 * mm)

        canvas_obj.setFont("Helvetica-Bold", 9)
        canvas_obj.setFillColor(colors.HexColor("#123A52"))
        canvas_obj.drawString(15 * mm, height - 10 * mm, "Autoclave Sterilization Report")

        canvas_obj.setFont("Helvetica", 7.5)
        canvas_obj.setFillColor(colors.HexColor("#4B5563"))
        canvas_obj.drawString(15 * mm, 10 * mm, f"Generated: {datetime.now():%Y-%m-%d %H:%M:%S}")
        canvas_obj.restoreState()

    def _summary_table(self, summary: pd.Series, cycle: pd.DataFrame) -> Table:
        styles = getSampleStyleSheet()
        cell = ParagraphStyle(
            "SummaryCell", parent=styles["BodyText"], fontName="Helvetica",
            fontSize=8.5, leading=10.5, spaceAfter=0, spaceBefore=0,
        )
        head = ParagraphStyle(
            "SummaryHead", parent=cell, fontName="Helvetica-Bold",
            fontSize=10, alignment=TA_CENTER, textColor=colors.HexColor("#0F3145"),
        )

        ster = cycle[cycle["PhaseCode"].astype(int) == 3]
        if ster.empty:
            metrics = {
                "MinTemp": 0.0, "MaxTemp": 0.0, "MaxPressure": 0.0, "TotalF0": 0.0,
            }
        else:
            temp_columns = ["Temperature", "Temperature2", "Temperature3", "Temperature4"]
            pressure_columns = ["Pressure", "Pressure2"]
            metrics = {
                "MinTemp": float(ster[temp_columns].min().min()),
                "MaxTemp": float(ster[temp_columns].max().max()),
                "MaxPressure": float(ster[pressure_columns].max().max()),
                "TotalF0": float(pd.to_numeric(ster["F0"], errors="coerce").fillna(0).sum()),
            }

        data = [
            [self._paragraph("Batch Information", head), "", self._paragraph("Sterilization Information", head), ""],
            [self._paragraph("Cycle No", cell), self._paragraph(summary["CycleNo"], cell),
             self._paragraph("Sterilization Set Temp (°C)", cell), self._paragraph(summary["SterTemp"], cell)],
            [self._paragraph("Batch Name", cell), self._paragraph(summary["BatchName"], cell),
             self._paragraph("Sterilization Time (min)", cell), self._paragraph(summary["SterTime"], cell)],
            [self._paragraph("Batch No", cell), self._paragraph(summary["BatchNo"], cell),
             self._paragraph("Cycle Start", cell), self._paragraph(summary["StartTime"], cell)],
            [self._paragraph("Batch Type", cell), self._paragraph(summary["BatchType"], cell),
             self._paragraph("Cycle End", cell), self._paragraph(summary["EndTime"], cell)],
            [self._paragraph("Load Name", cell), self._paragraph(summary["LoadName"], cell),
             self._paragraph("Minimum Sterilization Temp (°C)", cell), self._paragraph(f"{metrics['MinTemp']:.2f}", cell)],
            [self._paragraph("Operator Name", cell), self._paragraph(summary["OperatorName"], cell),
             self._paragraph("Maximum Sterilization Temp (°C)", cell), self._paragraph(f"{metrics['MaxTemp']:.2f}", cell)],
            [self._paragraph("", cell), self._paragraph("", cell),
             self._paragraph("Maximum Sterilization Pressure (bar)", cell), self._paragraph(f"{metrics['MaxPressure']:.3f}", cell)],
            [self._paragraph("", cell), self._paragraph("", cell),
             self._paragraph("Total F0 (Sterilization)", cell), self._paragraph(f"{metrics['TotalF0']:.2f}", cell)],
        ]
        table = Table(
            data,
            colWidths=[38 * mm, 62 * mm, 66 * mm, 61 * mm],
            repeatRows=1,
            hAlign="CENTER",
        )
        table.setStyle(TableStyle([
            ("SPAN", (0, 0), (1, 0)),
            ("SPAN", (2, 0), (3, 0)),
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#D8E4EA")),
            ("BOX", (0, 0), (-1, -1), 0.7, colors.HexColor("#6B7280")),
            ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#9CA3AF")),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        return table

    def _cycle_table(self, cycle: pd.DataFrame) -> LongTable:
        styles = getSampleStyleSheet()
        cell = ParagraphStyle(
            "CycleCell", parent=styles["BodyText"], fontName="Helvetica",
            fontSize=6.4, leading=7.5, alignment=TA_LEFT,
        )
        header = ParagraphStyle(
            "CycleHeader", parent=cell, fontName="Helvetica-Bold",
            textColor=colors.white, alignment=TA_CENTER,
        )
        columns = [
            ("Timestamp", "Timestamp"),
            ("PhaseName", "Phase"),
            ("Temperature", "T1 °C"),
            ("Temperature2", "T2 °C"),
            ("Temperature3", "T3 °C"),
            ("Temperature4", "T4 °C"),
            ("Pressure", "P1 bar"),
            ("Pressure2", "P2 bar"),
            ("F0", "F0"),
        ]

        rows: list[list[Paragraph]] = [[self._paragraph(title, header) for _, title in columns]]
        for _, record in cycle.iterrows():
            formatted = []
            for key, _ in columns:
                value = record[key]
                if key in {"Temperature", "Temperature2", "Temperature3", "Temperature4"}:
                    value = f"{float(value):.2f}"
                elif key in {"Pressure", "Pressure2"}:
                    value = f"{float(value):.3f}"
                elif key == "F0":
                    value = f"{float(value):.4f}"
                formatted.append(self._paragraph(value, cell))
            rows.append(formatted)

        table = LongTable(
            rows,
            colWidths=[35 * mm, 31 * mm, 20 * mm, 20 * mm, 20 * mm, 20 * mm, 20 * mm, 20 * mm, 20 * mm],
            repeatRows=1,
            hAlign="CENTER",
        )
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F4C6E")),
            ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#B4BBC2")),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ALIGN", (2, 1), (-1, -1), "RIGHT"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F4F7F9")]),
            ("LEFTPADDING", (0, 0), (-1, -1), 3),
            ("RIGHTPADDING", (0, 0), (-1, -1), 3),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]))
        return table

    def _generate_graph(self, graph_data: pd.DataFrame) -> Path:
        graph_path = self.temp_dir / "_temperature_pressure_graph.png"
        data = graph_data.copy()
        data["Timestamp"] = pd.to_datetime(data["Timestamp"], errors="raise")

        fig, ax_temp = plt.subplots(figsize=(11.0, 4.7))
        for column, label in [
            ("Temperature", "Temperature 1"),
            ("Temperature2", "Temperature 2"),
            ("Temperature3", "Temperature 3"),
            ("Temperature4", "Temperature 4"),
        ]:
            ax_temp.plot(data["Timestamp"], data[column], linewidth=1.1, label=label)

        ax_temp.set_xlabel("Time")
        ax_temp.set_ylabel("Temperature (°C)")
        ax_temp.grid(True, linewidth=0.3, alpha=0.5)

        ax_pressure = ax_temp.twinx()
        ax_pressure.plot(data["Timestamp"], data["Pressure"], linestyle="--", linewidth=1.1, label="Pressure 1")
        ax_pressure.plot(data["Timestamp"], data["Pressure2"], linestyle=":", linewidth=1.1, label="Pressure 2")
        ax_pressure.set_ylabel("Pressure (bar)")

        lines1, labels1 = ax_temp.get_legend_handles_labels()
        lines2, labels2 = ax_pressure.get_legend_handles_labels()
        ax_temp.legend(lines1 + lines2, labels1 + labels2, loc="best", ncol=3, fontsize=8)
        fig.autofmt_xdate(rotation=25)
        fig.tight_layout()
        fig.savefig(graph_path, dpi=170, bbox_inches="tight")
        plt.close(fig)
        return graph_path

    def _records_table(
        self,
        dataframe: pd.DataFrame,
        columns: list[tuple[str, str]],
        widths: Iterable[float],
    ) -> LongTable:
        styles = getSampleStyleSheet()
        cell = ParagraphStyle(
            "RecordCell", parent=styles["BodyText"], fontName="Helvetica",
            fontSize=6.7, leading=8.0,
        )
        header = ParagraphStyle(
            "RecordHeader", parent=cell, fontName="Helvetica-Bold",
            textColor=colors.white, alignment=TA_CENTER,
        )
        rows = [[self._paragraph(title, header) for _, title in columns]]
        if dataframe.empty:
            rows.append([self._paragraph("No records within the selected cycle period.", cell)] + [""] * (len(columns) - 1))
        else:
            for _, record in dataframe.iterrows():
                rows.append([self._paragraph(record.get(key, ""), cell) for key, _ in columns])

        table = LongTable(rows, colWidths=list(widths), repeatRows=1, hAlign="CENTER")
        style_commands = [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F4C6E")),
            ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#B4BBC2")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F4F7F9")]),
            ("LEFTPADDING", (0, 0), (-1, -1), 3),
            ("RIGHTPADDING", (0, 0), (-1, -1), 3),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]
        if dataframe.empty:
            style_commands.append(("SPAN", (0, 1), (-1, 1)))
        table.setStyle(TableStyle(style_commands))
        return table

    def generate_report(self, request: ReportRequest) -> Path:
        errors = self.validate(request)
        if errors:
            raise ReportGenerationError("\n".join(errors))

        output = self.output_path(request)
        if output.exists():
            raise FileExistsError(f"A file already exists at:\n{output}")

        summary_df = pd.read_csv(self.temp_dir / "Summary.csv")
        cycle = pd.read_csv(self.temp_dir / "CycleData.csv")
        if summary_df.empty or cycle.empty:
            raise ReportGenerationError("Temporary summary or cycle data is empty.")
        summary = summary_df.iloc[0]

        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            "ReportTitle", parent=styles["Title"], fontName="Helvetica-Bold",
            fontSize=20, leading=24, alignment=TA_CENTER,
            textColor=colors.HexColor("#0F3145"), spaceAfter=7 * mm,
        )
        section_style = ParagraphStyle(
            "SectionTitle", parent=styles["Heading1"], fontName="Helvetica-Bold",
            fontSize=14, leading=17, textColor=colors.HexColor("#0F4C6E"),
            spaceBefore=3 * mm, spaceAfter=4 * mm,
        )
        info_style = ParagraphStyle(
            "Info", parent=styles["BodyText"], fontName="Helvetica",
            fontSize=9, leading=12, textColor=colors.HexColor("#263238"),
        )
        note_style = ParagraphStyle(
            "Note", parent=info_style, fontSize=7.5, leading=9,
            textColor=colors.HexColor("#4B5563"),
        )

        output.parent.mkdir(parents=True, exist_ok=True)
        doc = SimpleDocTemplate(
            str(output),
            pagesize=landscape(A4),
            leftMargin=15 * mm,
            rightMargin=15 * mm,
            topMargin=20 * mm,
            bottomMargin=17 * mm,
            title=f"Autoclave Report - {summary['BatchNo']}",
            author="Md Anwar Hossain",
        )

        story = []
        if self.logo_file.exists():
            logo = Image(str(self.logo_file), width=24 * mm, height=12 * mm)
            logo.hAlign = "RIGHT"
            story.append(logo)

        story.append(Paragraph("Autoclave Sterilization Report", title_style))
        story.append(Paragraph(
            f"<b>Batch No:</b> {summary['BatchNo']} &nbsp;&nbsp;&nbsp; "
            f"<b>Cycle No:</b> {summary['CycleNo']}<br/>"
            f"<b>Cycle Period:</b> {summary['StartTime']} to {summary['EndTime']}",
            info_style,
        ))
        story.append(Spacer(1, 5 * mm))
        story.append(self._summary_table(summary, cycle))
        story.append(Spacer(1, 5 * mm))
        story.append(Paragraph(
            "Summary and Cycle Data are mandatory report sections. "
            "Optional sections are included according to the UI selection.",
            note_style,
        ))

        story.append(PageBreak())
        story.append(Paragraph("Cycle Data", section_style))
        story.append(self._cycle_table(cycle))

        if request.include_graph:
            graph_data = pd.read_csv(self.temp_dir / "TemperaturePressure.csv")
            graph_path = self._generate_graph(graph_data)
            story.append(PageBreak())
            story.append(Paragraph("Temperature and Pressure Graph", section_style))
            image = Image(str(graph_path), width=245 * mm, height=105 * mm)
            image.hAlign = "CENTER"
            story.append(image)

        if request.include_alarm_history:
            alarms = pd.read_csv(self.temp_dir / "Alarm.csv")
            story.append(PageBreak())
            story.append(Paragraph("Alarm History (Within Cycle Period)", section_style))
            story.append(self._records_table(
                alarms,
                [
                    ("Timestamp", "Timestamp"),
                    ("AlarmCode", "Alarm Code"),
                    ("AlarmMessage", "Alarm Message"),
                    ("OperatorName", "Operator"),
                    ("SigA", "SigA"),
                    ("SigB", "SigB"),
                ],
                [38 * mm, 24 * mm, 75 * mm, 32 * mm, 39 * mm, 39 * mm],
            ))

        if request.include_audit_trail:
            audit = pd.read_csv(self.temp_dir / "AuditTrail.csv")
            story.append(PageBreak())
            story.append(Paragraph("Audit Trail (Within Cycle Period)", section_style))
            story.append(self._records_table(
                audit,
                [
                    ("Timestamp", "Timestamp"),
                    ("ActionType", "Action Type"),
                    ("ActionName", "Action Name"),
                    ("ActionDescription", "Description"),
                    ("OperatorName", "Operator"),
                    ("SigA", "SigA"),
                    ("SigB", "SigB"),
                ],
                [35 * mm, 30 * mm, 32 * mm, 66 * mm, 27 * mm, 29 * mm, 29 * mm],
            ))

        try:
            doc.build(
                story,
                onFirstPage=self._header_footer,
                onLaterPages=self._header_footer,
                canvasmaker=NumberedCanvas,
            )
        except Exception as exc:
            output.unlink(missing_ok=True)
            raise ReportGenerationError(f"PDF generation failed:\n{exc}") from exc

        if not output.exists() or output.stat().st_size == 0:
            raise ReportGenerationError("The PDF was not created successfully.")
        return output
