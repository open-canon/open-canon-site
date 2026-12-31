"""Tests for the Questions of Bartholomew scraper and its variant apparatus."""

from open_canon_site.scrapers.gospel_of_bartholomew import parse_book


def _source() -> str:
    """Build source-shaped sections with the apparatus patterns from James's edition."""
    return """<p>Jerome, in the prologue: an introduction.</p><p>GOSPEL (QUESTIONS) OF ST. BARTHOLOMEW</p>
<p>Greek. 1 After the resurrection from the dead of our Lord Jesus Christ, Main opening.</p>
<p>2 Greek continuation.</p>
<p>3 Om.</p>
<p>Slavonic . 1 Slavonic opening.</p><p>2 Slavonic second verse.</p><p>3 Slavonic third verse.</p>
<p>Latin 2. At that time, Latin opening.</p><p>2 Latin second verse.</p><p>3 Latin third verse.</p>
<p>Greek . 4 Greek fourth verse.</p>
<p>Greek. 16-17 Greek combined.</p><p>[Slavonic. 16 First reading. 17 Second reading.]</p>
<p>Greek. 18 &lt;And Beliar said unto Hades&gt;: Be not troubled.</p>
<p>II</p><p>1 Mary section.</p>
<p>III</p><p>1 Abyss section.</p><p>6 Place (Cherukt Slav., Chairoudee Gr., Lat. 2 omits).</p>
<p>IV</p><p>37 Greek thirty seven. 38 Greek thirty eight.</p>
<p>(38 Lat. 2: Latin thirty eight. 39 Latin thirty nine.) 39 Greek thirty nine.</p>
<p>28 Greek base (al. called) first angel [Vienna MS. alternate order] and [Jerusalem MS, Lat. 1 reading one, Lat. 2 reading two]. The (twelve, lat. 2) angels.</p>
<p>42 Greek base (Lat. 2: Latin variant with pipes (canales) and an enumeration</p>
<p>45 Text (Lat. 2 enumerates all the transgressions</p>
<p>VI</p><p>1 Sin section.</p>
<p>THE BOOK OF THE RESURRECTION OF CHRIST BY BARTHOLOMEW THE APOSTLE</p>
<p>This is an editorial introduction.</p><p>The manuscript is broken.</p>
<p>Scanned and Edited by the transcription team.</p>"""


def _chapter(book, number: str):
    questions = next(item for item in book.content if item.osis_id == ["GosBarthQ"])
    return next(
        chapter for chapter in questions.content[1:] if chapter.osis_id == [f"GosBarthQ.{number}"]
    )


def _notes(verse):
    return [item for item in verse.content if getattr(item, "type_value", None) == "variant"]


def test_opening_uses_versification_and_one_note_per_source_per_verse():
    """Record the Greek omission and keep each Slavonic/Latin reading on its own verse."""
    chapter = _chapter(parse_book(_source()), "1")
    verses = {verse.n: verse for verse in chapter.content[1:]}
    assert [verse.n for verse in chapter.content[1:4]] == ["1", "2", "3"]
    assert [note.n for note in _notes(verses["1"])] == ["Slavonic", "Latin 2"]
    assert [note.n for note in _notes(verses["2"])] == ["Slavonic", "Latin 2"]
    assert [(note.n, note.content[0]) for note in _notes(verses["3"])] == [
        ("Greek", "Verse 3 is omitted in the Greek text."),
        ("Slavonic", "Slavonic third verse."),
        ("Latin 2", "Latin third verse."),
    ]
    assert all(note.lang == "en" for verse in verses.values() for note in _notes(verse))


def test_intro_and_range_readings():
    """Preserve the introduction and distinguish verses within a combined Greek range."""
    group = parse_book(_source())
    questions = next(item for item in group.content if item.osis_id == ["GosBarthQ"])
    assert any(
        getattr(item, "osis_id", []) == ["GosBarthQ.Introduction"] for item in questions.content
    )
    verses = {v.n: v for v in _chapter(group, "1").content[1:]}
    assert _notes(verses["16"])[0].content == ["First reading."]
    assert any(n.n == "Slavonic" and n.content == ["Second reading."] for n in _notes(verses["17"]))
    assert "Beliar" in verses["18"].content[0]
    notes = _notes(next(v for v in _chapter(group, "3").content[1:] if v.n == "6"))
    assert [(n.n, n.content[0]) for n in notes] == [
        ("Slavonic", "Cherukt"),
        ("Greek", "Chairoudee"),
        ("Latin 2", "omits"),
    ]


def test_latin_2_verses_38_and_39_are_separate_notes():
    """A variant spanning source paragraphs remains attached to its printed verses."""
    chapter = _chapter(parse_book(_source()), "4")
    verses = {verse.n: verse for verse in chapter.content[1:]}
    assert "Greek thirty eight." in verses["38"].content[0]
    assert [note.n for note in _notes(verses["38"])] == ["Latin 2"]
    assert _notes(verses["38"])[0].content == ["Latin thirty eight."]
    assert any(
        "Greek thirty nine." in item for item in verses["39"].content if isinstance(item, str)
    )
    assert _notes(verses["39"])[0].content == ["Latin thirty nine."]


def test_manuscript_and_inline_variants_leave_the_main_reading():
    """Keep witness readings as individual notes and remove them from the Greek text."""
    chapter = _chapter(parse_book(_source()), "4")
    verses = {verse.n: verse for verse in chapter.content[1:]}
    verse = verses["28"]
    notes = _notes(verse)
    assert [note.n for note in notes] == [
        "Greek",
        "Vienna MS",
        "Jerusalem MS",
        "Latin 1",
        "Latin 2",
    ]
    assert "al. called" not in str(verse.content[0])
    assert "alternate order" in next(note.content[0] for note in notes if note.n == "Vienna MS")
    assert "reading two" in next(note.content[0] for note in notes if note.n == "Latin 2")
    assert "twelve" in next(note.content[0] for note in notes if note.n == "Latin 2")
    verse42 = verses["42"]
    assert "canales" not in str(verse42.content[0])
    assert any(note.n == "Latin 2" and "canales" in note.content[0] for note in _notes(verse42))
    assert _notes(verses["45"])[0].content[0].endswith("transgressions")


def test_questions_text_stops_before_the_coptic_resurrection_book():
    """Keep the Questions and Coptic Resurrection as distinct books in one group."""
    book = parse_book(_source())
    assert [item.osis_id[0] for item in book.content if getattr(item, "osis_id", [])] == [
        "GosBarthQ",
        "GosBarthR",
    ]


def test_resurrection_book_is_included_as_unversified_prose():
    """Include the separate book and its broken manuscript commentary without verse IDs."""
    group = parse_book(_source())
    resurrection = next(item for item in group.content if item.osis_id == ["GosBarthR"])
    introduction = next(
        item
        for item in resurrection.content
        if getattr(getattr(item, "type_value", None), "value", None) == "introduction"
    )
    assert introduction.content[1].content == ["This is an editorial introduction."]
    assert introduction.content[2].content == ["The manuscript is broken."]
    assert all(getattr(item, "osis_id", None) == [] for item in introduction.content[1:])
