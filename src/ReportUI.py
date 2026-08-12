from __future__ import annotations

import os
import subprocess
import sys
import traceback
from pathlib import Path

import customtkinter as ctk
from PIL import Image
from tkinter import filedialog, messagebox

from .DataEngine import DataEngine, DataEngineError
from .ReportGenerator import ReportGenerationError, ReportGenerator, ReportRequest
from .ReportSelector import ReportSelector
from .app_paths import asset_path, project_root


# -----------------------------------------------------------------------------
# Visual system
# -----------------------------------------------------------------------------
ctk.set_appearance_mode("light")
ctk.set_default_color_theme("blue")

COLORS = {
    "navy": "#0B3B5A",
    "navy_hover": "#0A314A",
    "blue": "#116B92",
    "blue_hover": "#0D5B7D",
    "cyan": "#1FA6C8",
    "background": "#F3F6FA",
    "card": "#FFFFFF",
    "card_soft": "#F8FAFC",
    "border": "#DCE4EC",
    "text": "#172B3A",
    "muted": "#617386",
    "success": "#16856B",
    "success_bg": "#E7F7F2",
    "warning": "#B54708",
    "warning_bg": "#FFF4E5",
    "danger": "#B42318",
    "danger_bg": "#FDECEC",
    "disabled": "#A9B4BE",
}


