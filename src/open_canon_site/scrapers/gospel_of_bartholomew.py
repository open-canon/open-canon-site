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
    "Testament (Oxford: Clarendon Press, 1924). The Greek is the main reading; Slavonic, "
    "Latin, and manuscript variants are attached to their verses as notes. Source: " + SOURCE
)

_TRADITIONS = (
    (r"^\s*\[?\s*Latin\s*2\.?\s*", "Latin 2"),
    (r"^\s*\[?\s*Lat\.?\s*2[:.]?\s*", "Latin 2"),
    (r"^\s*\[?\s*Latin\s*1\.?\s*", "Latin 1"),
    (r"^\s*\[?\s*Lat\.?\s*1[:.]?\s*", "Latin 1"),
    (r"^\s*\[?\s*Slavonic\s*\.?\s*", "Slavonic"),
    (r"^\s*\[?\s*Slav\.?\s*\.?\s*", "Slavonic"),
    (r"^\s*Greek\s*\.?\s*", "Greek"),
)
_WITNESS = re.compile(
    r"Vienna MS|Jerusalem MS|Latin\s+[12I]\b|Lat\.?\s+[12I]\b|Slavonic|Slav\.?|Greek|Gr\.",
    re.IGNORECASE,
)


def _paragraphs(html: str) -> list[str]:
    """Extract paragraphs in document order, repairing the source's unclosed p tags.

    Returns:
        The cleaned paragraphs in source order.
    """
    for supplied in ("cometh", "the end", "And Beliar said unto Hades"):
        html = html.replace(f"<{supplied}>", f"&lt;{supplied}&gt;")
    chunks = re.split(r"<p\b[^>]*>", html, flags=re.IGNORECASE)[1:]
    return [
        normalize_whitespace(BeautifulSoup(chunk.split("</p>", 1)[0], "html.parser").get_text(" "))
        for chunk in chunks
    ]


