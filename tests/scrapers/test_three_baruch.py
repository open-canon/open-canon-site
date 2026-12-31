"""Regression checks for the Hughes 3 Baruch transcription and verse boundaries."""

import re
from pathlib import Path

import pytest
from bs4 import BeautifulSoup
from open_canon_site.parser import parse_osis_file
from open_canon_site.scrapers._osis import normalize_whitespace
from open_canon_site.scrapers.three_baruch import FILENAME, parse_book
from open_canon_site.scrapers.three_baruch_boundaries import VERSE_STARTS

FIXTURE = Path(__file__).parent / "fixtures/three_baruch_source.html"


def _html() -> str:
    """Read the source-shaped fixture for all 18 pages.

    Returns:
        The HTML fixture.
    """
    return FIXTURE.read_text()


def test_page_numbers_do_not_shift_chapter_titles():
    """A prologue precedes chapter 1 and heading detail becomes a summary."""
    book = parse_book(_html())
    prologue, first, _, third = book.content[1:5]
    assert prologue.osis_id == ["3Bar.Prologue"]
    assert first.osis_id == ["3Bar.1"]
    assert first.content[0].content == ["Chapter 1"]
    assert first.content[2].content[0].startswith("Lord, why didst Thou")
    assert third.content[0].content == ["Chapter 3"]
    assert third.content[1].content[0].content == ["The Second Heaven"]


@pytest.mark.parametrize("old,new", [("s5-3", "s5-2"), ('id="c18"', 'id="c19"'), ("s6-1", "s6-2")])
def test_source_order(old, new):
    """Reject repeated and missing source addresses."""
    with pytest.raises(ValueError):
        parse_book(_html().replace(old, new))


def test_whole_translation():
    """Render the three-verse prologue, 17 chapters and final doxology."""
    document = Path(__file__).resolve().parents[2] / "open-canon-osis-documents" / FILENAME
    (book,) = parse_osis_file(document).divisions
    assert [c.number for c in book.chapters] == ["", *map(str, range(1, 18))]
    assert len(book.chapters[0].verses) == 3
    assert sum(len(c.verses) for c in book.chapters) == 129
    assert book.chapters[0].verses[0].content[0].startswith("A narrative and revelation")
    assert any(v.content[-1].strip().endswith("Amen.") for v in book.chapters[-1].verses)


def test_numbered_verses_preserve_source_readings_and_reference_ids():
    """Every chapter uses consecutive IDs and the selected reference boundaries."""
    book = parse_book(_html())
    for chapter, anchors in VERSE_STARTS.items():
        verses = [v for v in book.content[chapter + 1].content if getattr(v, "osis_id", [])]
        assert len(verses) == len(anchors)
        for number, (verse, anchor) in enumerate(zip(verses, anchors, strict=True), 1):
            assert verse.osis_id == [f"3Bar.{chapter}.{number}"]
            assert verse.n == str(number)
            assert verse.content[0].startswith(anchor)
    second = book.content[3]
    assert second.content[2].content[0].startswith("And he took me and led me to the first heaven")
    chapter4 = book.content[5]
    verses4 = [v for v in chapter4.content if getattr(v, "osis_id", [])]
    assert verses4[8].content[0].startswith("[And I Baruch")
    chapter8 = book.content[9]
    assert chapter8.content[-1].content[0].startswith("For, as we said before")


def test_missing_anchor_is_rejected():
    """Do not silently assign verse numbers after source wording changes."""
    with pytest.raises(ValueError, match="verse anchor missing"):
        parse_book(
            _html().replace("And he took me and led me to the first heaven", "Changed source")
        )


def test_verse_segmentation_preserves_the_source_text():
    """Rejoin every verse and compare it with the source apart from verse labels."""
    book = parse_book(_html())
    soup = BeautifulSoup(_html(), "html.parser")
    for chapter in range(1, 18):
        rows = soup.select(f'div.fa-row[id^="s{chapter + 1}-"] .fa-col[lang="en"]')
        source = " ".join(normalize_whitespace(row.get_text()) for row in rows)
        source = re.sub(r"(?<![\w.])\d{1,3}\.(?:\s*[–-]\s*\d{1,3}\.)?\s*", "", source)
        verses = [v for v in book.content[chapter + 1].content if getattr(v, "osis_id", [])]
        assert normalize_whitespace(" ".join(v.content[0] for v in verses)) == source
