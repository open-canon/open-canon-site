"""Collect the April and June 1844 Nauvoo sermons as parallel reports.

Keep manuscript corrections and align June passages with Dunford’s numbers. Chapter
numbers identify accounts within a book, not the order in which notes were taken.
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

APRIL = "https://rsc.byu.edu/words-joseph-smith/7-april-1844-2-sunday-afternoon-grove-1-4-mile-east-temple"
JUNE = "https://rsc.byu.edu/words-joseph-smith/16-june-1844-1-sunday-morning-grove-east-temple"
TIMES = "https://centerplace.org/history/ts/v5n15.htm"
EXPOSITOR = (
    "https://en.wikisource.org/wiki/Page%3ANauvoo_Expositor_1844_%28IA_NauvooExpositor1844%29.pdf/3"
)
WORK = "NauvooSermons"
TITLE = "Joseph Smith’s Nauvoo Sermons of 1844"
FILENAME = "nauvoo-sermons.xml"
NS = "http://www.bibletechnologies.net/2003/OSIS/namespace"


APRIL_SECTIONS = (
    "Joseph Smith Diary",
    "Wilford Woodruff Diary",
    "Thomas Bullock Report",
    "William Clayton Report",
    "Samuel W. Richards Record",
    "Joseph Fielding Diary",
    "Willard Richards Diary",
    "William Clayton Diary",
    "George Laub Journal",
)

JUNE_SECTIONS = (
    "Thomas Bullock Report",
    "George Laub Journal",
    "McIntire Minute Book",
    "Alexander Neibaur Diary",
    "Joseph Smith Diary, by Willard Richards",
    "William Clayton Diary",
)


DUNFORD = "https://brotherdunford.org/pdf/SermonGrove.pdf"

# Parallel passages in Dunford's numbered edition (Teachings, pp. 369–376).
# Match the witnesses' own words, not the wording of the later compilation.
# A report can omit passages or revisit an earlier one (McIntire 11 → 5).
GROVE_STARTS: dict[str, tuple[tuple[int | None, str], ...]] = {
    "Thomas Bullock Report": (
        (1, "Prayer by N Whitney"),
        (2, "It is altogr. correct"),
        (3, "it has been my intentn."),
        (4, "the plurarlity of"),
        (5, "I have always decld."),
        (6, "our text says"),
        (7, "John was one of the men"),
        (8, "Paul says there are gods many"),
        (9, "mankind verily say that"),
        (10, "some say I do not"),
        (11, "the head God—organized"),
        (12, "in the very beginning"),
        (13, "Men say there is one"),
        (14, "I learned a test."),
        (15, "if Abra. reasoned"),
        (16, "I want you all to pay"),
        (17, "I have reason to think"),
        (18, "I want to stick to my"),
        (19, "they found fault with"),
        (20, "go & read the vision"),
        (21, "Paul—says there is one"),
        (22, "the Scrip are a very"),
        (23, "John sd. he was a"),
        (24, "old Catholic Church is"),
        (25, "I testify again as God"),
        (26, "God always sent a new"),
        (27, "did I build on anotr."),
    ),
    "George Laub Journal": (
        (13, "The Scripture Say I and"),
        (16, "as the Savior did or as"),
        (21, "the Scripture Say those"),
    ),
    "McIntire Minute Book": (
        (1, "Sunday the 16th of June"),
        (11, "He then preceded to"),
        (5, "and that God was a"),
        (13, "he quoted the 17th of"),
        (16, "Jesus said that all"),
        (None, "and also the 82 psalm"),  # Psalm 82:1 has no direct parallel in Dunford.
    ),
    "Alexander Neibaur Diary": ((1, "Preached from 1"),),
}


def _reports(html: str, headings: tuple[str, ...], closing_date: str) -> dict[str, list[Tag]]:
    """Group BYU paragraphs by reporter, stopping before the editorial notes.

    Validate every boundary, including diaries omitted from the collection.
    The first report has no heading. The date line before Notes closes the
    edition, whereas Laub's own date at the start of his report belongs to it.

    Returns:
        Source paragraphs by heading with editorial note links removed.

    Raises:
        ValueError: If a section boundary is missing or repeated.
    """
    soup = BeautifulSoup(html, "html.parser")
    first = headings[0]
    reports: dict[str, list[Tag]] = {first: []}
    closed = False
    heading = first
    for p in soup.select(".content-body-pane > p"):
        for ref in p.select("a.a-ref"):
            ref.decompose()
        line = normalize_whitespace(p.get_text())
        if "p-notes" in p.get("class", []):
            if not closed or tuple(reports) != headings or not all(reports.values()):
                raise ValueError(
                    f"Incomplete or reordered reports before {closing_date}: {list(reports)}"
                )
            return reports
        if not line:
            continue
        if closed:
            raise ValueError(f"Unexpected content after {closing_date}")
        if line == closing_date:
            closed = True
        elif "p-h2" in p.get("class", []):
            if line in reports:
                raise ValueError(f"Repeated heading: {line}")
            heading = line
            reports[heading] = []
        else:
            reports[heading].append(p)
    raise ValueError(f"Missing end of {first}")


def _publication(html: str) -> list[Tag]:
    """Read the August 15 minutes from the opening hymn through the benediction.

    Returns:
        The printed paragraphs, joining continuations across page breaks.

    Raises:
        ValueError: If the boundaries or intervening page labels are missing.
    """
    paragraphs: list[Tag] = []
    pages = []
    continuation = False
    for p in BeautifulSoup(html, "html.parser").find_all("p"):
        line = normalize_whitespace(p.get_text())
        if not line:
            continue
        if not paragraphs and not line.startswith("The president having arrived"):
            continue
        if line.startswith("(page "):
            pages.append(line)
            continuation = True
            continue
        if continuation:
            paragraphs[-1].append(" " + line)
            continuation = False
        else:
            paragraphs.append(p)
        if line.startswith("The choir sung a hymn at half past five") and "benediction" in line:
            if pages != [f"(page {n})" for n in range(612, 617)]:
                raise ValueError(f"Unexpected Times and Seasons pages: {pages}")
            return paragraphs
    raise ValueError("Incomplete Times and Seasons report")


def _commentary(html: str) -> list[Tag]:
    """Select the editorial paragraph and second resolution on the plurality of gods.

    Returns:
        Two excerpts in newspaper order without the scan's column labels.

    Raises:
        ValueError: If the transcript does not contain both passages.
    """
    soup = BeautifulSoup(html, "html.parser")
    for marker in soup.select(".wst-pagebreak, .wst-pagebreak-bottom, .noprint"):
        marker.decompose()
    excerpts = [
        p
        for p in soup.find_all("p")
        if p.get_text().startswith(("Among the many items of false doctrine", "Resolved 2nd,"))
    ]
    if len(excerpts) != 2:
        raise ValueError("Expected two Nauvoo Expositor excerpts")

    # The next resolution shares the same HTML paragraph. Trim the tail in place
    # to keep inline emphasis, even when the heading spans multiple text nodes.
    resolution = excerpts[1]
    third = re.search(r"\bResolved,?\s+3rd\b", resolution.get_text())
    if third:
        remaining = third.start()
        for node in list(resolution.strings):
            if remaining <= 0:
                node.extract()
            elif len(node) > remaining:
                node.replace_with(node[:remaining].rstrip())
            remaining -= len(node)
    if (
        "innumerable Gods" not in excerpts[0].get_text()
        or "plurality of Gods" not in excerpts[1].get_text()
    ):
        raise ValueError("Missing Nauvoo Expositor excerpts")
    return excerpts


def _paragraph(parent: ET.Element, p: Tag) -> None:
    """Copy mixed content without inserting spaces within a manuscript word."""
    node = ET.SubElement(parent, "p")
    for item in p.children:
        if isinstance(item, Tag) and item.name in {"s", "u", "i"}:
            style = {"s": "line-through", "u": "underline", "i": "italic"}[item.name]
            ET.SubElement(node, "hi", type=style).text = item.get_text()
        else:
            text = re.sub(r"\s+", " ", item.get_text())
            if len(node):
                node[-1].tail = (node[-1].tail or "") + text
            else:
                node.text = (node.text or "") + text
    if node.text:
        node.text = node.text.lstrip()
    if len(node) and node[-1].tail:
        node[-1].tail = node[-1].tail.rstrip()
    elif not len(node) and node.text:
        node.text = node.text.rstrip()


def _grove_verses(chapter: ET.Element, paragraphs: list[Tag], heading: str) -> None:
    """Keep manuscript order and assign Dunford numbers at verified passage starts.

    Raises:
        ValueError: If a boundary moves, disappears, or becomes ambiguous.
    """
    if any(p.find(True) for p in paragraphs):
        raise ValueError(f"Review new inline markup in {heading}")
    text = normalize_whitespace(" ".join(p.get_text() for p in paragraphs))
    starts = GROVE_STARTS[heading]
    for index, (number, opening) in enumerate(starts):
        if not text.startswith(opening):
            raise ValueError(f"Unexpected start of {heading} at {opening!r}")
        if index + 1 < len(starts):
            marker = starts[index + 1][1]
            if text.count(marker) != 1:
                raise ValueError(f"Missing or ambiguous boundary in {heading}: {marker}")
            boundary = text.index(marker)
            passage, text = text[:boundary], text[boundary:]
        else:
            passage = text
        if number is None:
            ET.SubElement(chapter, "p").text = passage.rstrip()
        else:
            verse_id = f"{chapter.attrib['osisID']}.{number}"
            ET.SubElement(chapter, "verse", osisID=verse_id).text = passage.rstrip()


def _chapter(
    book: ET.Element,
    label: str,
    paragraphs: list[Tag],
    source: str,
    url: str,
    *,
    grove_heading: str | None = None,
) -> None:
    """Add one named account with a source caption and local chapter number.

    Raises:
        ValueError: If the account is empty.
    """
    if not paragraphs:
        raise ValueError(f"Missing report: {label}")
    number = len(book.findall("div")) + 1
    chapter = ET.SubElement(book, "div", type="chapter", osisID=f"{book.attrib['osisID']}.{number}")
    ET.SubElement(chapter, "title", type="main").text = f"{number}. {label}"
    summary = ET.SubElement(chapter, "div", type="summary", canonical="false")
    caption = ET.SubElement(summary, "p")
    caption.text = source + " "
    ET.SubElement(caption, "a", href=url).text = "View source"
    if grove_heading is None:
        for p in paragraphs:
            _paragraph(chapter, p)
        return

    caption[-1].tail = " · "
    ET.SubElement(caption, "a", href=DUNFORD).text = "Dunford’s verse numbers"
    caption[-1].tail = " indicate approximate parallels. Gaps reflect shorter accounts."
    if grove_heading == "McIntire Minute Book":
        caption[
            -1
        ].tail += " McIntire records verse 11 before verse 5. His closing reference to Psalm 82:1 has no direct match."
    _grove_verses(chapter, paragraphs, grove_heading)


def convert(april: str, june: str, times: str, expositor: str) -> str:
    """Assemble one book group in reading order.

    Returns:
        The two books and the unnumbered commentary appendix as OSIS XML.
    """
    root = ET.Element("osis", xmlns=NS)
    text = ET.SubElement(
        root, "osisText", osisIDWork=WORK, osisRefWork=WORK, canonical="false", **{"xml:lang": "en"}
    )
    header = ET.SubElement(text, "header")
    work = ET.SubElement(header, "work", osisWork=WORK)
    ET.SubElement(work, "title").text = TITLE
    ET.SubElement(work, "creator", role="aut").text = "Joseph Smith Jr."
    ET.SubElement(work, "date").text = "1844"
    ET.SubElement(work, "description").text = (
        "Reports of the April 7 and June 16 sermons, Nauvoo, Illinois. Individual accounts "
        "transcribed in The Words of Joseph Smith, edited by Andrew F. Ehat and Lyndon W. Cook, "
        "BYU Religious Studies Center. Editorial footnote calls omitted. Printed compilation from "
        "Times and Seasons 5, no. 15. Appendix excerpts transcribed by Wikisource contributors."
    )
    for url in (APRIL, JUNE, TIMES, EXPOSITOR, DUNFORD):
        ET.SubElement(work, "source").text = url
    ET.SubElement(work, "refSystem").text = WORK
    group = ET.SubElement(text, "div", type="bookGroup", subType="x-parallelAccounts", osisID=WORK)
    ET.SubElement(group, "title", type="main").text = TITLE

    kfd = ET.SubElement(group, "div", type="book", osisID="KFD")
    ET.SubElement(kfd, "title", type="main").text = "King Follett Discourse"
    reports = _reports(april, APRIL_SECTIONS, "—7 April 1844 (2)")
    for heading, label in [
        ("Joseph Smith Diary", "Willard Richards (Joseph Smith’s journal)"),
        ("Samuel W. Richards Record", "Samuel W. Richards"),
        ("Wilford Woodruff Diary", "Wilford Woodruff"),
        ("Thomas Bullock Report", "Thomas Bullock"),
        ("William Clayton Report", "William Clayton"),
        ("George Laub Journal", "George Laub"),
    ]:
        source = "April 7, 1844 · The Words of Joseph Smith · " + heading
        if heading == "George Laub Journal":
            source += ". Laub dated this entry April 6, 1843. The editors discuss the discrepancy in note 124."
        _chapter(kfd, label, reports[heading], source, APRIL)
    _chapter(
        kfd,
        "Times and Seasons",
        _publication(times),
        "August 15, 1844 · Times and Seasons 5, no. 15, pp. 612–617. Compiled from the reports of Thomas Bullock and William Clayton.",
        TIMES,
    )

    appendix = ET.SubElement(kfd, "div", type="appendix", osisID="KFD.appendix", canonical="false")
    ET.SubElement(appendix, "title", type="main").text = "Appendix — Nauvoo Expositor commentary"
    ET.SubElement(appendix, "p").text = (
        "These excerpts show how some of Joseph Smith’s critics understood and challenged his "
        "teachings. Some may have heard him speak on April 7, though their attendance is "
        "unconfirmed. The Nauvoo Expositor published their objections on June 7, 1844, before the "
        "discourse appeared in Times and Seasons."
    )
    for p in _commentary(expositor):
        _paragraph(appendix, p)
    citation = ET.SubElement(appendix, "p")
    citation.text = (
        "Source: Nauvoo Expositor, June 7, 1844. Excerpts from the preamble and second resolution. "
    )
    ET.SubElement(
        citation, "a", href=EXPOSITOR
    ).text = "Scan and transcription by Wikisource contributors"
    citation[-1].tail = " · "
    ET.SubElement(
        citation, "a", href="https://creativecommons.org/licenses/by-sa/4.0/"
    ).text = "CC BY-SA 4.0"

    grove = ET.SubElement(group, "div", type="book", osisID="Grove")
    ET.SubElement(grove, "title", type="main").text = "Sermon at the Grove"
    reports = _reports(june, JUNE_SECTIONS, "—16 June 1844 (1)")
    for heading, label in [
        ("Thomas Bullock Report", "Thomas Bullock"),
        ("McIntire Minute Book", "William P. McIntire"),
        ("George Laub Journal", "George Laub"),
        ("Alexander Neibaur Diary", "Alexander Neibaur (diary note)"),
    ]:
        source = "June 16, 1844 · The Words of Joseph Smith · " + heading
        if heading == "Thomas Bullock Report":
            source += ". This report underlies History of the Church, 6:473–479."
        _chapter(grove, label, reports[heading], source, JUNE, grove_heading=heading)

    ET.indent(root, space="  ")
    return ET.tostring(root, encoding="unicode", xml_declaration=True) + "\n"


def run(args: argparse.Namespace) -> list[Path]:
    """Download the four source pages and write a single collection.

    Returns:
        The generated OSIS path in a one-element list.
    """
    http = CachedHttpFetcher(cache_dir=args.cache_dir, delay=args.delay)
    try:
        xml = convert(*(http.fetch_text(url=url) for url in (APRIL, JUNE, TIMES, EXPOSITOR)))
    finally:
        http.close()
    path = Path(args.output_dir) / FILENAME
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(xml, encoding="utf-8")
    return [path]


SPEC = ScraperSpec(
    name="nauvoo-sermons", help=TITLE + " to OSIS", source=APRIL, outputs=(FILENAME,), run=run
)
