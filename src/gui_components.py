"""
GUI components for the Process Tracker GUI application.
Contains reusable dialog and widget classes.
"""
import tkinter as tk
from tkinter import ttk

import tracker_utils as tu

# Color constants for dialog components
BG_COLOR_DIALOG = "#eaf6ff"
BG_COLOR_GRID_CELL = "#ffffff"
BG_COLOR_GRID_COMPLETE = "#d5f4e6"  # Light green
BG_COLOR_CHECKOUT = "#8e44ad"       # Purple for checkout mode

CHECKOUT_PATTERNS = ("Pixel", "Module")
# Vendor-TCO-sheet resistance (ohm/sq)
CHECKOUT_TCO_OPTIONS = (
    "Sz-ITO-20", "Sz-ITO-15", "CCC-ITO",
    "NSG-FTO-7", "NSG-FTO-10", "NSG-FTO-15", "NSG-FTO-20",
)


class TrayPositionDialog(tk.Toplevel):
    """Popup dialog for prompting user to scan samples for tray
    positions with visual grid."""

    def __init__(
        self, parent, tray_id, positions, on_skip_callback,
        on_skip_all_callback, on_undo_callback
    ):
        super().__init__(parent)
        self.title(f"Tray Mode - {tray_id}")
        self.configure(bg=BG_COLOR_DIALOG)
        self.resizable(False, False)

        self.parent = parent
        self.tray_id = tray_id
        self.positions = positions
        self.on_skip_callback = on_skip_callback
        self.on_skip_all_callback = on_skip_all_callback

        # Calculate grid dimensions from positions
        self.rows, self.cols = self._calculate_grid_dimensions(positions)

        self.cell_size = 80 if self.rows <= 2 else 60 if self.rows <= 5 else 50

        # Calculate dialog size based on grid
        grid_width = self.cols * self.cell_size + 40
        grid_height = self.rows * self.cell_size + 40
        dialog_width = max(600, grid_width + 40)
        # Extra space for message, manual entry and buttons
        dialog_height = grid_height + 250
        self.geometry(f"{dialog_width}x{dialog_height}")

        # Make dialog stay on top but NOT modal (so QR entry stays accessible)
        self.transient(parent)
        self.attributes('-topmost', True)

        self.update_idletasks()
        x = (parent.winfo_x() + (parent.winfo_width() // 2)
             - (self.winfo_width() // 2))
        y = (parent.winfo_y() + (parent.winfo_height() // 2)
             - (self.winfo_height() // 2))
        self.geometry(f"+{x}+{y}")

        self.message_label = tk.Label(
            self,
            text="Initializing...",
            bg=BG_COLOR_DIALOG,
            fg="#1a5276",
            font=("Arial", 14, "bold"),
            wraplength=dialog_width - 40
        )
        self.message_label.pack(pady=(10, 10))

        self.grid_frame = tk.Frame(
            self, bg=BG_COLOR_GRID_CELL, relief=tk.RIDGE, borderwidth=2
        )
        self.grid_frame.pack(pady=10, padx=20)

        self.grid_cells = {}
        self._create_grid()

        entry_frame = tk.Frame(self, bg=BG_COLOR_DIALOG)
        entry_frame.pack(pady=(5, 0))
        tk.Label(
            entry_frame, text="Sample ID:", bg=BG_COLOR_DIALOG
        ).pack(side=tk.LEFT, padx=(0, 5))
        self.manual_entry = tk.Entry(entry_frame, width=25)
        self.manual_entry.pack(side=tk.LEFT, padx=(0, 5))
        self.manual_entry.bind(
            "<Return>", lambda e: parent.handle_scan(self.manual_entry)
        )
        tk.Button(
            entry_frame, text="Add",
            command=lambda: parent.handle_scan(self.manual_entry)
        ).pack(side=tk.LEFT)

        btn_frame = tk.Frame(self, bg=BG_COLOR_DIALOG)
        btn_frame.pack(pady=(10, 20))

        self.skip_btn = tk.Button(
            btn_frame,
            text="Skip Current",
            command=self.skip_current,
            bg="#f39c12",
            fg="white",
            font=("Arial", 10, "bold"),
            relief=tk.RAISED,
            padx=15,
            pady=8,
            width=15
        )
        self.skip_btn.grid(row=0, column=0, padx=5)

        self.skip_all_btn = tk.Button(
            btn_frame,
            text="Skip All Remaining",
            command=self.skip_all_remaining,
            bg="#e74c3c",
            fg="white",
            font=("Arial", 10, "bold"),
            relief=tk.RAISED,
            padx=15,
            pady=8,
            width=15
        )
        self.skip_all_btn.grid(row=0, column=1, padx=5)

        self.undo_btn = tk.Button(
            btn_frame,
            text="Undo Last",
            command=on_undo_callback,
            bg="#7f8c8d",
            fg="white",
            font=("Arial", 10, "bold"),
            relief=tk.RAISED,
            padx=15,
            pady=8,
            width=15
        )
        self.undo_btn.grid(row=0, column=2, padx=5)

        # X button = skip all
        self.protocol("WM_DELETE_WINDOW", self.skip_all_remaining)

    def _calculate_grid_dimensions(self, positions):
        """Calculate grid dimensions from position strings (e.g., A1, B2, H8)."""
        if not positions:
            return 1, 1

        max_row = 0
        max_col = 0
        for pos in positions:
            row_letter = pos[0]
            col_num = int(pos[1:])
            row_index = ord(row_letter.upper()) - ord('A')
            max_row = max(max_row, row_index)
            max_col = max(max_col, col_num)

        return max_row + 1, max_col

    def _create_grid(self):
        """Create the visual grid of tray positions. Letters are x-axis, numbers are
        y-axis. Scan order: left->right, bottom->top."""
        row_numbers = sorted({int(pos[1:]) for pos in self.positions})
        col_letters = sorted({pos[0] for pos in self.positions})

        letter_to_x = {letter: idx for idx, letter in enumerate(col_letters)}
        number_to_y = {num: idx for idx, num in enumerate(row_numbers)}
        num_rows = len(row_numbers)

        for pos in self.positions:
            col_letter = pos[0]
            row_number = int(pos[1:])
            x_index = letter_to_x[col_letter]
            # 0 is bottom row, so flip the y_index
            y_index = num_rows - 1 - number_to_y[row_number]

            cell = tk.Frame(
                self.grid_frame,
                width=self.cell_size,
                height=self.cell_size,
                bg=BG_COLOR_GRID_CELL,
                relief=tk.RAISED,
                borderwidth=1
            )
            cell.grid(row=y_index, column=x_index, padx=2, pady=2)
            cell.grid_propagate(False)

            pos_label = tk.Label(
                cell,
                text=pos,
                bg=BG_COLOR_GRID_CELL,
                fg="#2c3e50",
                font=("Arial", 10, "bold")
            )
            pos_label.pack(pady=(5, 0))

            sample_label = tk.Label(
                cell,
                text="",
                bg=BG_COLOR_GRID_CELL,
                fg="#27ae60",
                font=("Arial", 8),
                wraplength=self.cell_size - 10
            )
            sample_label.pack(pady=(2, 0), expand=True)

            self.grid_cells[pos] = {
                'frame': cell,
                'sample_label': sample_label
            }

    def update_position(self, position):
        """Update the position being prompted for."""
        prompt_text = (
            f"Scan sample for position: {position}\n"
        )
        self.message_label.config(text=prompt_text)

    def update_grid(self, position, sample_id):
        """Update a grid cell with the scanned sample ID."""
        if position in self.grid_cells:
            cell_data = self.grid_cells[position]
            cell_data['sample_label'].config(text=sample_id)
            cell_data['frame'].config(bg=BG_COLOR_GRID_COMPLETE)

    def clear_grid(self, position):
        """Clear a grid cell's sample ID (used by undo)."""
        if position in self.grid_cells:
            cell_data = self.grid_cells[position]
            cell_data['sample_label'].config(text="")
            cell_data['frame'].config(bg=BG_COLOR_GRID_CELL)

    def skip_current(self):
        """Call the skip current callback."""
        self.on_skip_callback()
        self.parent.qr_entry.focus_set()

    def skip_all_remaining(self):
        """Call the skip all callback and close dialog."""
        self.parent.qr_entry.focus_set()
        self.on_skip_all_callback()
        self.destroy()

    def close(self):
        """Close the dialog."""
        self.destroy()


class BulkCheckoutDialog(tk.Toplevel):
    """Modal dialog for single or bulk sample checkout.

    Shows the scanned first sample ID, a count entry, pattern and TCO
    selectors, a live preview of the ID range, and Confirm/Cancel buttons.
    """

    def __init__(
        self, parent, first_sample_id, generate_ids_fn,
        on_confirm_callback, on_cancel_callback
    ):
        super().__init__(parent)
        self.title("Checkout Samples")
        self.configure(bg=BG_COLOR_DIALOG)
        self.resizable(False, False)

        self.parent = parent
        self.first_sample_id = first_sample_id
        self.generate_ids_fn = generate_ids_fn
        self.on_confirm_callback = on_confirm_callback
        self.on_cancel_callback = on_cancel_callback

        self.geometry("400x330")
        self.transient(parent)
        self.grab_set()

        # Center on parent
        self.update_idletasks()
        x = (parent.winfo_x() + (parent.winfo_width() // 2)
             - (self.winfo_width() // 2))
        y = (parent.winfo_y() + (parent.winfo_height() // 2)
             - (self.winfo_height() // 2))
        self.geometry(f"+{x}+{y}")

        # First sample label
        tk.Label(
            self,
            text=f"First sample: {first_sample_id}",
            bg=BG_COLOR_DIALOG,
            fg="#1a5276",
            font=("Arial", 12, "bold"),
        ).pack(pady=(15, 5))

        # Count entry row
        count_frame = tk.Frame(self, bg=BG_COLOR_DIALOG)
        count_frame.pack(pady=5)
        tk.Label(
            count_frame,
            text="Number of samples:",
            bg=BG_COLOR_DIALOG,
            font=("Arial", 10),
        ).pack(side=tk.LEFT, padx=(0, 8))

        self.count_var = tk.StringVar(value="1")
        self.count_entry = tk.Entry(
            count_frame, textvariable=self.count_var, width=6,
            font=("Arial", 11)
        )
        self.count_entry.pack(side=tk.LEFT)
        self.count_entry.select_range(0, tk.END)
        self.count_entry.focus_set()

        pattern_frame = tk.Frame(self, bg=BG_COLOR_DIALOG)
        pattern_frame.pack(pady=5)
        tk.Label(
            pattern_frame, text="Pattern:", bg=BG_COLOR_DIALOG,
            font=("Arial", 10),
        ).pack(side=tk.LEFT, padx=(0, 8))
        self.pattern_var = tk.StringVar()
        ttk.Combobox(
            pattern_frame, textvariable=self.pattern_var, state="readonly",
            values=CHECKOUT_PATTERNS, width=15, font=("Arial", 10),
        ).pack(side=tk.LEFT)

        tco_frame = tk.Frame(self, bg=BG_COLOR_DIALOG)
        tco_frame.pack(pady=5)
        tk.Label(
            tco_frame, text="TCO:", bg=BG_COLOR_DIALOG, font=("Arial", 10),
        ).pack(side=tk.LEFT, padx=(0, 8))
        self.tco_var = tk.StringVar()
        ttk.Combobox(
            tco_frame, textvariable=self.tco_var,
            values=CHECKOUT_TCO_OPTIONS, width=15, font=("Arial", 10),
        ).pack(side=tk.LEFT)

        self.preview_var = tk.StringVar()
        tk.Label(
            self,
            textvariable=self.preview_var,
            bg=BG_COLOR_DIALOG,
            fg="#27ae60",
            font=("Arial", 10),
            wraplength=360,
        ).pack(pady=(5, 0))

        self.error_var = tk.StringVar()
        tk.Label(
            self,
            textvariable=self.error_var,
            bg=BG_COLOR_DIALOG,
            fg="#c0392b",
            font=("Arial", 10, "bold"),
            wraplength=360,
        ).pack(pady=(0, 5))

        btn_frame = tk.Frame(self, bg=BG_COLOR_DIALOG)
        btn_frame.pack(pady=(5, 15))

        tk.Button(
            btn_frame,
            text="Confirm",
            command=self._confirm,
            bg=BG_COLOR_CHECKOUT,
            fg="white",
            font=("Arial", 10, "bold"),
            width=10,
            relief=tk.RAISED,
            padx=10,
            pady=6,
        ).grid(row=0, column=0, padx=8)

        tk.Button(
            btn_frame,
            text="Cancel",
            command=self._cancel,
            bg="#7f8c8d",
            fg="white",
            font=("Arial", 10, "bold"),
            width=10,
            relief=tk.RAISED,
            padx=10,
            pady=6,
        ).grid(row=0, column=1, padx=8)

        self.bind("<Return>", lambda e: self._confirm())
        self.bind("<Escape>", lambda e: self._cancel())
        self.protocol("WM_DELETE_WINDOW", self._cancel)

        self.count_var.trace_add("write", self._update_preview)
        self.pattern_var.trace_add("write", self._clear_error)
        self.tco_var.trace_add("write", self._clear_error)
        self._update_preview()

    def _clear_error(self, *_args):
        """Clear the validation error once the user edits a field."""
        self.error_var.set("")

    def _update_preview(self, *_args):
        """Recompute and display the checkout range preview."""
        try:
            count = int(self.count_var.get())
            if count < 1:
                self.preview_var.set("Count must be at least 1.")
                return
            ids = self.generate_ids_fn(self.first_sample_id, count)
            if count == 1:
                self.preview_var.set(f"Will check out: {ids[0]}")
            else:
                suffix = f" ({count} samples)" if count > 10 else ""
                self.preview_var.set(
                    f"Will check out: {ids[0]} \u2192 {ids[-1]}{suffix}"
                )
        except ValueError as exc:
            self.preview_var.set(f"Error: {exc}")
        except Exception:
            self.preview_var.set("Invalid count.")

    def _confirm(self):
        """Validate inputs and invoke the confirm callback."""
        try:
            count = int(self.count_var.get())
            if count < 1:
                return
        except ValueError:
            return
        pattern = self.pattern_var.get().strip()
        tco = self.tco_var.get().strip()
        error = tu.validate_checkout_details(pattern, tco)
        if error:
            self.error_var.set(error)
            return
        self.grab_release()
        self.destroy()
        self.on_confirm_callback(self.first_sample_id, count, pattern, tco)
        self.parent.qr_entry.focus_set()

    def _cancel(self):
        """Cancel checkout and close the dialog."""
        self.grab_release()
        self.destroy()
        self.on_cancel_callback()
        self.parent.qr_entry.focus_set()
