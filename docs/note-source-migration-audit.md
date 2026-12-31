# Source-note migration audit

The existing English Latter-day Saint Standard Works contain language labels in
note text, not in OSIS metadata. The publisher's [abbreviation guide](https://www.churchofjesuschrist.org/study/scriptures/quad/quad/abbreviations?lang=eng)
defines `GR` and `HEB` as alternate translations from Greek and Hebrew. John
1:27's `GR sandal strap` is therefore an alternative translation, not evidence
of a manuscript variant. The existing note text remains intact.

The reproducible migration in `scrapers.churchofjesuschrist.note_metadata`
replays the same source-backed interpretation used by the importer against the
archived OSIS snapshots. It only touches the original, untyped note form. It
records a source code on 2,398 notes: 5 in the Book of Mormon, 1,133 in the New
Testament and 1,260 in the Old Testament. The 20 notes reviewed individually
have the agreed `alternative`, `explanation` or `translation` classifications;
the exact text reviewed is recorded in `reviewed_notes.py` so a changed source
returns to triage.

Isaiah 24:15 retains its Hebrew language metadata but its type is deliberately
unset: the note suggests a possible scribal error without establishing which
witness has which reading. No source or witness has been invented.

Hebrews 2:7 and 1 Kings 17:1 each contain Hebrew and Greek in a single note.
Each source-specific passage is now wrapped in an OSIS `<seg
 type="x-source-reading" subType="x-source-lang-XXX">`, so the two readings
remain together and their language codes remain distinct. Their note type is
left unset; no manuscript variant is asserted. The Greek reading and Hebrew
comparison in 1 Peter 2:9 are similarly scoped, with type `translation`.
Text outside the segments, including shared references, remains in the same
note. The segment subtype identifies the source under discussion; it does not
change the language of the English note itself.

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
already present in the baseline. Removing the added metadata attributes and
source-reading segment tags reconstructs each original XML snapshot byte-for-byte.
Existing XSD validation errors in all three snapshots are unchanged; the added
attributes and segments validate in a separate OSIS 2.1.1 fixture.
