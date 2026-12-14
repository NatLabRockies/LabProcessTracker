"""
Shared utilities for process tracking applications.
Contains common functions and constants used by both CLI and GUI versions.
"""
import datetime
import csv
import os
import sys
import json
import re
import tempfile

# --- Constants ---
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"
# QR Code Prefixes (compact format for easier printing)
QR_SAMPLE_PREFIX = 'S%:'
QR_PROCESS_PREFIX = 'P%:'
QR_BATCH_PREFIX = 'B%:'
# Bare (unprefixed) sample IDs: YYMM + 2-3 digit counter, hyphen optional,
# e.g. 2601-01, 2601-123 (old format) or 260101, 2601123 (new format).
BARE_SAMPLE_ID_PATTERN = re.compile(r'^\d{4}-?\d{2,3}$')
EXIT_CMD = 'EXIT'
SAVE_CMD = 'SAVE'
UNDO_CMD = 'UNDO'
RESET_USER_CMD = 'RESET'

# --- Process Color Mappings ---
# Default color for unknown processes
DEFAULT_PROCESS_COLOR = "#95a5a6"  # Grey

# Map process names to colors (hex codes for GUI) - loaded from JSON
PROCESS_COLORS = {}
PROCESS_INFO = {}  # Full process information
TRAY_LAYOUTS = {}  # Tray position mappings - loaded from JSON

UNAPPROVED_FOLDER_NAME = "unapproved"

SCAN_LOG_FIELDNAMES = [
    'Timestamp', 'User', 'SampleID', 'ProcessName',
    'TrayID', 'Position', 'SessionID', 'BatchID',
]
# Scan logs created before v0.5.0 name the User column 'Operator'.
LEGACY_USER_FIELD = 'Operator'
GENERATION_FIELDNAMES = ['Timestamp', 'User', 'SampleID', 'Pattern', 'TCO']
CHECKOUT_FIELDNAMES = ['Timestamp', 'User', 'AssignedTo', 'SampleID']


