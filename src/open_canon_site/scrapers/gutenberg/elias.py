"""Convert Gutenberg's transcription of Whitney's 1914 Elias to OSIS 2.1.1.

The HTML uses paragraphs for poetic groups, br elements for lines, [N] for
authorial note calls, and trailing decimal numbers for printed line labels.
The labels are intentionally retained as printed (including numbering jumps).
There are no numbered scripture verses in this edition: use lg/l, not invented
verses. Line osisIDs count HTML poetic lines locally within each canto; @n
records the actual printed marginal numbers when present.
"""

from __future__ import annotations

import argparse
import re
import xml.etree.ElementTree as ET
from pathlib import Path

from bs4 import BeautifulSoup, Tag

from open_canon_site.scrapers._http import CachedHttpFetcher
from open_canon_site.scrapers._osis import normalize_whitespace
from open_canon_site.scrapers.base import ScraperSpec

SOURCE = "https://www.gutenberg.org/cache/epub/37718/pg37718-images.html"
OUTPUT_FILENAME = "elias.xml"
NS = "http://www.bibletechnologies.net/2003/OSIS/namespace"
XML = "http://www.w3.org/XML/1998/namespace"
WORK = "Elias"
TITLE = "Elias: An Epic of the Ages"
CANTOS = tuple(
    f"CANTO {name}"
    for name in ("ONE", "TWO", "THREE", "FOUR", "FIVE", "SIX", "SEVEN", "EIGHT", "NINE", "TEN")
)
POEM = ("PRELUDE", *CANTOS, "EPILOGUE")
FRONT = {
    "FOREWORD": "preface",
    "DEDICATION": "dedication",
    "THEME": "introduction",
    "ARGUMENT": "introduction",
    "CONTENTS": "tableofContents",
}
NOTE_CALL = re.compile(r"\[(\d+)\]")
NOTE_NUMBER = re.compile(r"^(\d+)\s*[—–-]")
MARGIN_NUMBER = re.compile(r"\s+(\d+)$")


def _element(parent: ET.Element, tag: str, text: str | None = None, **attrs: str) -> ET.Element:
    """Create a namespaced OSIS child with text and attributes.

    Returns:
        The appended XML element.
    """
    node = ET.SubElement(parent, f"{{{NS}}}{tag}", attrs)
    node.text = text
    return node


def _append_text(parent: ET.Element, text: str) -> None:
    """Append text to the current mixed-content position."""
    if len(parent):
        parent[-1].tail = (parent[-1].tail or "") + text
    else:
        parent.text = (parent.text or "") + text


def _bold_text(parent: ET.Element, text: str) -> None:
    """Gutenberg retains paired double asterisks for note headwords."""
    for i, piece in enumerate(re.split(r"\*\*(.+?)\*\*", text)):
        if i % 2:
            _element(parent, "hi", piece, type="bold")
        else:
            _append_text(parent, piece)


def _note(node: ET.Element, text: str, number: str, ref: str) -> None:
    """Embed Whitney’s explanatory note at its original reference."""
    note = _element(
        node,
        "note",
        canonical="false",
        type="explanation",
        placement="end",
        n=number,
        osisRef=ref,
        osisID=f"{ref}.note{number}",
    )
    first, *continuation = text.splitlines()
    _bold_text(note, first)
    if continuation:
        group = _element(note, "lg", type="x-quotation")
        for line in continuation:
            _element(group, "l", line)


def _inline(node: ET.Element, text: str, notes: dict[str, str], ref: str) -> None:
    """Replace bracketed note calls with embedded authorial notes."""
    start = 0
    for match in NOTE_CALL.finditer(text):
        _append_text(node, text[start : match.start()])
        number = match[1]
        _note(node, notes.pop(number), number, ref)
        start = match.end()
    _append_text(node, text[start:])


