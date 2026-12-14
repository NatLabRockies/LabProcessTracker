"""
Generate custom QR codes for the process tracker application.

Edit the lists in main() and run the script to generate labeled QR code images.
For testing edge cases, see generate_test_qr_codes.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from qr_utils import generate_qr_with_label  # noqa: E402


def main():
    project_root = Path(__file__).parent.parent
    output_dir = project_root / "custom_qr_codes"
    output_dir.mkdir(exist_ok=True)

    print(f"Generating CUSTOM QR codes in: {output_dir}\n")

    # Sample format: YYMMNNN where YY=year, MM=month, NNN=sample number.
    # No prefix needed (S%: is optional and kept only for old labels).
    samples = [
        ("2601001", "Sample: 2601001", "sample_2601001.png"),
        # ("2601002", "Sample: 2601002", "sample_2601002.png"),
    ]

    # Format: B%:BATCH_ID
    batches = [
        ("B%:1234", "Batch: 1234", "batch_1234.png"),
        # ("B%:5678", "Batch: 5678", "batch_5678.png"),
    ]

    # Format: P%:process_abbreviation (must match tools_processes.json)
    processes = [
        ("P%:ftlb234_spinbox", "Spincoating", "process_spincoating.png"),
        # ("P%:c215ss_jv", "JV Measurement", "process_jv.png"),
    ]

    # Format: T%:TRAY_ID
    trays = [
        # ("T%:066726-S-XXX", "Tray: 066726-S-XXX (2x2)", "tray_2x2.png"),
    ]

    commands = [
        # ("SAVE", "Command: SAVE", "command_SAVE.png"),
        # ("UNDO", "Command: UNDO", "command_UNDO.png"),
        # ("EXIT", "Command: EXIT", "command_EXIT.png"),
        # ("RESET", "Command: RESET", "command_RESET.png"),
    ]

    sections = [
        ("Samples", samples),
        ("Batches", batches),
        ("Processes", processes),
        ("Trays", trays),
        ("Commands", commands),
    ]

    total_count = 0
    for label, items in sections:
        if not items:
            continue
        print(f"=== Generating {label} ===")
        for data, qr_label, filename in items:
            generate_qr_with_label(data, qr_label, filename, output_dir)
            total_count += 1
        print()

    print(f"✓ Generated {total_count} custom QR codes successfully!\n")
    print(f"Location: {output_dir}")


if __name__ == "__main__":
    main()
