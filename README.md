<img src="https://img.shields.io/badge/version-v0.6.0-blue.svg" alt="Version">

<div align="left">
  <img src="logo/logo_text.jpg" alt="Sample Tracker Logo" width="400">
</div>

# Lab Process Tracker

A tracking application for lab operations with a graphical user interface.
Track processes and sample scans using QR code input, with logs saved to CSV files.

## Start the tracker

After downloading the repository from GitHub, you can run the tracker in multiple ways:

### 1. Run the standalone executable

Navigate to the `exe/dist` folder and double-click the executable:
- **`process_tracker_gui_v<version>.exe`**

### 2. Run the GUI from source

```bash
python src/process_tracker_gui.py
```

No additional installations are required beyond Python.

## How to use
**Sample/Process Tracking:**
1. **Enter your username**
  - Type your NLR username and click "Set" or press Enter
  - Use "Reset" button to change users

2. **Scan a PROCESS QR code** to set the tool/process:
   - This must be done first before scanning any samples
   - The first process scanned determines the log file name
     (e.g., `scan_log_pae_evap.csv`)
   - Valid processes are defined in `tools_processes.json`

3. **Scan SAMPLE QR codes** to log samples under the current process

4. **Switch between processes:**
   - When you scan a new process QR, your current records are saved automatically
   - You will see a notification showing how many records were saved
   - The new process is logged and you can start scanning more samples

**Mode menu:**
- Use the **Mode** menu at the top of the window to switch between
  **Process tracking** (the default), **Substrate generation** and **Checkout**
- The process block shows the active mode: `GENERATION MODE` (teal) or
  `CHECKOUT MODE` (purple)
- Switching modes saves any unsaved generation or checkout records first; if the
  save fails you stay in the current mode
- Modes can't be changed while in tray mode
- **Mode > Start tray…** starts tray mode by choosing a tray ID from
  `tray_layouts.json` (e.g. if a tray QR code is missing or damaged)

**Tray/Platen Tracking:**
- Enter your NLR username as before
- Scan a tray QR code (or use **Mode > Start tray…**) to enter tray mode
- Scan samples according to their position indicated in the tray mode window
  (A1, A2, B1, B2...)
- If needed, type a sample ID in the **Sample ID** box and press Enter or click
  **Add**; manually entered IDs use the same validation as scanned IDs
- You can skip individual positions or skip all remaining positions
- Click **Undo Last** to remove the most recently added sample and return to that
  tray position; undo is unavailable after a process has been logged for that tray
- Once all positions are filled or skipped, scan a single process QR code to associate
  and log all samples with that process
- Repeat for as many trays as you have, logging sample positions and associating a
  process with each tray of samples
- Scan the load QR code to log the time all trays are loaded

**Substrate Generation:**
- Use when substrates are made and labeled
- Choose **Mode > Substrate generation**
- Scan a sample QR code to open the generation dialog; enter the number of
  consecutively-numbered samples (e.g. `50` for samples `2601015` through
  `2601064`)
- Select the pattern (`Pixel` or `Module`) and the TCO as
  `Vendor-TCO-Resistivity` (e.g. `Sz-ITO-20`, `NSG-FTO-7`) from the list, or type
  a custom value; both are required
- Press `SAVE` (or switch mode) to write the records to
  `generation_log_YYYY-MM.csv`
- `UNDO` removes the last generation record while in generation mode

**Substrate Checkout:**
- Use when substrates are handed to another user
- Choose **Mode > Checkout**
- Scan a sample QR code to open the checkout dialog; enter the number of
  consecutively-numbered samples being checked out
- Enter the NLR username the samples are assigned to in **Assign to** (required;
  validated the same way as the login username)
- Press `SAVE` (or switch mode) to write the records to
  `checkout_log_YYYY-MM.csv`
- `UNDO` removes the last checkout record while in checkout mode

Generation and checkout logs with an unexpected header are left unchanged and the
save is reported as an error.

 **Command buttons:**
   - `UNDO` — Remove the last scan (or generation/checkout record) from the session
   - `SAVE` — Save current session scans, or the generation/checkout records in
     those modes
   - `RESET` — Change the user
   - `EXIT` — Exit the tracker (prompts to save if there are unsaved scans,
     generation or checkout records)

**QR Code Format:**
- Process QR codes must contain: `P%:abbreviated_name` (e.g., `P%:pae_evap`)
- Sample QR codes contain only the 7-digit sample ID `YYMMNNN`, with no prefix or
  hyphen (e.g., `2601123`)
  - Legacy labels (`S%:` prefix and/or hyphenated `YYMM-NN` / `YYMM-NNN`) are still
    accepted; IDs are logged exactly as scanned (minus any `S%:` prefix)
- Batch QR codes must contain: `B%:BatchID` (e.g., `B%:BATCH2025-001`)
- Tray QR codes must contain: `T%:TrayID` (e.g., `T%:072266-S-002`)
- The prefixes (`P%:`, `B%:`, and `T%:`) must be uppercase and include the colon
- Process names are case-insensitive (automatically normalized to lowercase)
- Sample IDs and Batch IDs preserve their original case

