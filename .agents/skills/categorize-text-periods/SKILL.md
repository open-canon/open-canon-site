---
name: categorize-text-periods
description: Assign Open Canon texts to the Periods index when adding, updating, or reviewing OSIS works or book divisions.
---

# Categorize text periods

The Periods index groups temporally related scriptures and stories for comparative reading.
Membership is navigational metadata, not a verdict about historicity, authorship, or canonicity.

## Period taxonomy

Use the exact keys in `src/open_canon_site/periods.json`, in their existing order:

1. Primordial / Creation — Creation and the earliest Adam and Eve narrative.
2. Antediluvian — before the Flood.
3. Postdiluvian — the Flood's aftermath through the pre-Abraham era.
4. Patriarchal — Abraham, Isaac, Jacob, Joseph and their era.
5. Mosaic / Exodus — Moses, the Exodus and wilderness.
6. Conquest and Judges — Joshua and the judges, through the transition to kingship.
7. United Monarchy — Saul, David and Solomon.
8. Divided Monarchy — the separate kingdoms, through Jerusalem's fall.
9. Babylonian Exile — the Babylonian captivity.
10. Second Temple — the Persian restoration through the pre-Christian era (use the more specific Christ/Apostolic categories for their narratives).
11. Life and Ministry of Christ — including the infancy and immediate Resurrection narratives.
12. Apostolic — the apostles and earliest Christian communities.
13. Post-Apostolic — subsequent Christian antiquity and medieval/early modern Christian works.
14. Latter-day Restoration — Restoration-era scripture and religious works.
15. Unknown — no defensible assignment.

## Decide memberships in precedence order

1. Read the primary text. Assign its substantive **claimed narrative setting(s)** first, regardless of when the surviving work was written. A genuine narrative spanning eras can belong to several periods; incidental references, quotations, typological parallels and future predictions do not qualify.
2. If no narrative setting is identifiable, use a sufficiently definite claimed period of authorship, revelation, recording or compilation. Explicit textual claims, inherited superscriptions and dated letters count; a modern editor's title or ordinary translation date does not.
3. If neither is identifiable, consult reliable scholarship; use a consensus composition period only when it is sufficiently unified to identify a collection.
4. If dates conflict or remain ambiguous, assign Unknown rather than guessing or treating mutually exclusive dating hypotheses as multi-period content.

**Restored ancient texts:** include claimed ancient texts restored via latter-day revelation or translation in both Latter-day Restoration and their claimed ancient narrative period(s), falling back to claimed ancient authorship if necessary. Original modern Restoration works (e.g. Elias) are not recovered ancient documents; classify them as Latter-day Restoration rather than by incidental ancient references.

**Book of Mormon:** retain the entire work under Latter-day Restoration only, as its independent American narrative is not organized by the biblical Levantine chronology. The Doctrine and Covenants also remains a single Restoration entry.

## Update the index

- Inspect the source OSIS `osisIDWork` and individual book `osisID` values; use actual IDs, not display titles or generated slugs. In anthologies, classify each independent book or equivalent leaf division, not the volume or its introduction. Unitary works (e.g. Shepherd of Hermas) may retain an entire-work entry even if internally divided.
- Edit `src/open_canon_site/periods.json`: each period maps a work ID to `null` for a whole-work entry, or to an array of specific book IDs within that work. Use the same book selector in multiple periods when appropriate; do not mix whole-work and book selectors for one work. Explicitly list reviewed but unresolved works under Unknown; unreviewed new books are automatically shown there.
- Keep existing ordinary collections intact. Never modify the text to support a categorization. Explain non-obvious or contested choices in the PR; cite supporting scholarship if needed.
- Run `uv run pytest tests/test_periods.py tests/test_generator.py` and verify the actual book's reading link. For added or regenerated OSIS XML also follow the repository's `osis-text-triage` skill.

## Worked examples

- Jubilees: Creation, Antediluvian, Postdiluvian, Patriarchal and Mosaic / Exodus; the narrative covers these eras even though Moses is the purported recipient.
- Gospel of Peter: Life and Ministry of Christ because its Passion/Resurrection story takes priority over the purported apostolic writer.
- Book of Moses: Primordial / Creation, Antediluvian, Mosaic / Exodus and Latter-day Restoration.
- Book of Abraham: Primordial / Creation, Patriarchal and Latter-day Restoration.
- Joseph Smith—Matthew: Life and Ministry of Christ and Latter-day Restoration.
- Elias: Latter-day Restoration only; an original Restoration-era work.
- Odes of Solomon: Unknown because the title is not itself an internal authorship claim and scholarly dating is disputed across the apostolic boundary.
