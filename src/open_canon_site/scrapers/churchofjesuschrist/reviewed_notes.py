"""Source notes reviewed individually for their primary OSIS purpose.

Keys are the complete source text, so changed notes return to triage.
"""

REVIEWED_NOTE_TYPES = {
    # 1 Nephi.16.34
    'HEB\xa0probably “consolation,” from verb naham, “be sorry, console oneself.”': 'explanation',
    # Mosiah.11.3
    'HEB\xa0related words: adjective, “shining”; verb, “to overlay or plate with metal.”': 'explanation',
    # Matthew.6.2
    'GR\xa0pretenders; the Greek word means “a play actor,” or “one who feigns, represents dramatically, or exaggerates a part.” TG\xa0Hypocrisy.': 'translation',
    # Matthew.28.19
    'GR\xa0preach to, make disciples of (meaning “make Christians in all nations”). TG\xa0Apostles; Israel, Mission of; Missionary Work; Mission of Early Saints; Mission of Latter-day Saints; Teaching.': 'alternative',
    # Acts.17.19
    'GR\xa0Hill of Ares (Mars); probably meaning the civil council which met there. Acts 17:34.': 'explanation',
    # 1 Corinthians.1.21
    'GR\xa0by means of, through.': 'alternative',
    # 1 Peter.2.9
    'GR\xa0purchased, preserved; note that in Ex. 19:5 the Hebrew word is segullah, meaning “special possession or property.” TG\xa0Israel, Mission of; Modesty; Peculiar People.': 'translation',
    # Genesis.2.2
    'HEB\xa0stopped, ceased; from the verb shavat; the noun shabbat (Engl. Sabbath) means a stopping or cessation. D&C 77:12; Moses 3:2 (1–3); Abr. 5:2 (1–3). TG\xa0Rest.': 'translation',
    # Genesis.16.12
    'HEB\xa0wild ass (metaphorical here for freedom-loving; probably a nomad). Gen. 21:20; Moses 6:38.': 'explanation',
    # Genesis.26.35
    'HEB\xa0bitterness of spirit (meaning great sorrow or grief).': 'explanation',
    # Genesis.37.36
    'HEB\xa0chief of the butchers, or the cooks; probably the chief steward.': 'alternative',
    # Leviticus.21.10
    'HEB\xa0(literally) whose hand is filled; i.e., who is equipped or authorized.': 'explanation',
    # Deuteronomy.1.17
    'HEB\xa0acknowledge faces. The idiom means to favor some unjustifiably. Lev. 19:15; Prov. 24:23; James 2:9 (1–9); D&C 1:35 (34–35); 38:16.': 'explanation',
    # Joshua.7.1
    'HEB\xa0achar means “trouble.”': 'explanation',
    # Judges.9.31
    'HEB\xa0(probably) incite the city.': 'alternative',
    # 1 Samuel.2.1
    'HEB\xa0horn; used figuratively, means “power,” “capacity.” Ps. 75:10; 89:17 (17, 24).': 'explanation',
    # Ezra.10.15
    'HEB\xa0(probably) stood up against this.': 'alternative',
    # Ecclesiastes.1.13
    'HEB\xa0(literally) “evil business”; i.e., that which is of little profit. Eccl. 4:8.': 'explanation',
    # Isaiah.2.1
    'HEB\xa0khazah, meaning “envisioned.” It means Isaiah received his message through a vision from the Lord.': 'explanation',
    # Isaiah.3.17
    'HEB\xa0expose; idiom meaning “put them to shame.”': 'explanation',
}

# Scoped source languages for reviewed notes; None denotes ordinary note text.
SEGMENTED_NOTES = {
    # Hebrews.2.7
    'HEB\xa0gods; GR\xa0angels.': [('heb', 'HEB\xa0gods; '), ('grc', 'GR\xa0angels.')],
    # 1 Peter.2.9
    'GR\xa0purchased, preserved; note that in Ex. 19:5 the Hebrew word is segullah, meaning “special possession or property.” TG\xa0Israel, Mission of; Modesty; Peculiar People.': [('grc', 'GR\xa0purchased, preserved;'), (None, ' note that in Ex. 19:5 '), ('heb', 'the Hebrew word is segullah, meaning “special possession or property.”'), (None, ' TG\xa0Israel, Mission of; Modesty; Peculiar People.')],
    # 1 Kings.17.1
    'HEB\xa0Eliyahu or Eliyah; GR\xa0Helias (Elias). Matt. 17:3 (1–4); Luke 4:25; D&C 110:13 (13–16).': [('heb', 'HEB\xa0Eliyahu or Eliyah; '), ('grc', 'GR\xa0Helias (Elias).'), (None, ' Matt. 17:3 (1–4); Luke 4:25; D&C 110:13 (13–16).')],
}
