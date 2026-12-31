"""Render pyosis content nodes to HTML strings."""

from __future__ import annotations

import html
import re
from typing import Any

from pyosis.generated.osis_core_2_1_1 import (
    ACt,
    CaptionCt,
    DivineNameCt,
    FigureCt,
    ForeignCt,
    HeadCt,
    HiCt,
    LCt,
    LgCt,
    ListCt,
    NoteCt,
    PCt,
    QCt,
    RdgCt,
    SegCt,
    TitleCt,
    TransChangeCt,
    VerseCt,
    WCt,
)


def _container_children(item: Any) -> list[Any]:
    """Return child nodes for pyosis containers with inconsistent field layouts."""
    content = getattr(item, "content", None)
    if isinstance(content, list):
        return content

    children = getattr(item, "children", None)
    if isinstance(children, list):
        items: list[Any] = []
        text = getattr(item, "text", None)
        if isinstance(text, str) and text:
            items.append(text)
        items.extend(children)
        return items

    children = []
    for attr in ("l", "lg", "q"):
        value = getattr(item, attr, None)
        if isinstance(value, list):
            children.extend(value)
    return children


def render_content(items: list[Any], note_counter: list[int] | None = None) -> str:
    """Render a list of mixed pyosis content items to an HTML string.

    Note markers are replaced with ``<sup>`` elements whose ``data-note``
    attribute carries the pre-assigned note id from the parser.

    Args:
        items:          Mixed content list from a pyosis model.
        note_counter:   Mutable list with one integer used to number note
                        markers sequentially within a chapter.

    Returns:
        An HTML string ready for use in a Jinja2 template (mark with
        ``| safe``).
    """
    if note_counter is None:
        note_counter = [0]

    parts: list[str] = []
    for item in items:
        parts.append(_render_item(item, note_counter))
    return "".join(parts)


# ---------------------------------------------------------------------------
# Internal dispatch
# ---------------------------------------------------------------------------


