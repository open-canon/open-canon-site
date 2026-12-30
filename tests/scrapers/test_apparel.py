"""Source structure regression tests for On the Apparel of Women."""

from argparse import Namespace
from unittest.mock import call, patch

import pytest
from open_canon_site.parser import parse_osis_file
from open_canon_site.scrapers import apparel
from open_canon_site.scrapers.apparel import parse_book


def test_sections_within_paragraph():
    """Ignore the contents and footnote markers but retain inline text."""
    html = "<p>Contents</p><h2>Book I.</h2>" + "".join(
        f'<p>Chapter <span class="chapterno">{n}.</span> Heading</p>'
        f'<p><span class="verse"><a name="{n}_1"></a>[1]</span>First <i>sin</i><sup>4</sup>.'
        f'<span class="verse"><a name="{n}_2"></a>[2]</span>Second.</p>'
        for n in range(1, 10)
    )
    chapter = parse_book(html, 0).content[1]
    assert chapter.content[1].content == ["First sin."]
    assert chapter.content[2].content == ["Second."]


def _page(book: str, counts: tuple[int, ...]) -> str:
    """Model the two different chapter and section layouts from the Tertullian Project."""
    body = [f"<h2>Book {book}.</h2>"]
    for chapter, count in enumerate(counts, 1):
        body.append(f'<p>Chapter <span class="chapterno">{chapter}.</span> Heading</p>')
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
    assert sum(len(ch.content) - 1 for ch in chapters) == 57
    assert chapters[0].content[1].osis_id == ["Apparel2.1.1"]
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
    assert second.chapters[-1].verses[-1].content == ["Book II, section 13.7."]


def test_incomplete_second_book_preserves_existing_output(tmp_path):
    """A partial download must not replace a previously generated work."""
    output = tmp_path / apparel.FILENAME
    output.write_text("previous edition", encoding="utf-8")
    args = Namespace(cache_dir=None, delay=0, output_dir=tmp_path)
    with patch.object(apparel, "CachedHttpFetcher") as fetcher:
        fetcher.return_value.fetch_text.side_effect = [BOOK_I, BOOK_II.rsplit("<p>Chapter", 1)[0]]
        with pytest.raises(ValueError, match="Incomplete Book II"):
            apparel.run(args)
    assert output.read_text(encoding="utf-8") == "previous edition"
