"""
Entry point for Library Organizer application

Usage:
    python -m library_organizer.main <library_path> [output_path]
"""
import argparse
import sys
from pathlib import Path

from library_organizer.core.organizer import DEFAULT_OUTPUT_PATH, LibraryOrganizer


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Convert and rename digital book files.")
    parser.add_argument("library_path", type=Path, help="Folder containing the books")
    parser.add_argument(
        "output_path",
        nargs="?",
        type=Path,
        help=f"Output folder for renamed books (default: {DEFAULT_OUTPUT_PATH})",
    )
    return parser.parse_args()


def main() -> int:
    """Main application entry point"""
    args = parse_args()
    library_path = args.library_path
    output_path = args.output_path

    if not library_path.is_dir():
        print(f"Error: Folder not found: {library_path}")
        return 1

    try:
        organizer = LibraryOrganizer(library_path, output_path)
        organizer.scan_library()
        organizer.export_books(organizer.output_path)
        print(
            f"Processed {organizer.stats['processed']}/{organizer.stats['total']} books; "
            f"converted and renamed {organizer.stats['exported']}; "
            f"duplicates skipped {organizer.stats['duplicates']}; "
            f"failed {organizer.stats['failed']}."
        )
        if organizer.stats['failed']:
            print(f"Failed files: {organizer.output_path / 'Failed'}")
            for failure in organizer.failures:
                print(f"  {failure['file']}: {failure['error']}")
    except KeyboardInterrupt:
        print("\n\nInterrupted by user")
        return 130
    except Exception as exc:
        print(f"\n\nError: {exc}")
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
