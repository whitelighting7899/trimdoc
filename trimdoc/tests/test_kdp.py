import json

import pytest
from docx import Document
from docx.shared import Inches

from trimdoc import kdp
from trimdoc.app import app
from trimdoc.convert import convert, find_libreoffice

needs_lo = pytest.mark.skipif(not find_libreoffice(), reason="LibreOffice not installed")


@pytest.mark.parametrize("pages,margin", [(24, 0.375), (150, 0.375), (151, 0.5), (300, 0.5),
                                          (301, 0.625), (600, 0.75), (828, 0.875)])
def test_inside_margin(pages, margin):
    assert kdp.inside_margin(pages) == margin


def test_cover_size_6x9_300_pages_white():
    c = kdp.cover_size((6, 9), 300, "white")
    assert c["spine"] == 0.676
    assert c["width"] == round(0.125 + 6 + 300 * 0.002252 + 6 + 0.125, 3)
    assert c["height"] == 9.25
    assert c["spine_text"] is True


def test_thin_book_has_no_spine_text():
    assert kdp.cover_size((5, 8), 60)["spine_text"] is False


def test_check_flags_problems():
    assert kdp.check((6, 9), 200, 0.5) == []
    problems = kdp.check((5.83, 8.27), 10, 0.1, "color")
    assert len(problems) == 3  # odd size, too few pages, margins too small
    assert any("at most 600" in p for p in kdp.check((6, 9), 700, 0.5, "color"))


def test_cover_api():
    res = app.test_client().post("/api/cover", data={"trim": "5x8", "pages": "200", "paper": "cream"})
    data = res.get_json()
    assert res.status_code == 200
    assert data["spine"] == 0.5 and data["problems"] == []


def test_cover_api_needs_pages():
    res = app.test_client().post("/api/cover", data={"trim": "5x8", "pages": ""})
    assert res.status_code == 400


@needs_lo
def test_kdp_mode_sets_gutter_for_page_count(tmp_path):
    doc = Document()
    for i in range(900):
        doc.add_paragraph(f"Line {i} of a long chapter that goes on and on. " * 6)
    src = tmp_path / "long.docx"
    doc.save(src)

    out, report = convert(src, "docx", (5, 8), 0.25, 0, tmp_path / "w", platform="kdp")
    assert report["pages"] > 150
    assert report["inside_margin"] >= kdp.inside_margin(report["pages"])
    s = Document(out).sections[0]
    assert s.left_margin + s.gutter >= Inches(kdp.inside_margin(report["pages"]) - 0.001)
    json.dumps(report)  # must fit in a response header
