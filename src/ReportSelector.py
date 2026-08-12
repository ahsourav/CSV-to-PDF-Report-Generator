from __future__ import annotations

import json
from pathlib import Path
from typing import Mapping

import pandas as pd

from .DataEngine import DataEngine, DataEngineError


class ReportSelector:
    GRAPH_FILE = "TemperaturePressure.csv"
    ALARM_FILE = "Alarm.csv"
    AUDIT_FILE = "AuditTrail.csv"
    SELECTION_FILE = "ReportSelection.json"

    def __init__(self, data_engine: DataEngine) -> None:
        self.engine = data_engine

    def _selected_period(self) -> tuple[pd.Timestamp, pd.Timestamp]:
        summary_path = self.engine.temp_dir / "Summary.csv"
        if not summary_path.exists():
            raise DataEngineError("Select a batch before choosing report parts.")
        summary = pd.read_csv(summary_path)
        if summary.empty:
            raise DataEngineError("Temporary batch summary is empty.")
        start = pd.to_datetime(summary.iloc[0]["StartTime"], errors="raise")
        end = pd.to_datetime(summary.iloc[0]["EndTime"], errors="raise")
        return start, end

    @staticmethod
    def _filter_period(df: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
        if "Timestamp" not in df.columns:
            raise DataEngineError("The selected source file has no Timestamp column.")
        data = df.copy()
        parsed = pd.to_datetime(data["Timestamp"], errors="coerce")
        if parsed.isna().any():
            raise DataEngineError("A selected source file contains invalid timestamp values.")
        return data[(parsed >= start) & (parsed <= end)].copy()

    def _write_graph_data(self, selected: bool) -> None:
        destination = self.engine.temp_dir / self.GRAPH_FILE
        if not selected:
            destination.unlink(missing_ok=True)
            return

        cycle_path = self.engine.temp_dir / "CycleData.csv"
        if not cycle_path.exists():
            raise DataEngineError("CycleData.csv is missing from temporary storage.")
        cycle = pd.read_csv(cycle_path)
        columns = [
            "Timestamp", "Temperature", "Temperature2", "Temperature3",
            "Temperature4", "Pressure", "Pressure2", "PhaseName", "PhaseCode",
        ]
        missing = [column for column in columns if column not in cycle.columns]
        if missing:
            raise DataEngineError(
                "Cycle data is missing graph columns: " + ", ".join(missing)
            )
        cycle[columns].to_csv(destination, index=False)

    def _write_filtered_source(self, source: Path, destination_name: str, selected: bool) -> None:
        destination = self.engine.temp_dir / destination_name
        if not selected:
            destination.unlink(missing_ok=True)
            return
        start, end = self._selected_period()
        source_df = self.engine._read_csv(source)
        selected_df = self._filter_period(source_df, start, end)
        selected_df.to_csv(destination, index=False)

    def apply_selection(self, selection: Mapping[str, bool]) -> dict[str, bool]:
        normalized = {
            "summary": True,
            "cycle_data": True,
            "temperature_pressure_graph": bool(selection.get("temperature_pressure_graph", True)),
            "alarm_history": bool(selection.get("alarm_history", True)),
            "audit_trail": bool(selection.get("audit_trail", True)),
        }

        self._write_graph_data(normalized["temperature_pressure_graph"])
        self._write_filtered_source(
            self.engine.alarm_file, self.ALARM_FILE, normalized["alarm_history"]
        )
        self._write_filtered_source(
            self.engine.audit_file, self.AUDIT_FILE, normalized["audit_trail"]
        )

        (self.engine.temp_dir / self.SELECTION_FILE).write_text(
            json.dumps(normalized, indent=2), encoding="utf-8"
        )
        return normalized
