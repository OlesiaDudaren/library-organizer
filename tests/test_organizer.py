from pathlib import Path

from library_organizer.core.organizer import DEFAULT_OUTPUT_PATH, LibraryOrganizer


def test_default_output_is_in_user_home(tmp_path):
    library = tmp_path / "books"
    library.mkdir()

    organizer = LibraryOrganizer(library)

    assert organizer.output_path == DEFAULT_OUTPUT_PATH
    assert organizer.output_path.parent == Path.home()
    assert organizer.output_path.name == "Organized_Library"


def test_extract_from_filename(tmp_path):
    organizer = LibraryOrganizer(tmp_path)

    author, title = organizer.extract_from_filename("Толстой Л.Н. - Война и мир.txt")

    assert author == "Толстой Л.Н."
    assert title == "Война И Мир"


def test_generated_filenames_use_sentence_case_without_periods(tmp_path):
    organizer = LibraryOrganizer(tmp_path)

    filename = organizer.generate_filename(
        "РОБЕРТ ХАЙНЛАЙН",
        "БЕЗДНА ВТОРОЕ СЛОВО И ДРУГИЕ",
        ".txt",
    )

    assert filename == "Роберт Хайнлайн - Бездна второе слово и другие.txt"
    assert organizer.generate_filename("Г. Адамов", "Изгнание владыки", ".txt") == (
        "Г Адамов - Изгнание владыки.txt"
    )


def test_processed_filename_metadata_is_normalized(tmp_path):
    source = tmp_path / "book.txt"
    source.write_text(
        "Роберт Хайнлайн\nБЕЗДНА второе СЛОВО и ДРУГИЕ\n\n"
        + ("Продолжение текста книги. " * 5),
        encoding="utf-8",
    )
    organizer = LibraryOrganizer(tmp_path)

    book = organizer.process_file(source)

    assert book["author"] == "Роберт Хайнлайн"
    assert book["title"] == "Бездна второе слово и другие"
    assert book["new_filename"] == "Роберт Хайнлайн - Бездна второе слово и другие.txt"


def test_detect_encoding_accepts_utf8_sample_cut_mid_character(tmp_path):
    source = tmp_path / "utf8.txt"
    source.write_text("Это русский текст", encoding="utf-8")
    organizer = LibraryOrganizer(tmp_path)

    assert organizer.detect_encoding(source, sample_size=5) == "utf-8"


def test_encoding_sanity_check_rejects_control_character_garble(tmp_path):
    organizer = LibraryOrganizer(tmp_path)
    mojibake = "Большинство".encode("utf-8").decode("iso8859-5")

    assert organizer._is_plausible_decoding("Русский текст и книга")
    assert not organizer._is_plausible_decoding(mojibake)
    assert not organizer._is_plausible_decoding("Текст" + "\x82" * 10)


def test_extract_author_and_lowercase_title_from_book_front_matter(tmp_path):
    organizer = LibraryOrganizer(tmp_path)
    content = 'Г. Адамов\nИзгнание владыки\n\nИздательство ЦК ЛКСМУ "Молодь"\n'

    author, title = organizer.extract_author_title_pair(
        content,
        "adamov2.txt",
    )

    assert author == "Г. Адамов"
    assert title == "Изгнание владыки"


def test_scan_library_is_recursive_and_quiet(tmp_path, capsys):
    library = tmp_path / "library"
    nested = library / "nested"
    nested.mkdir(parents=True)
    (nested / "book.txt").write_text(
        "Лев Толстой\nВойна и мир\n\nКнига о жизни.",
        encoding="utf-8",
    )

    organizer = LibraryOrganizer(library)
    organizer.scan_library()

    assert organizer.stats["total"] == 1
    assert organizer.stats["processed"] == 1
    assert capsys.readouterr().out == ""


def test_export_converts_text_to_utf8_and_moves_it_without_catalog(tmp_path):
    library = tmp_path / "library"
    output = tmp_path / "organized"
    library.mkdir()
    source = library / "book.txt"
    original_text = "Лев Толстой\nВойна и мир\n\n" + ("Книга о жизни. " * 5)
    source.write_bytes(original_text.encode("cp1251"))

    organizer = LibraryOrganizer(library)
    organizer.scan_library()
    organizer.export_books(output)

    exported = output / "Лев Толстой - Война и мир.txt"
    assert exported.read_text(encoding="utf-8") == original_text
    assert not source.exists()
    assert organizer.stats["exported"] == 1
    assert not list(output.glob("*.csv"))
    assert not list(output.glob("*.json"))


def test_non_text_files_move_unchanged_with_original_names_and_paths(tmp_path):
    library = tmp_path / "library"
    output = tmp_path / "organized"
    nested = library / "subfolder"
    nested.mkdir(parents=True)
    files = {
        "book.mobi": b"\x00mobi\xff",
        "scan.pdf": b"%PDF-\x80\xff",
        "archive.epub": b"PK\x03\x04\xff",
    }
    for filename, contents in files.items():
        (nested / filename).write_bytes(contents)

    organizer = LibraryOrganizer(library, output)
    organizer.scan_library()
    organizer.export_books(output)

    for filename, contents in files.items():
        exported = output / "subfolder" / filename
        assert exported.read_bytes() == contents
        assert not (nested / filename).exists()
    assert organizer.stats["total"] == len(files)
    assert organizer.stats["exported"] == len(files)


def test_export_moves_undecodable_text_to_failed_unchanged(tmp_path):
    library = tmp_path / "library"
    output = tmp_path / "organized"
    library.mkdir()
    text = "Лев Толстой\nВойна и мир\n\n" + ("Книга о жизни. " * 3000)
    source = library / "book.txt"
    source.write_bytes(text.encode("cp1251") + b"\x98")

    organizer = LibraryOrganizer(library)
    organizer.scan_library()
    organizer.export_books(output)

    failed = output / "Failed" / "book.txt"
    assert failed.read_bytes() == text.encode("cp1251") + b"\x98"
    assert not source.exists()
    assert organizer.stats["exported"] == 0
    assert organizer.stats["failed"] == 1
    assert organizer.failures[0]["file"] == "book.txt"
    assert organizer.failures[0]["path"] == str(failed)


def test_export_skips_book_already_in_output_folder(tmp_path):
    library = tmp_path / "library"
    output = tmp_path / "organized"
    library.mkdir()
    output.mkdir()
    content = "Роберт Хайнлайн\nБездна второе слово и другие\n\n" + ("Текст книги. " * 5)
    source = library / "book.txt"
    source.write_text(content, encoding="utf-8")
    existing = output / "Роберт Хайнлайн - Бездна второе слово и другие.txt"
    existing.write_text(content, encoding="utf-8")

    organizer = LibraryOrganizer(library)
    organizer.scan_library()
    organizer.export_books(output)

    assert source.exists()
    assert organizer.stats["duplicates"] == 1
    assert organizer.stats["exported"] == 0
    assert list(output.iterdir()) == [existing]


def test_export_skips_duplicate_book_within_same_run(tmp_path):
    library = tmp_path / "library"
    output = tmp_path / "organized"
    library.mkdir()
    content = "Роберт Хайнлайн\nБездна второе слово и другие\n\n" + ("Текст книги. " * 5)
    (library / "first.txt").write_text(content, encoding="utf-8")
    duplicate = library / "second.txt"
    duplicate.write_text(content, encoding="utf-8")

    organizer = LibraryOrganizer(library)
    organizer.scan_library()
    organizer.export_books(output)

    assert organizer.stats["exported"] == 1
    assert organizer.stats["duplicates"] == 1
    assert duplicate.exists()
