"""Read the Greek Life of Adam and Eve and Zosimus in the Ante-Nicene Fathers."""

from __future__ import annotations

import argparse
import re
from functools import partial
from pathlib import Path

import pyosis
from bs4 import BeautifulSoup, Tag

from open_canon_site.scrapers._http import CachedHttpFetcher
from open_canon_site.scrapers._osis import (
    consolidate_inline_strings,
    int_to_roman,
    normalize_whitespace,
)
from open_canon_site.scrapers.base import ScraperSpec

BASE = "https://en.wikisource.org/wiki/Ante-Nicene_Fathers/"
MOSES = "apocalypse-of-moses"
ZOSIMUS = "history-of-the-rechabites"
URLS = {
    MOSES: BASE + "Volume_VIII/Apocrypha_of_the_New_Testament/Revelation_of_Moses",
    ZOSIMUS: BASE
    + "Volume_IX/The_Narrative_of_Zosimus/The_Narrative_of_Zosimus_Concerning_the_Life_of_the_Blessed",
}
TITLES = {
    MOSES: "Apocalypse of Moses (Greek Life of Adam and Eve)",
    ZOSIMUS: "History of the Rechabites (Narrative of Zosimus)",
}


def _note(text: str) -> pyosis.NoteCt:
    """Classify the edition's notes without inferring a manuscript witness.

    Returns:
        The note with its reviewed OSIS type and, where clear, source language.
    """
    variant_prefixes = (
        "There is great variety as to these names", "One ms. adds:", "One ms. has:",
        "Perhaps for ἴσον", "C has:", "C has,", "I have read ταχυνθήσει",
        "The text has ματαίοις", "Inserted from", "ms. B.",
        "Perhaps τάφον", "The text has πονήσαντα", "The last clause is not in C",
        "ms. A here ends", "The mss. originally had", "Probably the reading should be",
        "ms. D ends",
    )
    if text.startswith(variant_prefixes):
        kind = "variant"
    elif text.startswith(("Or,", "Lit.,", "Lit,")):
        kind = "alternative"
    elif text.startswith("It seems to be settled") or text.startswith("This is after the version"):
        kind = "translation"
    else:
        kind = "explanation"
    # The text is a Greek edition; mixed Greek/Hebrew and Greek/Arabic notes
    # cannot be described by a single source-language code.
    greek = kind in {"alternative", "variant"}
    return pyosis.NoteCt(
        type_value=kind,
        sub_type="x-source-lang-grc" if greek else None,
        lang="en",
        content=[text],
    )


def _paragraph(p: Tag, notes: dict[str, str]) -> pyosis.PCt:
    """Keep the edition's emphasis and place each note at its call site.

    Returns:
        A mixed-content OSIS paragraph.

    Raises:
        ValueError: If a note marker has no matching text.
    """
    parts = []
    for item in p.children:
        if isinstance(item, Tag) and item.name == "sup":
            anchor = item.find("a", href=True)
            key = anchor["href"].split("#")[-1] if anchor else ""
            if not notes.get(key):
                raise ValueError(f"Missing footnote: {key}")
            parts.append(_note(notes.pop(key)))
        elif isinstance(item, Tag) and item.name == "i":
            parts.append(pyosis.HiCt(type_value="italic", content=[item.get_text()]))
        else:
            parts.append(re.sub(r"\s+", " ", item.get_text()))
    return pyosis.PCt(content=consolidate_inline_strings(parts))


