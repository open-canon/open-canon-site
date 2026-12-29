"""Source structure regression tests for The Apocalypse of Peter."""

from open_canon_site.scrapers.apocalypse_peter import parse_book


def test_embedded_numbers():
    """Keep the printed jump from 1 to 3 and recognize comma delimiters."""
    html = '<div class="mw-parser-output"><p>The Apocalypse of Peter.</p><p>1. …many<sup class="reference">1</sup> of them 3. And then '
    html += "".join(f"{n}, for there came " for n in range(4, 34)) + "</p></div>"
    verses = parse_book(html, 0).content[1].content
    assert verses[0].content == ["…many of them"]
    assert verses[1].osis_id == ["ApocPet.1.3"]
    assert verses[2].content == ["for there came"]


def test_fragment_citations():
    """Keep citation numbers in the text of each fragment."""
    html = '<div class="mw-parser-output"><p>Fragments of the Apocalypse of Peter.</p>'
    html += (
        "".join(f"<p>{n}. Clem. Alex. Eclog. 49. But the milk</p>" for n in range(1, 6)) + "</div>"
    )
    assert parse_book(html, 1).content[1].content[1].content == [
        "Clem. Alex. Eclog. 49. But the milk"
    ]
