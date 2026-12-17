#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Convert and organize digital book files."""

import re
import shutil
from pathlib import Path

DEFAULT_OUTPUT_DIRECTORY = "Organized_Library"
DEFAULT_OUTPUT_PATH = Path.home() / DEFAULT_OUTPUT_DIRECTORY
COMMON_RUSSIAN_WORDS = frozenset({
    'автор', 'автора', 'авторе', 'авторы', 'книга', 'книге', 'книги',
    'роман', 'рассказ', 'повесть', 'произведение', 'произведения',
    'который', 'которая', 'которые', 'несколько', 'нескольких', 'больше',
    'меньше', 'время', 'человек', 'людей', 'она', 'он', 'они', 'его', 'ее',
    'это', 'этот', 'этого', 'все', 'всем', 'был', 'была', 'были', 'стать',
    'года',
})
AUTHOR_PATTERNS = tuple(re.compile(pattern) for pattern in (
    r'^[А-ЯЁ][а-яё]+\s+[А-ЯЁ][а-яё]+(?:\s+[А-ЯЁ][а-яё]+)?$',
    r'^[А-ЯЁ][а-яё]+\s+[А-ЯЁ]\.\s*[А-ЯЁ]\.$',
    r'^[А-ЯЁ][а-яё]+\s+[А-ЯЁ]\.$',
    r'^[A-Z][a-z]+\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?$',
    r'^[A-Z]\.\s*[A-Z]\.\s*[A-Z][a-z]+$',
    r'^[A-Z][a-z]+\s+[A-Z]\.\s*[A-Z][a-z]+$',
    r'^[А-ЯЁ]\.\s*[А-ЯЁ][а-яё]+$',
    r'^[А-ЯЁ]\.\s*[А-ЯЁ]\.\s*[А-ЯЁ][а-яё]+$',
    r'^[А-ЯЁ][а-яё]+\s+[А-ЯЁ]\.\s*[А-ЯЁ]\.$',
    r'^[A-Za-z][A-Za-z0-9._-]+$',
    r'^[А-ЯЁ][а-яёА-ЯЁ\s]+$',
))