def parse_book(html: str, work: str) -> pyosis.DivCt:
    """Read the two Wikisource layouts without imposing modern verse divisions.

    Returns:
        One book with the printed chapter boundaries and translator's notes.

    Raises:
        ValueError: If headings, paragraphs or footnote references are incomplete.
    """
    soup = BeautifulSoup(html, "html.parser")
    rows = [p for p in soup.select(".mw-parser-output p") if p.get_text(strip=True)]
    moses = work == MOSES
    prefix = "ApocMos" if moses else "Rechab"
    title = TITLES[work]
    expected = (
        "Revelation of Moses."
        if moses
        else "The Narrative of Zosimus Concerning the Life of the Blessed."
    )
    if not rows or normalize_whitespace(rows[0].get_text()) != expected:
        raise ValueError(f"Missing title for {title}")
    notes = {
        li["id"]: normalize_whitespace(li.select_one(".reference-text").get_text())
        for li in soup.select("li[id^='cite_note-']:has(.reference-text)")
    }
    book = pyosis.DivCt(
        type_value=pyosis.OsisDivs.BOOK,
        osis_id=[prefix],
        canonical=True,
        content=[pyosis.TitleCt(type_value=pyosis.OsisTitles.MAIN, content=[title])],
    )
    paragraphs = rows[2:]
    # Walker's translation is continuous prose. Craigie's sections are I–XXII,
    # with unnumbered continuation paragraphs in XV and XXI.
    if len(paragraphs) != (23 if moses else 24) or len(notes) != (34 if moses else 2):
        raise ValueError(f"Incomplete paragraphs or notes in {title}")
    for p in paragraphs:
        if moses and len(book.content) == 1:
            heading = "Revelation of Moses"
        elif not moses and (match := re.match(r"^([IVX]+)\.\s+", p.get_text())):
            number = len(book.content)
            if match[1] != int_to_roman(number):
                raise ValueError(f"Unexpected section {match[1]} in {title}")
            p.contents[0].replace_with(p.contents[0][match.end() :])
            heading = f"Chapter {number}"
        else:
            book.content[-1].content.append(_paragraph(p, notes))
            continue
        chapter = pyosis.DivCt(
            type_value=pyosis.OsisDivs.CHAPTER,
            osis_id=[f"{prefix}.{len(book.content)}"],
            canonical=True,
            content=[
                pyosis.TitleCt(type_value=pyosis.OsisTitles.MAIN, content=[heading]),
                _paragraph(p, notes),
            ],
        )
        book.content.append(chapter)
    if notes or len(book.content) != (2 if moses else 23):
        raise ValueError(f"Unmatched notes or missing chapters in {title}")
    return book


def run(args: argparse.Namespace, *, key: str) -> list[Path]:
    """Fetch the requested transcription and serialize its OSIS document.

    Returns:
        The single generated XML path.
    """
    http = CachedHttpFetcher(cache_dir=args.cache_dir, delay=args.delay)
    try:
        book = parse_book(http.fetch_text(url=URLS[key]), key)
    finally:
        http.close()
    edition = (
        "Revelation of Moses, translated by Alexander Walker, Ante-Nicene Fathers VIII (1886)."
        if key == MOSES
        else "The Narrative of Zosimus Concerning the Life of the Blessed, translated by W. A. Craigie, Ante-Nicene Fathers IX (1896)."
    )
    work = pyosis.WorkCt(
        osis_work=key,
        lang="en",
        title=[pyosis.TitleCt(canonical=True, content=[TITLES[key]])],
        description=[
            pyosis.DescriptionCt(
                value=edition + " Transcribed by Wikisource contributors. Source: " + URLS[key]
            )
        ],
        type_value=[pyosis.TypeCt(type_value="OSIS", content=["Bible"])],
    )
    document = pyosis.OsisTextCt(
        lang="en",
        osis_idwork=key,
        osis_ref_work=TITLES[key],
        canonical=True,
        header=pyosis.HeaderCt(canonical=False, work=[work]),
        div=[book],
    )
    xml = pyosis.OsisXML(pyosis.Osis(osis_text=document)).to_xml()
    path = Path(args.output_dir) / (key + ".xml")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(xml, encoding="utf-8")
    return [path]


SPECS = tuple(
    ScraperSpec(
        name=key,
        help=title + " to OSIS",
        source=URLS[key],
        outputs=(key + ".xml",),
        run=partial(run, key=key),
    )
    for key, title in TITLES.items()
)