def load_process_data():
    """Load process and tool data from JSON file."""
    # Determine base path - handles both script and PyInstaller .exe
    if getattr(sys, 'frozen', False):
        # Running as compiled executable
        base_path = sys._MEIPASS  # type: ignore[attr-defined]
    else:
        # Running as script
        base_path = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    json_path = os.path.join(base_path, "tools_processes.json")

    try:
        with open(json_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        for tool in data.get('tools', []):
            abbreviated = tool.get('abbreviated', '')
            if abbreviated:
                PROCESS_COLORS[abbreviated] = tool.get('color', DEFAULT_PROCESS_COLOR)
                PROCESS_INFO[abbreviated] = {
                    'tool': tool.get('tool', ''),
                    'process': tool.get('notes', ''),
                    'color': tool.get('color', DEFAULT_PROCESS_COLOR),
                    'is_batch_operation': tool.get('is_batch_operation', False)
                }
    except FileNotFoundError:
        print(f"Warning: tools_processes.json not found at {json_path}")
        print("Using default/empty process configuration.")
    except json.JSONDecodeError as e:
        print(f"Warning: Error parsing tools_processes.json: {e}")
        print("Using default/empty process configuration.")


def load_tray_data():
    """Load tray layout data from JSON file."""
    # Determine base path - handles both script and PyInstaller .exe
    if getattr(sys, 'frozen', False):
        # Running as compiled executable
        base_path = sys._MEIPASS  # type: ignore[attr-defined]
    else:
        # Running as script
        base_path = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    json_path = os.path.join(base_path, "tray_layouts.json")

    try:
        with open(json_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        for tray in data.get('trays', []):
            tray_id = tray.get('tray_id', '')
            if tray_id:
                TRAY_LAYOUTS[tray_id] = tray.get('positions', [])
    except FileNotFoundError:
        print(f"Warning: tray_layouts.json not found at {json_path}")
        print("Tray tracking will not be available.")
    except json.JSONDecodeError as e:
        print(f"Warning: Error parsing tray_layouts.json: {e}")
        print("Tray tracking will not be available.")


# Load process and tray data at module import
load_process_data()
load_tray_data()


def get_log_filename(process_name: str, valid: bool = True) -> str:
    """Return scan log filename; quarantined name if process is unapproved."""
    return (
        f"scan_log_{process_name}.csv"
        if valid
        else f"scan_log_UNAPPROVED_{process_name}.csv"
    )


def get_output_dir(process_name: str, base_outputs: str) -> str:
    """Return base_outputs for valid processes, else the unapproved subfolder."""
    if process_name in PROCESS_COLORS:
        return base_outputs
    return os.path.join(base_outputs, UNAPPROVED_FOLDER_NAME)


# --- Output Directory Logic ---
def get_default_output_dir():
    """Determine the appropriate output directory for log files."""
    project_root = os.path.dirname(
        os.path.dirname(os.path.abspath(__file__))
    )
    project_outputs = os.path.join(project_root, "outputs")
    # Check if running from a temp directory (PyInstaller .exe)
    temp_dirs = [os.environ.get('TEMP'), os.environ.get('TMP')]
    is_temp = any(
        project_root.lower().startswith(td.lower())
        for td in temp_dirs if td
    )
    if os.path.isdir(project_outputs) and not is_temp:
        return project_outputs
    # Fallback to user's Documents
    user_docs = os.path.expanduser(
        r"~\Documents\process_tracking_outputs"
    )
    return user_docs


# --- Input Parsing ---
def parse_input(qr_text: str) -> tuple[str, str] | tuple[None, None]:
    """Parse QR code text and return (type, id), or (None, None) if invalid.

    Supports compact prefixes (S%:, P%:, B%:, T%:). The S%: prefix is
    optional for sample IDs matching ``BARE_SAMPLE_ID_PATTERN``
    (####-##, ####-###, ###### or #######).
    """
    try:
        qr_text = qr_text.strip()

        # Check for compact QR prefixes (include colon for uniqueness)
        if qr_text.startswith(QR_SAMPLE_PREFIX):
            data_id = qr_text[len(QR_SAMPLE_PREFIX):]
            # Reject empty IDs and whitespace after the prefix ("S%: 2601-01")
            if data_id and not data_id[0].isspace():
                return "SAMPLE", data_id
        elif qr_text.startswith(QR_PROCESS_PREFIX):
            data_id = qr_text[len(QR_PROCESS_PREFIX):]
            if data_id:  # Ensure there's an ID after the prefix
                return "PROCESS", data_id
        elif qr_text.startswith(QR_BATCH_PREFIX):
            data_id = qr_text[len(QR_BATCH_PREFIX):].strip()
            if data_id:  # Ensure there's an ID after the prefix
                return "BATCH", data_id
        elif qr_text.startswith("T%:"):
            data_id = qr_text[len("T%:"):]
            if data_id:
                return "TRAY", data_id

        # Bare sample ID (no S%: prefix), with or without hyphen
        if BARE_SAMPLE_ID_PATTERN.match(qr_text):
            return "SAMPLE", qr_text

        return None, None
    except Exception:
        return None, None


# --- Logging Functions ---
def create_log_record(
    username: str,
    process_name: str,
    sample_id: str = "",
    batch_id: str = ""
) -> dict:
    """Create a log record dict with the current timestamp."""
    scan_time = datetime.datetime.now().strftime(DATE_FORMAT)
    return {
        'Timestamp': scan_time,
        'User': username,
        'ProcessName': process_name,
        'SampleID': sample_id,
        'BatchID': batch_id,
    }


def create_log_record_with_tray(
    username: str,
    tray_id: str,
    position: str,
    sample_id: str,
    process_name: str,
    session_id: str = ""
) -> dict:
    """Create a log record dict with tray and position info."""
    scan_time = datetime.datetime.now().strftime(DATE_FORMAT)
    record = {
        'Timestamp': scan_time,
        'User': username,
        'SampleID': sample_id,
        'ProcessName': process_name,
        'TrayID': tray_id,
        'Position': position,
    }
    if session_id:
        record['SessionID'] = session_id
    return record


def _append_scan_records(filepath: str, records: list) -> None:
    """Append records to one scan log, adding missing columns if needed.

    New files get SCAN_LOG_FIELDNAMES. Existing files keep their columns;
    if a record needs a column the file lacks, or older rows are wider than
    the header, the file is rewritten with the missing columns appended.
    """
    rows = []
    if os.path.exists(filepath):
        with open(filepath, newline='', encoding='utf-8-sig') as f:
            rows = [row for row in csv.reader(f) if row]
    if not rows:
        _write_csv_atomic(filepath, SCAN_LOG_FIELDNAMES, records)
        return

    header = rows[0]
    if 'User' not in header and LEGACY_USER_FIELD in header:
        records = [
            {(LEGACY_USER_FIELD if k == 'User' else k): v
             for k, v in r.items()}
            for r in records
        ]
    has_user = 'User' in header or LEGACY_USER_FIELD in header
    fields = header + [
        f for f in SCAN_LOG_FIELDNAMES
        if f not in header and not (f == 'User' and has_user)
    ]
    old_rows = rows[1:]
    needs_rewrite = any(len(row) > len(header) for row in old_rows) or any(
        r.get(f) for r in records for f in fields[len(header):]
    )
    if not needs_rewrite:
        with open(filepath, 'a', newline='', encoding='utf-8') as csvfile:
            csv.DictWriter(
                csvfile, fieldnames=header, extrasaction='ignore'
            ).writerows(records)
        return
    if any(len(row) > len(fields) for row in old_rows):
        raise ValueError(
            f"Unexpected row length in {os.path.basename(filepath)}"
        )
    _write_csv_atomic(
        filepath, fields, [dict(zip(fields, row)) for row in old_rows] + records
    )


def save_log_to_csv(
    log_records: list, outputs_folder: str
) -> tuple[bool, str, list]:
    """Append scan records to the log file of each record's ProcessName.

    Unapproved processes go to the unapproved subfolder of outputs_folder.
    Returns (success, message, unsaved_records); unsaved_records keeps the
    records whose log file could not be written, in their original order.
    """
    if not log_records:
        return False, "No records to save.", []

    groups: dict = {}
    for record in log_records:
        groups.setdefault(record['ProcessName'], []).append(record)

    messages = []
    failed = set()
    for process_name, records in groups.items():
        folder = get_output_dir(process_name, outputs_folder)
        log_file = os.path.join(folder, get_log_filename(
            process_name, valid=process_name in PROCESS_COLORS
        ))
        try:
            os.makedirs(folder, exist_ok=True)
            _append_scan_records(log_file, records)
            messages.append(f"Saved {len(records)} record(s) to {log_file}.")
        except Exception as e:
            failed.add(process_name)
            messages.append(
                f"Could not save {len(records)} record(s) to {log_file}: {e}"
            )

    unsaved = [r for r in log_records if r['ProcessName'] in failed]
    return not failed, " ".join(messages), unsaved


# --- User Management ---
def validate_username(name: str) -> tuple[bool, str]:
    """Validate username; return (True, '') or (False, error_message)."""
    name = name.strip()
    if not name:
        return False, "User name cannot be empty."
    if len(name) < 2:
        return False, "User name must be at least 2 characters."
    if len(name) > 50:
        return False, "User name must be less than 50 characters."
    return True, ""


# --- Session State Helpers ---
def format_log_message(record: dict) -> str:
    """Format a log record into a human-readable terminal message."""
    msg = f"[LOGGED] {record['Timestamp']} | User: '{record['User']}'"

    if 'TrayID' in record and 'Position' in record:
        msg += f" | Tray: '{record['TrayID']}' | Pos: '{record['Position']}'"

    data_id = (
        f"Batch: '{record['BatchID']}'" if record.get('BatchID')
        else f"Sample: '{record['SampleID']}'"
    )
    msg += f" | {data_id} | Process: '{record['ProcessName']}'"

    if 'SessionID' in record:
        msg += f" | Session: {record['SessionID']}"

    return msg


def validate_and_normalize_process(
    process_input: str
) -> tuple[bool, str, str]:
    """Validate process input and normalize to lowercase.

    Returns:
        Tuple of (is_valid, normalized_process, error_message)
    """
    normalized = process_input.lower()
    if normalized not in PROCESS_COLORS:
        error_msg = (
            f"[WARNING] Process '{process_input}' is not implemented "
            "and will be quarantined.\n"
            "Records will be saved to a separate quarantine log file.\n"
            "Contact Rajiv.Daxini@nlr.gov to add this process to "
            "the database."
        )
        return False, normalized, error_msg
    return True, normalized, ""


def is_sample_type(scan_type: str) -> bool:
    """Return True if scan_type is SAMPLE."""
    return scan_type == "SAMPLE"


# --- Tray Mode Logic ---
def validate_tray_ready_for_process(
    tray_position_index: int, total_positions: int
) -> tuple[bool, str]:
    """Return (True, '') if all tray positions are filled/skipped."""
    if tray_position_index < total_positions:
        return (
            False,
            "[ERROR] Complete all tray positions or skip remaining "
            "before scanning process."
        )
    return True, ""


def should_accept_scan_in_tray_mode(
    data_type: str, tray_position_index: int, total_positions: int
) -> tuple[bool, str]:
    """Return (True, '') if the scan type is valid for the current tray state."""
    if is_sample_type(data_type):
        return True, ""
    elif data_type == "PROCESS":
        return validate_tray_ready_for_process(
            tray_position_index, total_positions
        )
    else:
        return (
            False,
            "[ERROR] In tray mode, only SAMPLE or PROCESS QR codes "
            "are accepted."
        )


def create_tray_batch_records(
    username: str,
    tray_id: str,
    tray_samples: list,
    process_name: str,
    session_id: str = "",
) -> list:
    """Create log records for all samples in a single tray."""
    return [
        create_log_record_with_tray(
            username, tray_id, entry["position"], entry["sample_id"],
            process_name, session_id,
        )
        for entry in tray_samples
    ]


# --- Sample Range Logic (substrate generation & checkout) ---
def generate_consecutive_sample_ids(start_id: str, count: int) -> list[str]:
    """Generate count consecutive IDs from start_id.

    Supported formats:
        * ``prefix-NNN`` (e.g. ``2503-015``): the suffix after the last
          hyphen is incremented and the hyphen is kept.
        * Hyphenless ``YYMMNN`` / ``YYMMNNN`` (e.g. ``2503015``): the first
          4 digits are the YYMM prefix and the remaining digits are
          incremented, so the counter never rolls into the YYMM part.

    Zero-padding of the counter is preserved.

    Raises:
        ValueError: If start_id is malformed, count < 1, or range overflows
                    the suffix padding.
    """
    if count < 1:
        raise ValueError(f"Count must be at least 1, got {count}.")
    if "-" in start_id:
        prefix, suffix = start_id.rsplit("-", 1)
        sep = "-"
        if not suffix:
            raise ValueError(
                f"Sample ID '{start_id}' must have a numeric suffix after "
                "the '-' separator (e.g. '2503-015')."
            )
        if not suffix.isdigit():
            raise ValueError(
                f"Suffix '{suffix}' in '{start_id}' is not numeric. "
                "Expected format: prefix-NNN (e.g. '2503-015')."
            )
    elif BARE_SAMPLE_ID_PATTERN.match(start_id):
        prefix, suffix = start_id[:4], start_id[4:]
        sep = ""
    else:
        raise ValueError(
            f"Sample ID '{start_id}' must be 'prefix-NNN' (e.g. '2503-015') "
            "or hyphenless YYMMNNN (e.g. '2503015')."
        )
    pad_len = len(suffix)
    start_num = int(suffix)
    max_num = (10 ** pad_len) - 1
    if start_num + count - 1 > max_num:
        raise ValueError(
            f"Range overflow: '{start_id}' + {count} samples would exceed "
            f"maximum suffix value {max_num} for {pad_len}-digit padding."
        )
    return [
        f"{prefix}{sep}{str(start_num + i).zfill(pad_len)}"
        for i in range(count)
    ]


def get_checkout_log_filename(year: int, month: int) -> str:
    """Return monthly checkout log filename, e.g. checkout_log_2026-04.csv."""
    return f"checkout_log_{year:04d}-{month:02d}.csv"


def get_generation_log_filename(year: int, month: int) -> str:
    """Return monthly generation log filename, e.g. generation_log_2026-04.csv."""
    return f"generation_log_{year:04d}-{month:02d}.csv"  # noqa: E231


def validate_generation_details(pattern: str, tco: str) -> str | None:
    """Return an error message if pattern or TCO is missing, else None."""
    if not (pattern or '').strip():
        return "Required: pattern (Pixel or Module)."
    if not (tco or '').strip():
        return "Required: TCO (e.g. Sz-ITO-20)."
    return None


def validate_checkout_details(assigned_to: str) -> str | None:
    """Return an error message if the checkout recipient is invalid, else None."""
    if not (assigned_to or '').strip():
        return "Required: Assign to (NLR username)."
    is_valid, error = validate_username(assigned_to)
    return None if is_valid else f"Assign to: {error}"


def create_range_records(
    username: str, sample_ids: list, details: dict, timestamp: str = ""
) -> list[dict]:
    """Create one record per sample ID sharing a timestamp, user and details."""
    ts = timestamp or datetime.datetime.now().strftime(DATE_FORMAT)
    return [
        {'Timestamp': ts, 'User': username, 'SampleID': sid, **details}
        for sid in sample_ids
    ]


def _write_csv_atomic(filepath: str, fieldnames: list, rows: list) -> None:
    """Write header + rows to a temp file, then atomically replace filepath.

    The original file is left untouched if writing fails.
    """
    fd, tmp_path = tempfile.mkstemp(
        dir=os.path.dirname(filepath) or '.', suffix='.tmp'
    )
    try:
        with os.fdopen(fd, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.DictWriter(
                csvfile, fieldnames=fieldnames, extrasaction='ignore'
            )
            writer.writeheader()
            writer.writerows(rows)
        os.replace(tmp_path, filepath)
    except BaseException:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
        raise


def _save_monthly_records(
    records: list, outputs_folder: str, fieldnames: list, filename_fn,
    label: str,
) -> tuple[bool, str]:
    """Append records to monthly CSV files (grouped by Timestamp month).

    filename_fn(year, month) names each monthly file; label (e.g. "checkout")
    is used in result messages.
    """
    if not records:
        return False, f"No {label} records to save."

    os.makedirs(outputs_folder, exist_ok=True)

    # Group records by (year, month) derived from each record's Timestamp
    monthly_groups: dict = {}
    for record in records:
        ts = datetime.datetime.strptime(record['Timestamp'], DATE_FORMAT)
        key = (ts.year, ts.month)
        monthly_groups.setdefault(key, []).append(record)

    total_written = 0
    files_written = []
    try:
        # Check every target file before writing any, so an unexpected header
        # in one month does not leave other months partially saved.
        plans = []
        for (year, month), month_records in monthly_groups.items():
            filename = filename_fn(year, month)
            filepath = os.path.join(outputs_folder, filename)
            mode = 'w'
            if os.path.exists(filepath):
                with open(filepath, newline='', encoding='utf-8-sig') as f:
                    existing_fields = csv.DictReader(f).fieldnames
                if existing_fields == fieldnames:
                    mode = 'a'
                elif existing_fields is not None:
                    raise ValueError(
                        f"Unexpected {label} log header in {filename}: "
                        f"{existing_fields}"
                    )
            plans.append((filename, filepath, mode, month_records))

        for filename, filepath, mode, rows in plans:
            if mode == 'a':
                with open(
                    filepath, 'a', newline='', encoding='utf-8'
                ) as csvfile:
                    writer = csv.DictWriter(
                        csvfile, fieldnames=fieldnames, extrasaction='ignore'
                    )
                    writer.writerows(rows)
            else:
                _write_csv_atomic(filepath, fieldnames, rows)
            total_written += len(rows)
            files_written.append(filename)
        return (
            True,
            f"Successfully saved {total_written} {label} record(s) to "
            f"{', '.join(files_written)}."
        )
    except Exception as e:
        return False, f"Could not save {label} log: {e}"


def save_checkout_to_csv(
    records: list, outputs_folder: str
) -> tuple[bool, str]:
    """Append checkout records to monthly checkout_log_YYYY-MM.csv files."""
    return _save_monthly_records(
        records, outputs_folder, CHECKOUT_FIELDNAMES,
        get_checkout_log_filename, "checkout",
    )


def save_generation_to_csv(
    records: list, outputs_folder: str
) -> tuple[bool, str]:
    """Append generation records to monthly generation_log_YYYY-MM.csv files."""
    return _save_monthly_records(
        records, outputs_folder, GENERATION_FIELDNAMES,
        get_generation_log_filename, "generation",
    )
