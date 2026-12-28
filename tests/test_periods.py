"""Tests for the independent, book-level Periods library index."""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from open_canon_site.generator import (
    _DEFAULT_PERIODS_PATH,
    _group_into_periods,
    generate_site,
)
from open_canon_site.parser import parse_osis_file

ROOT = Path(__file__).resolve().parents[1]
NS = "{http://www.bibletechnologies.net/2003/OSIS/namespace}"


def _document(tmp_path, work, content):
    path = tmp_path / f"{work}.xml"
    path.write_text(
        f'<osis xmlns="{NS[1:-1]}"><osisText osisIDWork="{work}" xml:lang="en">'
        f'<header><work osisWork="{work}"><title>{work}</title></work></header>'
        f"{content}</osisText></osis>",
        encoding="utf-8",
    )
    return path


def _book(book):
    return (
        f'<div type="book" osisID="{book}"><title>{book}</title>'
        f'<div type="chapter" osisID="{book}.1">'
        f'<verse osisID="{book}.1.1">Text.</verse></div></div>'
    )


def _titles(groups):
    return {group["name"]: [entry.title for entry in group["documents"]] for group in groups}


def test_periods_resolve_nested_books_and_unclassified_siblings(tmp_path):
    path = _document(
        tmp_path,
        "Anthology",
        '<div type="book" osisID="Wrapper"><title>Wrapper</title>'
        '<div type="introduction"><title>Intro</title><p>Introduction.</p></div>'
        + _book("First")
        + _book("Second")
        + "</div>",
    )
    doc = parse_osis_file(path)
    groups = _group_into_periods(
        [doc],
        {
            "Antediluvian": {"anthology": ["first", "FIRST"]},
            "Patriarchal": {"ANTHOLOGY": ["First"]},
            "Unknown": {},
        },
    )
    assert _titles(groups) == {
        "Antediluvian": ["First"],
        "Patriarchal": ["First"],
        "Unknown": ["Second"],
    }
    assert groups[0]["documents"][0].url == "anthology/first/first-1.html"
    assert any(div.div_id == "Wrapper" and div.chapters for div in doc.divisions)


def test_periods_are_work_scoped_and_unknown_is_independent(tmp_path):
    paths = [_document(tmp_path, name, _book("Same")) for name in ("One", "Two")]
    docs = [parse_osis_file(path) for path in paths]
    groups = _group_into_periods(
        docs,
        {"Mosaic / Exodus": {"One": ["Same"]}, "Unknown": {}},
    )
    assert _titles(groups) == {"Mosaic / Exodus": ["Same"], "Unknown": ["Two"]}
    assert groups[1]["documents"][0].url == "two/index.html"


def test_new_composite_unknown_has_individual_books(tmp_path):
    doc = parse_osis_file(_document(tmp_path, "New", _book("A") + _book("B")))
    groups = _group_into_periods([doc], {"Unknown": {}})
    assert _titles(groups) == {"Unknown": ["A", "B"]}
    assert [entry.url for entry in groups[0]["documents"]] == ["new/a/a-1.html", "new/b/b-1.html"]


def test_restored_ancient_books_and_book_of_mormon_exception(tmp_path):
    pgp = _document(tmp_path, "pgp", _book("Moses") + _book("Abraham"))
    bom = _document(tmp_path, "bom", _book("1Ne") + _book("2Ne"))
    groups = _group_into_periods([parse_osis_file(pgp), parse_osis_file(bom)])
    titles = _titles(groups)
    assert titles["Primordial / Creation"] == ["Moses", "Abraham"]
    assert titles["Antediluvian"] == ["Moses"]
    assert titles["Patriarchal"] == ["Abraham"]
    assert titles["Mosaic / Exodus"] == ["Moses"]
    assert titles["Latter-day Restoration"] == ["Moses", "Abraham", "bom"]
    assert all(
        "bom" not in names for name, names in titles.items() if name != "Latter-day Restoration"
    )
    assert "Unknown" not in titles


def test_period_index_links_and_existing_collections(tmp_path):
    doc = _document(tmp_path, "pgp", _book("Moses") + _book("Abraham"))
    custom = tmp_path / "collections.json"
    custom.write_text('[{"name":"My Library","work_ids":["pgp"]}]', encoding="utf-8")
    output = tmp_path / "site"
    generate_site([doc], output, collections_path=custom)
    html = (output / "index.html").read_text(encoding="utf-8")
    assert 'id="periods"' in html
    assert "Primordial / Creation" in html
    assert "Latter-day Restoration" in html
    assert "My Library" in html
    assert 'href="pgp/index.html"' in html
    assert 'href="pgp/moses/moses-1.html"' in html
    assert 'href="pgp/abraham/abraham-1.html"' in html
    assert (output / "pgp" / "moses" / "moses-1.html").is_file()
    assert (output / "pgp" / "abraham" / "abraham-1.html").is_file()
    sidebar = (output / "pgp" / "moses" / "moses-1.html").read_text(encoding="utf-8")
    assert "My Library" in sidebar


def test_period_catalog_selectors_match_repository_books():
    """Validate curated selectors against the checked-in source XML, without rendering it."""
    sources = sorted((ROOT / "open-canon-osis-documents").glob("*.xml"))
    if not sources:
        pytest.skip("Requires the source corpus (not included with the installed package)")
    config = json.loads(_DEFAULT_PERIODS_PATH.read_text(encoding="utf-8"))
    assert list(config)[-1] == "Unknown"
    whole = set()
    divisions = {}
    for period in config.values():
        for work, ids in period.items():
            if ids is None:
                whole.add(work.casefold())
            else:
                divisions.setdefault(work.casefold(), set()).update(i.casefold() for i in ids)
    assert not whole.intersection(divisions), "A work cannot be both whole and split"
    actual_works = set()
    actual_books = {}
    for path in sources:
        text = ET.parse(path).getroot().find(f".//{NS}osisText")
        assert text is not None
        work = text.attrib["osisIDWork"].casefold()
        actual_works.add(work)
        candidates = [
            div
            for div in text.iter(f"{NS}div")
            if div.attrib.get("type", "").casefold() in {"book", "bookgroup", "testament"}
        ]
        # Only leaf books are independent entries; wrapper introductions are not.
        leaves = {
            div.attrib["osisID"].casefold()
            for div in candidates
            if div.attrib.get("osisID")
            and not any(
                child is not div
                and child.attrib.get("type", "").casefold() in {"book", "bookgroup", "testament"}
                for child in div.iter(f"{NS}div")
            )
        }
        actual_books[work] = leaves
    # New, unreviewed books must be allowed: the runtime fallback puts them
    # in Unknown. Reject stale selectors without requiring a new assignment.
    assert whole.union(divisions) <= actual_works
    for work, expected in divisions.items():
        assert expected <= actual_books[work], work
