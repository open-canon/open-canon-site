"""Convert On the Apparel of Women to OSIS."""

import argparse
from pathlib import Path

import pyosis
from bs4 import BeautifulSoup

from open_canon_site.scrapers._http import CachedHttpFetcher
from open_canon_site.scrapers._osis import normalize_whitespace
from open_canon_site.scrapers.base import ScraperSpec

WORK = "apparel-of-women"
TITLE = "On the Apparel of Women"
URLS = (
    "https://www.tertullian.org/anf/anf04/anf04-06.htm",
    "https://www.tertullian.org/anf/anf04/anf04-07.htm",
)
EDITION = "Tertullian, translated by S. Thelwall, Ante-Nicene Fathers IV. Section numbers from the Tertullian Project."


def parse_book(html: str, index: int) -> pyosis.DivCt:
    """Read the body after the contents list, keeping Turcan's section anchors.

    Returns:
        The numbered OSIS division.

    Raises:
        ValueError: If the page lacks the expected structure.
    """
    soup = BeautifulSoup(html, "html.parser")
    prefix = f"Apparel{index + 1}"
    title = "Book I" if index == 0 else "Book II"
    heading = soup.find("h2")
    if not heading or normalize_whitespace(heading.get_text()) != title + ".":
        raise ValueError(f"Missing {title}")
    book = pyosis.DivCt(
        type_value=pyosis.OsisDivs.BOOK,
        osis_id=[prefix],
        canonical=True,
        content=[
            pyosis.TitleCt(
                type_value=pyosis.OsisTitles.MAIN, short=title, content=[TITLE + ", " + title]
            )
        ],
    )
    for note in soup.select("sup"):
        note.decompose()
    for marker in heading.find_all_next("span", class_="chapterno"):
        label = normalize_whitespace(marker.find_parent("p").get_text())
        chapter_id = f"{prefix}.{len(book.content)}"
        chapter = pyosis.DivCt(
            type_value=pyosis.OsisDivs.CHAPTER,
            osis_id=[chapter_id],
            canonical=True,
            content=[pyosis.TitleCt(content=[label])],
        )
        for section in marker.find_all_next("span", class_="verse"):
            number, verse = section.a["name"].split("_")
            if number != str(len(book.content)):
                break
            if int(verse) != len(chapter.content):
                raise ValueError(f"Unexpected section {number}_{verse}")
            parts = []
            for node in section.next_siblings:
                if getattr(node, "name", None) == "span" and "verse" in node.get("class", []):
                    break
                parts.append(node.get_text())
            text = normalize_whitespace("".join(parts))
            if not text:
                raise ValueError(f"Empty section {chapter_id}.{verse}")
            chapter.content.append(
                pyosis.VerseCt(osis_id=[f"{chapter_id}.{verse}"], canonical=True, content=[text])
            )
        if len(chapter.content) == 1:
            raise ValueError(f"Missing sections in {chapter_id}")
        book.content.append(chapter)
    if len(book.content) != (10 if index == 0 else 14):
        raise ValueError(f"Incomplete {title}")
    return book


def run(args: argparse.Namespace) -> list[Path]:
    """Download both pages and publish only after parsing the entire work.

    Returns:
        The generated document path in a list.
    """
    http = CachedHttpFetcher(cache_dir=args.cache_dir, delay=args.delay)
    try:
        pages = [http.fetch_text(url=url) for url in URLS]
    finally:
        http.close()

    work = pyosis.WorkCt(
        osis_work=WORK,
        lang="en",
        title=[pyosis.TitleCt(canonical=True, content=[TITLE])],
        description=[pyosis.DescriptionCt(value=EDITION + " Sources: " + " ".join(URLS))],
        type_value=[pyosis.TypeCt(type_value="OSIS", content=["Bible"])],
    )
    document = pyosis.OsisTextCt(
        lang="en",
        osis_idwork=WORK,
        osis_ref_work=TITLE,
        canonical=True,
        header=pyosis.HeaderCt(canonical=False, work=[work]),
        div=[parse_book(page, index) for index, page in enumerate(pages)],
    )
    xml = pyosis.OsisXML(pyosis.Osis(osis_text=document)).to_xml()
    path = Path(args.output_dir) / FILENAME
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(xml, encoding="utf-8")
    return [path]


FILENAME = WORK + ".xml"
SPEC = ScraperSpec(name=WORK, help=TITLE + " to OSIS", source=URLS[0], outputs=(FILENAME,), run=run)
