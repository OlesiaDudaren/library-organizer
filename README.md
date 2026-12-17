# Library Organizer

A command-line tool that converts text books to UTF-8 and renames book files using their author and title.

## Features

- Recursively scans all files in the input folder.
- Detects common text encodings and converts successfully decoded `.txt` books to UTF-8.
- Uses author and title from text files, falling back to filenames when needed, to rename `.txt` files.
- Moves all non-`.txt` files unchanged, preserving their filenames and relative subfolder paths.
- Moves successfully processed `.txt` files into the output folder with normalized author-title filenames.
- Moves files that cannot be processed or converted into the output folder's `Failed` subfolder, preserving their original contents.
- Skips books whose normalized author and title match an existing organized book or an earlier book in the same run.

## Requirements

- Python 3.7 or later.
- The application uses only the Python standard library. `requirements.txt` contains optional test dependencies.

## Installation

```bash
python -m venv .venv

# Windows
.venv\Scripts\activate

# Linux/macOS
source .venv/bin/activate

# Optional: install dependencies for running tests
python -m pip install -r requirements.txt
```

## Usage

Run the organizer with a library folder:

```bash
python -m library_organizer.main "/path/to/books"
```

Optionally provide an output root:

```bash
python -m library_organizer.main "/path/to/books" "/path/to/output"
```

By default, the output folder is `Organized_Library` in your home folder. You can provide a different output folder. For example, on Windows:

```powershell
python -m library_organizer.main "F:\Books\Library" "D:\Organized"
```

This writes outputs to `D:\Organized`. Without the second argument, outputs go to `%USERPROFILE%\Organized_Library`, outside this source project.

## Output

The output folder contains successfully converted and renamed books. Failed files are placed in its `Failed` subfolder.

Filenames use normalized author names and sentence-case titles, for example `Роберт Хайнлайн - Бездна второе слово и другие.txt`.

## Project layout

```text
library-organizer/
├── library_organizer/
│   ├── __init__.py
│   ├── main.py
│   ├── core/
│   │   ├── __init__.py
│   │   └── organizer.py
├── tests/
│   ├── __init__.py
│   └── test_organizer.py
├── requirements.txt
└── README.md
```

## Tests

```bash
python -m pytest -q
```
