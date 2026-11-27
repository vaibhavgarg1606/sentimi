"""Text normalisation applied before rule matching.

Goal: make obfuscated spellings ("K.I.L.L", "k1ll", "kiiilll", zero-width characters) look
like plain text so the rules can stay simple. The output is ONLY used for matching; it is
never stored or shown. The function is pure and stdlib-only.
"""

import re
import unicodedata

# Look-alike letters from other scripts that survive NFKC (small, deliberately incomplete).
_CONFUSABLES = str.maketrans(
    {
        "\u0430": "a",  # Cyrillic a
        "\u0435": "e",  # Cyrillic e
        "\u043e": "o",  # Cyrillic o
        "\u0440": "p",  # Cyrillic er
        "\u0441": "c",  # Cyrillic es
        "\u0443": "y",  # Cyrillic u
        "\u0445": "x",  # Cyrillic ha
        "\u0456": "i",  # Cyrillic Ukrainian i
        "\u0455": "s",  # Cyrillic dze
        "\u043a": "k",  # Cyrillic ka
        "\u03bf": "o",  # Greek omicron
        "\u03b9": "i",  # Greek iota
        "\u03b1": "a",  # Greek alpha
        # Smart quotes become plain quotes so quote-based guards work; apostrophes are dropped.
        "\u201c": '"',
        "\u201d": '"',
        "\u201e": '"',
        "\u00ab": '"',
        "\u00bb": '"',
    }
)

# Apostrophes are removed so "don't", "dont" and "don’t" all become "dont".
_APOSTROPHES = str.maketrans("", "", "'\u2019\u2018\u02bc`\u00b4")

# Characters people swap in for letters. Only applied inside tokens that also contain a letter,
# so plain numbers ("2000", "13") and symbols are left alone.
_LEET = str.maketrans(
    {
        "0": "o",
        "1": "i",
        "3": "e",
        "4": "a",
        "5": "s",
        "7": "t",
        "@": "a",
        "$": "s",
        "!": "i",
        "+": "t",
    }
)
_EDGE_PUNCT = '.,;:!?"()[]{}<>'

# Three or more single letters separated by dots, dashes, underscores, stars or single spaces:
# "s.u.i.c.i.d.e", "k i l l".
_SPACED_LETTERS = re.compile(r"(?<![a-z0-9])(?:[a-z](?:[.\-_*]+|\s)){2,}[a-z](?![a-z0-9])")
_SEPARATORS = re.compile(r"[.\-_*]+")
_REPEATS = re.compile(r"([a-z])\1{2,}")
_WHITESPACE = re.compile(r"\s+")


def _unleet_token(match: re.Match[str]) -> str:
    token = match.group(0)
    start = 0
    end = len(token)
    while start < end and token[start] in _EDGE_PUNCT:
        start += 1
    while end > start and token[end - 1] in _EDGE_PUNCT:
        end -= 1
    core = token[start:end]
    if any("a" <= c <= "z" for c in core) and core.translate(_LEET) != core:
        core = core.translate(_LEET)
    return token[:start] + core + token[end:]


def _join_spaced_letters(match: re.Match[str]) -> str:
    # Remove the separators between the single letters: "k.i.l.l" -> "kill".
    return re.sub(r"\s", "", _SEPARATORS.sub("", match.group(0)))


def normalize(text: str) -> str:
    """Return a lowercase, de-obfuscated, whitespace-collapsed copy of `text`."""
    text = unicodedata.normalize("NFKC", text).lower()
    # Drop invisible "format" characters (zero-width space/joiner, BOM, soft hyphen, ...).
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Cf")
    text = text.translate(_CONFUSABLES).translate(_APOSTROPHES)
    text = re.sub(r"\S+", _unleet_token, text)
    text = _SPACED_LETTERS.sub(_join_spaced_letters, text)
    # "kiiilll" -> "kiill": letter runs are capped at two (keeps real double letters like "kill").
    # The rules treat each letter as "one or more", so they match both. Digits are left alone.
    text = _REPEATS.sub(r"\1\1", text)
    return _WHITESPACE.sub(" ", text).strip()
