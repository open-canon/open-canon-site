"""Regression coverage for source-backed standard-works note migration."""

from open_canon_site.scrapers.churchofjesuschrist.note_metadata import (
    migrate_archived_xml,
    source_metadata,
)


def test_source_edition_abbreviations_are_alternative_translations():
    """Use the publisher's labels without guessing about complex notes."""
    assert source_metadata("GR\u00a0sandal strap.") == ("grc", "alternative")
    assert source_metadata("HEB\u00a0expanse.") == ("heb", "alternative")
    assert source_metadata("GR\u00a0means this in Greek.") == ("grc", None)
    assert source_metadata("HEB\u00a0gods; GR\u00a0angels.") == (None, None)
    assert source_metadata("OR\u00a0alternative expression") == (None, None)


def test_migration_preserves_note_body_is_idempotent_and_leaves_unknowns():
    """Retain the original text and do not reprocess migrated or mixed notes."""
    before = ('<osis><note canonical="false" TEIform="note">GR\u00a0sandal strap.</note>'
              '<note canonical="false" TEIform="note">HEB\u00a0gods; GR\u00a0angels.</note>'
              '<note canonical="false" TEIform="note">OR\u00a0other.</note></osis>')
    after, count = migrate_archived_xml(before)
    assert count == 1
    assert ('<note canonical="false" TEIform="note" type="alternative" '
            'subType="x-source-lang-grc">GR\u00a0sandal strap.</note>') in after
    assert before.split('</note>', 1)[1] == after.split('</note>', 1)[1]
    assert migrate_archived_xml(after) == (after, 0)
