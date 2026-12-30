"""Checks for the Nauvoo sermon sources and the collection's reading order."""

import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
from bs4 import BeautifulSoup
from open_canon_site.generator import generate_site
from open_canon_site.parser import parse_osis_file
from open_canon_site.scrapers.nauvoo_sermons import (
    DUNFORD,
    FILENAME,
    _commentary,
    _grove_verses,
    _publication,
    _reports,
)

DOCUMENT = Path(__file__).resolve().parents[2] / "open-canon-osis-documents" / FILENAME


def test_report_boundaries_and_corrections():
    """Retain the first unheaded report, excluding note calls and unrelated diaries."""
    reports = _reports(
        '<div class="content-body-pane">'
        '<p><a class="a-ref" href="#_note-1">[1]</a> 3 1/<wbr>4 P. M.—Joseph</p>'
        '<p class="p-h2">Samuel W. Richards Record <a class="a-ref">[118]</a></p>'
        "<p>Not God from all Eternity.</p>"
        '<p class="p-h2">George Laub Journal</p>'
        '<p>April the 6th, 1843 <a class="a-ref">[124]</a> By Joseph Smith our Prophet</p>'
        '<p>—7 April 1844 (2)</p><p class="p-notes">Notes</p><p>Editorial text</p></div>',
        ("Joseph Smith Diary", "Samuel W. Richards Record", "George Laub Journal"),
        "—7 April 1844 (2)",
    )
    assert reports["Joseph Smith Diary"][0].get_text(strip=True) == "3 1/4 P. M.—Joseph"
    assert list(reports) == [
        "Joseph Smith Diary",
        "Samuel W. Richards Record",
        "George Laub Journal",
    ]
    assert [p.get_text() for p in reports["George Laub Journal"]] == [
        "April the 6th, 1843  By Joseph Smith our Prophet"
    ]


def test_publication_joins_pages_and_rejects_partial_minutes():
    """Join the broken sentence on pages 612–613 and exclude the next article."""
    start = (
        "<p>Earlier minutes</p><p>The president having arrived; the choir sang a hymn.</p>"
        "<p>King Follett, who was crushed to death</p><p>(page 612)</p><p>in a well,</p>"
    )
    with pytest.raises(ValueError):
        _publication(start)
    pages = "".join(f"<p>(page {n})</p><p>continued.</p>" for n in range(613, 617))
    end = "<p>The choir sung a hymn at half past five o'clock and dismissed with a benediction.</p>"
    result = _publication(start + pages + end + "<p>(To be continued.)</p>")
    assert result[1].get_text().startswith("King Follett, who was crushed to death in a well,")
    assert result[-1].get_text().endswith("benediction.")


def test_commentary_excludes_column_label():
    """Join the editorial text across a Wikisource column marker."""
    html = (
        "<p>Among the many items of false doctrine … innumerable Gods … and thine "
        '<span class="wst-pagebreak">page 2, col. B</span>honor, power and glory</p>'
        "<p>Other matter</p><p><i>Resolved 2nd</i>, Inasmuch as … plurality of Gods</p>"
    )
    excerpts = _commentary(html)
    assert len(excerpts) == 2
    assert excerpts[0].get_text().endswith("thine honor, power and glory")


@pytest.mark.parametrize(
    "third",
    [
        " Resolved, 3rd, That we disapprobate and discountenance",
        "<br><i>Resolved 3rd</i>, That we disapprobate and discountenance",
    ],
)
def test_second_resolution_ends_inside_the_paragraph(third):
    """Keep the styled second resolution intact even when the third shares its paragraph."""
    html = (
        "<p>Among the many items of false doctrine … innumerable Gods</p>"
        "<p><i>Resolved 2nd</i>, Inasmuch as … <i>plurality of Gods</i> … Jesus Christ."
        + third
        + " every attempt to unite church and state.</p>"
    )
    resolution = _commentary(html)[1]
    assert resolution.get_text().strip().endswith("Jesus Christ.")
    assert [tag.get_text() for tag in resolution.select("i") if tag.get_text()] == [
        "Resolved 2nd",
        "plurality of Gods",
    ]