def _render_item(item: Any, nc: list[int]) -> str:
    if item is None:
        return ""
    if isinstance(item, str):
        return html.escape(item)
    # Note marker tuple injected by the parser
    if isinstance(item, tuple) and len(item) == 2 and item[0] == "note_marker":
        nc[0] += 1
        label = _int_to_alpha(nc[0])
        note_id = item[1]
        return (
            f'<sup class="note-marker" data-note="{html.escape(note_id)}">'
            f'<a href="#note-{html.escape(note_id)}">{html.escape(label)}</a>'
            f"</sup>"
        )
    if isinstance(item, WCt):
        return render_content(item.content, nc)
    if isinstance(item, HiCt):
        return _render_hi(item, nc)
    if str(getattr(item, "qname", "")).endswith("}head"):
        return f"<h3>{html.escape(getattr(item, 'text', '') or '')}</h3>"
    if isinstance(item, TitleCt):
        return f"<h3>{render_content(item.content, nc)}</h3>"
    if isinstance(item, HeadCt):
        return f"<h3>{render_content(item.content, nc)}</h3>"
    if isinstance(item, PCt):
        return f"<p>{render_content(item.content, nc)}</p>"
    if isinstance(item, FigureCt):
        return _render_figure(item, nc)
    if isinstance(item, LgCt):
        return f'<div class="lg">{render_content(_container_children(item), nc)}</div>'
    if isinstance(item, LCt):
        return _render_line(item, nc)
    if isinstance(item, QCt):
        level = getattr(item, "level", 1) or 1
        return f'<div class="q q-{level}">{render_content(item.content, nc)}</div>'
    if isinstance(item, ACt):
        href = item.href or "#"
        return f'<a href="{html.escape(href)}">{render_content(item.content, nc)}</a>'
    if isinstance(item, DivineNameCt):
        return f'<span class="divine-name">{render_content(item.content, nc)}</span>'
    if isinstance(item, TransChangeCt):
        return f'<em class="transchange">{render_content(item.content, nc)}</em>'
    if isinstance(item, ForeignCt):
        return f'<em class="foreign">{render_content(item.content, nc)}</em>'
    if isinstance(item, SegCt):
        subtype = item.sub_type or ""
        kind = getattr(item.type_value, "value", item.type_value)
        if kind == "x-source-reading" and re.fullmatch(r"x-source-lang-[a-zA-Z]{3}", subtype):
            code = subtype.removeprefix("x-source-lang-").lower()
            abbreviation = _SOURCE_LANGUAGES.get(code)
            contents = list(item.content)
            prefix = ""
            if abbreviation and contents and isinstance(contents[0], str):
                match = re.match(r"^(GR|HEB)(\s+)", contents[0])
                if match and match.group(1) == abbreviation:
                    prefix = (
                        f'<span class="note-source-language">{html.escape(abbreviation)}</span>'
                    )
                    contents[0] = match.group(2) + contents[0][match.end():]
            return (f'<span class="seg note-source-reading" data-source-language="{code}">'
                    f'{prefix}{render_content(contents, nc)}</span>')
        return f'<span class="seg">{render_content(item.content, nc)}</span>'
    if isinstance(item, RdgCt):
        return render_content(item.content, nc)
    if isinstance(item, ListCt):
        items_html = "".join(
            f"<li>{render_content(getattr(li, 'content', []), nc)}</li>"
            for li in (item.content or [])
        )
        return f"<ul>{items_html}</ul>"
    if isinstance(item, NoteCt):
        # Inline note that was not pre-processed by the parser (e.g. nested)
        return ""
    if isinstance(item, VerseCt):
        # Nested verse inside another verse (unusual); skip milestone markers
        if item.s_id or item.e_id:
            return ""
        return render_content(item.content, nc)
    # Generic fallback for elements with a content list
    children = _container_children(item)
    if children:
        return render_content(children, nc)
    return ""


def _render_line(item: LCt, nc: list[int]) -> str:
    """Render poetic lines, preserving optional source numbers and indent levels."""
    attrs = 'class="l"'
    if item.level and item.level > 1:
        attrs += f' style="--poetry-indent: {item.level - 1}"'
    if item.osis_id:
        line_id = html.escape(" ".join(item.osis_id), quote=True)
        attrs += f' id="v-{line_id}" data-verse="{line_id}"'
    content = render_content(item.content, nc)
    if item.n:
        number = html.escape(str(item.n))
        content = (
            f'<span class="poetry-line-text">{content}</span>'
            f'<span class="poetry-line-number">{number}</span>'
        )
    return f"<div {attrs}>{content}</div>"


# ---------------------------------------------------------------------------
# figure element
# ---------------------------------------------------------------------------


def _render_figure(item: FigureCt, nc: list[int]) -> str:
    """Render a ``<figure>`` as an HTML ``<figure>`` with an ``<img>`` and optional caption."""
    if not item.src:
        return ""
    alt = html.escape(item.alt or "")
    img = f'<img src="{html.escape(item.src)}" alt="{alt}" loading="lazy">'
    captions = [render_content(c.content, nc) for c in item.caption if isinstance(c, CaptionCt)]
    figcaption = f"<figcaption>{' '.join(captions)}</figcaption>" if captions else ""
    return f'<figure class="osis-figure">{img}{figcaption}</figure>'


# ---------------------------------------------------------------------------
# hi (highlighting) element
# ---------------------------------------------------------------------------

_HI_TAG_MAP: dict[str, str] = {
    "bold": "strong",
    "italic": "em",
    "emphasis": "em",
    "super": "sup",
    "sup": "sup",
    "sub": "sub",
    "underline": "u",
    "line-through": "s",
    "small-caps": "span",
}


