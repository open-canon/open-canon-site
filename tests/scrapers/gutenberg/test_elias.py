"""Regression tests for Gutenberg's 1914 Elias conversion."""

from pathlib import Path
from xml.etree import ElementTree as ET

from bs4 import BeautifulSoup
from open_canon_site.parser import parse_osis_file
from open_canon_site.renderer import render_content
from open_canon_site.scrapers.gutenberg.elias import (
    FRONT,
    NS,
    POEM,
    _notes,
    _poetry,
    convert,
)

N = {"o": NS}


def test_poetry_br_groups_note_and_printed_number():
    """Preserve verse-like lines, indentation, note anchors and margin numbers."""
    # Extracted source shape, including the narrow single-space label in Canto VI.
    html = "<p>  A line[2],  1810<br>\nNext line. 1820<br></p>"
    tag = BeautifulSoup(html, "html.parser").p
    root = ET.Element("root")
    notes = {"2": "2—1810. **A line.** Commentary."}
    assert _poetry(root, tag, notes, "Elias.6", 0) == 2
    assert not notes
    lines = root.findall("o:lg/o:l", N)
    assert [line.get("n") for line in lines] == ["1810", "1820"]
    assert [line.get("level") for line in lines] == ["2", "1"]
    assert lines[0].text == "A line"
    note = lines[0].find("o:note", N)
    assert note.attrib["osisRef"] == "Elias.6.1"
    assert note.attrib["canonical"] == "false"
    assert note.find("o:hi", N).text == "A line."
    assert note.tail == ","
    assert lines[1].text == "Next line."


def test_continued_note_keeps_lorenzo_snow_quotation():
    """Do not drop the second paragraph of note 18."""
    tags = BeautifulSoup(
        "<h5>CANTO FIVE</h5><p>18—1247. **Exalted Man.** Note.</p>"
        "<p>As man now is, God once was;<br>As God now is, man may be.<br></p>",
        "html.parser",
    ).find_all(["h5", "p"])
    notes, _ = _notes(tags)
    assert notes["CANTO FIVE"]["18"].splitlines() == [
        "18—1247. **Exalted Man.** Note.",
        "As man now is, God once was;",
        "As God now is, man may be.",
    ]


def test_full_structure_and_note_coverage(tmp_path):
    """Render standards-compliant line groups and anchor notes to the correct line."""
    # Compact fixture using the real ebook's headings and bracketed note scheme.
    front = "".join(f"<h2>{name}</h2><p>Text.</p>" for name in FRONT)
    headings = "".join(f"<h2>{name}</h2><p>Line[1]. 10<br>Second line.<br></p>" for name in POEM)
    notes = "".join(f"<h5>{name}</h5><p>1—10. **Line.** Note.</p>" for name in POEM)
    source = (
        "<html><body><header>Gutenberg boilerplate</header><h1>ELIAS</h1>"
        f"{front}{headings}<h2>NOTES</h2><p>Explanation: Notes.</p>{notes}"
        "<footer>License boilerplate</footer></body></html>"
    )
    output = convert(source)
    assert "boilerplate" not in output
    root = ET.fromstring(output)
    assert len(root.findall('.//o:div[@type="chapter"]', N)) == 12
    assert len(root.findall(".//o:note", N)) == 12
    assert not root.findall(".//o:verse", N)
    path = tmp_path / "elias.xml"
    path.write_text(output)
    doc = parse_osis_file(path)
    chapter = next(c for c in doc.divisions[0].chapters if c.chapter_id == "Elias.1")
    rendered = render_content(chapter.body)
    assert 'id="v-Elias.1.1"' in rendered
    assert '<span class="poetry-line-number">10</span>' in rendered
    assert 'class="note-marker"' in rendered
    assert chapter.notes[0].verse_id == "Elias.1.1"


def test_committed_edition_preserves_source_structure():
    """Check stable counts and IDs in the complete generated edition."""
    path = Path(__file__).resolve().parents[3] / "open-canon-osis-documents" / "elias.xml"
    root = ET.parse(path).getroot()
    chapters = root.findall('.//o:div[@type="chapter"]', N)
    assert len(chapters) == 12
    notes = root.findall(".//o:note", N)
    assert len(notes) == 313
    labels = [int(line.get("n")) for line in root.findall(".//o:l[@n]", N)]
    assert 3090 in labels and 4000 in labels and 3100 not in labels
    assert 1820 in labels
    assert len(root.findall(".//o:l", N)) == 3459
    ids = [node.get("osisID") for node in root.iter() if node.get("osisID")]
    assert len(ids) == len(set(ids))
