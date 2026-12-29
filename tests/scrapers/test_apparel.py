"""Source structure regression tests for On the Apparel of Women."""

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