def _render_hi(item: HiCt, nc: list[int]) -> str:
    raw = getattr(item, "type_value", None)
    # Enum value gives e.g. OsisHi.ITALIC; use .value to get 'italic'
    rend = (raw.value if hasattr(raw, "value") else str(raw or "")).lower().strip()
    tag = _HI_TAG_MAP.get(rend, "span")
    css_class = ""
    if rend == "small-caps":
        css_class = ' class="small-caps"'
    inner = render_content(item.content, nc)
    return f"<{tag}{css_class}>{inner}</{tag}>"


# ---------------------------------------------------------------------------
# Note content rendering
# ---------------------------------------------------------------------------


# Labels are display conventions, while the original source code remains in NoteData.
_SOURCE_LANGUAGES = {
    "grc": "GR", "lat": "LAT", "heb": "HEB", "arc": "ARAM", "tmr": "ARAM",
    "jpa": "ARAM", "oar": "ARAM", "sam": "ARAM", "syc": "SYR", "gez": "GEZ",
    "chu": "SLA", "cop": "COP", "kat": "GEO", "geo": "GEO", "got": "GOT",
    "ara": "ARA", "akk": "AKK", "ang": "OLD ENG", "uga": "UGA",
}
# Older variant notes identify the source in n without a separate language code.
# These map to display labels only: do not invent an underlying ISO code.
_LEGACY_LANGUAGES = {"greek": "GR", "slavonic": "SLA", "latin": "LAT"}


def render_note_content(
    items: list[Any],
    source_language: str | None = None,
    source_label: str | None = None,
    note_type: str | None = None,
) -> str:
    """Render metadata and note content for both the tray and the mobile popup."""
    label = source_label.strip() if source_label else ""
    # n is also routinely used for footnote numbers and page references. Only
    # variant/alternative notes or explicit source metadata make it a candidate
    # source label, and numeric reference forms are never witness names.
    marker = re.fullmatch(r"[0-9ivxlcdm]+(?:[:.][0-9ivxlcdm]+)*[a-z]?", label, re.I)
    if marker or not (source_language or note_type in {"variant", "alternative"}):
        label = ""
    abbreviation = _SOURCE_LANGUAGES.get(source_language.lower(), "") if source_language else ""
    # A bare legacy language is not a manuscript name. Preserve its display even if
    # the precise language code is unknown; Latin 2 is a distinct source label.
    if label and not source_language:
        match = re.fullmatch(r"(Greek|Slavonic|Latin)(?:\s+(\d+))?", label, re.I)
        if match:
            abbreviation = _LEGACY_LANGUAGES[match.group(1).lower()]
            if not match.group(2):
                label = ""

    content = list(items)
    # Existing standard-works notes retain their literal GR / HEB prefix.
    # Strip it from the rendered body only when it matches structured metadata.
    if abbreviation and content and isinstance(content[0], str):
        literal = re.match(r"^\s*(GR|HEB)\s+", content[0])
        if literal and literal.group(1) == abbreviation:
            content[0] = content[0][literal.end():]

    # Only remove a clearly delimited repeated source prefix in a plain text node.
    if label and content and isinstance(content[0], str):
        pattern = r"^\s*" + re.escape(label) + r"\s*[:.]\s+"
        stripped = re.sub(pattern, "", content[0], count=1, flags=re.I)
        if stripped.strip():
            content[0] = stripped

    prefix = ""
    if abbreviation:
        prefix += f'<span class="note-source-language">{html.escape(abbreviation)}</span> '
    if label:
        prefix += f'{html.escape(label)}: '
    return prefix + render_content(content, note_counter=[0])


# ---------------------------------------------------------------------------
# Utilities
# ---------------------------------------------------------------------------


def _int_to_alpha(n: int) -> str:
    """Convert 1 → a, 2 → b, …, 26 → z, 27 → aa, …"""
    result = ""
    while n > 0:
        n, rem = divmod(n - 1, 26)
        result = chr(ord("a") + rem) + result
    return result