def parse_book(html: str) -> pyosis.DivCt:
    """Build the five extant Questions sections with verse-aligned apparatus.

    Returns:
        The OSIS book; verse IDs follow the printed versification.

    Raises:
        ValueError: If the expected text boundaries or sections are missing.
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
    resurrection_end = (
        next(
            (
                i
                for i, text in enumerate(paragraphs[end + 1 :], start=end + 1)
                if text.startswith("Scanned and Edited by")
            ),
            len(paragraphs),
        )
        if end is not None
        else None
    )
    if start is None or end is None or end <= start or resurrection_end is None:
        raise ValueError("Could not find both Bartholomew book boundaries")
    resurrection_text = [text for text in paragraphs[end + 1 : resurrection_end] if text]
    intro_start = next(
        (i for i, t in enumerate(paragraphs) if t.startswith("Jerome, in the prologue")), None
    )
    intro_end = next(
        (i for i, t in enumerate(paragraphs) if t.startswith("GOSPEL (QUESTIONS)")), None
    )
    introduction = (
        paragraphs[intro_start:intro_end] if intro_start is not None and intro_end else []
    )

    section_names = {"II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6}
    chapters: list[pyosis.DivCt] = []
    number = 1
    verses: list[pyosis.VerseCt] = []
    verse_map: dict[str, pyosis.VerseCt] = {}
    current_verse: str | None = None
    variant_language: str | None = None
    variant_continuation: tuple[str, str] | None = None

    for original in paragraphs[start:end]:
        if original in section_names:
            if not verses:
                raise ValueError(f"Empty chapter {number}")
            chapters.append(_chapter(number, verses))
            number = section_names[original]
            verses, verse_map = [], {}
            current_verse = variant_language = None
            variant_continuation = None
            continue

        if number == 1 and original == "3 Om.":
            _add_variant(
                verses,
                verse_map,
                chapter=number,
                number="3",
                language="Greek",
                text="Verse 3 is omitted in the Greek text.",
            )
            current_verse = "3"
            continue

        if variant_continuation:
            close = original.find(")")
            if close < 0:
                language, verse_number = variant_continuation
                _add_variant(
                    verses,
                    verse_map,
                    chapter=number,
                    number=verse_number,
                    language=language,
                    text=original,
                )
                continue
            language, verse_number = variant_continuation
            for source_number, body in _verse_segments(original[:close]):
                _add_variant(
                    verses,
                    verse_map,
                    chapter=number,
                    number=source_number,
                    language=language,
                    text=body,
                )
            original = original[close + 1 :].strip()
            variant_continuation = None
            if not original:
                continue

        continued = re.match(
            r"^\((\d{1,2})\s+(?:Lat(?:in)?\.?\s*2)\s*:\s*(.*)$",
            original,
            flags=re.IGNORECASE,
        )
        if continued:
            verse_number = continued.group(1)
            body = continued.group(2)
            close = body.find(")")
            if close < 0:
                _add_variant(
                    verses,
                    verse_map,
                    chapter=number,
                    number=verse_number,
                    language="Latin 2",
                    text=body,
                )
                variant_continuation = ("Latin 2", verse_number)
                current_verse = verse_number
                continue
            for source_number, reading in _verse_segments(f"{verse_number} {body[:close]}"):
                _add_variant(
                    verses,
                    verse_map,
                    chapter=number,
                    number=source_number,
                    language="Latin 2",
                    text=reading,
                )
            original = body[close + 1 :].strip()

        language, text = _tradition_prefix(original)
        if language == "Greek":
            variant_language = None
            language = None
        elif language:
            variant_language = language
        elif variant_language:
            language = variant_language

        if not text:
            continue

        if language == "Latin 2" and number == 1 and text.startswith("At that time"):
            text = "1 " + text
        segments = _verse_segments(text)
        if language:
            if not segments:
                if current_verse:
                    _add_variant(
                        verses,
                        verse_map,
                        chapter=number,
                        number=current_verse,
                        language=language,
                        text=text,
                    )
                continue
            for verse_number, body in segments:
                _add_variant(
                    verses,
                    verse_map,
                    chapter=number,
                    number=verse_number,
                    language=language,
                    text=body,
                )
                current_verse = verse_number
            continue

        if segments:
            for verse_number, body in segments:
                main, variants = _inline_variants(body)
                _add_main(verses, verse_map, number, verse_number, main)
                current_verse = verse_number
                for witness, reading in variants:
                    if witness == "Latin 2" and re.match(r"Lat\.\s*2:40\b", reading, re.I):
                        for variant_number, variant_text in _verse_segments(
                            re.sub(r"^Lat\.\s*2:\s*", "", reading, flags=re.I)
                        ):
                            _add_variant(
                                verses,
                                verse_map,
                                chapter=number,
                                number=variant_number,
                                language=witness,
                                text=variant_text,
                            )
                        continue
                    _add_variant(
                        verses,
                        verse_map,
                        chapter=number,
                        number=verse_number,
                        language=witness,
                        text=reading,
                    )
        elif current_verse:
            main, variants = _inline_variants(text)
            current = _find_verse(verse_map, current_verse)
            if current is None:
                raise ValueError(f"Continuation has no verse {current_verse} in section {number}")
            _append_text(current, main)
            for witness, reading in variants:
                _add_variant(
                    verses,
                    verse_map,
                    chapter=number,
                    number=current_verse,
                    language=witness,
                    text=reading,
                )

    if number != 6 or not verses:
        raise ValueError("Expected the final Questions section")
    chapters.append(_chapter(number, verses))
    if len(chapters) != 5:
        raise ValueError(f"Expected five extant source sections, found {len(chapters)}")

    questions_book = pyosis.DivCt(
        type_value=pyosis.OsisDivs.BOOK,
        osis_id=["GosBarthQ"],
        canonical=True,
        content=[
            pyosis.TitleCt(type_value=pyosis.OsisTitles.MAIN, content=["Questions of Bartholomew"]),
            *(
                [
                    pyosis.DivCt(
                        type_value=pyosis.OsisDivs.INTRODUCTION,
                        osis_id=["GosBarthQ.Introduction"],
                        canonical=False,
                        content=[
                            pyosis.TitleCt(
                                type_value=pyosis.OsisTitles.MAIN,
                                content=["Introduction by M. R. James"],
                            ),
                            *[pyosis.PCt(content=[text]) for text in introduction if text],
                        ],
                    )
                ]
                if introduction
                else []
            ),
            *chapters,
        ],
    )
    resurrection_title = "The Book of the Resurrection of Christ by Bartholomew the Apostle"
    resurrection_book = pyosis.DivCt(
        type_value=pyosis.OsisDivs.BOOK,
        osis_id=["GosBarthR"],
        canonical=True,
        content=[
            pyosis.TitleCt(type_value=pyosis.OsisTitles.MAIN, content=[resurrection_title]),
            pyosis.DivCt(
                type_value=pyosis.OsisDivs.INTRODUCTION,
                osis_id=["GosBarthR.Text"],
                canonical=False,
                content=[
                    pyosis.TitleCt(
                        type_value=pyosis.OsisTitles.MAIN,
                        content=["Source Text and Editorial Commentary"],
                    ),
                    *[pyosis.PCt(content=[text]) for text in resurrection_text],
                ],
            ),
        ],
    )
    return pyosis.DivCt(
        type_value=pyosis.OsisDivs.BOOK_GROUP,
        osis_id=["GosBarth"],
        canonical=True,
        content=[
            pyosis.TitleCt(type_value=pyosis.OsisTitles.MAIN, content=[TITLE]),
            questions_book,
            resurrection_book,
        ],
    )


def _tradition_prefix(text: str) -> tuple[str | None, str]:
    """Return an explicit tradition label and the paragraph remainder.

    Returns:
        A normalized label, or None, and the remaining paragraph.
    """
    for pattern, language in _TRADITIONS:
        match = re.match(pattern, text, flags=re.IGNORECASE)
        if match:
            return language, text[match.end() :].strip().rstrip("]")
    return None, text


def _verse_segments(text: str) -> list[tuple[str, str]]:
    """Split top-level printed verse numbers, retaining ranges and gaps.

    Returns:
        Verse labels and their text in source order.
    """
    marker = re.compile(r"(\d{1,2}(?:[–-]\d{1,2})?)\.?\s+(?=[A-Z‘“:<])")
    matches = []
    stack: list[str] = []
    pairs = {"(": ")", "[": "]"}
    index = 0
    while index < len(text):
        char = text[index]
        if char in pairs:
            stack.append(pairs[char])
        elif stack and char == stack[-1]:
            stack.pop()
        if not stack:
            match = marker.match(text, index)
            if match and (index == 0 or not (text[index - 1].isalnum() or text[index - 1] == ".")):
                matches.append(match)
                index = match.end()
                continue
        index += 1
    result = []
    for position, match in enumerate(matches):
        end = matches[position + 1].start() if position + 1 < len(matches) else len(text)
        result.append((match.group(1).replace("-", "–"), text[match.end() : end].strip()))
    return result


def _inline_variants(text: str) -> tuple[str, list[tuple[str, str]]]:
    """Move balanced bracketed and parenthetical alternatives into verse notes.

    Returns:
        Base text and source-labelled alternative readings.
    """
    spans = _balanced_groups(text)
    main = []
    variants = []
    cursor = 0
    for start, end in spans:
        group = text[start:end]
        is_square = group.startswith("[")
        if is_square or _is_variant(group):
            main.append(text[cursor:start])
            closed = group.endswith("]" if is_square else ")")
            variants.extend(_variant_notes(group[1 : -1 if closed else None].strip()))
            cursor = end
    main.append(text[cursor:])
    return normalize_whitespace("".join(main)), variants


def _balanced_groups(text: str) -> list[tuple[int, int]]:
    """Return non-overlapping balanced parenthetical and square-bracket spans."""
    pairs = {"(": ")", "[": "]"}
    stack: list[tuple[str, int]] = []
    spans = []
    for index, char in enumerate(text):
        if char in pairs:
            stack.append((char, index))
        elif char in {")", "]"} and stack and pairs[stack[-1][0]] == char:
            opener, start = stack.pop()
            if not stack:
                spans.append((start, index + 1))
    if stack:
        spans.append((stack[0][1], len(text)))
    return spans


def _is_variant(text: str) -> bool:
    """Return whether a reading contains an apparatus or witness marker."""
    return bool(
        re.search(
            r"Latin|Lat\.|Slav|Greek|Vienna|Jerusalem|\bal\.(?:\s|$)|\bor\b|canales|reading",
            text,
            flags=re.IGNORECASE,
        )
    )


def _variant_notes(text: str) -> list[tuple[str, str]]:
    """Separate a multi-witness apparatus into one note per source.

    Returns:
        A list of witness labels and the corresponding reading.
    """
    if re.fullmatch(r"Cherukt Slav\., Chairoudee Gr\., Lat\. 2 omits", text):
        return [("Slavonic", "Cherukt"), ("Greek", "Chairoudee"), ("Latin 2", "omits")]
    labels = list(_WITNESS.finditer(text))
    if not labels:
        return [("Greek", text)]
    notes = []
    for index, match in enumerate(labels):
        end = labels[index + 1].start() if index + 1 < len(labels) else len(text)
        label = re.sub(r"\.$", "", match.group(0)).strip()
        if re.match(r"Lat|Latin", label, re.IGNORECASE):
            label = f"Latin {'1' if label[-1].upper() == 'I' else label[-1]}"
        elif re.match(r"Slav", label, re.IGNORECASE):
            label = "Slavonic"
        elif re.match(r"Gr", label, re.IGNORECASE):
            label = "Greek"
        reading = text[match.start() : end].strip(" ,;:")
        if index == 0 and match.start():
            reading = text[:end].strip(" ,;:")
        notes.append((label, reading))
    return notes


def _verse_ids(chapter: int, number: str) -> list[str]:
    """Build OSIS IDs for a printed verse number or combined range.

    Returns:
        The OSIS IDs represented by the printed number.
    """
    if "–" not in number:
        return [f"GosBarthQ.{chapter}.{number}"]
    first, last = map(int, number.split("–"))
    return [f"GosBarthQ.{chapter}.{n}" for n in range(first, last + 1)]


def _append_text(verse: pyosis.VerseCt, text: str) -> None:
    """Append text to a verse, joining adjacent prose fragments cleanly."""
    if not text:
        return
    if verse.content and isinstance(verse.content[-1], str):
        verse.content[-1] = normalize_whitespace(verse.content[-1] + " " + text)
    else:
        verse.content.append(text)


def _find_verse(verse_map: dict[str, pyosis.VerseCt], number: str) -> pyosis.VerseCt | None:
    """Find an exact verse or a printed combined range that contains it.

    Returns:
        The matching verse, or None when the number is not present yet.
    """
    verse = verse_map.get(number)
    if verse is not None or "–" in number:
        return verse
    numeric = int(number)
    for label, candidate in verse_map.items():
        if "–" not in label:
            continue
        first, last = map(int, label.split("–"))
        if first <= numeric <= last:
            return candidate
    return None


def _add_main(
    verses: list[pyosis.VerseCt],
    verse_map: dict[str, pyosis.VerseCt],
    chapter: int,
    number: str,
    text: str,
) -> None:
    """Add or append the base reading for a printed verse."""
    if "–" in number:
        first, last = map(int, number.split("–"))
        for index in range(first, last + 1):
            _add_main(verses, verse_map, chapter, str(index), text if index == first else "")
        _add_variant(
            verses,
            verse_map,
            chapter=chapter,
            number=str(last),
            language="Greek",
            text=f"The Greek text prints verses {first}–{last} together; see verse {first}.",
        )
        return
    verse = _find_verse(verse_map, number)
    if verse is None:
        verse = pyosis.VerseCt(
            osis_id=_verse_ids(chapter, number), n=number, canonical=True, content=[]
        )
        verse_map[number] = verse
        verses.append(verse)
    _append_text(verse, text)


def _add_variant(
    verses: list[pyosis.VerseCt],
    verse_map: dict[str, pyosis.VerseCt],
    *,
    chapter: int,
    number: str,
    language: str,
    text: str,
) -> None:
    """Add a witness reading to the matching verse's variant apparatus."""
    verse = _find_verse(verse_map, number)
    if verse is None:
        verse = pyosis.VerseCt(
            osis_id=_verse_ids(chapter, number), n=number, canonical=True, content=[]
        )
        verse_map[number] = verse
        verses.append(verse)
    existing = next(
        (item for item in verse.content if isinstance(item, pyosis.NoteCt) and item.n == language),
        None,
    )
    if existing is None:
        source_code = {"Greek": "grc", "Latin 1": "lat", "Latin 2": "lat"}.get(language)
        verse.content.append(
            pyosis.NoteCt(
                type_value="variant",
                sub_type=f"x-source-lang-{source_code}" if source_code else None,
                n=language,
                lang="en",
                content=[text],
            )
        )
    elif text and text not in existing.content:
        existing.content[0] = normalize_whitespace(existing.content[0] + " " + text)


def _chapter(number: int, verses: list[pyosis.VerseCt]) -> pyosis.DivCt:
    """Wrap one Questions section in an OSIS chapter.

    Returns:
        The chapter division.
    """
    return pyosis.DivCt(
        type_value=pyosis.OsisDivs.CHAPTER,
        osis_id=[f"GosBarthQ.{number}"],
        canonical=True,
        content=[
            pyosis.TitleCt(type_value=pyosis.OsisTitles.MAIN, content=[f"Chapter {number}"]),
            *verses,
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
        title=[
            pyosis.TitleCt(canonical=True, content=[TITLE]),
            pyosis.TitleCt(
                canonical=True,
                type_value=pyosis.OsisTitles.PARALLEL,
                content=["Questions of Bartholomew"],
            ),
        ],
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
