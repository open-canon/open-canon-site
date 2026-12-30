"""Source structure regression tests for On the Apparel of Women."""

from argparse import Namespace
from unittest.mock import call, patch

import pytest
from open_canon_site.parser import parse_osis_file
from open_canon_site.scrapers import apparel
from open_canon_site.scrapers._osis import int_to_roman
from open_canon_site.scrapers.apparel import parse_book


def test_sections_within_paragraph():
    """Ignore the contents and footnote markers but retain inline text."""
    html = "<p>Contents</p>" + BOOK_I.replace(
        "Book I, section 1.1.", "First <i>sin</i><sup>4</sup>."
    ).replace("Book I, section 1.2.", "Second.")
    chapter = parse_book(html, 0).content[1]
    assert chapter.content[2].content == ["First sin."]
    assert chapter.content[3].content == ["Second."]


def _page(book: str, counts: tuple[int, ...]) -> str:
    """Model the two different chapter and section layouts from the Tertullian Project."""
    body = [f"<h2>Book {book}.</h2>"]
    for chapter, count in enumerate(counts, 1):
        heading = "Introduction. First synopsis." if chapter == 1 else "Another synopsis."
        body.append(
            f'<p>Chapter <span class="chapterno">{int_to_roman(chapter)}.</span>&nbsp;----{heading}</p>'
        )
        sections = "".join(
            f'<span class="verse"><a name="{chapter}_{number}"></a>[{number}]</span>'
            f"Book {book}, section {chapter}.{number}."
            for number in range(1, count + 1)
        )
        body.append(f"<p>{sections}</p>")
    return "".join(body)


BOOK_I = _page("I", (3, 5, 3, 2, 4, 3, 2, 6, 3))
BOOK_II = _page("II", (4, 6, 3, 2, 5, 4, 3, 3, 8, 6, 3, 3, 7))


def test_book_ii_sections():
    """Book II restarts its section numbers and extends through 13.7."""
    book = parse_book(BOOK_II, 1)
    chapters = book.content[1:]
    assert book.osis_id == ["Apparel2"]
    assert len(chapters) == 13
    assert sum(len(ch.content) - 2 for ch in chapters) == 57
    assert chapters[0].content[2].osis_id == ["Apparel2.1.1"]
    last = chapters[-1].content[-1]
    assert last.osis_id == ["Apparel2.13.7"]
    assert last.content == ["Book II, section 13.7."]


def test_run_downloads_and_serializes_both_books(tmp_path):
    """Verify the source order, single output and both books via the site's reader."""
    args = Namespace(cache_dir=None, delay=0, output_dir=tmp_path)
    with patch.object(apparel, "CachedHttpFetcher") as fetcher:
        http = fetcher.return_value
        http.fetch_text.side_effect = [BOOK_I, BOOK_II]
        paths = apparel.run(args)
    assert http.fetch_text.call_args_list == [
        call(url="https://www.tertullian.org/anf/anf04/anf04-06.htm"),
        call(url="https://www.tertullian.org/anf/anf04/anf04-07.htm"),
    ]
    http.close.assert_called_once_with()
    assert paths == [tmp_path / "apparel-of-women.xml"]
    first, second = parse_osis_file(paths[0]).divisions
    assert [
        (book.div_id, len(book.chapters), sum(len(c.verses) for c in book.chapters))
        for book in (first, second)
    ] == [("Apparel1", 9, 31), ("Apparel2", 13, 57)]
    for book in (first, second):
        intro, next_chapter = book.chapters[:2]
        assert intro.title == "Chapter 1: Introduction"
        assert intro.summary[0].content == ["First synopsis."]
        assert next_chapter.title == "Chapter 2"
        assert next_chapter.summary[0].content == ["Another synopsis."]
        assert not intro.body
    assert second.chapters[-1].verses[-1].content == ["Book II, section 13.7."]


@pytest.mark.parametrize(
    ("second_page", "error"),
    [
        (BOOK_II.rsplit("<p>Chapter", 1)[0], "Incomplete Book II"),
        (BOOK_II.rsplit('<span class="verse">', 1)[0], "Apparel2.13 expected 7 sections, got 6"),
    ],
)
def test_incomplete_second_book_preserves_existing_output(tmp_path, second_page, error):
    """A partial download must not replace a previously generated work."""
    output = tmp_path / apparel.FILENAME
    output.write_text("previous edition", encoding="utf-8")
    args = Namespace(cache_dir=None, delay=0, output_dir=tmp_path)
    with patch.object(apparel, "CachedHttpFetcher") as fetcher:
        fetcher.return_value.fetch_text.side_effect = [BOOK_I, second_page]
        with pytest.raises(ValueError, match=error):
            apparel.run(args)
    assert output.read_text(encoding="utf-8") == "previous edition"


def test_missing_last_section_of_interior_chapter():
    """Check individual chapter endings even when later chapters are present."""
    html = BOOK_I.replace(
        '<span class="verse"><a name="2_5"></a>[5]</span>Book I, section 2.5.', ""
    )
    with pytest.raises(ValueError, match="Apparel1.2 expected 5 sections, got 4"):
        parse_book(html, 0)
