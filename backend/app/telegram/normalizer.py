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
    "\u064A": "\u06CC",  # ي -> ی
    # Arabic kaf -> Persian kaf
    "\u0643": "\u06A9",  # ك -> ک
    # Arabic alef with hamza below/above variants -> plain alef
    "\u0622": "\u0627",  # آ -> ا
    "\u0625": "\u0627",  # إِ -> ا
    "\u0623": "\u0627",  # أ -> ا
    # Teh marbuta -> heh
    "\u0629": "\u0647",  # ة -> ه
    # Arabic-Indic digits -> Western
    "\u0660": "0", "\u0661": "1", "\u0662": "2", "\u0663": "3", "\u0664": "4",
    "\u0665": "5", "\u0666": "6", "\u0667": "7", "\u0668": "8", "\u0669": "9",
    # Extended Arabic-Indic digits
    "\u06F0": "0", "\u06F1": "1", "\u06F2": "2", "\u06F3": "3", "\u06F4": "4",
    "\u06F5": "5", "\u06F6": "6", "\u06F7": "7", "\u06F8": "8", "\u06F9": "9",
}

# Zero-width characters to remove or normalize
ZWNJ = "\u200C"  # zero-width non-joiner
ZWJ = "\u200D"   # zero-width joiner
BOM = "\uFEFF"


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
