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
SECTION_COUNTS = (
    (3, 5, 3, 2, 4, 3, 2, 6, 3),
    (4, 6, 3, 2, 5, 4, 3, 3, 8, 6, 3, 3, 7),
)
EDITION = "Tertullian, translated by S. Thelwall, Ante-Nicene Fathers IV. Section numbers from the Tertullian Project."


def parse_book(html: str, index: int) -> pyosis.DivCt:
    """Read the body after the contents list, keeping the Tertullian Project's section anchors.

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
    markers = heading.find_all_next("span", class_="chapterno")
    expected = SECTION_COUNTS[index]
    if len(markers) != len(expected):
        raise ValueError(
            f"Incomplete {title}: expected {len(expected)} chapters, got {len(markers)}"
        )
    for number, marker in enumerate(markers, 1):
        count = expected[number - 1]
        chapter_id = f"{prefix}.{number}"
        # The site prints "Chapter I. ----Introduction. …" in a single heading.
        # Only the label belongs in the sidebar. Keep the synopsis above the text.
        description = normalize_whitespace("".join(s.get_text() for s in marker.next_siblings))
        description = description.lstrip("- ")
        label = f"Chapter {number}"
        if number == 1 and description.startswith("Introduction."):
            label += ": Introduction"
            description = description.removeprefix("Introduction.").strip()
        chapter = pyosis.DivCt(
            type_value=pyosis.OsisDivs.CHAPTER,
            osis_id=[chapter_id],
            canonical=True,
            content=[pyosis.TitleCt(content=[label])],
        )
        if description:
            chapter.content.append(
                pyosis.DivCt(
                    type_value=pyosis.OsisDivs.SUMMARY,
                    canonical=False,
                    content=[pyosis.PCt(content=[description])],
                )
            )
        verses = []
        for section in marker.find_all_next("span", class_="verse"):
            source_number, verse = section.a["name"].split("_")
            if source_number != str(number):
                break
            if int(verse) != len(verses) + 1:
                raise ValueError(f"Unexpected section {source_number}_{verse}")
            parts = []
            for node in section.next_siblings:
                if getattr(node, "name", None) == "span" and "verse" in node.get("class", []):
                    break
                parts.append(node.get_text())
            text = normalize_whitespace("".join(parts))
            if not text:
                raise ValueError(f"Empty section {chapter_id}.{verse}")
            verses.append(
                pyosis.VerseCt(osis_id=[f"{chapter_id}.{verse}"], canonical=True, content=[text])
            )
        if len(verses) != count:
            raise ValueError(
                f"Incomplete {title}: {chapter_id} expected {count} sections, got {len(verses)}"
            )
        chapter.content.extend(verses)
        book.content.append(chapter)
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