class LibraryOrganizer:
    """Scan, rename, and convert a digital book library."""

    def __init__(self, library_path, output_path=None):
        self.library_path = Path(library_path)
        self.output_path = (
            Path(output_path)
            if output_path
            else DEFAULT_OUTPUT_PATH
        )

        self.books = []
        self.stats = {
            'total': 0,
            'processed': 0,
            'exported': 0,
            'duplicates': 0,
            'failed': 0,
        }
        self.failures = []

    @staticmethod
    def _is_plausible_decoding(text):
        if '\ufffd' in text or '\x00' in text:
            return False

        control_count = sum(
            1
            for char in text
            if (ord(char) < 32 and char not in '\t\n\r\f')
            or 0x7f <= ord(char) <= 0x9f
        )
        return control_count <= max(2, len(text) // 1000)

    def detect_encoding(self, file_path, sample_size=30000):
        """Detect a text file's encoding from a sample."""
        try:
            with open(file_path, 'rb') as f:
                raw_sample = f.read(sample_size)
        except OSError:
            return 'utf-8'

        if raw_sample.startswith(b'\xef\xbb\xbf'):
            return 'utf-8-sig'

        try:
            raw_sample.decode('utf-8')
            return 'utf-8'
        except UnicodeDecodeError as exc:
            if (
                exc.reason == 'unexpected end of data'
                and exc.end == len(raw_sample)
            ):
                try:
                    raw_sample[:exc.start].decode('utf-8')
                    return 'utf-8'
                except UnicodeDecodeError:
                    pass

        encodings = [
            'windows-1251', 'cp1251',
            'koi8-r', 'iso-8859-5',
            'cp866', 'mac-cyrillic',
            'latin-1'
        ]
        best_encoding = 'windows-1251'
        best_score = -1

        for encoding in encodings:
            try:
                decoded = raw_sample.decode(encoding)
                if not self._is_plausible_decoding(decoded):
                    continue

                cyrillic_count = len(re.findall(r'[А-Яа-яЁё]', decoded))
                words = re.findall(r'\b[А-Яа-яЁёA-Za-z]+\b', decoded)
                word_count = len([w for w in words if len(w) > 2])
                common_count = sum(
                    1 for w in words
                    if w.lower() in COMMON_RUSSIAN_WORDS
                )
                score = cyrillic_count * 2 + word_count + common_count * 20

                if score > best_score:
                    best_score = score
                    best_encoding = encoding

            except (UnicodeDecodeError, LookupError):
                continue

        return best_encoding

    def read_file_safe(self, file_path, max_chars=100000):
        """Read a text file using its detected encoding."""
        encoding = self.detect_encoding(file_path)

        try:
            with open(file_path, 'r', encoding=encoding, errors='ignore') as f:
                content = f.read(max_chars)
            return content, encoding
        except (OSError, UnicodeDecodeError):
            try:
                with open(file_path, 'r', encoding='latin-1') as f:
                    content = f.read(max_chars)
                return content, 'latin-1'
            except (OSError, UnicodeDecodeError):
                return "", encoding

    def clean_lines(self, lines):
        """Remove separators and metadata lines from text."""
        clean = []

        for line in lines:
            line = line.strip()

            if len(line) < 2:
                continue

            if re.match(r'^\d+$', line):
                continue

            if self.is_separator_line(line):
                continue

            clean.append(line)

            if len(clean) >= 50:
                break

        return clean

    def is_separator_line(self, line):
        stripped = line.strip()
        return (
            not stripped
            or set(stripped) <= set("-=*~_ ")
            or stripped.startswith(("#", "***", "==="))
        )

    def is_author_name(self, text):
        """Check whether a line resembles an author name."""
        text = text.strip().rstrip('.')

        if len(text) < 2 or len(text) > 60:
            return False

        for pattern in AUTHOR_PATTERNS:
            if pattern.fullmatch(text):
                return True

        return False

    def is_title(self, text):
        text = text.strip().rstrip('.')

        if len(text) < 2 or len(text) > 200:
            return False

        # Long all-uppercase lines are usually table-of-contents entries.
        if text.isupper() and len(text) > 30:
            return False

        # Skip metadata and web addresses.
        if any(x in text.lower() for x in ['@', 'www.', 'http', 'fido', 'copyright']):
            return False

        return True

    def extract_from_filename(self, filename):
        """Extract author and title from a filename."""
        name_clean = filename.replace('.txt', '').replace('.pdf', '')
        name_clean = re.sub(r'^\d+', '', name_clean).strip('_- ')

        # Support common author/title separators.
        for sep in [' - ', '_-_', ' -- ', '--', '_']:
            if sep in name_clean:
                parts = name_clean.split(sep, 1)
                if len(parts) == 2:
                    author = self.normalize_name(parts[0])
                    title = self.normalize_name(parts[1])
                    return author, title

        return "Неизвестный автор", self.normalize_name(name_clean)


    def normalize_name(self, name):
        """Normalize whitespace and separators in a name."""
        name = name.replace('_', ' ').replace('-', ' ')
        name = re.sub(r'\s+', ' ', name).strip()
        words = name.split()
        return ' '.join(word.capitalize() if word.islower() else word for word in words)

    def extract_author_title_pair(self, content, filename):
        """Extract a title and author from leading text or fall back to the filename."""
        lines = self.clean_lines(content.splitlines())

        author = "Неизвестный автор"
        title = "Без названия"
        for index, line in enumerate(lines[:20]):
            if self.is_author_name(line):
                author = self.normalize_name(line)
                for candidate in lines[index + 1:index + 6]:
                    if self.is_title(candidate):
                        title = candidate.strip()
                        break
                break

        if title == "Без названия":
            filename_author, filename_title = self.extract_from_filename(filename)
            if author == "Неизвестный автор":
                author = filename_author
            title = filename_title

        return author, title

    def process_file(self, file_path):
        """Extract a new name for text files; preserve names for other files."""
        filename = file_path.name
        ext = file_path.suffix.lower()

        if ext == '.txt':
            content, _ = self.read_file_safe(file_path)
            if not content or len(content) < 30:
                raise ValueError("File is empty or too short to identify")
            author, title = self.extract_author_title_pair(content, filename)
            author = self.format_author_name(author)
            title = self.format_book_title(title)
            return {
                'author': author,
                'title': title,
                'original_path': str(file_path),
                'relative_path': str(file_path.relative_to(self.library_path)),
                'new_filename': self.generate_filename(author, title, ext),
            }

        return {
            'original_path': str(file_path),
            'relative_path': str(file_path.relative_to(self.library_path)),
            'new_filename': filename,
        }

    def format_author_name(self, author):
        """Format author names for filenames."""
        author = re.sub(r'\.', '', author)
        author = re.sub(r'\s+', ' ', author).strip()
        if author.casefold() == "неизвестный автор":
            return "Неизвестный автор"

        words = author.title().split()
        for index in range(1, len(words)):
            if words[index] in {"И", "Др"}:
                words[index] = words[index].lower()
        return ' '.join(words)

    def format_book_title(self, title):
        """Format book titles in sentence case for filenames."""
        title = re.sub(r'\.', '', title)
        title = re.sub(r'\s+', ' ', title).strip().lower()
        return re.sub(
            r'[А-Яа-яЁёA-Za-z]',
            lambda match: match.group(0).upper(),
            title,
            count=1,
        )

    def generate_filename(self, author, title, ext):
        """Generate a readable filename from an author and title."""
        def clean(s):
            s = re.sub(r'[<>:"/\\|?*]', '', s)
            s = re.sub(r'\s+', ' ', s)
            return s.strip()[:80]

        return (
            f"{clean(self.format_author_name(author))} - "
            f"{clean(self.format_book_title(title))}{ext}"
        )

    def book_identity(self, author, title):
        """Return a normalized identity for duplicate checks."""
        return (
            self.format_author_name(author).casefold(),
            self.format_book_title(title).casefold(),
        )

    def scan_library(self, limit=None):
        """Find all files and prepare text files for renaming."""
        library_root = self.library_path.resolve()
        output_root = self.output_path.resolve()
        failed_root = output_root / "Failed"
        all_files = sorted(
            path
            for path in self.library_path.rglob("*")
            if path.is_file()
            and (
                output_root == library_root
                or output_root not in path.resolve().parents
            )
            and failed_root not in path.resolve().parents
        )
        self.stats['total'] = len(all_files)

        if limit:
            all_files = all_files[:limit]

        for file_path in all_files:
            try:
                book = self.process_file(file_path)
                self.books.append(book)
                self.stats['processed'] += 1
            except (OSError, UnicodeError, ValueError) as exc:
                self.move_to_failed(file_path, exc)

    @staticmethod
    def _unique_path(directory, filename):
        candidate = directory / filename
        stem = candidate.stem
        suffix = candidate.suffix
        index = 2
        while candidate.exists():
            candidate = directory / f"{stem} ({index}){suffix}"
            index += 1
        return candidate

    def move_to_failed(self, source, error, output_dir=None, relative_path=None):
        """Move a source file that could not be processed or converted to Failed."""
        failed_dir = Path(output_dir or self.output_path) / "Failed"
        try:
            destination = failed_dir / (relative_path or source.name)
            destination.parent.mkdir(parents=True, exist_ok=True)
            if destination.exists():
                destination = self._unique_path(destination.parent, destination.name)
            shutil.move(str(source), str(destination))
            self.stats['failed'] += 1
            self.failures.append({
                'file': source.name,
                'path': str(destination),
                'error': str(error),
            })
        except OSError as move_error:
            self.stats['failed'] += 1
            self.failures.append({
                'file': source.name,
                'path': str(source),
                'error': f"{error}; could not move to Failed: {move_error}",
            })

    def export_books(self, output_dir):
        """Convert text files to UTF-8 and move renamed files into the output folder."""
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        existing_books = set()
        for path in output_dir.iterdir():
            if not path.is_file() or path.suffix.lower() != '.txt':
                continue
            parts = path.stem.split(" - ", 1)
            if len(parts) != 2:
                continue
            title = re.sub(r'\s+\(\d+\)$', '', parts[1])
            existing_books.add(self.book_identity(parts[0], title))

        for book in self.books:
            source = Path(book['original_path'])
            suffix = source.suffix.lower()
            candidate = None
            candidate_created = False
            relative_path = Path(book['relative_path'])
            is_text = suffix == '.txt'
            try:
                if is_text:
                    identity = self.book_identity(book['author'], book['title'])
                    if identity in existing_books:
                        self.stats['duplicates'] += 1
                        continue

                original_bytes = source.read_bytes()
                if is_text:
                    encoding = self.detect_encoding(source)
                    text = original_bytes.decode(encoding)
                    exported_bytes = text.encode('utf-8')
                    candidate = self._unique_path(
                        output_dir,
                        f"{Path(book['new_filename']).stem}{suffix}",
                    )
                else:
                    text = None
                    exported_bytes = original_bytes
                    candidate = output_dir / relative_path
                    if candidate.exists():
                        raise FileExistsError(
                            f"Unchanged destination already exists: {candidate}"
                        )
                    candidate.parent.mkdir(parents=True, exist_ok=True)

                with candidate.open('xb') as destination:
                    candidate_created = True
                    destination.write(exported_bytes)
                exported_bytes = candidate.read_bytes()
                if suffix == '.txt':
                    if exported_bytes.decode('utf-8') != text:
                        raise OSError(f"UTF-8 verification failed: {candidate}")
                elif exported_bytes != original_bytes:
                    raise OSError(f"File verification failed: {candidate}")

                source.unlink()
                book['new_filename'] = candidate.name
                book['output_path'] = str(candidate)
                if is_text:
                    existing_books.add(identity)
                self.stats['exported'] += 1
            except (OSError, UnicodeError) as exc:
                if candidate_created:
                    try:
                        if candidate.exists():
                            candidate.unlink()
                    except OSError as cleanup_error:
                        exc = OSError(f"{exc}; could not remove incomplete export: {cleanup_error}")
                self.move_to_failed(source, exc, output_dir, relative_path)