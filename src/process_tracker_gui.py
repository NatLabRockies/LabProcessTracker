import tkinter as tk
from tkinter import scrolledtext, messagebox
import datetime
import os
import tracker_utils as tu
from gui_components import (
    TrayPositionDialog, TraySelectDialog, CheckoutDialog, GenerationDialog,
    BG_COLOR_CHECKOUT, BG_COLOR_GENERATION,
)

OUTPUTS_FOLDER = tu.get_default_output_dir()

# Font size constants
FONT_SIZE_LARGE = 26
FONT_SIZE_MEDIUM = 22

# Sample block: (text template using {info}, font size)
_SAMPLE_BLOCK = {
    "SAMPLE": ("Sample\n{info}", FONT_SIZE_MEDIUM),
    "BATCH": ("Batch\n{info}", FONT_SIZE_MEDIUM),
    "ERROR": ("ERROR\n{info}", FONT_SIZE_MEDIUM),
    "ALERT": ("{info}", FONT_SIZE_LARGE),
    "UNDO": ("Last scan undone", FONT_SIZE_LARGE),
    "RESET": ("No sample", FONT_SIZE_LARGE),
}

MODE_PROCESS = "process"
MODE_GENERATION = "generation"
MODE_CHECKOUT = "checkout"

# Modes where scanning one sample opens a dialog logging a range of samples.
# "noun" is used in messages, "describe" summarises a record's details.
_RANGE_MODES = {
    MODE_GENERATION: {
        "menu_label": "Substrate generation",
        "noun": "generation",
        "color": BG_COLOR_GENERATION,
        "dialog": GenerationDialog,
        "save": tu.save_generation_to_csv,
        "describe": lambda r: f"{r['Pattern']} | TCO: '{r['TCO']}'",
    },
    MODE_CHECKOUT: {
        "menu_label": "Checkout",
        "noun": "checkout",
        "color": BG_COLOR_CHECKOUT,
        "dialog": CheckoutDialog,
        "save": tu.save_checkout_to_csv,
        "describe": lambda r: f"Assigned to: '{r['AssignedTo']}'",
    },
}


