"""Persian text normalization for search.

Preserves original content; produces a normalized form used only for searching.
Handles:
- Arabic/Persian character variants (ي/ی, ك/ك)
- Zero-width non-joiner (ZWNJ) and zero-width joiner
- Arabic-Indic and Eastern Arabic digits -> Western digits
- Punctuation and whitespace normalization
"""

import re

# Arabic/Persian character normalization map
CHAR_MAP = {
    # Arabic yeh -> Persian yeh
    "\u064a": "\u06cc",  # ي -> ی
    # Arabic kaf -> Persian kaf
    "\u0643": "\u06a9",  # ك -> ک
    # Arabic alef with hamza below/above variants -> plain alef
    "\u0622": "\u0627",  # آ -> ا
    "\u0625": "\u0627",  # إِ -> ا
    "\u0623": "\u0627",  # أ -> ا
    # Teh marbuta -> heh
    "\u0629": "\u0647",  # ة -> ه
    # Arabic-Indic digits -> Western
    "\u0660": "0",
    "\u0661": "1",
    "\u0662": "2",
    "\u0663": "3",
    "\u0664": "4",
    "\u0665": "5",
    "\u0666": "6",
    "\u0667": "7",
    "\u0668": "8",
    "\u0669": "9",
    # Extended Arabic-Indic digits
    "\u06f0": "0",
    "\u06f1": "1",
    "\u06f2": "2",
    "\u06f3": "3",
    "\u06f4": "4",
    "\u06f5": "5",
    "\u06f6": "6",
    "\u06f7": "7",
    "\u06f8": "8",
    "\u06f9": "9",
}

# Zero-width characters to remove or normalize
ZWNJ = "\u200c"  # zero-width non-joiner
ZWJ = "\u200d"  # zero-width joiner
BOM = "\ufeff"


def normalize_text(text: str) -> str:
    """Normalize text for search without mutating the original.

    Returns a lowercase, character-normalized, digit-normalized,
    whitespace-collapsed string suitable for substring/trigram matching.
    """
    if not text:
        return ""

    # Remove BOM
    text = text.replace(BOM, "")

    # Strip Arabic/Turkish diacritics (tashkeel: U+064B-U+065F, U+0670) so
    # "مِثيل" matches "مثل". Preserve letter base forms.
    text = "".join(ch for ch in text if not ("\u064b" <= ch <= "\u065f" or ch == "\u0670"))

    # Map characters
    mapped = []
    for ch in text:
        if ch in (ZWNJ, ZWJ):
            # treat joiners as whitespace separator
            mapped.append(" ")
        elif ch in CHAR_MAP:
            mapped.append(CHAR_MAP[ch])
        else:
            mapped.append(ch)
    text = "".join(mapped)

    # Lowercase
    text = text.casefold()

    # Collapse whitespace and punctuation: keep words (unicode letters/digits),
    # replace runs of non-word characters with a single space.
    text = re.sub(r"[\W_]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()

    return text


def normalize_query(query: str) -> str:
    """Normalize a user search query the same way as indexed content."""
    return normalize_text(query)
