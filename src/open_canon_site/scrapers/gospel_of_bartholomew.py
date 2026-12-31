"""Import M. R. James's edition of the Questions of Bartholomew."""

from __future__ import annotations

import argparse
import re
from pathlib import Path

import pyosis
from bs4 import BeautifulSoup

from open_canon_site.scrapers._http import CachedHttpFetcher
from open_canon_site.scrapers._osis import normalize_whitespace
from open_canon_site.scrapers.base import ScraperSpec

WORK = "gospel-of-bartholomew"
TITLE = "Gospel of Bartholomew"
SOURCE = "https://www.gnosis.org/library/gosbart.htm"
FILENAME = WORK + ".xml"
EDITION = (
    "Questions of Bartholomew, translated and edited by M. R. James in The Apocryphal New "
    "Testament (Oxford: Clarendon Press, 1924). The Greek text is the main reading; the "
    "opening Slavonic and Latin 2 readings are retained in a variant note. Source: " + SOURCE
)


def _paragraphs(html: str) -> list[str]:
    """Extract paragraphs in document order, repairing the source's unclosed p tags.

    Returns:
        The cleaned paragraphs in source order.
    """
    chunks = re.split(r"<p\b[^>]*>", html, flags=re.IGNORECASE)[1:]
    return [
        normalize_whitespace(BeautifulSoup(chunk.split("</p>", 1)[0], "html.parser").get_text(" "))
        for chunk in chunks
    ]


def parse_book(html: str) -> pyosis.DivCt:
    """Build six chapter divisions from James's Questions text.

    Returns:
        The OSIS book with the opening source traditions attached as a variant note.

    Raises:
        ValueError: If the expected text boundaries or six sections are missing.
    """
    paragraphs = _paragraphs(html)
    start = next(
        (
            i
            for i, text in enumerate(paragraphs)
            if text.startswith("Greek. 1 After the resurrection")
        ),
        None,
    )
    end = next(
        (i for i, text in enumerate(paragraphs) if text.startswith("THE BOOK OF THE RESURRECTION")),
        None,
    )
    if start is None or end is None or end <= start:
        raise ValueError("Could not find the Questions of Bartholomew text boundaries")

    section_names = {"II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6}
    chapters: list[pyosis.DivCt] = []
    number = 1
    content: list[pyosis.PCt] = []
    opening_variants: list[str] = []
    in_opening_variants = False
    for text in paragraphs[start:end]:
        if text in section_names:
            if not content:
                raise ValueError(f"Empty chapter {number}")
            chapters.append(_chapter(number, content))
            number = section_names[text]
            content = []
            continue
        if number == 1 and text.startswith(("3 Om.", "Slavonic", "Latin 2.")):
            in_opening_variants = True
        elif number == 1 and in_opening_variants and not text.startswith("Greek"):
            opening_variants.append(text)
            continue
        elif number == 1 and text.startswith("Greek"):
            in_opening_variants = False
        if number == 1 and text.startswith(("3 Om.", "Slavonic", "Latin 2.")):
            opening_variants.append(text)
            continue
        # Labels identify the edition's base tradition and are not part of the reading.
        text = re.sub(r"^(?:Greek\s*\.\s*)", "", text)
        if not text:
            continue
        if number == 1 and opening_variants and content:
            variants = "\n".join(opening_variants)
            content[0].content.append(
                pyosis.NoteCt(type_value="variant", n="Slavonic and Latin 2", content=[variants])
            )
            opening_variants.clear()
        content.append(pyosis.PCt(content=_paragraph_content(text)))
    if number != 6 or not content:
        raise ValueError("Expected the final Questions section")
    if opening_variants:
        content[0].content.append(
            pyosis.NoteCt(
                type_value="variant",
                n="Slavonic and Latin 2",
                content=["\n".join(opening_variants)],
            )
        )
    chapters.append(_chapter(number, content))
    if len(chapters) != 5:
        raise ValueError(f"Expected five source sections, found {len(chapters)}")
    return pyosis.DivCt(
        type_value=pyosis.OsisDivs.BOOK,
        osis_id=["GosBarth"],
        canonical=True,
        content=[pyosis.TitleCt(type_value=pyosis.OsisTitles.MAIN, content=[TITLE]), *chapters],
    )


def _paragraph_content(text: str) -> list[object]:
    """Turn inline Slavonic and Latin 2 readings into OSIS variant notes.

    Returns:
        Mixed paragraph text and notes in source order.
    """
    parts = re.split(r"(\((?:Lat(?:in)?\.?\s*2|Slavonic)[^()]*\))", text, flags=re.IGNORECASE)
    result: list[object] = []
    for part in parts:
        if not part:
            continue
        if re.match(r"^\((?:Lat(?:in)?\.?\s*2|Slavonic)", part, flags=re.IGNORECASE):
            label = "Latin 2" if re.match(r"^\(Lat", part, flags=re.IGNORECASE) else "Slavonic"
            result.append(
                pyosis.NoteCt(
                    type_value="variant",
                    n=label,
                    content=[part[1:-1].strip()],
                )
            )
        else:
            result.append(part)
    return result


def _chapter(number: int, content: list[pyosis.PCt]) -> pyosis.DivCt:
    """Wrap one Questions section in an OSIS chapter.

    Returns:
        The chapter division.
    """
    return pyosis.DivCt(
        type_value=pyosis.OsisDivs.CHAPTER,
        osis_id=[f"GosBarth.{number}"],
        canonical=True,
        content=[
            pyosis.TitleCt(type_value=pyosis.OsisTitles.MAIN, content=[f"Chapter {number}"]),
            *content,
        ],
    )


def run(args: argparse.Namespace) -> list[Path]:
    """Fetch, validate, and write the text as OSIS.

    Returns:
        The generated OSIS path.
    """
    http = CachedHttpFetcher(cache_dir=args.cache_dir, delay=args.delay)
    try:
        book = parse_book(http.fetch_text(url=SOURCE))
    finally:
        http.close()
    work = pyosis.WorkCt(
        osis_work=WORK,
        lang="en",
        title=[pyosis.TitleCt(canonical=True, content=[TITLE])],
        description=[pyosis.DescriptionCt(value=EDITION)],
        type_value=[pyosis.TypeCt(type_value="OSIS", content=["Bible"])],
    )
    document = pyosis.OsisTextCt(
        lang="en",
        osis_idwork=WORK,
        osis_ref_work=TITLE,
        canonical=True,
        header=pyosis.HeaderCt(canonical=False, work=[work]),
        div=[book],
    )
    path = Path(args.output_dir) / FILENAME
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(pyosis.OsisXML(pyosis.Osis(osis_text=document)).to_xml(), encoding="utf-8")
    return [path]


SPEC = ScraperSpec(name=WORK, help=TITLE + " to OSIS", source=SOURCE, outputs=(FILENAME,), run=run)
