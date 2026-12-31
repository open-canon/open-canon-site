"""Tests for the OSIS content renderer."""

from __future__ import annotations

from open_canon_site.renderer import _int_to_alpha, render_content, render_note_content

# ---------------------------------------------------------------------------
# Utilities
# ---------------------------------------------------------------------------


def test_int_to_alpha_single():
    assert _int_to_alpha(1) == "a"
    assert _int_to_alpha(26) == "z"


def test_int_to_alpha_double():
    assert _int_to_alpha(27) == "aa"
    assert _int_to_alpha(52) == "az"


# ---------------------------------------------------------------------------
# Rendering plain strings
# ---------------------------------------------------------------------------


def test_render_plain_string():
    assert render_content(["Hello world"]) == "Hello world"


def test_render_html_escaped():
    assert render_content(["<b>bold</b>"]) == "&lt;b&gt;bold&lt;/b&gt;"


def test_render_none_item():
    assert render_content([None]) == ""


def test_render_empty_list():
    assert render_content([]) == ""


# ---------------------------------------------------------------------------
# Note markers
# ---------------------------------------------------------------------------


def test_render_note_marker_tuple():
    nc = [0]
    result = render_content([("note_marker", "doc-n1")], nc)
    assert '<sup class="note-marker"' in result
    assert 'data-note="doc-n1"' in result
    assert ">a<" in result  # first marker is "a"


def test_render_note_marker_increments():
    nc = [0]
    content = [
        ("note_marker", "doc-n1"),
        ("note_marker", "doc-n2"),
    ]
    result = render_content(content, nc)
    assert ">a<" in result
    assert ">b<" in result


def test_render_note_marker_links_to_note():
    nc = [0]
    result = render_content([("note_marker", "doc-n1")], nc)
    assert 'href="#note-doc-n1"' in result


# ---------------------------------------------------------------------------
# Pyosis element rendering
# ---------------------------------------------------------------------------


def _make_hi(type_value_str: str, inner: str):
    """Create a HiCt instance with the given type."""
    from pyosis.generated.osis_core_2_1_1 import HiCt, OsisHi

    return HiCt.model_construct(type_value=OsisHi(type_value_str), content=[inner])


def test_render_hi_italic():
    hi = _make_hi("italic", "word")
    assert render_content([hi]) == "<em>word</em>"


def test_render_hi_bold():
    hi = _make_hi("bold", "word")
    assert render_content([hi]) == "<strong>word</strong>"


def test_render_hi_superscript():
    hi = _make_hi("super", "3")
    assert render_content([hi]) == "<sup>3</sup>"


def test_render_hi_subscript():
    hi = _make_hi("sub", "2")
    assert render_content([hi]) == "<sub>2</sub>"


def test_render_hi_small_caps():
    hi = _make_hi("small-caps", "Lord")
    assert 'class="small-caps"' in render_content([hi])


def _make_divine_name(text: str):
    from pyosis.generated.osis_core_2_1_1 import DivineNameCt

    return DivineNameCt.model_construct(content=[text])


def test_render_divine_name():
    dn = _make_divine_name("LORD")
    result = render_content([dn])
    assert '<span class="divine-name">LORD</span>' == result


def test_render_line_group_from_structured_children():
    from pyosis.generated.osis_core_2_1_1 import LCt, LgCt

    lg = LgCt.model_construct(
        l=[
            LCt.model_construct(content=["Line one"]),
            LCt.model_construct(content=["Line two"]),
        ]
    )

    assert (
        render_content([lg])
        == '<div class="lg"><div class="l">Line one</div><div class="l">Line two</div></div>'
    )


def _make_note_ct(inner: str):
    from pyosis.generated.osis_core_2_1_1 import NoteCt

    return NoteCt.model_construct(content=[inner])


def test_render_inline_note_is_suppressed():
    """NoteCt instances that were not pre-processed by parser should be hidden."""
    note = _make_note_ct("Note text")
    assert render_content([note]) == ""


