"""Tests for 3 Baruch's prologue, source numbering and chapter synopses."""

from pathlib import Path

import pytest
from bs4 import BeautifulSoup
from open_canon_site.parser import parse_osis_file
from open_canon_site.scrapers.three_baruch import FILENAME, ROW_COUNTS, parse_book


def _html() -> str:
    """Build source-shaped rows with navigation distinct from the transcribed text.

    Returns:
        A small complete page with one descriptive heading.
    """
    parts = ["<div>Download</div>"]
    fixture = BeautifulSoup(
        (Path(__file__).parent / "fixtures/three_baruch_chapters_2_3.html").read_text(),
        "html.parser",
    )
    for page, count in enumerate(ROW_COUNTS, 1):
        title = f"Chapter {page - 1}." if page > 1 else "Prologue"
        if page == 4:
            title += " The Second Heaven"
        parts.append(f'<div class="fa-chap" id="c{page}">{title}</div>')
        for n in range(1, count + 1):
            row = fixture.select_one(f"#s{page}-{n}")
            if row:
                parts.append(str(row))
                continue
            parts.append(
                f'<div class="fa-row" id="s{page}-{n}"><div class="fa-num">{page}.{n}</div>'
                f'<div class="fa-col" lang="en">Paragraph {n} &amp; words.</div></div>'
            )
    return "".join(parts)


def test_page_numbers_do_not_shift_chapter_titles():
    """A prologue precedes chapter 1 and the heading detail becomes a summary."""
    book = parse_book(_html())
    prologue, first, _, third = book.content[1:5]
    assert prologue.osis_id == ["3Bar.Prologue"]
    assert first.osis_id == ["3Bar.1"]
    assert first.content[0].content == ["Chapter 1"]
    assert first.content[2].content == ["Paragraph 2 & words."]
    assert third.content[0].content == ["Chapter 3"]
    assert third.content[1].content[0].content == ["The Second Heaven"]


@pytest.mark.parametrize("old,new", [("s5-3", "s5-2"), ('id="c18"', 'id="c19"'), ("s6-1", "s6-2")])
def test_source_order(old, new):
    """Reject repeated and missing source addresses."""
    with pytest.raises(ValueError):
        parse_book(_html().replace(old, new))


def test_whole_translation():
    """Retain unnumbered passages, combined numbers and the last doxology."""
    document = Path(__file__).resolve().parents[2] / "open-canon-osis-documents" / FILENAME
    (book,) = parse_osis_file(document).divisions
    assert [c.number for c in book.chapters] == ["", *map(str, range(1, 18))]
    assert sum(len(c.verses) for c in book.chapters) == 76
    assert [(v.number, v.content[0]) for v in book.chapters[0].verses] == [
        (
            "1",
            "A narrative and revelation of Baruch, concerning those ineffable things which he saw by command of God. Bless Thou, O Lord.",
        ),
        (
            "2",
            "A revelation of Baruch, who stood upon the river Gel weeping over the captivity of Jerusalem, when also Abimelech was preserved by the hand of God, at the farm of Agrippa.",
        ),
        ("3", "And he was sitting thus at the beautiful gates, where the Holy of holies lay."),
    ]
    assert book.chapters[4].verses[0].number == "1–8"
    assert any(
        "Noah" in str(c.body) or "Noah" in str([v.content for v in c.verses]) for c in book.chapters
    )
    assert any(v.content[-1].strip().endswith("Amen.") for v in book.chapters[-1].verses)


def test_numbered_verses_in_prologue_and_chapters_are_separate():
    """Split printed inline verse markers while keeping unnumbered prose paragraphs."""
    source = (
        _html()
        .replace(
            'lang="en">Paragraph 1 &amp; words.',
            'lang="en">1. First verse. 2. Second verse. 3. Third verse.',
            1,
        )
        .replace(
            'lang="en">Paragraph 2 &amp; words.',
            'lang="en">1. – 2. Grouped opening. 3. Third verse.',
            1,
        )
    )
    prologue, first = parse_book(source).content[1:3]
    assert [(v.osis_id, v.n) for v in prologue.content[1:]] == [
        (["3Bar.0.1"], "1"),
        (["3Bar.0.2"], "2"),
        (["3Bar.0.3"], "3"),
    ]
    assert [(v.osis_id, v.n) for v in first.content if hasattr(v, "osis_id") and v.osis_id] == [
        (["3Bar.1.1", "3Bar.1.2"], "1–2"),
        (["3Bar.1.3"], "3"),
    ]


def test_printed_verse_boundaries_in_first_and_second_heavens():
    """Restore scan-verified markers missing from the online transcription."""
    book = parse_book(_html())
    second = book.content[3]
    third = book.content[4]
    assert [v.n for v in second.content[1:]] == ["1", "2", "3", "4", "5", "6–7"]
    assert second.content[2].content[0].startswith("which no one")
    assert [v.n for v in third.content[2:]] == [str(n) for n in range(1, 9)]
    assert third.content[5].content[0].startswith("men, whose appearance")
