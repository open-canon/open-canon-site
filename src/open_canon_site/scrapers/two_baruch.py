"""Import R. H. Charles's translation of the Syriac Apocalypse of Baruch."""

from __future__ import annotations

import argparse
import re
from pathlib import Path

import pyosis
from bs4 import BeautifulSoup

from open_canon_site.scrapers._http import CachedHttpFetcher
from open_canon_site.scrapers._osis import normalize_whitespace
from open_canon_site.scrapers.base import ScraperSpec

WORK = "2-baruch"
TITLE = "Apocalypse of Baruch (2 Baruch)"
SOURCE = "https://sermonindex.net/fathers/2-baruch-syriac-apocalypse-charles/"
PRINTED_EDITION = "https://tile.loc.gov/storage-services/public/gdcmassbookdig/apocalypseofbaru00cha/apocalypseofbaru00cha.pdf"
FILENAME = WORK + ".xml"
EDITION = (
    "R. H. Charles, The Apocalypse of Baruch (London: Adam and Charles Black, 1896). "
    "SermonIndex transcription; chapter headings and paragraph breaks follow the source. "
    "Damaged text and verse boundaries are checked against Charles (1896): "
    + PRINTED_EDITION
    + " Source: "
    + SOURCE
)


def parse_book(html: str) -> pyosis.DivCt:
    """Read the 87 chapters and retain the source's paragraph numbering inline.

    Returns:
        The complete OSIS book.

    Raises:
        ValueError: If a chapter heading or its text is missing or out of order.
    """
    soup = BeautifulSoup(html, "html.parser")
    headings = soup.select(".fa-chap")
    if len(headings) != 87:
        raise ValueError(f"Expected 87 chapters, found {len(headings)}")
    content = [pyosis.TitleCt(type_value=pyosis.OsisTitles.MAIN, content=[TITLE])]
    for number, heading in enumerate(headings, 1):
        title = f"Chapter {number}"
        label = normalize_whitespace(heading.get_text())
        if heading.get("id") != f"c{number}" or not (
            label == title or label.startswith(title + ".") or label.startswith(title + " ")
        ):
            raise ValueError(f"Expected {title}, found {label!r}")
        chapter_content = [pyosis.TitleCt(type_value=pyosis.OsisTitles.MAIN, content=[title])]
        summary = label[len(title) :].lstrip(". ").strip()
        if summary:
            chapter_content.append(
                pyosis.DivCt(
                    type_value=pyosis.OsisDivs.SUMMARY,
                    canonical=False,
                    content=[pyosis.PCt(content=[summary])],
                )
            )
        rows = []
        row_number = 0
        for row in heading.find_next_siblings("div"):
            if "fa-chap" in row.get("class", []):
                break
            if "fa-row" not in row.get("class", []):
                continue
            row_number += 1
            row_id = f"s{number}-{row_number}"
            if row.get("id") != row_id:
                raise ValueError(f"Expected {row_id} in {title}")
            columns = row.select('.fa-col[lang="en"]')
            if len(columns) != 1:
                raise ValueError(f"Expected one English column at {row_id}")
            text = normalize_whitespace(columns[0].get_text())
            if not text:
                raise ValueError(f"Empty text at {row_id}")
            repairs = {
                "s5-2": [
                    ("6. 7. And they", "6. And they"),
                    ("And we sat there and fasted", "7. And we sat there and fasted"),
                ],
                "s6-1": [
                    ("And I was grieving over Zion", "2. And I was grieving over Zion"),
                    ("And lo! suddenly a strong spirit", "3. And lo! suddenly a strong spirit"),
                    ("And I beheld, and lo! four angels", "4. And I beheld, and lo! four angels"),
                    ("And another angel began to descend", "5. And another angel began to descend"),
                    ("For I am first sent to speak", "6. For I am first sent to speak"),
                ],
                "s13-1": [
                    ("1. 2. And it", "1. And it"),
                    ("‘Stand upon thy feet", "2. ‘Stand upon thy feet"),
                    ("So that, if ever those prosperous", "4. So that, if ever those prosperous"),
                    ("Say thou to them, thou and those", "5. Say thou to them, thou and those"),
                    ("6. 7. And then", "6. And then"),
                    ("And if they say at that time:", "7. And if they say at that time:"),
                    (
                        "8. For how long? Thou wilt say to them:",
                        "For how long? 8. Thou wilt say to them:",
                    ),
                ],
                "s13-3": [("Fragment.11.", "Fragment. 11.")],
                "s21-1": [
                    ("1. – 10. And I went", "1. And I went"),
                    (
                        "And afterwards I came to that place",
                        "2. And afterwards I came to that place",
                    ),
                    ("And it came to pass at sunset", "3. And it came to pass at sunset"),
                    ("‘O Thou that hast made the earth", "4. ‘O Thou that hast made the earth"),
                    ("Thou that hast commanded the air", "5. Thou that hast commanded the air"),
                    (
                        "Thou that rulest with great thought",
                        "6. Thou that rulest with great thought",
                    ),
                    ("To Thee only does this belong", "7. To Thee only does this belong"),
                    ("Who causest the drops of rain", "8. Who causest the drops of rain"),
                    ("For Thou alone art able to sustain", "9. For Thou alone art able to sustain"),
                    ("For Thou alone dost live immortal", "10. For Thou alone dost live immortal"),
                ],
                "s21-3": [
                    ("Life.12. 13. Thou", "Life. 12. Thou"),
                    ("For if there were this life only", "13. For if there were this life only"),
                    ("15. – 18. For the nature", "15. For the nature"),
                    ("For what we were formerly", "16. For what we were formerly"),
                    ("For if a consummation had not", "17. For if a consummation had not"),
                    (
                        "But regarding everything that comes from Thee",
                        "18. But regarding everything that comes from Thee",
                    ),
                ],
                "s21-4": [
                    ("Promise.19. 20. How", "Promise. 19. How"),
                    ("Command therefore in mercy", "20. Command therefore in mercy"),
                ],
                "s29-1": [
                    (
                        "2. therefore all who live will experience (them). For at that time",
                        "therefore all who live will experience (them). 2. For at that time",
                    ),
                    (
                        "And those who have hungered shall rejoice",
                        "6. And those who have hungered shall rejoice",
                    ),
                    (
                        "For winds shall go forth from before Me",
                        "7. For winds shall go forth from before Me",
                    ),
                    (
                        "And it shall come to pass at that self-same time",
                        "8. And it shall come to pass at that self-same time",
                    ),
                ],
                "s31-1": [
                    (
                        "And they all assembled in the valley",
                        "2. And they all assembled in the valley",
                    ),
                    ("And I answered and said unto them:", "3. And I answered and said unto them:"),
                ],
                "s44-1": [("‘Behold, I go unto my fathers", "2. ‘Behold, I go unto my fathers")],
                "s45-1": [
                    ("2. ‘Do ye therefore", "1. ‘Do ye therefore"),
                    ("For if ye teach them", "2. For if ye teach them"),
                ],
                "s48-9": [("People.48.", "People. 48.")],
                "s54-1": [
                    ("1. – 3. And I besought", "1. And I besought"),
                    (
                        "(Thou) for whom nothing is too hard",
                        "2. (Thou) for whom nothing is too hard",
                    ),
                    ("(Thou) to whom the depths", "3. (Thou) to whom the depths"),
                ],
                "s56-1": [
                    ("And the Mighty One hath assuredly", "2. And the Mighty One hath assuredly"),
                    (
                        "For as thou didst see a great cloud",
                        "3. For as thou didst see a great cloud",
                    ),
                    ("And it came to pass when the word", "4. And it came to pass when the word"),
                    ("And as thou didst previously see", "5. And as thou didst previously see"),
                ],
                "s62-1": [
                    ("And all the iniquities which kings", "2. And all the iniquities which kings"),
                    ("And the curse of Jezebel", "3. And the curse of Jezebel"),
                    ("And the withholding of rain", "4. And the withholding of rain"),
                    ("And the time of their captivity", "5. And the time of their captivity"),
                    ("And Salmanasar king of Assyria", "6. And Salmanasar king of Assyria"),
                ],
                "s68-1": [
                    ("1. 2. ‘And the bright twelfth", "1. ‘And the bright twelfth"),
                    (
                        "For after these things a time will come",
                        "2. For after these things a time will come",
                    ),
                    ("Nevertheless, they will be saved", "3. Nevertheless, they will be saved"),
                    ("4. 5. And they will have", "4. And they will have"),
                    (
                        "And at that time after a little interval",
                        "5. And at that time after a little interval",
                    ),
                    ("6. 7. Nevertheless", "6. Nevertheless"),
                    (
                        "But it will come to pass after these things",
                        "7. But it will come to pass after these things",
                    ),
                ],
                "s77-1": [
                    ("But behold! 5. ye are here with me.", "5. But behold! ye are here with me.")
                ],
                "s77-4": [
                    ("20. and the other I sent", "and the other I sent"),
                    ("And I called the eagle and spake", "20. And I called the eagle and spake"),
                ],
                "s84-1": [
                    ("3. ‘If ye transgress the law", "‘If ye transgress the law"),
                    (
                        "And other things also he used to say",
                        "3. And other things also he used to say",
                    ),
                    (
                        "and lo! they have befallen you:",
                        "and lo! they have befallen you: for ye have forsaken the law.",
                    ),
                ],
                "s84-2": [("6. for ye have forsaken the law. Lo!", "6. Lo!")],
                "s53-1": [
                    ("And when I had said these things", "1. And when I had said these things"),
                    ("a cloud was lili-l ascending", "a cloud was ascending"),
                    ("And I saw the cloud passing", "2. And I saw the cloud passing"),
                    (
                        "And it came to pass after these things that that cloud",
                        "3. And it came to pass after these things that that cloud",
                    ),
                    (
                        "And I saw that there was not one and the same likeness",
                        "4. And I saw that there was not one and the same likeness",
                    ),
                    (
                        "For in the first beginning they were black",
                        "5. For in the first beginning they were black",
                    ),
                    ("Now this was done twelve times", "6. Now this was done twelve times"),
                    (
                        "And it came to pass at the end of the cloud",
                        "7. And it came to pass at the end of the cloud",
                    ),
                ],
                "s53-2": [
                    (
                        "And after these things I saw how that lightning",
                        "8. And after these things I saw how that lightning",
                    ),
                    (
                        "Now that lightning shone exceedingly",
                        "9. Now that lightning shone exceedingly",
                    ),
                    (
                        "And it took hold of the whole earth",
                        "10. And it took hold of the whole earth",
                    ),
                    (
                        "And I saw after these things, and lo! twelve rivers",
                        "11. And I saw after these things, and lo! twelve rivers",
                    ),
                    (
                        "And by reason of my fear I awoke. this Purpose.",
                        "12. And by reason of my fear I awoke.",
                    ),
                ],
            }
            for before, after in repairs.get(row_id, []):
                if text.count(before) != 1:
                    raise ValueError(
                        f"Printed-edition correction no longer matches {row_id}: {before}"
                    )
                text = text.replace(before, after, 1)
            if row_id == "s27-1":
                damaged = "1. – 4. And He answered and said unto me:"
                restored = (
                    "1. And He answered and said unto me: ‘Into twelve parts is that time divided, "
                    "and each one of them is reserved for that which is appointed for it. 2. In the "
                    "first part there shall be the beginning of commotions. 3. And in the second "
                    "part (there shall be) slayings of the great ones. 4. And in the third part the "
                    "fall of many by death. 5. And in the fourth part the sending of the sword. "
                    "6. And in the fifth part famine and the withholding of rain. 7. And in the sixth "
                    "part earthquakes and terrors. 8. [Wanting.] 9. And in the eighth part a multitude "
                    "of spectres and attacks of the Shedim. 10. And in the ninth part the fall of fire. "
                    "11. And in the tenth part rapine and much oppression. 12. And in the eleventh "
                    "part wickedness and unchastity. 13. And in the twelfth part confusion from the "
                    "mingling together of all those things aforesaid. 14. For these parts of that time "
                    "are reserved, and shall be mingled one with another and minister one to another."
                )
                if damaged not in text or "the scan could not be read" not in text:
                    raise ValueError("Chapter 27 OCR gap no longer matches the known source")
                text = restored
            rows.extend(_parse_row(text, number))
        if not rows:
            raise ValueError(f"No text in {title}")
        chapter_content.extend(rows)
        content.append(
            pyosis.DivCt(
                type_value=pyosis.OsisDivs.CHAPTER,
                osis_id=[f"2Bar.{number}"],
                canonical=True,
                content=chapter_content,
            )
        )
    return pyosis.DivCt(
        type_value=pyosis.OsisDivs.BOOK,
        osis_id=["2Bar"],
        canonical=True,
        content=content,
    )


