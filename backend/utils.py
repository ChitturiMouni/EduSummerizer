# =====================================================
# EduSummerizer Utilities
# backend/utils.py
# =====================================================
# Consolidated utility functions to eliminate duplicates
# =====================================================

import re

# =====================================================
# SUPPORTED LANGUAGES
# =====================================================

SUPPORTED_LANGUAGES = {
    "en": "English",
    "te": "Telugu",
    "hi": "Hindi",
    "ta": "Tamil",
    "kn": "Kannada",
    "ml": "Malayalam",
    "mr": "Marathi",
}

COLLEGE_ALIASES = {
    "kiet": "Kakinada Institute of Engineering and Technology",
    "kakinada institute of engineering and technology": "Kakinada Institute of Engineering and Technology",
    "kakinada institution of engineering and technology": "Kakinada Institute of Engineering and Technology",
}

# =====================================================
# HELPER FUNCTIONS
# =====================================================


def clean_text(text):
    """Normalize whitespace and return a plain text string."""
    if text is None:
        return ""
    return " ".join(str(text).split())


def normalize_college(value):
    """Use one college name for abbreviations and full-name variants."""
    cleaned = clean_text(value)
    key = cleaned.casefold().replace(".", "")
    return COLLEGE_ALIASES.get(key, cleaned)


def is_full_official_college_name(value):
    """Reject abbreviated names at registration while retaining legacy matching."""
    cleaned = clean_text(value)
    if len(cleaned) > 150 or len(cleaned.split()) < 2:
        return False

    key = cleaned.casefold().replace(".", "")
    if key in {
        "college name",
        "my college",
        "sample college",
        "test college",
        "your college",
    }:
        return False

    abbreviated_aliases = {
        alias
        for alias, canonical in COLLEGE_ALIASES.items()
        if " " not in alias and alias != canonical.casefold()
    }
    if key in abbreviated_aliases or any(
        word.casefold().strip("().,") in abbreviated_aliases
        for word in cleaned.split()
    ):
        return False

    words = [word.strip("().,") for word in cleaned.split()]
    if cleaned.isupper():
        substantive_words = [
            word for word in words
            if len(re.sub(r"[^A-Z]", "", word)) >= 4
        ]
        return len(substantive_words) >= 3

    return not any(
        re.fullmatch(r"[A-Z]{2,}", word)
        for word in words
    )


def college_match_values(value):
    """Return normalized and legacy spellings usable in database comparisons."""
    normalized = normalize_college(value)
    values = {normalized.casefold()}
    values.update(alias for alias, canonical in COLLEGE_ALIASES.items() if canonical == normalized)
    return values


def allowed_file(filename, extensions=None):
    """
    Check whether a filename has an allowed extension.
    
    Args:
        filename (str): The filename to check
        extensions (set, optional): Set of allowed extensions. 
                                   If None, uses config defaults.
    
    Returns:
        bool: True if file extension is allowed, False otherwise
    """
    if extensions is None:
        from config import Config
        extensions = Config.ALLOWED_EXTENSIONS

    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in extensions
    )
