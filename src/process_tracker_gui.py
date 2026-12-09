import tkinter as tk
from tkinter import scrolledtext, messagebox, ttk
import datetime
import os
import tracker_utils as tu
from gui_components import TrayPositionDialog, BulkCheckoutDialog, BG_COLOR_CHECKOUT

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


# --- GUI Class ---
class ProcessTrackerGUI(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Lab Process Tracker")
        self.geometry("900x800")
        self.minsize(800, 700)

        # Modern dark theme colors
        self.colors = {
            'bg_dark': '#2c3e50',
            'bg_medium': '#34495e',
            'bg_light': '#ecf0f1',
            'accent': '#3498db',
            'success': '#27ae60',
            'warning': '#f39c12',
            'danger': '#e74c3c',
            'text_light': '#ecf0f1',
            'text_dark': '#2c3e50',
            'border': '#bdc3c7'
        }

        self.configure(bg=self.colors['bg_dark'])

        # Apply modern ttk theme
        self.style = ttk.Style()
        self.style.theme_use('clam')
        self.configure_styles()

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

        # Checkout mode state
        self.checkout_mode = False
        self.checkout_records = []

        self.create_widgets()

        self.protocol("WM_DELETE_WINDOW", self.exit_app)

    def configure_styles(self):
        """Configure ttk styles for modern appearance."""
        # Button style
        self.style.configure(
            'Modern.TButton',
            background=self.colors['accent'],
            foreground=self.colors['text_light'],
            borderwidth=0,
            focuscolor='none',
            font=('Segoe UI', 10, 'bold')
        )
        self.style.map('Modern.TButton',
                       background=[('active', '#2980b9')],
                       relief=[('pressed', 'flat')]
                       )

        # Entry style
        self.style.configure(
            'Modern.TEntry',
            fieldbackground=self.colors['bg_light'],
            borderwidth=2,
            relief='flat'
        )

    def create_widgets(self):
        # Main container
        main_container = tk.Frame(self, bg=self.colors['bg_dark'])
        main_container.pack(fill=tk.BOTH, expand=True, padx=15, pady=15)

        # NLR Username Entry
        header_frame = tk.Frame(main_container, bg=self.colors['bg_dark'])
        header_frame.pack(fill=tk.X, pady=(0, 15))

        title_label = tk.Label(
            header_frame,
            text="🔬 Lab Process Tracker",
            font=('Segoe UI', 20, 'bold'),
            bg=self.colors['bg_dark'],
            fg=self.colors['text_light']
        )
        title_label.pack()

        # Operator section with modern card design
        operator_card = tk.Frame(
            main_container,
            bg=self.colors['bg_medium'],
            relief=tk.FLAT,
            bd=0
        )
        operator_card.pack(fill=tk.X, pady=(0, 15))

        operator_inner = tk.Frame(operator_card, bg=self.colors['bg_medium'])
        operator_inner.pack(fill=tk.X, padx=15, pady=15)

        tk.Label(
            operator_inner,
            text="NLR Username",
            font=('Segoe UI', 11, 'bold'),
            bg=self.colors['bg_medium'],
            fg=self.colors['text_light']
        ).pack(side=tk.LEFT, padx=(0, 10))

        self.user_entry = tk.Entry(
            operator_inner,
            width=20,
            font=('Segoe UI', 11),
            bg=self.colors['bg_light'],
            fg=self.colors['text_dark'],
            relief=tk.FLAT,
            bd=2
        )
        self.user_entry.pack(side=tk.LEFT, padx=(0, 10), ipady=5)
        self.user_entry.focus_set()
        self.user_entry.bind("<Return>", lambda e: self.set_user())

        self.set_user_btn = tk.Button(
            operator_inner,
            text="✓ Set",
            command=self.set_user,
            font=('Segoe UI', 10, 'bold'),
            bg=self.colors['success'],
            fg='white',
            relief=tk.FLAT,
            padx=20,
            pady=8,
            cursor='hand2'
        )
        self.set_user_btn.pack(side=tk.LEFT, padx=(0, 5))

        self.reset_user_btn = tk.Button(
            operator_inner,
            text="↻ Reset",
            command=self.reset_user,
            font=('Segoe UI', 10, 'bold'),
            bg=self.colors['warning'],
            fg='white',
            relief=tk.FLAT,
            padx=20,
            pady=8,
            cursor='hand2',
            state="disabled"
        )
        self.reset_user_btn.pack(side=tk.LEFT)

        # Status display area
        status_container = tk.Frame(main_container, bg=self.colors['bg_dark'])
        status_container.pack(fill=tk.BOTH, expand=True, pady=(0, 10))

        # Configure row weights to prevent process/sample from expanding too much
        status_container.grid_rowconfigure(0, weight=1)
        status_container.grid_rowconfigure(1, weight=1)
        status_container.grid_columnconfigure(0, weight=1)

        # Process Status Block
        self.process_frame = tk.Frame(
            status_container,
            bg='grey',
            relief=tk.FLAT,
            bd=0
        )
        self.process_frame.grid(row=0, column=0, sticky='nsew', pady=(0, 10))

        self.process_label = tk.Label(
            self.process_frame,
            text="No process set",
            font=('Segoe UI', FONT_SIZE_LARGE, 'bold'),
            bg='grey',
            fg='white',
            wraplength=800,
            justify=tk.CENTER
        )
        self.process_label.place(relx=0.5, rely=0.5, anchor=tk.CENTER)

        # Sample Status Block
        self.sample_frame = tk.Frame(
            status_container,
            bg='#95a5a6',
            relief=tk.FLAT,
            bd=0
        )
        self.sample_frame.grid(row=1, column=0, sticky='nsew')

        self.sample_label = tk.Label(
            self.sample_frame,
            text="No sample",
            font=('Segoe UI', FONT_SIZE_LARGE, 'bold'),
            bg='#95a5a6',
            fg='white',
            wraplength=800,
            justify=tk.CENTER
        )
        self.sample_label.place(relx=0.5, rely=0.5, anchor=tk.CENTER)

        # QR Input section (always visible, fixed size)
        input_card = tk.Frame(
            main_container,
            bg=self.colors['bg_medium']
        )
        input_card.pack(fill=tk.X, pady=(0, 10))

        input_inner = tk.Frame(input_card, bg=self.colors['bg_medium'])
        input_inner.pack(fill=tk.X, padx=15, pady=15)

        tk.Label(
            input_inner,
            text="Scan QR Code:",
            font=('Segoe UI', 11, 'bold'),
            bg=self.colors['bg_medium'],
            fg=self.colors['text_light']
        ).pack(anchor=tk.W, pady=(0, 5))

        self.qr_entry = tk.Entry(
            input_inner,
            font=('Segoe UI', 12),
            bg=self.colors['bg_light'],
            fg=self.colors['text_dark'],
            relief=tk.FLAT,
            bd=2
        )
        self.qr_entry.pack(fill=tk.X, ipady=8)
        self.qr_entry.bind("<Return>", lambda e: self.handle_scan())

        # Command Buttons (always visible, fixed size)
        btn_frame = tk.Frame(main_container, bg=self.colors['bg_dark'])
        btn_frame.pack(pady=(0, 10))

        button_config = {
            'font': ('Segoe UI', 10, 'bold'),
            'relief': tk.FLAT,
            'padx': 25,
            'pady': 10,
            'cursor': 'hand2',
            'fg': 'white'
        }

        self.save_btn = tk.Button(
            btn_frame,
            text="💾 SAVE",
            command=self.save_log,
            bg=self.colors['success'],
            **button_config
        )
        self.save_btn.grid(row=0, column=0, padx=5)

        self.undo_btn = tk.Button(
            btn_frame,
            text="↶ UNDO",
            command=self.undo_last_scan,
            bg=self.colors['warning'],
            **button_config
        )
        self.undo_btn.grid(row=0, column=1, padx=5)

        self.exit_btn = tk.Button(
            btn_frame,
            text="✖ EXIT",
            command=self.exit_app,
            bg=self.colors['danger'],
            **button_config
        )
        self.exit_btn.grid(row=0, column=2, padx=5)
        self.checkout_btn = tk.Button(
            btn_frame,
            text="CHECKOUT",
            width=12,
            command=self.toggle_checkout_mode,
            bg=self.colors['accent'],
            **button_config
        )
        self.checkout_btn.grid(row=0, column=3, padx=5)
        self._checkout_btn_default_bg = self.checkout_btn.cget("bg")
        self._checkout_btn_default_fg = self.checkout_btn.cget("fg")

        # Terminal (always visible, fixed size)
        terminal_card = tk.Frame(
            main_container,
            bg=self.colors['bg_medium']
        )
        terminal_card.pack(fill=tk.X, pady=(0, 10))

        terminal_inner = tk.Frame(terminal_card, bg=self.colors['bg_medium'])
        terminal_inner.pack(fill=tk.X, padx=10, pady=10)

        tk.Label(
            terminal_inner,
            text="Activity Log",
            font=('Segoe UI', 10, 'bold'),
            bg=self.colors['bg_medium'],
            fg=self.colors['text_light']
        ).pack(anchor=tk.W, pady=(0, 5))

        self.terminal = scrolledtext.ScrolledText(
            terminal_inner,
            height=4,
            state='disabled',
            font=('Consolas', 10),
            bg='#1e272e',
            fg='#00ff00',
            insertbackground='white',
            relief=tk.FLAT,
            bd=0,
            wrap=tk.WORD,
            takefocus=0

        )
        self.terminal.pack(pady=5, fill=tk.BOTH, expand=True)
        # Block focus/selection in the activity log
        self.terminal.bind(
            "<1>", lambda e: (self.qr_entry.focus_set(), "break")
        )
        self.terminal.bind("<FocusIn>", lambda e: self.qr_entry.focus_set())

        # Footer info
        self.log_file_label = tk.Label(
            main_container,
            text="Scan a PROCESS QR code to set the tool and begin logging.",
            font=('Segoe UI', 8),
            bg=self.colors['bg_dark'],
            fg=self.colors['border']
        )
        self.log_file_label.pack()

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

    # --- Checkout Mode ---
    def toggle_checkout_mode(self):
        """Toggle checkout mode on or off."""
        if self.checkout_mode:
            self.exit_checkout_mode()
        else:
            self.enter_checkout_mode()

    def enter_checkout_mode(self):
        """Enter checkout mode: log samples against user without a process."""
        if self.tray_mode:
            self.print_terminal(
                "[ERROR] Cannot enter checkout mode during tray mode. "
                "Complete or exit tray scanning first."
            )
            return
        self.checkout_mode = True
        self.process_frame.config(bg=BG_COLOR_CHECKOUT)
        self.process_label.config(bg=BG_COLOR_CHECKOUT, text="CHECKOUT MODE")
        self.checkout_btn.config(
            text="EXIT CHECKOUT", bg=BG_COLOR_CHECKOUT, fg="white"
        )
        self.print_terminal(
            "[CHECKOUT] Checkout mode active. Scan a sample QR code to begin."
        )
        self.qr_entry.focus_set()

    def exit_checkout_mode(self):
        """Exit checkout mode, auto-saving any pending checkout records."""
        if self.checkout_records:
            self.save_checkout_log()
        self.checkout_mode = False
        self.checkout_btn.config(
            text="CHECKOUT",
            bg=self._checkout_btn_default_bg,
            fg=self._checkout_btn_default_fg,
        )
        if self.current_process:
            self.update_process_block(
                self.current_process,
                valid=self.current_process in tu.PROCESS_COLORS,
            )
        else:
            self.update_process_block(None)
        self.print_terminal("[CHECKOUT] Checkout mode exited.")
        self.qr_entry.focus_set()

    def handle_checkout_scan(self, sample_id: str):
        """Open BulkCheckoutDialog after scanning a sample in checkout mode."""
        BulkCheckoutDialog(
            self,
            sample_id,
            tu.generate_consecutive_sample_ids,
            self._confirm_checkout,
            lambda: self.print_terminal("[CHECKOUT] Cancelled."),
        )

    def _confirm_checkout(
        self, first_sample_id: str, count: int, pattern: str, tco: str
    ):
        """Create checkout records for first_sample_id plus count-1 consecutives."""
        try:
            sample_ids = tu.generate_consecutive_sample_ids(
                first_sample_id, count
            )
        except ValueError as exc:
            self.print_terminal(f"[CHECKOUT ERROR] {exc}")
            return
        now = datetime.datetime.now().strftime(tu.DATE_FORMAT)
        for sid in sample_ids:
            self.checkout_records.append({
                'Timestamp': now,
                'User': self.username,
                'SampleID': sid,
                'Pattern': pattern,
                'TCO': tco,
            })
        details = f"{pattern} | TCO: '{tco}'"
        if count == 1:
            last = self.checkout_records[-1]
            self.print_terminal(
                f"[CHECKOUT] {last['Timestamp']} | "
                f"User: '{last['User']}' | Sample: '{last['SampleID']}' | "
                f"{details}"
            )
        else:
            self.print_terminal(
                f"[CHECKOUT] {count} samples queued: "
                f"{sample_ids[0]} \u2192 {sample_ids[-1]} | {details}. "
                f"{len(self.checkout_records)} total unsaved."
            )
        self.qr_entry.focus_set()

    def save_checkout_log(self):
        """Save pending checkout records to the checkout log CSV."""
        if not self.checkout_records:
            self.print_terminal("[INFO] No checkout records to save.")
            return
        success, message = tu.save_checkout_to_csv(
            self.checkout_records, OUTPUTS_FOLDER
        )
        if success:
            self.print_terminal(f"[SUCCESS] {message}")
            self.checkout_records.clear()
        else:
            self.print_terminal(f"[CRITICAL ERROR] {message}")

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

        # --- Checkout Mode ---
        if self.checkout_mode:
            if tu.is_sample_type(data_type):
                self.handle_checkout_scan(data_id)
            else:
                self.print_terminal(
                    "[CHECKOUT] Only sample QR codes are accepted "
                    "in checkout mode."
                )
            return

        # --- Tray Mode Entry ---
        if data_type == "TRAY":
            tray_id = data_id
            layout = tu.TRAY_LAYOUTS.get(tray_id)
            if not layout:
                self.print_terminal(f"[ERROR] Unknown tray ID: {tray_id}")
                return

            if self.tray_mode and self.tray_position_index < len(self.tray_positions):
                self.print_terminal(
                    "[ERROR] Complete or skip all positions in current tray "
                    "before scanning a new tray."
                )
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
                record_count = len(self.log_records)
                old_log_file = os.path.basename(self.log_file)
                success, _ = tu.save_log_to_csv(
                    self.log_records,
                    self.log_file,
                    self.outputs_folder
                )
                if success:
                    self.log_records.clear()
                    self.print_terminal(
                        f"[AUTO-SAVE] Saved {record_count} record(s) to "
                        f"{old_log_file}"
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
        if self.checkout_mode:
            if self.checkout_records:
                removed = self.checkout_records.pop()
                self.print_terminal(
                    f"[UNDO] Removed checkout: '{removed['SampleID']}' | "
                    f"{removed.get('Pattern', '')} | "
                    f"TCO: '{removed.get('TCO', '')}'"
                )
            else:
                self.print_terminal("[INFO] No checkout records to undo.")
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
        if self.checkout_mode:
            self.save_checkout_log()
            return
        if not self.log_file:
            self.print_terminal(
                "[ERROR] No log file defined. "
                "Please scan a PROCESS QR code first."
            )
            return

        success, message = tu.save_log_to_csv(
            self.log_records, self.log_file, OUTPUTS_FOLDER
        )

        if success:
            self.print_terminal(f"[SUCCESS] {message}")
            self.log_records.clear()
        else:
            self.print_terminal(f"[CRITICAL ERROR] {message}")

    def exit_app(self):
        """Exit the application with prompt to save unsaved data."""
        self.close_tray_dialog()

        if self.checkout_records:
            count = len(self.checkout_records)
            if messagebox.askyesno(
                "Unsaved Checkout Data",
                f"You have {count} unsaved checkout record(s). "
                "Save before exiting?"
            ):
                self.save_checkout_log()

        if self.log_records:
            count = len(self.log_records)
            if messagebox.askyesno(
                "Unsaved Data",
                f"You have {count} unsaved record(s). "
                "Save before exiting?"
            ):
                self.save_log()
                if not self.log_records:
                    self.destroy()
                elif messagebox.askyesno(
                    "Save Failed",
                    "Failed to save. Exit anyway?"
                ):
                    self.destroy()
            elif messagebox.askyesno(
                "Confirm Exit",
                "Exit without saving? "
                "All unsaved data will be lost."
            ):
                self.destroy()
        else:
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
            font=("Segoe UI", font_size, "bold"),
        )


if __name__ == "__main__":
    app = ProcessTrackerGUI()
    app.mainloop()