def test_sermons_share_contents_but_restart_numbering(tmp_path):
    """Read the collection from both books, including the unnumbered appendix."""
    kfd, grove = parse_osis_file(DOCUMENT).divisions
    assert [c.number for c in kfd.chapters] == ["1", "2", "3", "4", "5", "6", "7", ""]
    assert [c.number for c in grove.chapters] == ["1", "2", "3", "4"]
    assert "Times and Seasons" in kfd.chapters[6].title
    assert "Appendix" in kfd.chapters[-1].title
    assert "Neibaur" in grove.chapters[-1].title
    generate_site([DOCUMENT], tmp_path)
    for book in (kfd, grove):
        path = tmp_path / "nauvoosermons" / book.slug / (book.chapters[0].slug + ".html")
        page = BeautifulSoup(path.read_text(encoding="utf-8"), "html.parser")
        links = page.select(".nav-chapter-list a")
        assert [a.get_text(strip=True) for a in links] == [
            c.title for b in (kfd, grove) for c in b.chapters
        ]
        assert all((path.parent / a["href"]).is_file() for a in links)
    appendix = tmp_path / "nauvoosermons" / kfd.slug / (kfd.chapters[-1].slug + ".html")
    body = BeautifulSoup(appendix.read_text(encoding="utf-8"), "html.parser").select_one(
        ".chapter-body"
    )
    assert "attendance" in body.get_text()
    assert "innumerable Gods" in body.get_text()
    assert "Resolved, 3rd" not in body.get_text()
    assert "political power and influence" not in body.get_text()


@pytest.mark.parametrize("change", ["missing", "renamed", "reordered", "no date"])
def test_omitted_diary_still_bounds_the_previous_report(change):
    """A broken Fielding heading must never append his diary to Richards's account."""
    headings = ("Samuel W. Richards Record", "Joseph Fielding Diary", "Willard Richards Diary")
    fielding = '<p class="p-h2">Joseph Fielding Diary</p><p>I have evidence enough</p>'
    willard = '<p class="p-h2">Willard Richards Diary</p><p>people special conference.</p>'
    date = "—7 April 1844 (2)"
    sections = fielding + willard
    if change == "missing":
        sections = sections.replace('<p class="p-h2">Joseph Fielding Diary</p>', "")
    elif change == "renamed":
        sections = sections.replace("Fielding", "Field")
    elif change == "reordered":
        sections = willard + fielding
    html = (
        '<div class="content-body-pane"><p>Not God from all Eternity.</p>'
        + sections
        + ("" if change == "no date" else f"<p>{date}</p>")
        + '<p class="p-notes">Notes</p></div>'
    )
    with pytest.raises(ValueError, match="Incomplete or reordered"):
        _reports(html, headings, date)


def test_grove_parallel_passages(tmp_path):
    """Each address opens at a parallel passage in the original witness's order."""
    grove = parse_osis_file(DOCUMENT).divisions[1]
    generate_site([DOCUMENT], tmp_path)
    numbers = [list(range(1, 28)), [1, 11, 5, 13, 16], [13, 16, 21], [1]]
    for chapter, expected in zip(grove.chapters, numbers, strict=True):
        page = tmp_path / "nauvoosermons" / grove.slug / (chapter.slug + ".html")
        soup = BeautifulSoup(page.read_text(encoding="utf-8"), "html.parser")
        assert [int(v.get_text(strip=True)) for v in soup.select(".verse-number")] == expected
        assert [v["id"] for v in soup.select(".verse")] == [
            f"v-{chapter.chapter_id}.{n}" for n in expected
        ]
        assert DUNFORD in [a["href"] for a in soup.select(".chapter-summary a")]
        assert not soup.select_one(".chapter-body:not(.chapter-body-trailing) p")
        if chapter.number == "2":
            assert "82 psalm" in soup.select_one(".chapter-body-trailing").get_text()
            assert "82 psalm" not in soup.select(".verse-text")[-1].get_text()


def test_grove_missing_or_duplicated_boundary(monkeypatch):
    """Stop rather than silently renumbering an edited transcription."""
    from open_canon_site.scrapers.nauvoo_sermons import GROVE_STARTS

    monkeypatch.setitem(GROVE_STARTS, "Witness", ((1, "First"), (3, "Third")))
    for html in ("<p>First only.</p>", "<p>First Third Third</p>"):
        with pytest.raises(ValueError, match="Missing or ambiguous"):
            _grove_verses(
                ET.Element("div", osisID="Grove.1"),
                BeautifulSoup(html, "html.parser").select("p"),
                "Witness",
            )
    html = "<p>First[?]—Third &amp; last.</p>"
    chapter = ET.Element("div", osisID="Grove.1")
    _grove_verses(chapter, BeautifulSoup(html, "html.parser").select("p"), "Witness")
    assert [v.text for v in chapter] == ["First[?]—", "Third & last."]
