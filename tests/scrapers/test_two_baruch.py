"""Tests for the Syriac Apocalypse of Baruch scraper."""

from open_canon_site.scrapers.two_baruch import _parse_row, parse_book


def _html() -> str:
    """Build the source's chapter and paragraph layout with its known damaged scan line."""
    parts = []
    for chapter in range(1, 88):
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
