# Source-note migration audit

The existing English Latter-day Saint Standard Works contain language labels in
note text, not in OSIS metadata. The publisher's [abbreviation guide](https://www.churchofjesuschrist.org/study/scriptures/quad/quad/abbreviations?lang=eng)
defines `GR` and `HEB` as alternate translations from Greek and Hebrew. John
1:27's `GR sandal strap` is therefore an alternative translation, not evidence
of a manuscript variant. The existing note text remains intact.

The reproducible migration in `scrapers.churchofjesuschrist.note_metadata`
replays the same prefix interpretation used by the importer against the archived
OSIS snapshots. It only touches the original, untyped note form. It marks the
source code as `grc` or `heb` and sets `type="alternative"` where the note is
not flagged as a possible broader discussion. In 2,396 single-language notes:

| Document | Source language recorded | Alternative | Purpose left open |
| --- | ---: | ---: | ---: |
| Book of Mormon | 5 | 3 | 2 |
| New Testament | 1,132 | 1,127 | 5 |
| Old Testament | 1,259 | 1,245 | 14 |

The purpose check is deliberately conservative; for example, Matthew 6:2
combines an alternate rendering with a discussion of the Greek word. A note left
open retains its source-language metadata and full original content, and may be
reviewed individually without changing the source text. No source or witness is invented.

Two mixed-language notes are unchanged because the single-language subtype
cannot express both of their sources: Hebrews 2:7 (`HEB …; GR …`) and 1 Kings
17:1 (`HEB …; GR …`). Preserve both readings and their references until the
project adopts a representation for multiple languages within one note.

An audit of language- and witness-related wording in other documents found
editorial notes, citations, manuscript comparisons and foreign words in the
same free-text field. Examples include Acts of Paul and Thecla's Greek and
Bodleian Latin comparison, Barnabas's Old Latin omission, and readings attributed
to Athanasius in the Shepherd of Hermas. These require source-specific handling
rather than the Standard Works prefix rule. For example, the Barnabas note
explicitly reports a variant omission, but its `n` already holds a printed
footnote reference; preserve both that reference and the Old Latin witness when
migrating it. These notes have not yet been reclassified. The Bartholomew scraper
and its witness-specific notes are still on PR #165 and need coordination there.

The triage rendered 240 Book of Mormon, 261 New Testament and 930 Old Testament
pages. Verse counts and visible plain text were unchanged. The structural checker
reported no new findings; its repeated-word and punctuation hints concern text
already present in the baseline. Removing only the generated metadata attributes
reconstructs each original XML snapshot byte-for-byte. Existing XSD validation
errors in all three snapshots are unchanged; the new note attributes validate in
a separate OSIS 2.1.1 fixture.
