"""Source-backed metadata for the Church's English scripture study notes.

GR and HEB are identified as alternative translations in the edition's own
abbreviation guide: https://www.churchofjesuschrist.org/study/scriptures/quad/quad/abbreviations?lang=eng
"""

from __future__ import annotations

import argparse
import html
import re
from pathlib import Path

from open_canon_site.scrapers.churchofjesuschrist.reviewed_notes import (
    REVIEWED_NOTE_TYPES,
    SEGMENTED_NOTES,
)

_PREFIX = re.compile(r"^(GR|HEB)\s+(.+)", re.DOTALL)
_ANOTHER_LANGUAGE = re.compile(r"\b(?:GR|HEB)\s+")
# These notes can contain translation discussion, explanation, or a variant as
# well as an alternative; preserve their language but leave the type unassigned.
_UNCERTAIN_PURPOSE = re.compile(
    r"\b(?:meaning|means|probably|related words|from verb|literally|"
    r"manuscript|scribal|variant)\b", re.IGNORECASE
)
_LANGUAGE = {"GR": "grc", "HEB": "heb"}


def source_metadata(text: str) -> tuple[str | None, str | None]:
    """Return (source language, note type) only when the source supports them."""
    if text in SEGMENTED_NOTES:
        return None, REVIEWED_NOTE_TYPES.get(text)
    match = _PREFIX.match(text)
    if not match or _ANOTHER_LANGUAGE.search(match.group(2)):
        return None, None
    purpose = None if _UNCERTAIN_PURPOSE.search(match.group(2)) else "alternative"
    return _LANGUAGE[match.group(1)], REVIEWED_NOTE_TYPES.get(text, purpose)


# The archived standard-works XML was produced by this scraper's predecessor.
# Replay metadata only on its exact plain note form, without reserializing the
# documents or changing source text, whitespace, IDs, or existing attributes.
_LEGACY_NOTE = re.compile(
    r'(<note canonical="false" TEIform="note")(>)(.*?)(</note>)', re.DOTALL
)
_TAG = re.compile(r"<[^>]*>")


def migrate_archived_xml(xml: str) -> tuple[str, int]:
    """Apply the import rule to an archived standard-works OSIS snapshot.

    Returns:
        The migrated XML and number of notes changed.
    """
    count = 0

    def update(match: re.Match[str]) -> str:
        """Add metadata only when this note has a supported source prefix.

        Returns:
            The original or metadata-annotated note markup.

        Raises:
            ValueError: If a reviewed note contains unexpected markup.
        """
        nonlocal count
        text = html.unescape(_TAG.sub("", match.group(3)))
        language, purpose = source_metadata(text)
        segments = SEGMENTED_NOTES.get(text)
        if not language and segments is None:
            return match.group(0)
        kind = f' type="{purpose}"' if purpose else ""
        if segments is not None:
            if '<seg type="x-source-reading"' in match.group(3):
                return match.group(0)
            # These reviewed notes are plain text in the archived snapshot. Do
            # not rewrite a note with markup or a different entity spelling.
            if html.escape(text, quote=False) != match.group(3):
                raise ValueError("Reviewed note differs from expected plain XML text")
            body = "".join(
                (f'<seg type="x-source-reading" subType="x-source-lang-{lang}">'
                 f'{html.escape(part, quote=False)}</seg>')
                if lang else html.escape(part, quote=False)
                for lang, part in segments
            )
            count += 1
            return f'{match.group(1)}{kind}>{body}{match.group(4)}'
        count += 1
        return (
            f'{match.group(1)}{kind} subType="x-source-lang-{language}"'
            f'{match.group(2)}{match.group(3)}{match.group(4)}'
        )

    return _LEGACY_NOTE.sub(update, xml), count


def main() -> None:
    """Migrate a snapshot without requiring the remote source API."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="Archived standard-works OSIS snapshot")
    parser.add_argument("output", type=Path, help="Path to the regenerated OSIS file")
    args = parser.parse_args()
    with args.input.open(encoding="utf-8", newline="") as source:
        result, count = migrate_archived_xml(source.read())
    with args.output.open("w", encoding="utf-8", newline="") as destination:
        destination.write(result)
    print(f"Migrated {count} notes: {args.input} -> {args.output}")


if __name__ == "__main__":
    main()
