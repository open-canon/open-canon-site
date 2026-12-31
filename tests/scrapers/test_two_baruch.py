"""Tests for the Syriac Apocalypse of Baruch scraper."""

from pathlib import Path

from bs4 import BeautifulSoup
from open_canon_site.scrapers.two_baruch import _parse_row, parse_book


def _html() -> str:
    """Build the source's chapter and paragraph layout with its known damaged scan line."""
    parts = []
    fixture = BeautifulSoup(
        (Path(__file__).parent / "fixtures/two_baruch_verse_repairs.html").read_text(),
        "html.parser",
    )
    for chapter in range(1, 88):
        source_heading = fixture.select_one(f"#c{chapter}")
        if source_heading:
            parts.append(str(source_heading))
            for row in source_heading.find_next_siblings("div"):
                if "fa-chap" in row.get("class", []):
                    break
                if "fa-row" in row.get("class", []):
                    parts.append(str(row))
            continue
        parts.append(f'<div class="fa-chap" id="c{chapter}">Chapter {chapter}.</div>')
        body = "1. First verse. 2. Second verse."
        if chapter == 6:
            body = (
                "1. And I was grieving over Zion. And lo! suddenly a strong spirit. "
                "And I beheld, and lo! four angels. And another angel began to descend. "
                "For I am first sent to speak."
            )
        if chapter == 53:
            body = (
                "And when I had said these things a cloud was lili-l ascending. "
                "And I saw the cloud passing. And it came to pass after these things that that cloud. "
                "And I saw that there was not one and the same likeness. "
                "For in the first beginning they were black. Now this was done twelve times. "
                "And it came to pass at the end of the cloud."
            )
        if chapter == 27:
            body = (
                "1. – 4. And He answered and said unto me: Into twelve parts is that time divided, "
                "and each one is reserved. begin- [the text from here to verse is missing: 5. 6. "
                "the scan could not be read] in the fifth part famine."
            )
        parts.append(
            f'<div class="fa-row" id="s{chapter}-1"><div class="fa-col" lang="en">{body}</div></div>'
        )
        if chapter == 53:
            parts.append(
                '<div class="fa-row" id="s53-2"><div class="fa-col" lang="en">'
                "And after these things I saw how that lightning. Now that lightning shone exceedingly. "
                "And it took hold of the whole earth. And I saw after these things, and lo! twelve rivers. "
                "And by reason of my fear I awoke. this Purpose.</div></div>"
            )
        if chapter == 27:
            parts.append(
                '<div class="fa-row" id="s27-2"><div class="fa-col" lang="en">'
                "15. For some shall leave out some of their own.</div></div>"
            )
    return "".join(parts)


def test_chapter_27_gap_is_restored_and_verses_split():
    """Restore the public-domain Charles text and retain the wanting verse."""
    book = parse_book(_html())
    chapter = book.content[27]
    verses = [item for item in chapter.content if getattr(item, "osis_id", None)]
    assert [verse.n for verse in verses] == [str(n) for n in range(1, 16)]
    assert [verse.osis_id for verse in verses] == [[f"2Bar.27.{n}"] for n in range(1, 16)]
    assert "second part" in verses[2].content[0]
    assert "fourth part" in verses[4].content[0]
    assert verses[7].content == ["[Wanting.]"]
    assert "the scan could not be read" not in " ".join(v.content[0] for v in verses)


def test_complete_source_has_87_chapters():
    """Preserve all chapters, including the epistle to the nine and a half tribes."""
    book = parse_book(_html())
    assert len(book.content) - 1 == 87
    assert book.content[-1].osis_id == ["2Bar.87"]


def test_numbered_range_and_later_row_keep_source_ids():
    """Printed numbers identify a range and do not restart in a later row."""
    ranged = _parse_row("6. 7. Combined text.", 5)[0]
    later = _parse_row("8. Next text.", 5)[0]
    assert ranged.n == "6–7"
    assert ranged.osis_id == ["2Bar.5.6", "2Bar.5.7"]
    assert later.osis_id == ["2Bar.5.8"]


def test_printed_boundaries_are_restored_across_source_rows():
    """Previously missing numbers now identify the printed verse beginnings."""
    book = parse_book(_html())
    samples = {
        (13, 4): "So that, if ever",
        (13, 11): "But now, ye peoples",
        (21, 12): "Thou knowest where",
        (21, 19): "How long will",
        (29, 2): "For at that time",
        (31, 2): "And they all assembled",
        (44, 2): "‘Behold, I go",
        (45, 1): "‘Do ye therefore",
        (48, 48): "[‘ But now",
        (54, 4): "(Thou) who revealest",
        (56, 2): "And the Mighty One",
        (62, 6): "And Salmanasar",
        (68, 3): "Nevertheless, they will be saved",
        (77, 20): "And I called the eagle",
        (84, 6): "Lo! I also say",
    }
    for (chapter, number), prefix in samples.items():
        verse = next(
            item
            for item in book.content[chapter].content
            if getattr(item, "osis_id", []) == [f"2Bar.{chapter}.{number}"]
        )
        assert verse.content[0].startswith(prefix)
    chapter84 = book.content[84]
    verse5 = next(v for v in chapter84.content if getattr(v, "osis_id", []) == ["2Bar.84.5"])
    assert verse5.content[0].endswith("for ye have forsaken the law.")
    for chapter in (13, 21, 29, 31, 44, 45, 48, 54, 56, 62, 68, 77, 84):
        numbers = [
            int(osis_id.rsplit(".", 1)[-1])
            for item in book.content[chapter].content
            for osis_id in getattr(item, "osis_id", [])
            if osis_id.startswith(f"2Bar.{chapter}.")
        ]
        assert numbers == list(range(1, max(numbers) + 1))
