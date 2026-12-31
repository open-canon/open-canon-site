"""Import H. M. Hughes's Greek Apocalypse of Baruch (3 Baruch) from SermonIndex.

The site's navigation counts the prologue as its first page. Its row labels
are paragraph addresses, not the verse numbers printed in the translation.
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

import pyosis
from bs4 import BeautifulSoup

from open_canon_site.scrapers._http import CachedHttpFetcher
from open_canon_site.scrapers._osis import normalize_whitespace
from open_canon_site.scrapers.base import ScraperSpec

WORK = "3-baruch"
TITLE = "Greek Apocalypse of Baruch (3 Baruch)"
SOURCE = "https://sermonindex.net/fathers/3-baruch-greek-apocalypse-hughes/"
FILENAME = WORK + ".xml"
EDITION = (
    "Translated by H. M. Hughes in R. H. Charles, ed., The Apocrypha and Pseudepigrapha "
    "of the Old Testament in English, vol. II (Oxford: Clarendon Press, 1913). "
    "SermonIndex OCR transcription. Printed section numbers and ranges are retained inline. "
    "Source: " + SOURCE
)
# Include every source row, even continuations that have no verse number.
ROW_COUNTS = (1, 2, 1, 1, 3, 1, 3, 2, 2, 2, 2, 2, 1, 1, 1, 1, 1, 1)


def parse_book(html: str) -> pyosis.DivCt:
    """Read the prologue and numbered chapters without guessing verse boundaries.

    Returns:
        An OSIS book with titles separated from the edition's descriptive headings.

    Raises:
        ValueError: If the source has missing, empty, duplicate or out-of-order rows.
    """
    soup = BeautifulSoup(html, "html.parser")
    book = pyosis.DivCt(
        type_value=pyosis.OsisDivs.BOOK,
        osis_id=["3Bar"],
        canonical=True,
        content=[pyosis.TitleCt(type_value=pyosis.OsisTitles.MAIN, content=[TITLE])],
    )
    headings = soup.select(".fa-chap")
    if len(headings) != len(ROW_COUNTS):
        raise ValueError("Expected the prologue and 17 chapters of 3 Baruch")
    for page, heading in enumerate(headings, 1):
        chapter = page - 1
        title = f"Chapter {chapter}" if chapter else "Prologue"
        prefix = title + "." if chapter else title
        label = normalize_whitespace(heading.get_text())
        if heading.get("id") != f"c{page}" or not (
            label == prefix or label.startswith(prefix + " ")
        ):
            raise ValueError(f"Expected {title}, found {label!r}")
        content = [pyosis.TitleCt(type_value=pyosis.OsisTitles.MAIN, content=[title])]
        summary = label[len(prefix) :].strip()
        if summary:
            content.append(
                pyosis.DivCt(
                    type_value=pyosis.OsisDivs.SUMMARY,
                    canonical=False,
                    content=[pyosis.PCt(content=[summary])],
                )
            )
        paragraphs = []
        verse_number = 0
        row_number = 0
        for row in heading.find_next_siblings("div"):
            if "fa-chap" in row.get("class", []):
                break
            if "fa-row" not in row.get("class", []):
                continue
            row_number += 1
            row_id = f"s{page}-{row_number}"
            if row.get("id") != row_id:
                raise ValueError(f"Expected {row_id} in {title}")
            columns = row.select(".fa-col[lang=en]")
            if len(columns) != 1 or not (body := normalize_whitespace(columns[0].get_text())):
                raise ValueError(f"Expected one English text at {row_id}")
            # Charles marks verses inline in the transcription. Split only on a
            # numbered marker followed by prose; ranges remain identified in n.
            # Adjacent labels such as 5. 6. identify a grouped verse range.
            body = re.sub(r"(\d{1,3})\.\s+(\d{1,3})\.\s+(?=[A-Z‘“])", r"\1. – \2. ", body)
            markers = list(
                re.finditer(r"(?<![\w.])(\d{1,3})\.(?:\s*[–-]\s*(\d{1,3})\.)?\s+(?=[A-Z‘“])", body)
            )
            if not markers:
                paragraphs.append(pyosis.PCt(content=[body]))
                continue
            if body[: markers[0].start()].strip():
                paragraphs.append(pyosis.PCt(content=[body[: markers[0].start()].strip()]))
            for index, marker in enumerate(markers):
                end = markers[index + 1].start() if index + 1 < len(markers) else len(body)
                verse_number += 1
                source_number = marker.group(1)
                source_end = marker.group(2)
                text = body[marker.end() : end].strip()
                if not text:
                    raise ValueError(f"Empty verse at {row_id}")
                paragraphs.append(
                    pyosis.VerseCt(
                        osis_id=[f"3Bar.{chapter}.{verse_number}"],
                        n=source_number + (f"–{source_end}" if source_end else ""),
                        canonical=True,
                        content=[text],
                    )
                )
        if row_number != ROW_COUNTS[chapter]:
            raise ValueError(
                f"Incomplete {title}: expected {ROW_COUNTS[chapter]} source rows, got {row_number}"
            )
        book.content.append(
            pyosis.DivCt(
                type_value=pyosis.OsisDivs.CHAPTER if chapter else pyosis.OsisDivs.INTRODUCTION,
                osis_id=[f"3Bar.{chapter}" if chapter else "3Bar.Prologue"],
                canonical=True,
                content=[*content, *paragraphs],
            )
        )
    return book


def run(args: argparse.Namespace) -> list[Path]:
    """Download and validate all chapters before writing the text.

    Returns:
        The generated OSIS file path.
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
    xml = pyosis.OsisXML(pyosis.Osis(osis_text=document)).to_xml()
    path = Path(args.output_dir) / FILENAME
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(xml, encoding="utf-8")
    return [path]


SPEC = ScraperSpec(name=WORK, help=TITLE + " to OSIS", source=SOURCE, outputs=(FILENAME,), run=run)
