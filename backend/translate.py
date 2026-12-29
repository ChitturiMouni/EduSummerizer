# =====================================================
# EduSummerizer Translation & Language Utilities
# backend/translate.py
# =====================================================

import json

from langdetect import detect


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


# =====================================================
# TEXT CLEANING
# =====================================================

def clean_text(text):
    """
    Normalize whitespace in a string: collapse runs of
    whitespace/newlines/tabs into single spaces and trim.
    """
    if not text:
        return ""

    text = text.replace("\r", " ")
    text = text.replace("\n", " ")
    text = text.replace("\t", " ")

    while "  " in text:
        text = text.replace("  ", " ")

    return text.strip()


# =====================================================
# LANGUAGE DETECTION
# =====================================================

def detect_language(text):
    """
    Detect the language code of a text string safely.
    Falls back to "en" on any error.
    """
    try:
        return detect(text)
    except Exception:
        return "en"


def language_name(code):
    """
    Return the human-readable name for a language code.
    Falls back to the code itself if unknown.
    """
    return SUPPORTED_LANGUAGES.get(code, code)


# =====================================================
# TRANSLATION
# =====================================================

def translate_text(text, target="en", source="auto"):
    """Translate content with the configured provider, or preserve it offline."""
    if not text or not target or target == source:
        return text
    try:
        from backend.ai_client import get_client, get_model
        target_name = SUPPORTED_LANGUAGES.get(target, target)
        response = get_client().chat.completions.create(
            model=get_model(),
            messages=[{
                "role": "user",
                "content": f"Translate faithfully to {target_name}. Return only the translation:\n\n{text}"
            }],
            max_tokens=1200
        )
        translated = (response.choices[0].message.content or "").strip()
        return translated or text
    except Exception:
        return text


def translate_texts(texts, target="en"):
    """Translate a batch of UI strings while preserving their source keys."""
    if not texts or target == "en":
        return {text: text for text in texts}

    try:
        from backend.ai_client import get_client, get_model

        target_name = SUPPORTED_LANGUAGES.get(target, target)
        response = get_client().chat.completions.create(
            model=get_model(),
            messages=[{
                "role": "user",
                "content": (
                    f"Translate each value to {target_name}. Return only a valid JSON object "
                    "with the exact original strings as keys and translations as values. "
                    "Do not translate product names, file extensions, or URLs.\n\n"
                    + json.dumps({str(index): text for index, text in enumerate(texts)}, ensure_ascii=False)
                )
            }],
            max_tokens=5000
        )
        content = (response.choices[0].message.content or "").strip()
        if content.startswith("```"):
            content = content.split("\n", 1)[1].rsplit("```", 1)[0].strip()
        translated_by_index = json.loads(content)
        return {
            text: translated_by_index.get(str(index), text)
            for index, text in enumerate(texts)
        }
    except Exception:
        return {text: text for text in texts}


def translate_summary(summary_text, target="en"):
    """
    Translate a summary / notes block to the target language.
    Keeps newlines intact so formatting is preserved.
    """
    if not summary_text:
        return summary_text

    return translate_text(summary_text, target)


# =====================================================
# END OF backend/translate.py
# =====================================================