# --- GUI Class ---
class ProcessTrackerGUI(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Lab Process Tracker GUI")
        self.geometry("700x650")
        self.configure(bg="#f0f0f0")
        self.current_process = None
        self.tool_process = None
        self.log_file = None
        self.username = None
        self.log_records = []

        # Tray mode state - updated for multi-tray support
        self.tray_mode = False
        self.current_tray_id = None  # Currently active tray
        self.tray_positions = []  # Positions for current tray
        # Dict of {tray_id: [{"position": pos, "sample_id": id}, ...]}
        self.tray_samples = {}
        self.tray_position_index = 0  # Index for current tray
        self.tray_dialog = None
        # Multi-tray session state
        self.all_trays_in_session = []  # List of completed tray IDs
        self.trays_with_process = set()  # Trays already logged with a process
        self.session_id = None  # Session ID for batch operations

        # Generation/checkout state: one list of unsaved records per range mode
        self.mode = MODE_PROCESS
        self.range_records = {mode: [] for mode in _RANGE_MODES}

        self.create_widgets()

        self.protocol("WM_DELETE_WINDOW", self.exit_app)

    def create_widgets(self):
        self._create_menu()

        # Main container with margins
        main_container = tk.Frame(self, bg="#f0f0f0")
        main_container.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)

        # NLR Username Entry
        username_frame = tk.Frame(main_container, bg="#f0f0f0")
        username_frame.pack(pady=(10, 0))

        tk.Label(
            username_frame, text="NLR Username:", bg="#f0f0f0"
        ).pack(side=tk.LEFT, padx=(0, 5))
        self.user_entry = tk.Entry(username_frame, width=25)
        self.user_entry.pack(side=tk.LEFT, padx=(0, 5))
        self.user_entry.focus_set()
        self.user_entry.bind("<Return>", lambda e: self.set_user())

        self.set_user_btn = tk.Button(
            username_frame, text="Set", command=self.set_user
        )
        self.set_user_btn.pack(side=tk.LEFT, padx=(0, 5))

        self.reset_user_btn = tk.Button(
            username_frame,
            text="Reset",
            command=self.reset_user,
            state="disabled"
        )
        self.reset_user_btn.pack(side=tk.LEFT)

        # Process Status Block
        self.process_frame = tk.Frame(main_container, height=150, bg="grey")
        self.process_frame.pack(pady=(10, 0), fill=tk.BOTH, expand=True)
        self.process_label = tk.Label(
            self.process_frame,
            text="No process",
            font=("Arial", FONT_SIZE_LARGE, "bold"),
            bg="grey",
            fg="white",
            wraplength=380,
        )
        self.process_label.place(relx=0.5, rely=0.5, anchor=tk.CENTER)

        # Sample Status Block
        self.sample_frame = tk.Frame(main_container, height=150, bg="#95a5a6")
        self.sample_frame.pack(pady=(5, 10), fill=tk.BOTH, expand=True)

        # Label "No sample" or "SAMPLE\n{ID}"
        self.sample_label = tk.Label(
            self.sample_frame,
            text="No sample",
            font=("Arial", FONT_SIZE_LARGE, "bold"),
            bg="#95a5a6",
            fg="white",
            wraplength=380,
            justify=tk.CENTER,
        )
        self.sample_label.place(relx=0.5, rely=0.5, anchor=tk.CENTER)

        # QR Input
        tk.Label(main_container, text="Scan QR Code:", bg="#f0f0f0").pack()
        self.qr_entry = tk.Entry(main_container, width=50)
        self.qr_entry.pack(pady=5)
        self.qr_entry.bind("<Return>", lambda e: self.handle_scan())

        # Command Buttons
        btn_frame = tk.Frame(main_container, bg="#f0f0f0")
        btn_frame.pack(pady=10)
        self.save_btn = tk.Button(
            btn_frame, text="SAVE", width=10, command=self.save_log
        )
        self.save_btn.grid(row=0, column=0, padx=5)
        self.undo_btn = tk.Button(
            btn_frame, text="UNDO", width=10, command=self.undo_last_scan
        )
        self.undo_btn.grid(row=0, column=1, padx=5)
        self.exit_btn = tk.Button(
            btn_frame, text="EXIT", width=10, command=self.exit_app
        )
        self.exit_btn.grid(row=0, column=2, padx=5)

        # Terminal Output
        tk.Label(main_container, text="Activity Log:", bg="#f0f0f0").pack()
        self.terminal = scrolledtext.ScrolledText(
            main_container,
            width=80,
            height=5,
            state="disabled",
            font=("Consolas", 9),
            takefocus=0
        )
        self.terminal.pack(pady=5, fill=tk.BOTH, expand=True)
        # Block focus/selection in the activity log
        self.terminal.bind(
            "<1>", lambda e: (self.qr_entry.focus_set(), "break")
        )
        self.terminal.bind("<FocusIn>", lambda e: self.qr_entry.focus_set())

        # Info
        self.log_file_label = tk.Label(
            main_container,
            text="Scan a PROCESS QR code to set the tool and begin logging.",
            bg="#f0f0f0",
            fg="gray",
            font=("Arial", 8),
        )
        self.log_file_label.pack(pady=(5, 0))

    def set_user(self):
        name = self.user_entry.get().strip()
        is_valid, error_msg = tu.validate_username(name)
        if not is_valid:
            self.print_terminal(f"[ERROR] {error_msg}")
            return
        self.username = name
        greeting = (
            f"Hello, {self.username}. Have fun scanning... "
            "ps I hope your processes have a UWL file"
        )
        self.print_terminal(greeting)
        self.user_entry.config(state="disabled")
        self.set_user_btn.config(state="disabled")
        self.reset_user_btn.config(state="normal")
        self.qr_entry.focus_set()

    def reset_user(self):
        """Reset the NLR username, allowing a new user to take over."""
        if not self.username:
            self.print_terminal("[INFO] No NLR username is currently set.")
            return

        old_user = self.username
        self.username = None
        self.user_entry.delete(0, tk.END)
        self.user_entry.config(state="normal")
        self.set_user_btn.config(state="normal")
        self.reset_user_btn.config(state="disabled")
        self.print_terminal(f"[RESET] NLR username '{old_user}' has been reset.")
        self.print_terminal("Please enter a new NLR username to continue.")
        self.user_entry.focus_set()

    # --- Mode Menu ---
    def _create_menu(self):
        """Create the Mode menu for switching modes and starting trays."""
        menubar = tk.Menu(self)
        mode_menu = tk.Menu(menubar, tearoff=0)
        self.mode_var = tk.StringVar(value=self.mode)
        mode_menu.add_radiobutton(
            label="Process tracking", variable=self.mode_var,
            value=MODE_PROCESS, command=lambda: self.set_mode(MODE_PROCESS),
        )
        for mode, spec in _RANGE_MODES.items():
            mode_menu.add_radiobutton(
                label=spec["menu_label"], variable=self.mode_var, value=mode,
                command=lambda m=mode: self.set_mode(m),
            )
        mode_menu.add_separator()
        mode_menu.add_command(
            label="Start tray\u2026", command=self.open_tray_select
        )
        menubar.add_cascade(label="Mode", menu=mode_menu)
        self.config(menu=menubar)

    def set_mode(self, new_mode):
        """Switch between process tracking, generation and checkout modes.

        Pending generation/checkout records are saved before leaving that
        mode; the switch is cancelled if they cannot be saved.
        """
        if new_mode == self.mode:
            return
        if self.tray_mode:
            self.print_terminal(
                "[ERROR] Cannot change mode during tray mode. "
                "Complete or exit tray scanning first."
            )
            self.mode_var.set(self.mode)
            return
        if self.range_records.get(self.mode) and not self.save_range_log():
            self.mode_var.set(self.mode)
            return

        self.mode = new_mode
        self.mode_var.set(new_mode)
        spec = _RANGE_MODES.get(new_mode)
        if spec:
            tag = spec["noun"].upper()
            self.process_frame.config(bg=spec["color"])
            self.process_label.config(bg=spec["color"], text=f"{tag} MODE")
            self.print_terminal(
                f"[{tag}] {spec['menu_label']} mode active. "
                "Scan a sample QR code to begin."
            )
        else:
            if self.current_process:
                self.update_process_block(
                    self.current_process,
                    valid=self.current_process in tu.PROCESS_COLORS,
                )
            else:
                self.update_process_block(None)
            self.print_terminal("[MODE] Process tracking mode active.")
        self.qr_entry.focus_set()

    def open_tray_select(self):
        """Choose a tray from tray_layouts.json instead of scanning its QR."""
        if not self.username:
            self.print_terminal("[ERROR] Please enter user name first.")
            return
        self.set_mode(MODE_PROCESS)
        if self.mode != MODE_PROCESS or self._tray_incomplete():
            return
        if not tu.TRAY_LAYOUTS:
            self.print_terminal(
                "[ERROR] No tray layouts available in tray_layouts.json."
            )
            return
        TraySelectDialog(self, sorted(tu.TRAY_LAYOUTS), self.start_tray)

    # --- Generation & Checkout ---
    def handle_range_scan(self, sample_id: str):
        """Open the current mode's range dialog for a scanned sample."""
        spec = _RANGE_MODES[self.mode]
        tag = spec["noun"].upper()
        spec["dialog"](
            self,
            sample_id,
            tu.generate_consecutive_sample_ids,
            self._confirm_range,
            lambda: self.print_terminal(f"[{tag}] Cancelled."),
        )

    def _confirm_range(self, first_sample_id: str, count: int, details: dict):
        """Queue records for first_sample_id plus count-1 consecutive IDs."""
        spec = _RANGE_MODES[self.mode]
        tag = spec["noun"].upper()
        try:
            sample_ids = tu.generate_consecutive_sample_ids(
                first_sample_id, count
            )
        except ValueError as exc:
            self.print_terminal(f"[{tag} ERROR] {exc}")
            return
        new_records = tu.create_range_records(
            self.username, sample_ids, details
        )
        records = self.range_records[self.mode]
        records.extend(new_records)
        summary = spec["describe"](new_records[0])
        if count == 1:
            record = new_records[0]
            self.print_terminal(
                f"[{tag}] {record['Timestamp']} | "
                f"User: '{record['User']}' | Sample: '{record['SampleID']}' | "
                f"{summary}"
            )
        else:
            self.print_terminal(
                f"[{tag}] {count} samples queued: "
                f"{sample_ids[0]} \u2192 {sample_ids[-1]} | {summary}. "
                f"{len(records)} total unsaved."
            )
        self.qr_entry.focus_set()

    def save_range_log(self, mode=None):
        """Save pending records for a generation/checkout mode.

        Defaults to the current mode. Returns True if nothing is left unsaved.
        """
        mode = mode or self.mode
        spec = _RANGE_MODES[mode]
        records = self.range_records[mode]
        if not records:
            self.print_terminal(f"[INFO] No {spec['noun']} records to save.")
            return True
        success, message = spec["save"](records, OUTPUTS_FOLDER)
        if success:
            self.print_terminal(f"[SUCCESS] {message}")
            records.clear()
        else:
            self.print_terminal(f"[CRITICAL ERROR] {message}")
        return success

    def show_tray_dialog(self, tray_id, positions, position):
        """Show or update the tray position dialog."""
        if (self.tray_dialog is None or
                not self.tray_dialog.winfo_exists()):
            self.tray_dialog = TrayPositionDialog(
                self,
                tray_id,
                positions,
                self.skip_current_position,
                self.skip_all_remaining_positions,
                self.undo_last_scan
            )
            self.tray_dialog.update_position(position)
        else:
            self.tray_dialog.update_position(position)
            self.tray_dialog.lift()

        self.tray_dialog.manual_entry.focus_set()

    def close_tray_dialog(self):
        """Close the tray position dialog if it exists."""
        if self.tray_dialog and self.tray_dialog.winfo_exists():
            self.tray_dialog.close()
            self.tray_dialog = None
            self.qr_entry.focus_set()

    def _finish_current_tray(self):
        """Mark current tray complete and print session totals."""
        self.all_trays_in_session.append(self.current_tray_id)
        self.close_tray_dialog()

        sample_count = len(self.tray_samples[self.current_tray_id])
        tray_count = len(self.all_trays_in_session)
        total_samples = sum(
            len(self.tray_samples[tray_id])
            for tray_id in self.all_trays_in_session
        )

        self.print_terminal(
            f"[TRAY] Tray {self.current_tray_id} complete with "
            f"{sample_count} sample(s). "
            f"Total: {tray_count} tray(s), "
            f"{total_samples} sample(s) in session."
        )
        self.print_terminal(
            "[TRAY] Scan another TRAY to add to session, "
            "or scan PROCESS QR code."
        )

    def _tray_incomplete(self):
        """Report and return True if the current tray still has open positions."""
        if self.tray_mode and self.tray_position_index < len(self.tray_positions):
            self.print_terminal(
                "[ERROR] Complete or skip all positions in current tray "
                "before scanning a new tray."
            )
            return True
        return False

    def start_tray(self, tray_id):
        """Enter tray mode for tray_id (from a tray QR scan or the Mode menu)."""
        layout = tu.TRAY_LAYOUTS.get(tray_id)
        if not layout:
            self.print_terminal(f"[ERROR] Unknown tray ID: {tray_id}")
            return
        if self._tray_incomplete():
            return

        if not self.tray_mode or len(self.all_trays_in_session) == 0:
            self.session_id = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            self.print_terminal(
                f"[SESSION] Started new multi-tray session: "
                f"{self.session_id}"
            )

        self.tray_mode = True
        self.current_tray_id = tray_id
        self.tray_positions = layout
        self.tray_samples[tray_id] = []
        self.trays_with_process.discard(tray_id)
        self.tray_position_index = 0

        self.show_tray_dialog(tray_id, layout, self.tray_positions[0])

        tray_num = len(self.all_trays_in_session) + 1
        self.print_terminal(
            f"[TRAY MODE] Tray {tray_num}: {tray_id} loaded "
            f"({len(layout)} positions)."
        )
        self.update_sample_block(None, status_type="RESET")

    def skip_current_position(self):
        """Skip the current position and move to next."""
        if (self.tray_mode and
                self.tray_position_index < len(self.tray_positions)):
            skipped_pos = self.tray_positions[self.tray_position_index]
            self.print_terminal(f"[TRAY] Skipped position {skipped_pos}.")
            self.tray_position_index += 1
            if self.tray_position_index < len(self.tray_positions):
                next_pos = self.tray_positions[self.tray_position_index]
                self.show_tray_dialog(
                    self.current_tray_id, self.tray_positions, next_pos
                )
            else:
                self._finish_current_tray()

    def skip_all_remaining_positions(self):
        """Skip all remaining tray positions and allow process scanning."""
        if (self.tray_mode and
                self.tray_position_index < len(self.tray_positions)):
            skipped = len(self.tray_positions) - self.tray_position_index
            self.print_terminal(f"[TRAY] Skipped {skipped} remaining position(s).")
            self.tray_position_index = len(self.tray_positions)
            self._finish_current_tray()

    def handle_scan(self, entry=None):
        if not self.username:
            self.print_terminal("[ERROR] Please enter user name first.")
            return
        if entry is None:
            entry = self.qr_entry
        qr_text = entry.get().strip()
        entry.delete(0, tk.END)
        entry.focus_set()
        if not qr_text:
            return

        cmds = {
            tu.EXIT_CMD: self.exit_app,
            tu.SAVE_CMD: self.save_log,
            tu.UNDO_CMD: self.undo_last_scan,
            tu.RESET_USER_CMD: self.reset_user,
        }
        cmd = cmds.get(qr_text.upper())
        if cmd:
            cmd()
            return

        data_type, data_id = tu.parse_input(qr_text)
        if not data_type:
            self.print_terminal(
                f"[ERROR] Invalid format: '{qr_text}'. "
                "Use 'P%:Name', a sample ID (e.g. '2601123'), 'B%:ID', "
                "or 'T%:TrayID'."
            )
            return

        # --- Generation / Checkout Modes ---
        spec = _RANGE_MODES.get(self.mode)
        if spec:
            if tu.is_sample_type(data_type):
                self.handle_range_scan(data_id)
            else:
                self.print_terminal(
                    f"[{spec['noun'].upper()}] Only sample QR codes are "
                    f"accepted in {spec['noun']} mode."
                )
            return

        # --- Tray Mode Entry ---
        if data_type == "TRAY":
            self.start_tray(data_id)
            return

        # --- Tray Mode: Sequential Sample Scanning ---
        if self.tray_mode:
            # Validate if this scan type is acceptable in tray mode
            should_accept, error_msg = tu.should_accept_scan_in_tray_mode(
                data_type, self.tray_position_index, len(self.tray_positions)
            )
            if not should_accept:
                self.print_terminal(error_msg)
                return

            if tu.is_sample_type(data_type):
                # Check if we're trying to scan more samples than positions
                if self.tray_position_index >= len(self.tray_positions):
                    self.print_terminal(
                        "[ERROR] All tray positions filled. "
                        "Scan PROCESS to assign, or scan new TRAY ID."
                    )
                    return

                pos = self.tray_positions[self.tray_position_index]
                sample_id = data_id

                # Add to current tray's sample list
                self.tray_samples[self.current_tray_id].append(
                    {"position": pos, "sample_id": sample_id}
                )

                # Update grid display
                if self.tray_dialog and self.tray_dialog.winfo_exists():
                    self.tray_dialog.update_grid(pos, sample_id)

                self.print_terminal(
                    f"[TRAY] Sample '{sample_id}' → position {pos}."
                )
                self.tray_position_index += 1

                if self.tray_position_index < len(self.tray_positions):
                    next_pos = self.tray_positions[self.tray_position_index]
                    if self.tray_dialog and self.tray_dialog.winfo_exists():
                        self.tray_dialog.update_position(next_pos)
                    self.update_sample_block(sample_id, status_type="SAMPLE")
                else:
                    # Current tray complete
                    self.all_trays_in_session.append(self.current_tray_id)
                    self.close_tray_dialog()

                    sample_count = len(self.tray_samples[self.current_tray_id])
                    tray_count = len(self.all_trays_in_session)
                    total_samples = sum(
                        len(samples) for samples in self.tray_samples.values()
                    )

                    self.print_terminal(
                        f"[TRAY] Tray {self.current_tray_id} complete "
                        f"({sample_count} samples). "
                        f"{tray_count} tray(s) in session "
                        f"({total_samples} total samples)."
                    )
                    self.print_terminal(
                        "[TRAY] Scan PROCESS for this tray, "
                        "BATCH OPERATION to apply to all trays, "
                        "or scan next TRAY ID."
                    )
                    self.update_sample_block(None, status_type="RESET")
                return

            elif data_type == "PROCESS":
                is_valid, normalized_process, error_msg = (
                    tu.validate_and_normalize_process(data_id)
                )
                if not is_valid:
                    self.print_terminal(error_msg)

                proc_info = tu.PROCESS_INFO.get(normalized_process, {})
                is_batch_op = proc_info.get('is_batch_operation', False)

                if is_batch_op:
                    if not self.all_trays_in_session:
                        self.print_terminal(
                            "[ERROR] No completed trays in session for batch operation."
                        )
                        return
                    self.current_process = normalized_process
                    self.tool_process = normalized_process
                    self.outputs_folder = tu.get_output_dir(
                        normalized_process, OUTPUTS_FOLDER
                    )
                    valid = normalized_process in tu.PROCESS_COLORS
                    self.log_file = os.path.join(
                        self.outputs_folder,
                        tu.get_log_filename(self.tool_process, valid=valid)
                    )
                    tool_display_name = proc_info.get(
                        'tool', self.tool_process
                    )
                    process_display_name = proc_info.get(
                        'process', self.current_process
                    )

                    batch_records = []
                    for tray_id, samples in self.tray_samples.items():
                        batch_records.extend(tu.create_tray_batch_records(
                            self.username, tray_id, samples,
                            self.current_process, self.session_id,
                        ))
                    self.log_records.extend(batch_records)

                    for record in batch_records:
                        self.print_terminal(tu.format_log_message(record))

                    tray_count = len(self.all_trays_in_session)
                    sample_count = len(batch_records)
                    self.print_terminal(
                        f"[BATCH OPERATION] '{process_display_name}' applied to "
                        f"{tray_count} tray(s) ({sample_count} samples) - "
                        f"Session: {self.session_id}"
                    )

                    self.tray_mode = False
                    self.current_tray_id = None
                    self.tray_positions = []
                    self.tray_samples = {}
                    self.tray_position_index = 0
                    self.all_trays_in_session = []
                    self.trays_with_process = set()
                    self.session_id = None

                    self.title(f"Lab Process Tracker GUI - {tool_display_name}")
                    self.log_file_label.config(
                        text=f"Log will be saved to: {self.log_file}",
                        fg="orange" if not valid else "gray"
                    )
                    self.update_sample_block(None, status_type="RESET")
                    self.update_process_block(self.current_process, valid=valid)

                else:
                    if (
                        self.current_tray_id and
                        self.current_tray_id not in self.all_trays_in_session and
                        self.tray_samples.get(self.current_tray_id)
                    ):
                        self.all_trays_in_session.append(self.current_tray_id)
                        self.close_tray_dialog()

                    if not self.all_trays_in_session:
                        self.print_terminal(
                            "[ERROR] No samples in current tray to assign process."
                        )
                        return

                    self.current_process = normalized_process
                    self.tool_process = normalized_process
                    self.outputs_folder = tu.get_output_dir(
                        normalized_process, OUTPUTS_FOLDER
                    )
                    valid = normalized_process in tu.PROCESS_COLORS
                    self.log_file = os.path.join(
                        self.outputs_folder,
                        tu.get_log_filename(self.tool_process, valid=valid)
                    )
                    tool_display_name = proc_info.get(
                        'tool', self.tool_process
                    )

                    current_tray_samples = self.tray_samples[self.current_tray_id]
                    batch_records = tu.create_tray_batch_records(
                        self.username,
                        self.current_tray_id,
                        current_tray_samples,
                        self.current_process
                    )
                    self.log_records.extend(batch_records)
                    self.trays_with_process.add(self.current_tray_id)
                    for record in batch_records:
                        self.print_terminal(tu.format_log_message(record))

                    self.print_terminal(
                        f"[TRAY] Process '{tool_display_name}' assigned to "
                        f"{len(current_tray_samples)} sample(s) in tray "
                        f"{self.current_tray_id}."
                    )
                    self.print_terminal(
                        "[TRAY] Ready to scan next TRAY or BATCH OPERATION process."
                    )

                    self.title(f"Lab Process Tracker GUI - {tool_display_name}")
                    self.log_file_label.config(
                        text=f"Log will be saved to: {self.log_file}",
                        fg="orange" if not valid else "gray"
                    )
                    self.update_process_block(self.current_process, valid=valid)
                return

        # --- Normal Mode (no tray) ---
        if data_type == "PROCESS":
            is_valid, normalized_process, error_msg = (
                tu.validate_and_normalize_process(data_id)
            )

            if (
                self.tool_process is not None
                and normalized_process != self.tool_process
                and self.log_records
            ):
                success, message, unsaved = tu.save_log_to_csv(
                    self.log_records, OUTPUTS_FOLDER
                )
                self.log_records[:] = unsaved
                if success:
                    self.print_terminal(f"[AUTO-SAVE] {message}")
                else:
                    self.print_terminal(f"[WARNING] Auto-save failed. {message}")
                    self.print_terminal(
                        f"[WARNING] {len(unsaved)} record(s) still unsaved; "
                        "scan SAVE to retry."
                    )

            if not is_valid:
                self.print_terminal(error_msg)

            self.current_process = normalized_process
            self.outputs_folder = tu.get_output_dir(
                normalized_process, OUTPUTS_FOLDER
            )
            valid = normalized_process in tu.PROCESS_COLORS
            self.tool_process = normalized_process
            self.log_file = os.path.join(
                self.outputs_folder,
                tu.get_log_filename(self.tool_process, valid=valid)
            )
            proc_info = tu.PROCESS_INFO.get(self.tool_process, {})
            tool_display_name = proc_info.get('tool', self.tool_process)
            process_display_name = proc_info.get('process', self.current_process)
            self.title(f"Lab Process Tracker GUI - {tool_display_name}")
            self.log_file_label.config(
                text=f"Log will be saved to: {self.log_file}",
                fg="orange" if not valid else "gray",
            )
            self.print_terminal(f">>> TOOL SET: '{tool_display_name}'")
            self.print_terminal(f">>> Log file: {self.log_file}")

            self.update_process_block(self.current_process, valid=valid)
            self.update_sample_block(None, status_type="RESET")
            self.print_terminal(
                f">>> PROCESS UPDATED: Now running: '{process_display_name}'"
            )
        elif tu.is_sample_type(data_type):
            if not self.tool_process or not self.current_process:
                self.print_terminal(
                    "[ALERT] Cannot log sample. "
                    "Please scan a PROCESS QR code first."
                )
                self.update_sample_block(
                    "No tool/process set", status_type="ALERT"
                )
            else:
                self.log_scan_event(self.current_process, sample_id=data_id)
                self.update_sample_block(data_id, status_type="SAMPLE")
        elif data_type == "BATCH":
            if not self.tool_process or not self.current_process:
                self.print_terminal(
                    "[ALERT] Cannot log batch. "
                    "Please scan a PROCESS QR code first."
                )
                self.update_sample_block(
                    "No tool/process set", status_type="ALERT"
                )
            else:
                self.log_scan_event(self.current_process, batch_id=data_id)
                self.update_sample_block(data_id, status_type="BATCH")
        else:
            self.print_terminal(
                f"[ERROR] Unknown data type: '{data_type}'"
            )
            self.update_sample_block(data_type, status_type="ERROR")

    def log_scan_event(self, process_name, sample_id="", batch_id=""):
        record = tu.create_log_record(
            self.username, process_name, sample_id, batch_id
        )
        self.log_records.append(record)
        self.print_terminal(tu.format_log_message(record))

    def undo_last_scan(self):
        self.qr_entry.focus_set()
        spec = _RANGE_MODES.get(self.mode)
        if spec:
            records = self.range_records[self.mode]
            if records:
                removed = records.pop()
                self.print_terminal(
                    f"[UNDO] Removed {spec['noun']}: '{removed['SampleID']}' | "
                    f"{spec['describe'](removed)}"
                )
            else:
                self.print_terminal(
                    f"[INFO] No {spec['noun']} records to undo."
                )
            return
        if self.tray_mode and self.current_tray_id:
            if self.current_tray_id in self.trays_with_process:
                self.print_terminal(
                    "[INFO] Cannot undo: a process has already been logged "
                    f"for tray {self.current_tray_id}."
                )
                return
            current_tray_samples = self.tray_samples.get(self.current_tray_id, [])
            if current_tray_samples and self.tray_position_index > 0:
                removed_sample = current_tray_samples.pop()
                self.tray_position_index = self.tray_positions.index(
                    removed_sample['position']
                )
                prev_pos = self.tray_positions[self.tray_position_index]

                if self.current_tray_id in self.all_trays_in_session:
                    self.all_trays_in_session.remove(self.current_tray_id)

                if self.tray_dialog and self.tray_dialog.winfo_exists():
                    self.tray_dialog.clear_grid(removed_sample['position'])
                    self.tray_dialog.update_position(prev_pos)
                else:
                    self.show_tray_dialog(
                        self.current_tray_id, self.tray_positions, prev_pos
                    )
                    for entry in current_tray_samples:
                        self.tray_dialog.update_grid(
                            entry['position'], entry['sample_id']
                        )

                self.print_terminal(
                    f"[UNDO] Removed sample '{removed_sample['sample_id']}' "
                    f"from position {removed_sample['position']}."
                )
                self.update_sample_block("Last scan undone", status_type="UNDO")
                self.tray_dialog.manual_entry.focus_set()
            else:
                self.print_terminal("[INFO] No tray samples to undo.")
        else:
            if not self.log_records:
                self.print_terminal("[INFO] No scans to undo.")
                return
            r = self.log_records.pop()
            data_id = (
                f"Batch: '{r['BatchID']}'" if r.get('BatchID')
                else f"Sample: '{r['SampleID']}'"
            )
            self.print_terminal(
                f"[UNDO] Removed last scan: {r['Timestamp']} | "
                f"Process: '{r['ProcessName']}' | {data_id}"
            )
            self.update_sample_block("Last scan undone", status_type="UNDO")

    def save_log(self):
        if self.mode in _RANGE_MODES:
            self.save_range_log()
        else:
            self._save_scan_log()

    def _save_scan_log(self):
        """Save pending scan records. Returns True if nothing is left unsaved."""
        if not self.log_records:
            self.print_terminal("[INFO] No scan records to save.")
            return True
        success, message, unsaved = tu.save_log_to_csv(
            self.log_records, OUTPUTS_FOLDER
        )
        self.log_records[:] = unsaved
        if success:
            self.print_terminal(f"[SUCCESS] {message}")
        else:
            self.print_terminal(f"[CRITICAL ERROR] {message}")
        return success

    def _confirm_exit_with(self, noun, count, save):
        """Ask to save count unsaved noun records; return True to keep exiting."""
        if messagebox.askyesno(
            f"Unsaved {noun.capitalize()} Data",
            f"You have {count} unsaved {noun} record(s). Save before exiting?"
        ):
            return save() or messagebox.askyesno(
                "Save Failed",
                f"Failed to save {noun} records. Exit anyway? "
                "Unsaved records will be lost."
            )
        return messagebox.askyesno(
            "Confirm Exit",
            f"Exit without saving {count} {noun} record(s)? They will be lost."
        )

    def exit_app(self):
        """Exit the application with prompt to save unsaved data."""
        self.close_tray_dialog()

        pending = [
            (spec["noun"], self.range_records[mode],
             lambda m=mode: self.save_range_log(m))
            for mode, spec in _RANGE_MODES.items()
        ]
        pending.append(("scan", self.log_records, self._save_scan_log))
        for noun, records, save in pending:
            if records and not self._confirm_exit_with(noun, len(records), save):
                return
        self.destroy()

    def print_terminal(self, msg):
        self.terminal.config(state="normal")
        self.terminal.insert(tk.END, msg + "\n")
        self.terminal.see(tk.END)
        self.terminal.config(state="disabled")

    def update_process_block(self, process_name, valid=True):
        if process_name:
            color = tu.PROCESS_COLORS.get(process_name, tu.DEFAULT_PROCESS_COLOR)
            info = tu.PROCESS_INFO.get(process_name, {})
            text = info.get('process', process_name)
            if process_name not in tu.PROCESS_COLORS:
                text += "\n[UNAPPROVED — quarantined]"
        else:
            color = "grey"
            text = "No process"
        self.process_frame.config(bg=color)
        self.process_label.config(bg=color, text=text)

    def update_sample_block(self, sample_info, status_type="SAMPLE"):
        template, font_size = _SAMPLE_BLOCK.get(
            status_type, _SAMPLE_BLOCK["RESET"]
        )
        self.sample_label.config(
            text=template.format(info=sample_info),
            font=("Arial", font_size, "bold"),
        )


if __name__ == "__main__":
    app = ProcessTrackerGUI()
    app.mainloop()