def _parse_row(text: str, chapter: int) -> list[pyosis.PCt | pyosis.VerseCt]:
    """Split printed verse markers while keeping unnumbered source paragraphs.

    Returns:
        OSIS paragraphs and verses in their source order.

    Raises:
        ValueError: If a printed verse marker has no corresponding text.
    """
    text = re.sub(r"(\d{1,3})\.\s+(\d{1,3})\.\s+(?=[A-Z‘“])", r"\1. – \2. ", text)
    markers = list(
        re.finditer(r"(?<![\w.])(\d{1,3})\.(?:\s*[–-]\s*(\d{1,3})\.)?\s+(?=[A-Z‘“\[(])", text)
    )
    if not markers:
        return [pyosis.PCt(content=[text])]
    content: list[pyosis.PCt | pyosis.VerseCt] = []
    if text[: markers[0].start()].strip():
        content.append(pyosis.PCt(content=[text[: markers[0].start()].strip()]))
    for index, marker in enumerate(markers):
        end = markers[index + 1].start() if index + 1 < len(markers) else len(text)
        source_end = marker.group(2)
        verse = text[marker.end() : end].strip()
        if not verse:
            raise ValueError(f"Empty verse {marker.group(1)} in chapter {chapter}")
        current = marker.group(1) + (f"–{source_end}" if source_end else "")
        first = int(marker.group(1))
        last = int(source_end) if source_end else first
        if last < first:
            raise ValueError(f"Invalid verse range {current} in chapter {chapter}")
        content.append(
            pyosis.VerseCt(
                osis_id=[f"2Bar.{chapter}.{n}" for n in range(first, last + 1)],
                n=current,
                canonical=True,
                content=[verse],
            )
        )
    return content


def run(args: argparse.Namespace) -> list[Path]:
    """Download, validate, and write the OSIS text.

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
    path = Path(args.output_dir) / FILENAME
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(pyosis.OsisXML(pyosis.Osis(osis_text=document)).to_xml(), encoding="utf-8")
    return [path]


SPEC = ScraperSpec(name=WORK, help=TITLE + " to OSIS", source=SOURCE, outputs=(FILENAME,), run=run)
