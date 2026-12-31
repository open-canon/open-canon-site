"""Regression checks for both Ante-Nicene Fathers transcriptions."""

from pathlib import Path

import pytest
from bs4 import BeautifulSoup
from open_canon_site.parser import parse_osis_file
from open_canon_site.scrapers.ante_nicene import MOSES, ZOSIMUS, _note, _paragraph, parse_book

DOCUMENTS = Path(__file__).resolve().parents[2] / "open-canon-osis-documents"


def test_notes_distinguish_manuscript_and_translation_alternatives():
    """Keep manuscript variants distinct from translations and ordinary explanations."""
    variant = _note("One ms. adds: And Adam lived 930 years.")
    alternative = _note("Or, plagues.")
    explanation = _note("i.e., of the garden.")
    assert (variant.type_value, variant.sub_type) == ("variant", "x-source-lang-grc")
    assert (alternative.type_value, alternative.sub_type) == ("alternative", "x-source-lang-grc")
    assert (explanation.type_value, explanation.sub_type) == ("explanation", None)


def test_mixed_content_preserves_spaces_and_note_position():
    """Nonbreaking spaces, embedded words and inline references stay in reading order."""
    html = (
        '<p>This<span>&nbsp;</span>is <i>it</i><sup><a href="#cite_note-1">[1]</a></sup>,'
        " a keep<span>er</span> of sheep.</p>"
    )
    notes = {"cite_note-1": "Literal reading."}
    parts = _paragraph(BeautifulSoup(html, "html.parser").p, notes).content
    assert parts[0] == "This is "
    assert parts[1].content == ["it"]
    assert parts[2].content == ["Literal reading."]
    assert parts[3] == ", a keeper of sheep."
    assert not notes


def test_missing_reference_text_is_an_error():
    """Reject incomplete notes instead of silently losing a call."""
    p = BeautifulSoup('<p>Text<sup><a href="#cite_note-2">[2]</a></sup></p>', "html.parser").p
    with pytest.raises(ValueError, match="cite_note-2"):
        _paragraph(p, {})


def test_incomplete_transcription():
    """Do not accept the opening alone as a complete text."""
    html = '<div class="mw-parser-output"><p>Revelation of Moses.</p><p>——</p><p>Account and life of Adam and Eve.</p></div>'
    with pytest.raises(ValueError, match="Incomplete"):
        parse_book(html, MOSES)


def test_greek_life_preserves_the_continuous_text_and_notes():
    """Walker has no numbered chapters or verses in this edition."""
    (book,) = parse_osis_file(DOCUMENTS / (MOSES + ".xml")).divisions
    (page,) = book.chapters
    assert len(page.body) == 23
    assert len(page.notes) == 34
    assert "Adam and Eve" in page.body[0].content[0]
    assert page.body[-1].content[-1].strip().endswith("Amen.")


def test_zosimus_continuations_and_colophon():
    """Check the continuation paragraphs, the closing testimony and both notes."""
    (book,) = parse_osis_file(DOCUMENTS / (ZOSIMUS + ".xml")).divisions
    assert [c.number for c in book.chapters] == [str(i) for i in range(1, 23)]
    assert [c.number for c in book.chapters if len(c.body) > 1] == ["15", "21"]
    assert "Jeremiah" in book.chapters[6].body[0].content[0]
    assert sum(len(c.notes) for c in book.chapters) == 2
    assert book.chapters[-1].body[-1].content[-1].strip().endswith("Amen.")