**Batch vs Sample Logging:**
- **Sample scanning:** Used to log individual samples processed through a tool
- **Batch scanning:** Used to log that an entire batch went through a process; records a
  `BatchID` instead of a `SampleID` (mutually exclusive per scan)

**Process Validation & Quarantine Logging:**

When you scan a process QR code (`P%:process_name`):

- If the process **is listed in `tools_processes.json`**:
  - The process is set and scans are logged to a dedicated CSV file
    (e.g., `scan_log_pae_evap.csv`).
  - The process block is color-coded and the activity log confirms the process/tool.

- If the process **is NOT listed in `tools_processes.json`**:
  - You will see a **WARNING** in the activity log and process block.
  - All scans for this process are logged in a **quarantine CSV file** named
    `scan_log_UNAPPROVED_<process_name>.csv` in the `unapproved/` subfolder of the
    output folder.
  - You can continue logging samples for this process, but records are kept separate
    from approved processes.
  - **Contact Rajiv.Daxini@nlr.gov** to request adding new processes to the database.

## Output

- Logs are saved to tool-specific CSV files (e.g., `scan_log_pae_evap.csv`,
  `scan_log_c60_evap.csv`)
- **Multi-process sessions:** When you switch between different processes, the
  application automatically saves records to the appropriate file for each process
- **Generation log:** Substrate generation records are appended to a monthly file
  (e.g., `generation_log_2026-04.csv`) with columns
  `Timestamp, User, SampleID, Pattern, TCO`
- **Checkout log:** Checkout records are appended to a monthly file
  (e.g., `checkout_log_2026-04.csv`) with columns
  `Timestamp, User, AssignedTo, SampleID`
- Default output locations:
  - **Running from source:** `outputs/` folder in the project directory, if that
    folder exists; otherwise `~/Documents/process_tracking_outputs/`
  - **Running as executable:** `~/Documents/process_tracking_outputs/`
- The output folder is created on first save if it does not exist
- If a log file already exists, new session outputs will be appended

## Key Files and Folders

- **`src/`** - Main application code
- **`exe/dist/`** - Standalone executable
- **`outputs/`** - Output location for CSV logs when running from source (create it
  to use it; not created automatically)
- **`tools_processes.json`** - Central database of all tools/processes
- **`tray_layouts.json`** - Tray position mappings
- **`scripts/`** - QR code generation, UWL population, and build utilities
- **`tests/`** - Test suite

## Requirements

- Python 3.10 or higher

All dependencies are managed via `pyproject.toml`.
No external dependencies required unless using optional features or development tools.

## For Developers

Install the package locally with pip:

```bash
pip install .
```

If you also want to install optional dependencies for building standalone executables
(using PyInstaller), running tests (using pytest), or generating QR codes, use:

```bash
# Install build dependencies (PyInstaller)
pip install .[build]

# Install test dependencies (pytest, pytest-cov)
pip install .[test]

# Install QR code generation dependencies (qrcode, pillow)
pip install .[qr]

# Install all development dependencies (build + test + qr + flake8)
pip install .[dev]
```

#### Building Executable

To build the standalone executable:

```bash
python scripts/create_exe.py
```

The executable will be created in `exe/dist/` directory:
- `process_tracker_gui_v<version>.exe` - GUI version (no console window)

**Note:** You need PyInstaller installed: `pip install .[build]`

#### Running Tests

To run the test suite:

```bash
python scripts/run_tests.py

# Or directly with pytest
pytest tests/ -v

# With coverage report (requires pytest-cov)
pytest tests/ -v --cov --cov-report=term-missing --cov-report=html
```

**Note:** You need to install the test dependencies first: `pip install .[test]`

The test suite covers `tracker_utils.py` and `populate_uwl.py`. The GUI is
validated through manual testing and usage. Coverage reports are generated in
`htmlcov/` — open `htmlcov/index.html` for details.

## Generating QR Codes

Two scripts are provided for QR code generation:

- **`scripts/generate_test_qr_codes.py`** - Create test set with valid/invalid examples
- **`scripts/generate_custom_qr_codes.py`** - Template for generating custom QR codes

Run either script to generate labeled QR code images (requires `pip install .[qr]`):
```bash
python scripts/generate_test_qr_codes.py
```

QR codes are saved to `test_qr_codes/` or `custom_qr_codes/` folders.

## Populating UWL Files

`scripts/populate_uwl.py` writes the scan log time and date into the
corresponding UWL's "Time & Place" item (the "Location" value is left unchanged),
saving a copy of the UWL file. The original file is never modified.

```bash
# Single UWL file
python scripts/populate_uwl.py \
    --uwl path/to/2601015.uwl \
    --scan-log outputs/scan_log_bcp_ag_evap.csv \
    --sample-id 2601015 \
    --process bcp_ag_evap

# Auto-locate UWL from a directory by sample ID
python scripts/populate_uwl.py \
    --uwl-dir path/to/uwl_files/ \
    --scan-log outputs/scan_log_bcp_ag_evap.csv \
    --sample-id 2601015 \
    --process bcp_ag_evap \
    --output-dir ./populated/
```

Output is written to `{stem}_populated.uwl` in the same directory as the input
file (or `--output-dir` if specified). Note: The process name must match the process
object's name in the UWL file exactly.
