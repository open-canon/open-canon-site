"""Tests for the Questions of Bartholomew scraper."""

from open_canon_site.scrapers.gospel_of_bartholomew import parse_book


def _source() -> str:
    """Build the relevant part of the source page."""
    return """<p>Greek. 1 After the resurrection from the dead of our Lord Jesus Christ, Main Greek opening.</p>
<p>2 Greek continuation.</p>
<p>3 Om.</p>
<p>Slavonic . 1 Alternate opening.</p>
<p>2 Alternate continuation.</p>
<p>Latin 2. Alternate Latin reading.</p>
<p>Greek . 4 Main Greek continuation.</p>
<p>II</p><p>1 Mary section.</p>
<p>III</p><p>1 Abyss section.</p><p>2 Main reading (Lat. 2, alternate phrase) continues.</p>
<p>IV</p><p>1 Satan section.</p>
<p>VI</p><p>1 Sin section.</p>
<p>THE BOOK OF THE RESURRECTION OF CHRIST BY BARTHOLOMEW THE APOSTLE</p>"""


def test_questions_sections_and_opening_variants_are_preserved():
    """Keep the Greek opening in the text and the Slavonic/Latin readings in one note."""
    book = parse_book(_source())
    assert [chapter.osis_id for chapter in book.content[1:]] == [
        ["GosBarth.1"],
        ["GosBarth.2"],
        ["GosBarth.3"],
        ["GosBarth.4"],
        ["GosBarth.6"],
    ]
    opening = book.content[1].content[1].content
    assert (
        opening[0]
        == "1 After the resurrection from the dead of our Lord Jesus Christ, Main Greek opening."
    )
    variants = [item for item in opening if getattr(item, "type_value", None) == "variant"]
    assert len(variants) == 1
    assert "Alternate opening" in variants[0].content[0]
    assert "Alternate Latin reading" in variants[0].content[0]
    assert "Greek continuation" in book.content[1].content[2].content[0]
    inline = book.content[3].content[2].content
    assert "Main reading " in inline[0]
    assert inline[1].type_value == "variant"
    assert inline[1].n == "Latin 2"
    assert "continues." in inline[2]


def test_questions_text_stops_before_the_coptic_resurrection_book():
    """Do not include the separate Coptic Book of the Resurrection in this work."""
    book = parse_book(_source())
    rendered = " ".join(
        item.content[0]
        for chapter in book.content[1:]
        for item in chapter.content[1:]
        if getattr(item, "content", None) and isinstance(item.content[0], str)
    )
    assert "THE BOOK OF THE RESURRECTION" not in rendered
