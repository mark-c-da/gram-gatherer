"""Keyword classify + caption-sufficiency + light field extraction."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

TYPE_TO_FOLDER = {
    "recipe": "recipes",
    "book": "books",
    "album": "albums",
    "song": "songs",
    "workout": "workouts",
    "other": "other",
}

RECIPE_WORDS = (
    "recipe",
    "ingredients",
    "tbsp",
    "tsp",
    "tablespoon",
    "teaspoon",
    "preheat",
    "bake",
    "oven",
    "simmer",
    "whisk",
    "saute",
    "sauté",
    "cook",
    "cups",
    "clove",
    "marinade",
    "serving",
)
BOOK_WORDS = (
    "book",
    "books",
    "bookstagram",
    "bookrecs",
    "novel",
    "author",
    "memoir",
    "paperback",
    "hardcover",
    "isbn",
    "chapter",
    "pages",
    "reading",
    "currently reading",
)
ALBUM_WORDS = (
    "album",
    "vinyl",
    "tracklist",
    "spotify",
    "apple music",
    "listen to",
    "discography",
    "albums",
    "playlist",
    "new music",
    "lp",
    "ep",
    "released",
    "stream",
)
SONG_STRONG_WORDS = (
    "chords",
    "chord",
    "tabs",
    "tab",
    "capo",
    "strumming",
    "fingerpicking",
    "fingerstyle",
    "chord progression",
    "chord chart",
)
SONG_WORDS = SONG_STRONG_WORDS + (
    "guitar",
    "ukulele",
    "piano",
    "progression",
    "how to play",
    "tutorial",
    "lesson",
)
WORKOUT_WORDS = (
    "workout",
    "workouts",
    "exercise",
    "exercises",
    "reps",
    "rounds",
    "sets",
    "plank",
    "pushups",
    "push-ups",
    "conditioning",
    "homeworkout",
    "circuit",
    "amrap",
    "emom",
    "dumbbell",
    "kettlebell",
)
ROUNDS_RE = re.compile(r"\b\d+\s*rounds?\b", re.I)
MOVE_LINE_RE = re.compile(r"^\s*\d+\s+[A-Za-z].+", re.M)

MEASURE_RE = re.compile(
    r"\b\d+([./]\d+)?\s*(cups?|tbsp|tsp|tablespoons?|teaspoons?|oz|ounces?|lbs?|g|kg|ml|l)\b",
    re.I,
)
HASHTAG_RE = re.compile(r"#\S+")
MENTION_RE = re.compile(r"@\S+")
NON_SLUG_RE = re.compile(r"[^a-z0-9]+")
TITLE_BY_AUTHOR_RE = re.compile(
    r"^\s*(?:[-*•]\s*)?(?P<title>.+?)\s+by\s+(?P<author>[A-Z][\w.'-]+(?:\s+[A-Z][\w.'-]+){0,3})\s*$"
)
BOOK_LIST_HEADING_RE = re.compile(
    r"\b(books?\s+mentioned|book\s+recs?|reading\s+list|tbr)\b",
    re.I,
)


CHORD_RE = re.compile(r"^[A-G](?:#|b)?(?:maj|min|dim|aug|sus|add|m|M)?\d{0,2}(?:sus\d|add\d|b\d|#\d)?(?:/[A-G](?:#|b)?)?$")
CHORD_SPLIT_RE = re.compile(r"[\s,|>→–—-]+")
SECTION_LABEL_RE = re.compile(r"^\s*(?:[-*•]\s*)?([A-Za-z][A-Za-z0-9 ]{0,24}?)\s*[:=]\s*(.+)$")
CAPO_RE = re.compile(r"\bcapo\s*(?:on|at|fret)?\s*(?:the\s*)?(\d{1,2}|[a-z]+(?:th|st|nd|rd))\b", re.I)
KEY_RE = re.compile(r"\b(?:in\s+the\s+)?key\s+of\s+([A-G](?:#|b)?m?)\b", re.I)

ALBUM_CUE_LEADS = {"finally", "next", "first", "lastly", "then", "also", "plus", "and"}
ALBUM_TITLE_CONNECTORS = {
    "and", "the", "of", "a", "an", "in", "on", "to", "for", "at",
    "out", "up", "off", "down", "over", "is", "my", "your", "it", "no", "me", "you",
}
ALBUM_ARTIST_CONNECTORS = {"and", "&", "x"}
ALBUM_TITLE_BLOCKLIST = {
    "photo", "photos", "video", "music", "produced", "written", "directed", "shot",
    "edited", "cover art", "curated", "posted", "made", "hosted", "created", "followed",
    "album", "albums", "song", "songs", "post", "reel", "credit", "credits", "art",
    "design", "words", "lyrics", "new albums", "music video", "special thanks", "thanks",
}
BY_SPLIT_RE = re.compile(r"\s+by\s+", re.I)
SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+|\n+")
LIST_PREFIX_RE = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s*")
DASH_ALBUM_RE = re.compile(
    r"^\s*(?:[-*•]|\d+[.)])\s*[*_]*(?P<title>[^—–\-*_]{2,80}?)[*_]*\s+[—–-]\s+(?P<artist>[^—–\-]{2,60}?)\s*(?:[—–-].*)?$"
)


@dataclass
class StructuredItem:
    item_type: str
    folder: str
    title: str
    author: str = ""
    fields: dict[str, str] = field(default_factory=dict)
    ingredients: list[str] = field(default_factory=list)
    steps: list[str] = field(default_factory=list)
    books: list[str] = field(default_factory=list)
    moves: list[str] = field(default_factory=list)
    albums: list[str] = field(default_factory=list)
    chords: list[str] = field(default_factory=list)
    progressions: list[str] = field(default_factory=list)


def classify(text: str) -> str:
    lowered = (text or "").lower()
    song_score = _song_score(text or "")
    album_score = _score(lowered, ALBUM_WORDS)
    book_score = _score(lowered, BOOK_WORDS)
    if song_score >= 2 and song_score >= album_score:
        return "song"
    book_hit = bool(extract_book_mentions(text) or BOOK_LIST_HEADING_RE.search(text or ""))
    if book_hit and not (album_score >= 2 and album_score > book_score):
        return "book"
    album_bonus = 2 if album_score >= 1 and len(extract_album_mentions(text)) >= 2 else 0
    scores = {
        "recipe": _score(lowered, RECIPE_WORDS) + (2 if MEASURE_RE.search(lowered) else 0),
        "book": book_score,
        "album": album_score + album_bonus,
        "song": song_score,
        "workout": _score(lowered, WORKOUT_WORDS) + (2 if ROUNDS_RE.search(lowered) else 0),
    }
    best = max(scores, key=scores.get)
    if scores[best] >= 2:
        return best
    return "other"


SWIPE_RE = re.compile(
    r"\b(swipe|slides?|carousel|see (the )?(list|slides?)|link in bio)\b",
    re.I,
)


def caption_sufficient(caption: str) -> bool:
    """True when the caption already has the item — before OCR or Whisper."""
    text = caption or ""
    if not text.strip():
        return False
    if extract_book_mentions(text):
        return True
    if _workout_in_caption(text):
        return True
    if _score(text.lower(), RECIPE_WORDS) >= 2 or bool(MEASURE_RE.search(text)):
        return True
    if is_song_text(text):
        return bool(extract_chords(text))
    mentions = extract_album_mentions(text)
    if len(mentions) >= 2 and _score(text.lower(), ALBUM_WORDS) >= 1:
        return True
    if _score(text.lower(), ALBUM_WORDS) >= 2 and (mentions or len(_strip_tags(text)) >= 120):
        return True
    # "Swipe for the list" is not enough even if it talks about books.
    if SWIPE_RE.search(text):
        return False
    cleaned = _strip_tags(text)
    if len(cleaned) < 80:
        return False
    kind = classify(text)
    if kind == "album":
        return bool(mentions)
    if kind in {"recipe", "book", "workout"}:
        return True
    return len(cleaned) >= 200


def extract_workout_moves(text: str) -> list[str]:
    moves: list[str] = []
    for raw in (text or "").splitlines():
        line = raw.strip()
        if not line:
            continue
        if ROUNDS_RE.search(line) or re.search(r"conditioning|circuit|warmup|cool.?down", line, re.I):
            moves.append(line)
            continue
        if MOVE_LINE_RE.match(line) and not MEASURE_RE.search(line):
            moves.append(line)
    return moves[:40]


def _workout_in_caption(text: str) -> bool:
    if _score(text.lower(), WORKOUT_WORDS) >= 2:
        return True
    numbered = MOVE_LINE_RE.findall(text or "")
    return bool(ROUNDS_RE.search(text or "")) and len(numbered) >= 3


def extract_book_mentions(text: str) -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for raw in (text or "").splitlines():
        match = TITLE_BY_AUTHOR_RE.match(raw.strip())
        if not match:
            continue
        title = match.group("title").strip(" -–—:").strip()
        author = match.group("author").strip()
        if len(title) < 3 or title.lower() in {"books mentioned", "book", "books"}:
            continue
        key = (title.lower(), author.lower())
        if key in seen:
            continue
        seen.add(key)
        found.append((title, author))
    return found


def extract_album_mentions(text: str) -> list[tuple[str, str]]:
    """Return (title, artist) pairs from list lines and spoken "Title by Artist" sentences."""
    found: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()

    def add(title: str, artist: str) -> None:
        title = title.strip(" -–—:*_\"'").strip()
        artist = artist.strip(" -–—:*_\"'.,").strip()
        if len(title) < 2 or len(artist) < 2:
            return
        if title.lower() in ALBUM_TITLE_BLOCKLIST:
            return
        key = (title.lower(), artist.lower())
        if key in seen:
            return
        seen.add(key)
        found.append((title, artist))

    for raw in (text or "").splitlines():
        match = DASH_ALBUM_RE.match(raw)
        if match:
            add(match.group("title"), match.group("artist"))
    for sentence in SENTENCE_SPLIT_RE.split(text or ""):
        sentence = LIST_PREFIX_RE.sub("", sentence).strip().replace("*", "").replace("_", " ")
        for pair in _title_by_artist_pairs(sentence):
            add(*pair)
    return found[:40]


def _title_by_artist_pairs(sentence: str) -> list[tuple[str, str]]:
    pieces = BY_SPLIT_RE.split(sentence)
    pairs: list[tuple[str, str]] = []
    for before, after in zip(pieces, pieces[1:]):
        title = _trailing_title(before)
        artist = _leading_artist(after)
        if title and artist:
            pairs.append((title, artist))
    return pairs


def _trailing_title(before: str) -> str:
    tokens = before.split()
    run: list[str] = []
    for token in reversed(tokens):
        if token[-1] in ",;:!?.":
            break
        word = token.strip("\"'()")
        if not word:
            break
        if word[0].isupper() or word[0].isdigit():
            run.append(token)
        elif word.lower() in ALBUM_TITLE_CONNECTORS:
            run.append(token)
        else:
            break
        if len(run) >= 8:
            break
    run.reverse()
    while run and run[0].lower().strip("\"'") in ALBUM_TITLE_CONNECTORS - {"the", "a", "an", "my", "your", "no", "me", "you", "it"}:
        run.pop(0)
    while run and run[0].lower().strip("\"'") in ALBUM_CUE_LEADS:
        run.pop(0)
    while run and run[-1].lower() in ALBUM_TITLE_CONNECTORS - {"out", "up", "off", "down", "over", "me", "you", "it"}:
        run.pop()
    if not run or not (run[0][0].isupper() or run[0][0].isdigit()):
        return ""
    return " ".join(run)


def _leading_artist(after: str) -> str:
    tokens = after.split()
    run: list[str] = []
    for idx, token in enumerate(tokens):
        word = token.strip("\"'()")
        bare = word.rstrip(",;:!?.")
        if not bare:
            break
        if bare.lower() in ALBUM_ARTIST_CONNECTORS and run:
            nxt = tokens[idx + 1] if idx + 1 < len(tokens) else ""
            if nxt and (nxt[0].isupper() or nxt[0].isdigit()):
                run.append(bare)
                continue
            break
        if not (bare[0].isupper() or bare[0].isdigit()):
            break
        run.append(bare)
        if word[-1] in ",;:!?." or len(run) >= 6:
            break
    while run and run[-1].lower() in ALBUM_ARTIST_CONNECTORS:
        run.pop()
    return " ".join(run)


def _chord_tokens(line: str) -> list[str]:
    body = line.strip()
    label = SECTION_LABEL_RE.match(body)
    if label:
        body = label.group(2)
    tokens = [t.strip("()[]") for t in CHORD_SPLIT_RE.split(body) if t.strip("()[]")]
    return tokens


def _chord_line(line: str) -> list[str]:
    tokens = _chord_tokens(line)
    if len(tokens) < 3:
        return []
    chords = [t for t in tokens if CHORD_RE.match(t)]
    if len(chords) != len(tokens):
        return []
    return chords


def extract_chords(text: str) -> list[str]:
    """Distinct chord symbols, in order, from lines that read as chord progressions."""
    seen: set[str] = set()
    chords: list[str] = []
    for raw in (text or "").splitlines():
        for chord in _chord_line(raw):
            if chord not in seen:
                seen.add(chord)
                chords.append(chord)
    return chords


def extract_progressions(text: str) -> list[str]:
    """Chord lines as "Label: Am F C G" (label defaults to Progression)."""
    lines: list[str] = []
    seen: set[str] = set()
    for raw in (text or "").splitlines():
        chords = _chord_line(raw)
        if not chords:
            continue
        label_match = SECTION_LABEL_RE.match(raw.strip())
        label = label_match.group(1).strip().title() if label_match else "Progression"
        entry = f"{label}: {' '.join(chords)}"
        if entry not in seen:
            seen.add(entry)
            lines.append(entry)
    return lines[:20]


def extract_key_capo(text: str) -> str:
    parts: list[str] = []
    key = KEY_RE.search(text or "")
    if key:
        parts.append(f"Key {key.group(1)}")
    capo = CAPO_RE.search(text or "")
    if capo:
        parts.append(f"Capo {capo.group(1)}")
    return ", ".join(parts)


SONG_HASHTAG_RE = re.compile(r"#\w*(?:tabs?|chords?|fingerstyle|guitar\w*)\b", re.I)


def _song_score(text: str) -> int:
    lowered = (text or "").lower()
    score = _score(lowered, SONG_WORDS)
    if SONG_HASHTAG_RE.search(text or ""):
        score += 1
    if extract_chords(text):
        score += 2
    return score


def is_song_text(text: str) -> bool:
    """Tabs/chords reel: a strong word (chords, tab, capo…) or a written chord line."""
    lowered = (text or "").lower()
    return (
        _score(lowered, SONG_STRONG_WORDS) >= 1
        or bool(re.search(r"#\w*(?:tabs?|chords?)\b", lowered))
        or _song_score(text or "") >= 2
    )


def structure_item(text: str, fallback_author: str = "") -> StructuredItem:
    item_type = classify(text)
    title = title_from_text(text)
    author = fallback_author.strip()
    item = StructuredItem(
        item_type=item_type,
        folder=TYPE_TO_FOLDER[item_type],
        title=title,
        author=author,
    )
    if item_type == "recipe":
        item.ingredients = _extract_list_section(text, ("ingredient",))
        item.steps = _extract_list_section(text, ("instruction", "method", "steps", "directions"))
        if not item.ingredients:
            item.ingredients = [line for line in _meaningful_lines(text) if MEASURE_RE.search(line)][:20]
    elif item_type == "book":
        item.books = [f"{title} — {author}" for title, author in extract_book_mentions(text)]
        item.fields["why_save"] = _first_sentence(text)
        if not item.author:
            item.author = _author_guess(text)
    elif item_type == "album":
        mentions = extract_album_mentions(text)
        if mentions:
            item.albums = [f"*{title}* — {artist}" for title, artist in mentions]
            item.fields["curator"] = author or _mention_guess(text)
        else:
            item.fields["artist"] = author or _author_guess(text)
        item.fields["notes"] = _first_sentence(text)
    elif item_type == "song":
        item.title = _song_title(text) or item.title
        item.chords = extract_chords(text)
        item.progressions = extract_progressions(text)
        item.fields["artist"] = _song_artist(text)
        item.fields["key_capo"] = extract_key_capo(text)
        item.fields["notes"] = _first_sentence(text)
    elif item_type == "workout":
        item.moves = extract_workout_moves(text)
        item.fields["why_save"] = _first_sentence(text)
    else:
        item.fields["summary"] = _first_sentence(text)
    return item


def title_from_text(text: str, max_len: int = 80) -> str:
    for line in (text or "").splitlines():
        cleaned = _strip_tags(line).strip(" -–—")
        if len(cleaned) >= 3:
            sentence = re.split(r"(?<=[.!?])\s+", cleaned, maxsplit=1)[0]
            return sentence[:max_len].rstrip()
    return "Untitled"


def slugify(text: str, max_len: int = 40) -> str:
    slug = NON_SLUG_RE.sub("-", (text or "").lower()).strip("-")
    slug = slug[:max_len].strip("-")
    return slug or "item"


def _score(text: str, words: tuple[str, ...]) -> int:
    return sum(1 for word in words if re.search(rf"\b{re.escape(word)}\b", text))


def _strip_tags(text: str) -> str:
    cleaned = HASHTAG_RE.sub("", text or "")
    cleaned = MENTION_RE.sub("", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def _meaningful_lines(text: str) -> list[str]:
    lines: list[str] = []
    for raw in (text or "").splitlines():
        line = raw.strip().lstrip("-*•").strip()
        if len(_strip_tags(line)) >= 3:
            lines.append(line)
    return lines


def _extract_list_section(text: str, headings: tuple[str, ...]) -> list[str]:
    lines = (text or "").splitlines()
    collecting = False
    collected: list[str] = []
    heading_re = re.compile(
        rf"^\s*(?:#+\s*)?(?:{'|'.join(headings)})s?\b",
        re.I,
    )
    stop_re = re.compile(r"^\s*(?:#+\s*)?(ingredients?|instructions?|method|steps|directions|notes)\b", re.I)
    for raw in lines:
        if heading_re.match(raw):
            collecting = True
            continue
        if collecting and stop_re.match(raw) and not heading_re.match(raw):
            break
        if collecting:
            line = raw.strip().lstrip("-*•0123456789.) ").strip()
            if line:
                collected.append(line)
    return collected[:30]


def _first_sentence(text: str) -> str:
    cleaned = _strip_tags(text)
    if not cleaned:
        return ""
    parts = re.split(r"(?<=[.!?])\s+", cleaned, maxsplit=1)
    return parts[0][:280]


SONG_TITLE_RES = (
    re.compile(r"^\s*(?:learn|how to play|play)\s+(?P<t>.+?)\s+(?:on|with|using|in)\s+", re.I),
    re.compile(r"^\s*(?P<t>.+?)\s+(?:guitar\s+|bass\s+|ukulele\s+)?(?:tabs?|chords?)\b", re.I),
)


def _song_title(text: str) -> str:
    first = _strip_tags(title_from_text(text, max_len=120))
    for pattern in SONG_TITLE_RES:
        match = pattern.match(first)
        if match:
            return match.group("t").strip(" -–—:,.\"'")
    return first.strip(" -–—:,.")


def _mention_guess(text: str) -> str:
    mention = re.search(r"@([A-Za-z0-9_.]+)", text or "")
    return mention.group(1) if mention else ""


def _song_artist(text: str) -> str:
    match = re.search(r"\bby\s+([A-Z][\w.'-]+(?:\s+[A-Z][\w.'-]+){0,3})", text or "")
    if match:
        return match.group(1).strip()
    return ""


def _author_guess(text: str) -> str:
    match = re.search(r"\bby\s+([A-Z][\w.'-]+(?:\s+[A-Z][\w.'-]+){0,3})", text or "")
    if match:
        return match.group(1).strip()
    mention = re.search(r"@([A-Za-z0-9_.]+)", text or "")
    if mention:
        return mention.group(1)
    return ""
