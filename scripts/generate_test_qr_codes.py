"""
Generate QR code images for testing the process tracker application.
Creates a minimal set of valid and invalid QR codes to test all edge cases.

This script generates test QR codes with labels for easy identification.
For generating custom QR codes, see generate_custom_qr_codes.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from qr_utils import generate_qr_with_label  # noqa: E402


# (section_label, [(data, qr_label, filename), ...])
# Sample format: bare YYMMNNN (new) or YYMM-NN/NNN (old); S%: prefix optional.
# Batch: B%:NNNN. Process: P%:abbr. Tray: T%:ID.
_SECTIONS = [
    ("Valid Samples - new format (2)", [
        ("2601001", "Sample: 2601001", "sample_2601001.png"),
        ("2601002", "Sample: 2601002", "sample_2601002.png"),
    ]),
    ("Valid Samples - old format (3)", [
        ("2512-99", "Sample: 2512-99", "sample_2512-99.png"),
        ("S%:2601-01", "Sample: S%:2601-01", "sample_2601-01.png"),
        ("S%:2601-02", "Sample: S%:2601-02", "sample_2601-02.png"),
    ]),
    ("Valid Batch (1)", [
        ("B%:1234", "Batch: 1234", "batch_1234.png"),
    ]),
    ("Valid Processes (3)", [
        ("P%:pae_evap", "Process: PAE evaporation", "process_pae_evap.png"),
        ("P%:c60_evap", "Process: C60 evaporation", "process_c60_evap.png"),
        ("P%:bcp_ag_evap", "Process: BCP/Ag evaporation", "process_bcp_ag_evap.png"),
    ]),
    ("Valid Trays (2)", [
        ("T%:066726-S-001", "Tray: 066726-S-001 (2x2)", "tray_066726_2x2.png"),
        ("T%:072266-S-001", "Tray: 072266-S-001 (5x5)", "tray_072266_5x5.png"),
    ]),
    ("Invalid QR Codes (edge cases)", [
        ("X%:2601-01", "BAD: Invalid Prefix", "bad_invalid_prefix.png"),
        ("26011", "BAD: Sample ID Too Short", "bad_short_sample_id.png"),
        ("S%2601-01", "BAD: Missing Colon", "bad_missing_colon.png"),
        ("S%:", "BAD: Empty ID", "bad_empty_id.png"),
        ("P%:fake_process", "BAD: Unapproved Process", "bad_unapproved_process.png"),
        ("S%: 2601-01", "BAD: Space After Prefix", "bad_space_in_id.png"),
        ("RANDOM TEXT", "BAD: Invalid Format", "bad_random_text.png"),
    ]),
]


def main():
    project_root = Path(__file__).parent.parent
    output_dir = project_root / "test_qr_codes"
    output_dir.mkdir(exist_ok=True)

    print(f"Generating TEST QR codes in: {output_dir}\n")
    print("This is a minimal test set. "
          "For custom QR codes, use generate_custom_qr_codes.py\n")

    for label, items in _SECTIONS:
        print(f"=== {label} ===")
        for data, qr_label, filename in items:
            generate_qr_with_label(data, qr_label, filename, output_dir)
        print()

    print("\u2713 All TEST QR codes generated successfully!\n")
    print(f"Location: {output_dir}")
    print(f"Total files: {len(list(output_dir.glob('*.png')))} PNG images\n")
    print("To generate custom QR codes, "
          "edit and run generate_custom_qr_codes.py")


if __name__ == "__main__":
    main()
