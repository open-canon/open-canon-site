"""Convert The Apocalypse of Peter to OSIS."""

import argparse
import re
from pathlib import Path

import pyosis
from bs4 import BeautifulSoup

from open_canon_site.scrapers._http import CachedHttpFetcher
from open_canon_site.scrapers._osis import normalize_whitespace
from open_canon_site.scrapers.base import ScraperSpec

WORK = "apocalypse-of-peter"
TITLE = "The Apocalypse of Peter"
BASE = "https://en.wikisource.org/wiki/Ante-Nicene_Fathers/Volume_IX/The_Apocalypse_of_Peter/"
URLS = (BASE + "The_Apocalypse_of_Peter", BASE + "Fragments_of_the_Apocalypse_of_Peter")
EDITION = "Ante-Nicene Fathers, volume IX, transcribed at Wikisource."
BOOKS = (("ApocPet", TITLE), ("FragPet", "Fragments of the Apocalypse of Peter"))


def parse_book(html: str, index: int) -> pyosis.DivCt:
    """Separate the Akhmim text from the patristic excerpts, retaining section anchors.

    Returns:
        The numbered OSIS division.

    Raises:
        ValueError: If the page lacks the expected structure.
    """
    soup = BeautifulSoup(html, "html.parser")
    prefix, title = BOOKS[index]
    for note in soup.select("sup.reference, sup.mw-ref"):
        note.decompose()
    paragraphs = [normalize_whitespace(p.get_text()) for p in soup.select(".mw-parser-output p")]
    if title + "." not in paragraphs:
        raise ValueError(f"Missing {title}")
    chapter = pyosis.DivCt(
        type_value=pyosis.OsisDivs.CHAPTER, osis_id=[prefix + ".1"], canonical=True, content=[]
    )
    # The main text uses both "7, for" and "8. And". Fragment citations
    # such as "Eclog. 48." are part of the text, never inline verse numbers.
    pattern = r"^(\d+)\.\s+" if index else r"(?<!\S)(\d+)[.,]\s+"
    expected = list(range(1, 6)) if index else [1, *range(3, 34)]
    numbers = []
    for paragraph in paragraphs:
        if not re.match(r"^\d+\.\s+", paragraph):
            continue
        sections = re.split(pattern, paragraph)
        for number, text in zip(sections[1::2], sections[2::2], strict=True):
            if not text.strip():
                raise ValueError(f"Empty section {number}")
            numbers.append(int(number))
            chapter.content.append(
                pyosis.VerseCt(
                    osis_id=[f"{prefix}.1.{number}"], canonical=True, content=[text.strip()]
                )
            )
    if numbers != expected:
        raise ValueError(f"Unexpected numbering in {title}: {numbers}")
    return pyosis.DivCt(
        type_value=pyosis.OsisDivs.BOOK,
        osis_id=[prefix],
        canonical=True,
        content=[pyosis.TitleCt(type_value=pyosis.OsisTitles.MAIN, content=[title]), chapter],
    )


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
