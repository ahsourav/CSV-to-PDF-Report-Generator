from __future__ import annotations

import json
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

from .app_paths import project_root


class DataEngineError(RuntimeError):
    """Raised when source data cannot be prepared for a selected batch."""


class DataEngine:
    REQUIRED_SUMMARY_COLUMNS = {
        "CycleNo", "BatchName", "BatchNo", "BatchType", "LoadName",
        "OperatorName", "SterTemp", "SterTime", "StartTime", "EndTime",
    }
    REQUIRED_CYCLE_COLUMNS = {
        "Timestamp", "Temperature", "Temperature2", "Temperature3",
        "Temperature4", "Pressure", "Pressure2", "PhaseName",
        "PhaseCode", "F0",
    }

    def __init__(self, root_dir: str | Path | None = None) -> None:
        self.root_dir = Path(root_dir) if root_dir is not None else project_root()
        self.data_dir = self.root_dir / "Data"
        self.temp_dir = self.root_dir / "Temp"
        self.summary_file = self.data_dir / "BatchSummary.csv"
        self.cycle_file = self.data_dir / "BatchData.csv"
        self.alarm_file = self.data_dir / "Alarm.csv"
        self.audit_file = self.data_dir / "AuditTrail.csv"
        self.temp_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _parse_datetime(value: Any) -> datetime:
        try:
            return pd.to_datetime(value, errors="raise").to_pydatetime()
        except Exception as exc:
            raise DataEngineError(f"Invalid date/time value: {value}") from exc

    def _read_csv(self, path: Path) -> pd.DataFrame:
        if not path.exists():
            raise DataEngineError(f"Required data file was not found:\n{path}")
        try:
            return pd.read_csv(path)
        except Exception as exc:
            raise DataEngineError(f"Unable to read CSV file:\n{path}\n\n{exc}") from exc

    @staticmethod
    def _require_columns(df: pd.DataFrame, required: set[str], file_name: str) -> None:
        missing = sorted(required.difference(df.columns))
        if missing:
            raise DataEngineError(
                f"{file_name} is missing required columns:\n" + ", ".join(missing)
            )

    def load_batch_names(self) -> list[str]:
        summary = self._read_csv(self.summary_file)
        self._require_columns(summary, self.REQUIRED_SUMMARY_COLUMNS, self.summary_file.name)
        names = [str(value).strip() for value in summary["BatchName"].dropna().tolist()]
        return sorted(dict.fromkeys(name for name in names if name))

    def get_batch_summary(self, batch_name: str) -> dict[str, Any]:
        summary = self._read_csv(self.summary_file)
        self._require_columns(summary, self.REQUIRED_SUMMARY_COLUMNS, self.summary_file.name)
        matches = summary[summary["BatchName"].astype(str) == str(batch_name)]
        if matches.empty:
            raise DataEngineError(f"Batch name was not found: {batch_name}")
        if len(matches) > 1:
            raise DataEngineError(
                f"More than one batch uses the name '{batch_name}'. "
                "Batch names must be unique in BatchSummary.csv."
            )
        record = matches.iloc[0].to_dict()
        record["StartTime"] = self._parse_datetime(record["StartTime"])
        record["EndTime"] = self._parse_datetime(record["EndTime"])
        if record["StartTime"] > record["EndTime"]:
            raise DataEngineError("Batch StartTime is later than EndTime.")
        return record

    def clear_temp(self) -> None:
        self.temp_dir.mkdir(parents=True, exist_ok=True)
        for item in self.temp_dir.iterdir():
            if item.name == ".gitkeep":
                continue
            if item.is_dir():
                shutil.rmtree(item)
            else:
                item.unlink()

    def prepare_batch(self, batch_name: str) -> dict[str, Any]:
        summary = self.get_batch_summary(batch_name)
        cycle = self._read_csv(self.cycle_file)
        self._require_columns(cycle, self.REQUIRED_CYCLE_COLUMNS, self.cycle_file.name)

        cycle = cycle.copy()
        cycle["_Timestamp"] = pd.to_datetime(cycle["Timestamp"], errors="coerce")
        invalid_rows = int(cycle["_Timestamp"].isna().sum())
        if invalid_rows:
            raise DataEngineError(
                f"{self.cycle_file.name} contains {invalid_rows} invalid timestamp row(s)."
            )

        start = pd.Timestamp(summary["StartTime"])
        end = pd.Timestamp(summary["EndTime"])
        selected_cycle = cycle[
            (cycle["_Timestamp"] >= start) & (cycle["_Timestamp"] <= end)
        ].drop(columns=["_Timestamp"])

        if selected_cycle.empty:
            raise DataEngineError(
                "No cycle data was found inside the selected batch period:\n"
                f"{start} to {end}"
            )

        self.clear_temp()
        pd.DataFrame([{
            **summary,
            "StartTime": summary["StartTime"].strftime("%Y-%m-%d %H:%M:%S"),
            "EndTime": summary["EndTime"].strftime("%Y-%m-%d %H:%M:%S"),
        }]).to_csv(self.temp_dir / "Summary.csv", index=False)
        selected_cycle.to_csv(self.temp_dir / "CycleData.csv", index=False)

        metadata = {
            "BatchName": str(summary["BatchName"]),
            "BatchNo": str(summary["BatchNo"]),
            "CycleNo": str(summary["CycleNo"]),
            "StartTime": summary["StartTime"].strftime("%Y-%m-%d %H:%M:%S"),
            "EndTime": summary["EndTime"].strftime("%Y-%m-%d %H:%M:%S"),
            "CycleRows": int(len(selected_cycle)),
        }
        (self.temp_dir / "SelectedBatch.json").write_text(
            json.dumps(metadata, indent=2), encoding="utf-8"
        )
        return metadata