class ReportGeneratorUI(ctk.CTk):
    """One-page professional UI for batch report generation."""

    def __init__(self) -> None:
        super().__init__()

        self.title("Autoclave Report Generator")
        self.geometry("1100x750")
        self.minsize(1000, 700)
        self.configure(fg_color=COLORS["background"])
        self._center_window(1100, 750)

        self.root_dir = project_root()
        self.engine = DataEngine(self.root_dir)
        self.selector = ReportSelector(self.engine)
        self.generator = ReportGenerator(self.root_dir)
        self.selected_batch: dict[str, object] | None = None

        icon_path = asset_path("app_icon.ico")
        if icon_path.exists() and sys.platform.startswith("win"):
            try:
                self.iconbitmap(str(icon_path))
            except Exception:
                pass

        self.batch_var = ctk.StringVar(value="Select a completed batch")
        self.file_name_var = ctk.StringVar()
        self.directory_var = ctk.StringVar(value=str(self.root_dir / "GeneratedReports"))
        self.status_var = ctk.StringVar(value="Select a batch to prepare the report data.")
        self.output_hint_var = ctk.StringVar(value="The PDF will be saved in the selected directory.")

        self.graph_var = ctk.BooleanVar(value=True)
        self.alarm_var = ctk.BooleanVar(value=True)
        self.audit_var = ctk.BooleanVar(value=True)

        self.batch_no_var = ctk.StringVar(value="—")
        self.cycle_no_var = ctk.StringVar(value="—")
        self.start_var = ctk.StringVar(value="—")
        self.end_var = ctk.StringVar(value="—")

        self._build_ui()
        self._load_batches()
        self.file_name_var.trace_add("write", self._output_fields_changed)
        self.directory_var.trace_add("write", self._output_fields_changed)
        self._update_generate_state()

    # ------------------------------------------------------------------ helpers
    def _center_window(self, width: int, height: int) -> None:
        self.update_idletasks()
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        x = max((sw - width) // 2, 0)
        y = max((sh - height) // 2, 0)
        self.geometry(f"{width}x{height}+{x}+{y}")

    def _font(self, size: int, weight: str = "normal") -> ctk.CTkFont:
        return ctk.CTkFont(family="Segoe UI", size=size, weight=weight)

    def _card(self, parent, **grid_options) -> ctk.CTkFrame:
        frame = ctk.CTkFrame(
            parent,
            fg_color=COLORS["card"],
            corner_radius=12,
            border_width=1,
            border_color=COLORS["border"],
        )
        frame.grid(**grid_options)
        return frame

    def _section_title(self, parent, number: str, title: str, description: str) -> None:
        title_row = ctk.CTkFrame(parent, fg_color="transparent")
        title_row.grid(row=0, column=0, columnspan=12, sticky="ew", padx=20, pady=(15, 9))
        title_row.grid_columnconfigure(1, weight=1)

        badge = ctk.CTkLabel(
            title_row,
            text=number,
            width=28,
            height=28,
            corner_radius=14,
            fg_color="#E6F3F8",
            text_color=COLORS["blue"],
            font=self._font(12, "bold"),
        )
        badge.grid(row=0, column=0, rowspan=2, sticky="w", padx=(0, 10))

        ctk.CTkLabel(
            title_row,
            text=title,
            text_color=COLORS["text"],
            font=self._font(15, "bold"),
            anchor="w",
        ).grid(row=0, column=1, sticky="w")
        ctk.CTkLabel(
            title_row,
            text=description,
            text_color=COLORS["muted"],
            font=self._font(10),
            anchor="w",
        ).grid(row=1, column=1, sticky="w", pady=(1, 0))

    # -------------------------------------------------------------------- layout
    def _build_ui(self) -> None:
        """
        Keep the branded header and action bar fixed while allowing all
        report configuration cards to scroll vertically in the middle area.
        """
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        self._build_header()

        # Scrollable middle content. CustomTkinter supplies the right-side
        # scrollbar and mouse-wheel scrolling automatically.
        body = ctk.CTkScrollableFrame(
            self,
            fg_color="transparent",
            corner_radius=0,
            scrollbar_fg_color=COLORS["background"],
            scrollbar_button_color="#AFC0CD",
            scrollbar_button_hover_color=COLORS["blue"],
        )
        body.grid(
            row=1,
            column=0,
            sticky="nsew",
            padx=(24, 12),
            pady=(18, 8),
        )
        body.grid_columnconfigure(0, weight=1)
        self.scrollable_body = body

        self._build_batch_card(body)
        self._build_sections_card(body)
        self._build_output_card(body)

        # Fixed footer: status remains visible and Generate Report stays at
        # the bottom-right even while the form is being scrolled.
        footer = ctk.CTkFrame(
            self,
            fg_color=COLORS["background"],
            corner_radius=0,
        )
        footer.grid(row=2, column=0, sticky="ew", padx=24, pady=(0, 14))
        footer.grid_columnconfigure(0, weight=1)
        self._build_action_bar(footer)

    def _build_header(self) -> None:
        header = ctk.CTkFrame(self, fg_color=COLORS["navy"], corner_radius=0, height=92)
        header.grid(row=0, column=0, sticky="ew")
        header.grid_propagate(False)
        header.grid_columnconfigure(1, weight=1)

        logo_path = asset_path("app_logo.png")
        if logo_path.exists():
            self.logo_image = ctk.CTkImage(Image.open(logo_path), size=(52, 52))
            logo = ctk.CTkLabel(header, text="", image=self.logo_image)
        else:
            logo = ctk.CTkLabel(
                header, text="AR", width=52, height=52, corner_radius=14,
                fg_color=COLORS["cyan"], text_color="white", font=self._font(18, "bold"),
            )
        logo.grid(row=0, column=0, rowspan=2, padx=(24, 14), pady=20)

        ctk.CTkLabel(
            header,
            text="Autoclave Report Generator",
            text_color="white",
            font=self._font(24, "bold"),
            anchor="w",
        ).grid(row=0, column=1, sticky="sw", pady=(19, 0))
        ctk.CTkLabel(
            header,
            text="Validated batch reporting from time-series, alarm and audit data",
            text_color="#C7DDE8",
            font=self._font(11),
            anchor="w",
        ).grid(row=1, column=1, sticky="nw", pady=(3, 18))

        ctk.CTkLabel(
            header,
            text="CSV DATA ENGINE  •  PDF OUTPUT",
            fg_color="#174F6B",
            text_color="#DDF3FA",
            corner_radius=13,
            height=28,
            font=self._font(9, "bold"),
        ).grid(row=0, column=2, rowspan=2, padx=(14, 24), pady=31, sticky="e")

    def _build_batch_card(self, parent) -> None:
        card = self._card(parent, row=0, column=0, sticky="ew", pady=(0, 12))
        card.grid_columnconfigure(0, weight=1)
        self._section_title(card, "1", "Batch Selection", "Choose a completed batch and load its validated cycle period.")

        controls = ctk.CTkFrame(card, fg_color="transparent")
        controls.grid(row=1, column=0, sticky="ew", padx=20)
        controls.grid_columnconfigure(0, weight=1)

        self.batch_combo = ctk.CTkComboBox(
            controls,
            variable=self.batch_var,
            values=[],
            height=38,
            corner_radius=8,
            border_width=1,
            border_color="#C7D3DE",
            button_color=COLORS["blue"],
            button_hover_color=COLORS["blue_hover"],
            dropdown_fg_color="white",
            dropdown_hover_color="#EAF4F8",
            dropdown_text_color=COLORS["text"],
            fg_color="white",
            text_color=COLORS["text"],
            font=self._font(11),
            dropdown_font=self._font(11),
            state="readonly",
        )
        self.batch_combo.grid(row=0, column=0, sticky="ew", padx=(0, 10))

        ctk.CTkButton(
            controls,
            text="Select Batch",
            width=138,
            height=38,
            corner_radius=8,
            fg_color=COLORS["blue"],
            hover_color=COLORS["blue_hover"],
            font=self._font(11, "bold"),
            command=self._select_batch,
        ).grid(row=0, column=1)

        info = ctk.CTkFrame(card, fg_color=COLORS["card_soft"], corner_radius=8)
        info.grid(row=2, column=0, sticky="ew", padx=20, pady=(11, 15))
        for col in range(4):
            info.grid_columnconfigure(col, weight=1, uniform="batchinfo")

        self._metric(info, 0, "BATCH NO.", self.batch_no_var)
        self._metric(info, 1, "CYCLE NO.", self.cycle_no_var)
        self._metric(info, 2, "START TIME", self.start_var)
        self._metric(info, 3, "END TIME", self.end_var)

    def _metric(self, parent, column: int, title: str, value_var: ctk.StringVar) -> None:
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.grid(row=0, column=column, sticky="ew", padx=13, pady=9)
        if column > 0:
            ctk.CTkFrame(parent, width=1, fg_color="#DCE4EC").grid(
                row=0, column=column, sticky="nsw", pady=8
            )
        ctk.CTkLabel(
            frame, text=title, text_color=COLORS["muted"], font=self._font(8, "bold"), anchor="w"
        ).pack(anchor="w")
        ctk.CTkLabel(
            frame, textvariable=value_var, text_color=COLORS["text"], font=self._font(10, "bold"), anchor="w"
        ).pack(anchor="w", pady=(2, 0))

    def _build_sections_card(self, parent) -> None:
        card = self._card(parent, row=1, column=0, sticky="ew", pady=(0, 12))
        card.grid_columnconfigure(0, weight=1, uniform="sectioncol")
        card.grid_columnconfigure(1, weight=1, uniform="sectioncol")
        self._section_title(card, "2", "Report Content", "Required sections are locked. Optional sections can be included or removed.")

        self._section_option(
            card, 1, 0, "Summary", "Batch identity, cycle period and sterilization metrics",
            required=True,
        )
        self._section_option(
            card, 1, 1, "Cycle Data", "Timestamped process records for the selected batch",
            required=True,
        )
        self._section_option(
            card, 2, 0, "Temperature and Pressure Graph", "Four temperature and two pressure channels",
            variable=self.graph_var,
        )
        self._section_option(
            card, 2, 1, "Alarm History", "Alarm events within the selected cycle period",
            variable=self.alarm_var,
        )
        self._section_option(
            card, 3, 0, "Audit Trail", "Operator and system actions within the cycle period",
            variable=self.audit_var,
            columnspan=2,
        )

    def _section_option(
        self,
        parent,
        row: int,
        column: int,
        title: str,
        description: str,
        variable: ctk.BooleanVar | None = None,
        required: bool = False,
        columnspan: int = 1,
    ) -> None:
        panel = ctk.CTkFrame(
            parent,
            fg_color="#F9FBFC" if not required else "#F4F7F9",
            corner_radius=9,
            border_width=1,
            border_color="#E2E8EF",
        )
        left_pad = (20, 7) if column == 0 else (7, 20)
        if columnspan == 2:
            left_pad = (20, 20)
        panel.grid(
            row=row, column=column, columnspan=columnspan, sticky="ew",
            padx=left_pad, pady=(0, 8),
        )
        panel.grid_columnconfigure(1, weight=1)

        var = variable or ctk.BooleanVar(value=True)
        checkbox = ctk.CTkCheckBox(
            panel,
            text="",
            variable=var,
            width=22,
            checkbox_width=20,
            checkbox_height=20,
            corner_radius=5,
            border_width=2,
            fg_color=COLORS["blue"],
            hover_color=COLORS["blue_hover"],
            border_color="#8CA0AF",
            command=self._selection_changed,
        )
        checkbox.grid(row=0, column=0, rowspan=2, padx=(12, 8), pady=11)
        checkbox.select()
        if required:
            checkbox.configure(state="disabled", fg_color="#78909C", border_color="#78909C")

        ctk.CTkLabel(
            panel,
            text=title,
            text_color=COLORS["text"],
            font=self._font(11, "bold"),
            anchor="w",
        ).grid(row=0, column=1, sticky="sw", pady=(8, 0))
        ctk.CTkLabel(
            panel,
            text=description,
            text_color=COLORS["muted"],
            font=self._font(9),
            anchor="w",
        ).grid(row=1, column=1, sticky="nw", pady=(1, 8))

        if required:
            ctk.CTkLabel(
                panel,
                text="REQUIRED",
                fg_color="#E4EAEE",
                text_color="#607480",
                corner_radius=9,
                height=20,
                font=self._font(8, "bold"),
            ).grid(row=0, column=2, rowspan=2, padx=12, pady=14)

    def _build_output_card(self, parent) -> None:
        card = self._card(parent, row=2, column=0, sticky="ew", pady=(0, 12))
        card.grid_columnconfigure(0, weight=1)
        self._section_title(card, "3", "Output Settings", "Confirm the PDF filename and destination before generation.")

        fields = ctk.CTkFrame(card, fg_color="transparent")
        fields.grid(row=1, column=0, sticky="ew", padx=20, pady=(0, 8))
        fields.grid_columnconfigure(0, weight=1)
        fields.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(fields, text="Suggested File Name", text_color=COLORS["text"], font=self._font(9, "bold")).grid(
            row=0, column=0, sticky="w", padx=(0, 8)
        )
        ctk.CTkLabel(fields, text="Save Directory", text_color=COLORS["text"], font=self._font(9, "bold")).grid(
            row=0, column=1, sticky="w", padx=(8, 0)
        )

        self.file_entry = ctk.CTkEntry(
            fields,
            textvariable=self.file_name_var,
            height=37,
            corner_radius=8,
            border_width=1,
            border_color="#C7D3DE",
            fg_color="white",
            text_color=COLORS["text"],
            font=self._font(10),
            placeholder_text="Select a batch to generate a suggested filename",
        )
        self.file_entry.grid(row=1, column=0, sticky="ew", padx=(0, 8), pady=(5, 0))

        directory_row = ctk.CTkFrame(fields, fg_color="transparent")
        directory_row.grid(row=1, column=1, sticky="ew", padx=(8, 0), pady=(5, 0))
        directory_row.grid_columnconfigure(0, weight=1)
        ctk.CTkEntry(
            directory_row,
            textvariable=self.directory_var,
            height=37,
            corner_radius=8,
            border_width=1,
            border_color="#C7D3DE",
            fg_color="white",
            text_color=COLORS["text"],
            font=self._font(10),
        ).grid(row=0, column=0, sticky="ew", padx=(0, 7))
        ctk.CTkButton(
            directory_row,
            text="Browse",
            width=88,
            height=37,
            corner_radius=8,
            fg_color="#E7EEF3",
            hover_color="#D9E5EC",
            text_color=COLORS["navy"],
            font=self._font(10, "bold"),
            command=self._browse_directory,
        ).grid(row=0, column=1)

        self.output_hint = ctk.CTkLabel(
            card,
            textvariable=self.output_hint_var,
            text_color=COLORS["muted"],
            font=self._font(9),
            anchor="w",
        )
        self.output_hint.grid(row=2, column=0, sticky="ew", padx=20, pady=(0, 12))

    def _build_action_bar(self, parent) -> None:
        bar = ctk.CTkFrame(parent, fg_color="transparent")
        bar.grid(row=0, column=0, sticky="ew")
        bar.grid_columnconfigure(0, weight=1)

        self.status_box = ctk.CTkFrame(bar, fg_color="#E9F2F6", corner_radius=9)
        self.status_box.grid(row=0, column=0, sticky="ew", padx=(0, 14), pady=(2, 0))
        self.status_dot = ctk.CTkLabel(
            self.status_box, text="●", width=24, text_color=COLORS["blue"], font=self._font(10)
        )
        self.status_dot.pack(side="left", padx=(10, 0), pady=9)
        ctk.CTkLabel(
            self.status_box,
            textvariable=self.status_var,
            text_color=COLORS["navy"],
            font=self._font(9),
            anchor="w",
        ).pack(side="left", fill="x", expand=True, padx=(2, 10), pady=9)

        self.generate_button = ctk.CTkButton(
            bar,
            text="Generate Report",
            width=178,
            height=44,
            corner_radius=9,
            fg_color=COLORS["blue"],
            hover_color=COLORS["blue_hover"],
            font=self._font(12, "bold"),
            command=self._prepare_generation,
        )
        self.generate_button.grid(row=0, column=1, sticky="e")

    # ------------------------------------------------------------------ actions
    def _load_batches(self) -> None:
        try:
            batches = self.engine.load_batch_names()
        except Exception as exc:
            self.batch_combo.configure(values=[])
            messagebox.showerror("Unable to Load Batches", str(exc), parent=self)
            return

        self.batch_combo.configure(values=batches)
        if batches:
            self.batch_var.set("Select a completed batch")

    def _current_selection(self) -> dict[str, bool]:
        return {
            "summary": True,
            "cycle_data": True,
            "temperature_pressure_graph": self.graph_var.get(),
            "alarm_history": self.alarm_var.get(),
            "audit_trail": self.audit_var.get(),
        }

    def _select_batch(self) -> None:
        batch_name = self.batch_var.get().strip()
        if not batch_name or batch_name == "Select a completed batch":
            messagebox.showwarning("Batch Required", "Select a batch name from the dropdown.", parent=self)
            return

        self.status_var.set("Preparing the selected batch and validating its cycle data...")
        self.update_idletasks()
        try:
            metadata = self.engine.prepare_batch(batch_name)
            self.selector.apply_selection(self._current_selection())
        except Exception as exc:
            self.selected_batch = None
            self._set_status("Batch preparation failed.", "error")
            messagebox.showerror("Batch Selection Failed", str(exc), parent=self)
            self._update_generate_state()
            return

        self.selected_batch = metadata
        self.batch_no_var.set(str(metadata["BatchNo"]))
        self.cycle_no_var.set(str(metadata["CycleNo"]))
        self.start_var.set(str(metadata["StartTime"]))
        self.end_var.set(str(metadata["EndTime"]))
        self.file_name_var.set(self.generator.suggested_file_name(str(metadata["BatchNo"])))
        self._set_status(
            f"Batch ready — {metadata['CycleRows']} cycle records copied to temporary storage.",
            "success",
        )
        self._update_generate_state()

    def _selection_changed(self) -> None:
        if not self.selected_batch:
            return
        try:
            selection = self.selector.apply_selection(self._current_selection())
        except Exception as exc:
            self._set_status("Unable to update report content selection.", "error")
            messagebox.showerror("Report Selection Failed", str(exc), parent=self)
            return

        enabled = [
            label for label, active in [
                ("Graph", selection["temperature_pressure_graph"]),
                ("Alarm History", selection["alarm_history"]),
                ("Audit Trail", selection["audit_trail"]),
            ] if active
        ]
        self._set_status("Optional content: " + (", ".join(enabled) if enabled else "None"), "info")

    def _browse_directory(self) -> None:
        initial = self.directory_var.get().strip() or str(self.root_dir)
        selected = filedialog.askdirectory(parent=self, initialdir=initial, title="Select Report Save Directory")
        if selected:
            self.directory_var.set(selected)

    def _output_fields_changed(self, *_args) -> None:
        file_name = self.file_name_var.get().strip()
        directory = self.directory_var.get().strip()
        if file_name and directory:
            output = Path(directory) / file_name
            if output.exists():
                self.output_hint_var.set("A file with this name already exists. Change the name or directory before generation.")
                self.output_hint.configure(text_color=COLORS["danger"])
            else:
                self.output_hint_var.set(f"Output: {output}")
                self.output_hint.configure(text_color=COLORS["muted"])
        else:
            self.output_hint_var.set("The PDF will be saved in the selected directory.")
            self.output_hint.configure(text_color=COLORS["muted"])
        self._update_generate_state()

    def _update_generate_state(self) -> None:
        ready = bool(
            self.selected_batch
            and self.file_name_var.get().strip()
            and self.directory_var.get().strip()
        )
        self.generate_button.configure(state="normal" if ready else "disabled")

    def _set_status(self, text: str, kind: str = "info") -> None:
        styles = {
            "info": ("#E9F2F6", COLORS["blue"], COLORS["navy"]),
            "success": (COLORS["success_bg"], COLORS["success"], "#12604E"),
            "error": (COLORS["danger_bg"], COLORS["danger"], "#8F1D16"),
            "warning": (COLORS["warning_bg"], COLORS["warning"], "#7A3500"),
        }
        bg, dot, text_color = styles.get(kind, styles["info"])
        self.status_box.configure(fg_color=bg)
        self.status_dot.configure(text_color=dot)
        self.status_var.set(text)
        # locate the text label that is the second child
        for child in self.status_box.winfo_children():
            if child is not self.status_dot and isinstance(child, ctk.CTkLabel):
                child.configure(text_color=text_color)

    def _build_request(self) -> ReportRequest:
        return ReportRequest(
            file_name=self.file_name_var.get().strip(),
            save_directory=Path(self.directory_var.get().strip()),
            include_graph=self.graph_var.get(),
            include_alarm_history=self.alarm_var.get(),
            include_audit_trail=self.audit_var.get(),
        )

    def _prepare_generation(self) -> None:
        if not self.selected_batch:
            messagebox.showwarning(
                "Batch Required",
                "Select a batch and click Select Batch before generating the report.",
                parent=self,
            )
            return

        try:
            self.selector.apply_selection(self._current_selection())
            request = self._build_request()
            errors = self.generator.validate(request)
            if errors:
                self._set_status("Report validation failed. Review the required fields.", "error")
                messagebox.showerror("Validation Failed", "\n\n".join(errors), parent=self)
                return
            details = self.generator.confirmation_details(request)
        except Exception as exc:
            self._set_status("Report validation failed.", "error")
            messagebox.showerror("Validation Failed", str(exc), parent=self)
            return

        self._show_confirmation(request, details)

    # --------------------------------------------------------------- confirmation
    def _show_confirmation(self, request: ReportRequest, details: dict[str, object]) -> None:
        dialog = ctk.CTkToplevel(self)
        dialog.title("Confirm Report Generation")
        dialog.geometry("690x560")
        dialog.resizable(False, False)
        dialog.configure(fg_color=COLORS["background"])
        dialog.transient(self)
        dialog.grab_set()
        dialog.focus_force()

        if sys.platform.startswith("win"):
            icon_path = asset_path("app_icon.ico")
            if icon_path.exists():
                try:
                    dialog.after(200, lambda: dialog.iconbitmap(str(icon_path)))
                except Exception:
                    pass

        shell = ctk.CTkFrame(dialog, fg_color=COLORS["card"], corner_radius=12, border_width=1, border_color=COLORS["border"])
        shell.pack(fill="both", expand=True, padx=20, pady=20)
        shell.grid_columnconfigure(0, weight=1)
        shell.grid_rowconfigure(3, weight=1)

        ctk.CTkLabel(
            shell, text="Confirm Report Generation", text_color=COLORS["text"], font=self._font(20, "bold"), anchor="w"
        ).grid(row=0, column=0, sticky="ew", padx=22, pady=(20, 2))
        ctk.CTkLabel(
            shell,
            text="Review the selected batch, report sections and output location.",
            text_color=COLORS["muted"], font=self._font(10), anchor="w",
        ).grid(row=1, column=0, sticky="ew", padx=22, pady=(0, 15))

        batch_info = ctk.CTkFrame(shell, fg_color=COLORS["card_soft"], corner_radius=8)
        batch_info.grid(row=2, column=0, sticky="ew", padx=22)
        batch_info.grid_columnconfigure(0, weight=1)
        batch_info.grid_columnconfigure(1, weight=1)
        self._dialog_value(batch_info, 0, 0, "BATCH", f"{details['BatchName']}  •  {details['BatchNo']}")
        self._dialog_value(batch_info, 0, 1, "CYCLE PERIOD", f"{details['StartTime']}\nto {details['EndTime']}")

        detail_box = ctk.CTkFrame(shell, fg_color="transparent")
        detail_box.grid(row=3, column=0, sticky="nsew", padx=22, pady=15)
        detail_box.grid_columnconfigure(0, weight=1)

        sections = "  •  " + "\n  •  ".join(str(s) for s in details["Sections"])
        ctk.CTkLabel(
            detail_box, text="REPORT CONTENT", text_color=COLORS["muted"], font=self._font(8, "bold"), anchor="w"
        ).grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(
            detail_box, text=sections, text_color=COLORS["text"], font=self._font(10), justify="left", anchor="w"
        ).grid(row=1, column=0, sticky="w", pady=(3, 12))

        ctk.CTkLabel(
            detail_box, text="OUTPUT FILE", text_color=COLORS["muted"], font=self._font(8, "bold"), anchor="w"
        ).grid(row=2, column=0, sticky="w")
        ctk.CTkLabel(
            detail_box,
            text=str(details["OutputPath"]),
            text_color=COLORS["text"],
            font=self._font(10),
            justify="left",
            anchor="w",
            wraplength=610,
        ).grid(row=3, column=0, sticky="w", pady=(3, 10))

        exists = bool(details["Exists"])
        if exists:
            warning = ctk.CTkFrame(detail_box, fg_color=COLORS["danger_bg"], corner_radius=8)
            warning.grid(row=4, column=0, sticky="ew", pady=(2, 0))
            ctk.CTkLabel(
                warning,
                text="A PDF with the same filename already exists. Overwriting is disabled. Close this window and change the filename or directory.",
                text_color=COLORS["danger"],
                font=self._font(9, "bold"),
                justify="left",
                wraplength=580,
            ).pack(anchor="w", padx=12, pady=10)

        buttons = ctk.CTkFrame(shell, fg_color="transparent")
        buttons.grid(row=4, column=0, sticky="ew", padx=22, pady=(0, 20))
        buttons.grid_columnconfigure(0, weight=1)

        ctk.CTkButton(
            buttons,
            text="Cancel",
            width=112,
            height=38,
            corner_radius=8,
            fg_color="#E7EEF3",
            hover_color="#D9E5EC",
            text_color=COLORS["navy"],
            font=self._font(10, "bold"),
            command=dialog.destroy,
        ).grid(row=0, column=1, sticky="e")

        # Requirement: when the file already exists, only Cancel is available.
        if not exists:
            ctk.CTkButton(
                buttons,
                text="Confirm and Generate",
                width=180,
                height=38,
                corner_radius=8,
                fg_color=COLORS["blue"],
                hover_color=COLORS["blue_hover"],
                font=self._font(10, "bold"),
                command=lambda: self._confirm_generation(dialog, request),
            ).grid(row=0, column=2, sticky="e", padx=(10, 0))

        dialog.update_idletasks()
        x = self.winfo_rootx() + (self.winfo_width() - dialog.winfo_width()) // 2
        y = self.winfo_rooty() + (self.winfo_height() - dialog.winfo_height()) // 2
        dialog.geometry(f"+{max(x, 0)}+{max(y, 0)}")

    def _dialog_value(self, parent, row: int, column: int, label: str, value: str) -> None:
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.grid(row=row, column=column, sticky="nsew", padx=14, pady=12)
        ctk.CTkLabel(frame, text=label, text_color=COLORS["muted"], font=self._font(8, "bold"), anchor="w").pack(anchor="w")
        ctk.CTkLabel(frame, text=value, text_color=COLORS["text"], font=self._font(10, "bold"), anchor="w", justify="left").pack(anchor="w", pady=(3,0))

    def _confirm_generation(self, dialog: ctk.CTkToplevel, request: ReportRequest) -> None:
        dialog.destroy()
        self.generate_button.configure(state="disabled", text="Generating...")
        self._set_status("Generating the validated PDF report...", "info")
        self.update_idletasks()

        try:
            output = self.generator.generate_report(request)
        except FileExistsError as exc:
            self._set_status("Report was not generated because the output file already exists.", "warning")
            messagebox.showerror("File Already Exists", str(exc), parent=self)
        except (ReportGenerationError, DataEngineError) as exc:
            self._set_status("Report generation failed.", "error")
            messagebox.showerror("Report Generation Failed", str(exc), parent=self)
        except Exception as exc:
            error_log = self.root_dir / "ReportGenerator_Error.log"
            error_log.write_text(traceback.format_exc(), encoding="utf-8")
            self._set_status("An unexpected error occurred. Technical details were logged.", "error")
            messagebox.showerror(
                "Unexpected Error",
                f"{exc}\n\nTechnical details were saved to:\n{error_log}",
                parent=self,
            )
        else:
            self._set_status(f"Report generated successfully: {output.name}", "success")
            messagebox.showinfo("Report Generated", f"Report created successfully:\n\n{output}", parent=self)
        finally:
            self.generate_button.configure(text="Generate Report")
            self._update_generate_state()


def main() -> None:
    try:
        app = ReportGeneratorUI()
        app.mainloop()
    except Exception:
        root_dir = project_root()
        log_file = root_dir / "ReportGenerator_Error.log"
        log_file.write_text(traceback.format_exc(), encoding="utf-8")
        try:
            from tkinter import Tk
            root = Tk()
            root.withdraw()
            messagebox.showerror("Application Error", f"The application could not start.\n\nSee:\n{log_file}")
            root.destroy()
        except Exception:
            pass
        sys.exit(1)


if __name__ == "__main__":
    main()
