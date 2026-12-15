from pathlib import Path

import pytest

from jd_match.extract import extract_text

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.mark.parametrize("name", ["sample.pdf", "sample.docx", "sample.txt"])
def test_extracts_text(name: str) -> None:
    text = extract_text(name, (FIXTURES / name).read_bytes())
    assert "Python developer with PostgreSQL experience" in text


def test_collapses_whitespace() -> None:
    text = extract_text("sample.txt", (FIXTURES / "sample.txt").read_bytes())
    assert text == "Ada Lovelace - Python developer with PostgreSQL experience\nSkills: python, sql"


def test_bad_utf8_is_replaced() -> None:
    assert extract_text("cv.md", b"caf\xe9") == "caf�"


@pytest.mark.parametrize("name", ["cv.pdf", "cv.docx"])
def test_corrupt_file_raises_value_error(name: str) -> None:
    with pytest.raises(ValueError, match="not a valid"):
        extract_text(name, b"not really a document")


def test_unsupported_extension() -> None:
    with pytest.raises(ValueError, match=r"\.rtf"):
        extract_text("cv.rtf", b"data")