def _sections(html: str) -> tuple[dict[str, list[Tag]], list[Tag]]:
    """Partition the ebook body by heading, excluding Gutenberg boilerplate.

    Returns:
        Section mapping and title page elements.

    Raises:
        ValueError: If the expected sections do not match.
    """
    soup = BeautifulSoup(html, "html.parser")
    sections: dict[str, list[Tag]] = {}
    title_page: list[Tag] = []
    current = title_page
    started = False
    for tag in soup.body.find_all(recursive=False):
        if tag.name == "footer":
            break
        if tag.name == "h1" and tag.get_text(strip=True) == "ELIAS":
            started = True
        if not started:
            continue
        if tag.name == "h2":
            current = sections.setdefault(tag.get_text(strip=True), [])
        else:
            current.append(tag)
    expected = (*FRONT, *POEM, "NOTES")
    if tuple(sections) != expected:
        raise ValueError(f"Unexpected Elias section sequence: {tuple(sections)}")
    return sections, title_page


def _notes(tags: list[Tag]) -> tuple[dict[str, dict[str, str]], str]:
    """Index endnotes by section and the printed note number.

    Returns:
        Note mapping and the author’s explanatory paragraph.

    Raises:
        ValueError: If a note is duplicated or cannot be recognized.
    """
    notes: dict[str, dict[str, str]] = {section: {} for section in ("DEDICATION", "THEME", *POEM)}
    section = ""
    number = ""
    explanation = ""
    for tag in tags:
        text = normalize_whitespace(tag.get_text())
        if tag.name == "h5":
            section = text
            number = ""
        elif text.startswith("Explanation:"):
            explanation = text
        elif text.startswith("NOTE TO "):
            key = text.split(".", 1)[0].removeprefix("NOTE TO ")
            notes[key]["1"] = text
        elif match := NOTE_NUMBER.match(text):
            number = match[1]
            if number in notes[section]:
                raise ValueError(f"Duplicate note {section} {number}")
            notes[section][number] = text
        elif section == "CANTO FIVE" and tag.find("br") and number == "18":
            # Lorenzo Snow's couplet and attribution continue note 18 in a
            # separate poetry paragraph (not a new note).
            notes[section][number] += "\n" + "\n".join(line.strip() for line in _lines(tag))
        elif text != "—-":
            raise ValueError(f"Unexpected endnote entry: {text}")
    return notes, explanation


def _lines(tag: Tag) -> list[str]:
    """Read poetic lines from Gutenberg's br-separated paragraph.

    Args:
        tag: Source poetry paragraph.

    Returns:
        Non-empty lines including original indentation.
    """
    return [
        line.strip("\r\n") for line in tag.get_text(separator="\n").splitlines() if line.strip()
    ]


def _poetry(parent: ET.Element, tag: Tag, notes: dict[str, str], ref: str, offset: int) -> int:
    """Build an OSIS line group.

    Returns:
        Updated local line count.
    """
    group = _element(parent, "lg", type="x-stanza")
    for raw in _lines(tag):
        offset += 1
        level = 1 + (len(raw) - len(raw.lstrip())) // 2
        text = raw.strip()
        attrs = {"level": str(level), "osisID": f"{ref}.{offset}"}
        if marker := MARGIN_NUMBER.search(text):
            attrs["n"] = marker[1]
            text = text[: marker.start()].rstrip()
        line = _element(group, "l", **attrs)
        _inline(line, text, notes, attrs["osisID"])
    return offset


def _division(book: ET.Element, kind: str, ref: str, heading: str, canonical: bool) -> ET.Element:
    """Create a titled OSIS division.

    Returns:
        The appended division element.
    """
    div = _element(book, "div", type=kind, osisID=ref, canonical=str(canonical).lower())
    _element(div, "title", heading, type="main", canonical=str(canonical).lower())
    return div


def _indent_blocks(node: ET.Element, depth: int = 0) -> None:
    """Format element-only containers without touching mixed content."""
    block = node.tag.rsplit("}", 1)[-1] in {"osis", "osisText", "header", "work", "div", "lg"}
    if block and len(node):
        node.text = "\n" + "  " * (depth + 1)
        for i, child in enumerate(node):
            child.tail = "\n" + "  " * (depth if i == len(node) - 1 else depth + 1)
    for child in node:
        _indent_blocks(child, depth + 1)