def test_render_note_content():
    result = render_note_content(["See <b>John</b> 1:1"])
    assert "See &lt;b&gt;John&lt;/b&gt; 1:1" in result


# ---------------------------------------------------------------------------
# Mixed content
# ---------------------------------------------------------------------------


def test_render_mixed_string_and_elements():
    hi = _make_hi("italic", "own")
    result = render_content(["In his ", hi, " image"])
    assert result == "In his <em>own</em> image"


# ---------------------------------------------------------------------------
# Figures
# ---------------------------------------------------------------------------


def test_render_figure_with_alt_and_escaped_src():
    import pyosis

    figure = pyosis.FigureCt(src="https://example.org/a.jpg?x=1&y=2", alt='A "plate"')
    out = render_content([figure])
    assert out == (
        '<figure class="osis-figure"><img src="https://example.org/a.jpg?x=1&amp;y=2" '
        'alt="A &quot;plate&quot;" loading="lazy"></figure>'
    )


def test_render_figure_without_src_renders_nothing():
    import pyosis

    assert render_content([pyosis.FigureCt()]) == ""


def test_render_figure_caption():
    import pyosis

    figure = pyosis.FigureCt(src="a.jpg", caption=[pyosis.CaptionCt(content=["Plate I"])])
    assert "<figcaption>Plate I</figcaption>" in render_content([figure])


def test_note_source_metadata_and_deduplication():
    from open_canon_site.renderer import render_note_content

    assert render_note_content(["Latin 2: A reading."], "lat", "Latin 2", "variant") == (
        '<span class="note-source-language">LAT</span> Latin 2: A reading.'
    )
    assert render_note_content(["Another reading."], None, "Slavonic", "variant") == (
        '<span class="note-source-language">SLA</span> Another reading.'
    )
    assert render_note_content(["Another reading."], None, "Latin 2", "variant") == (
        '<span class="note-source-language">LAT</span> Latin 2: Another reading.'
    )
    assert render_note_content(["Latin 2 continues."], "lat", "Latin 2", "variant").endswith(
        "Latin 2: Latin 2 continues."
    )
    assert render_note_content(["Text"], "tmr", "Vienna MS", "variant") == (
        '<span class="note-source-language">ARAM</span> Vienna MS: Text'
    )
    assert render_note_content(["Ordinary."], None, "1", None) == "Ordinary."
    assert render_note_content(["Ordinary."], None, "150:10", "explanation") == "Ordinary."
    assert render_note_content(["Ordinary."], None, "Budge", "explanation") == "Ordinary."
    assert render_note_content(["Text."], "lat", "150:10", "alternative") == (
        '<span class="note-source-language">LAT</span> Text.'
    )
    assert render_note_content(["Text"], "zzz", "<MS>", "alternative") == "&lt;MS&gt;: Text"


def test_note_literal_language_prefix_is_rendered_once():
    assert render_note_content(["GR\u00a0sandal strap."], "grc", None, "alternative") == (
        '<span class="note-source-language">GR</span> sandal strap.'
    )
    assert render_note_content(["HEB\u00a0expanse."], "heb", None, "alternative") == (
        '<span class="note-source-language">HEB</span> expanse.'
    )
    assert render_note_content(["GR\u00a0sandal strap."]) == "GR\u00a0sandal strap."


def test_scoped_source_readings_keep_labels_in_place():
    from pyosis.generated import SegCt

    items = [
        SegCt(
            type_value="x-source-reading", sub_type="x-source-lang-heb", content=["HEB\u00a0gods;"]
        ),
        " ",
        SegCt(
            type_value="x-source-reading", sub_type="x-source-lang-grc", content=["GR\u00a0angels."]
        ),
    ]
    rendered = render_note_content(items)
    assert 'data-source-language="heb"' in rendered
    assert 'data-source-language="grc"' in rendered
    assert '<span class="note-source-language">HEB</span>\u00a0gods;' in rendered
    assert '<span class="note-source-language">GR</span>\u00a0angels.' in rendered
