import io
import shutil

import pytest
from docx import Document
from docx.shared import Inches

from trimdoc.app import app
from trimdoc.convert import ConversionError, apply_trim, convert, find_libreoffice
from trimdoc.trim_sizes import resolve

needs_lo = pytest.mark.skipif(not find_libreoffice(), reason="LibreOffice not installed")


@pytest.fixture
def sample_docx(tmp_path):
    doc = Document()
    doc.add_heading("Chapter One", 1)
    for i in range(30):
        doc.add_paragraph(f"It was a dark and stormy night, paragraph {i}. " * 5)
    path = tmp_path / "in" / "novel.docx"
    path.parent.mkdir()
    doc.save(path)
    return path


def test_resolve_sizes():
    assert resolve("6x9") == (6.0, 9.0)
    assert resolve("original") is None
    assert resolve("custom", 5.06, 7.81) == (5.06, 7.81)
    with pytest.raises(ValueError):
        resolve("custom", 1, 9)
    with pytest.raises(ValueError):
        resolve("nope")


def test_apply_trim(sample_docx):
    apply_trim(sample_docx, (5.0, 8.0), margin=0.5, gutter=0.25)
    s = Document(sample_docx).sections[0]
    assert s.page_width == Inches(5) and s.page_height == Inches(8)
    assert s.left_margin == Inches(0.5) and s.gutter == Inches(0.25)


def test_margins_too_big(sample_docx):
    with pytest.raises(ConversionError):
        apply_trim(sample_docx, (5.0, 8.0), margin=3)


def test_txt_to_docx(tmp_path):
    src = tmp_path / "notes.txt"
    src.write_text("First paragraph\nstill first.\n\nSecond paragraph.")
    out, _ = convert(src, "docx", (6, 9), 0.75, 0, tmp_path)
    paras = [p.text for p in Document(out).paragraphs]
    assert paras == ["First paragraph still first.", "Second paragraph."]


@needs_lo
def test_docx_to_pdf_and_back(sample_docx, tmp_path):
    pdf, _ = convert(sample_docx, "pdf", (6, 9), 0.75, 0, tmp_path / "a")
    assert pdf.read_bytes().startswith(b"%PDF")
    work = tmp_path / "b"
    work.mkdir()
    shutil.copy(pdf, work / "book.pdf")
    docx, _ = convert(work / "book.pdf", "docx", (5, 8), 0.6, 0, work)
    doc = Document(docx)
    assert doc.sections[0].page_width == Inches(5)
    assert "dark and stormy" in "\n".join(p.text for p in doc.paragraphs)


def test_api_rejects_unknown_type():
    client = app.test_client()
    res = client.post("/api/convert", data={"file": (io.BytesIO(b"x"), "pic.xyz"), "format": "docx"})
    assert res.status_code == 400
    assert "aren't supported" in res.get_json()["error"]


def test_api_converts_txt():
    client = app.test_client()
    res = client.post("/api/convert", data={
        "file": (io.BytesIO(b"Hello reader."), "hi.txt"), "format": "docx", "trim": "5x8",
    })
    assert res.status_code == 200
    assert Document(io.BytesIO(res.data)).sections[0].page_width == Inches(5)