def convert(html: str) -> str:
    """Convert the complete 1914 Gutenberg HTML transcription to OSIS.

    Args:
        html: Full source page including title, poetry, and endnotes.

    Returns:
        XML document as Unicode text.

    Raises:
        ValueError: If any authorial notes could not be placed.
    """
    sections, title_page = _sections(html)
    notes, explanation = _notes(sections["NOTES"])
    ET.register_namespace("", NS)
    root = ET.Element(f"{{{NS}}}osis")
    text = _element(
        root,
        "osisText",
        osisIDWork=WORK,
        osisRefWork=WORK,
        canonical="true",
        **{f"{{{XML}}}lang": "en"},
    )
    header = _element(text, "header", canonical="false")
    work = _element(header, "work", osisWork=WORK)
    _element(work, "title", TITLE)
    _element(work, "creator", "Orson Ferguson Whitney", role="aut")
    _element(work, "date", "1914", event="edition")
    _element(
        work,
        "description",
        "Revised and annotated edition, 1914. "
        "Transcription by the Mormon Texts Project; poetic lines and authorial "
        "endnotes preserved from Project Gutenberg ebook 37718.",
    )
    _element(work, "publisher", "O. F. Whitney")
    _element(work, "identifier", WORK, type="OSIS")
    _element(work, "source", SOURCE)
    _element(work, "rights", "Public domain in the United States.")
    _element(work, "refSystem", WORK)
    book = _element(text, "div", type="book", canonical="true", osisID=WORK)
    _element(book, "title", TITLE, type="main", short=WORK)

    title = _division(book, "titlePage", f"{WORK}.title", "Title Page", False)
    for tag in title_page:
        if tag.find("i") and "\n" in tag.get_text():
            # The title-page epigraph is a two-line poem, not a prose paragraph.
            group = _element(title, "lg", type="x-epigraph")
            italic = tag.find("i")
            lines = italic.get_text().strip().splitlines()
            for line in lines:
                last = _element(group, "l")
                _element(last, "hi", normalize_whitespace(line), type="italic")
            _append_text(last, str(italic.next_sibling or "").strip())
        elif tag.find("br"):
            for line in _lines(tag):
                _element(title, "p", line.strip())
        else:
            para = _element(title, "p")
            if tag.find("i"):
                _element(para, "hi", normalize_whitespace(tag.get_text()), type="italic")
            else:
                para.text = normalize_whitespace(tag.get_text())

    for section, kind in FRONT.items():
        ref = f"{WORK}.{section.lower()}"
        div = _division(book, kind, ref, section, False)
        offset = 0
        for tag in sections[section]:
            if section == "DEDICATION" and tag.find("br"):
                offset = _poetry(div, tag, notes[section], ref, offset)
            else:
                para = _element(div, "p", normalize_whitespace(tag.get_text()))
                if para.text == "(SEE NOTE.)":
                    _note(para, notes[section].pop("1"), "1", ref)

    for number, section in enumerate(POEM):
        ref = f"{WORK}.{number}"
        div = _division(book, "chapter", ref, section, True)
        offset = 0
        for tag in sections[section]:
            raw = normalize_whitespace(tag.get_text())
            if tag.find("br"):
                offset = _poetry(div, tag, notes[section], ref, offset)
            elif tag.name == "h5" and raw == "(SEE NOTE.)":
                para = _element(div, "p", raw)
                _note(para, notes[section].pop("1"), "1", ref)
            else:
                para = _element(div, "p")
                _inline(para, raw, notes[section], ref)

    if any(notes.values()):
        raise ValueError(f"Unplaced authorial endnotes: {notes}")
    appendix = _division(book, "appendix", f"{WORK}.notes", "NOTES", False)
    _element(appendix, "p", explanation)
    _indent_blocks(root)
    return ET.tostring(root, encoding="unicode", xml_declaration=True) + "\n"


def run(args: argparse.Namespace) -> list[Path]:
    """Fetch the source via the shared cache and generate the OSIS file.

    Args:
        args: Common scraper CLI options.

    Returns:
        Path of the generated document in a one-element list.
    """
    fetcher = CachedHttpFetcher(cache_dir=args.cache_dir, delay=args.delay)
    try:
        html = fetcher.fetch_text(url=SOURCE)
    finally:
        fetcher.close()
    output = Path(args.output_dir) / OUTPUT_FILENAME
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(convert(html), encoding="utf-8")
    return [output]


SPEC = ScraperSpec(
    name="elias",
    help="Elias: An Epic of the Ages (1914 revised edition) to OSIS",
    source=SOURCE,
    outputs=(OUTPUT_FILENAME,),
    run=run,
)
