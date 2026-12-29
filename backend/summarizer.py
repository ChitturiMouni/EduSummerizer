# =====================================================
# EduSummarizer AI
# backend/summarizer.py
# Part 1
# Imports, Configuration & Helper Functions
# =====================================================

import io
import os
import re
import tempfile
from typing import cast

from flask import (
    Blueprint,
    request,
    jsonify,
    session,
    send_file
)

from werkzeug.utils import secure_filename

from database.models import (
    db,
    Summary
)

from backend.notes_generator import (
    _google_image_references,
    _mermaid_topic_flowchart,
    _source_code_examples,
    _source_formulas,
    _unique_points,
    save_notes,
)

from backend.local_ai import (
    extract_key_sentences,
    summarize_text as local_summarize_text,
)
from backend.translate import SUPPORTED_LANGUAGES as TRANSLATION_LANGUAGES, translate_text

# =====================================================
# PDF
# =====================================================

import PyPDF2
import pdfplumber

# =====================================================
# DOCX
# =====================================================

from docx import Document

# =====================================================
# PPTX
# =====================================================

from pptx import Presentation

# =====================================================
# OCR
# =====================================================

from PIL import Image
import pytesseract


def configure_tesseract():
    """Find the Windows Tesseract executable and data files robustly."""
    configured = (os.getenv("TESSERACT_CMD") or "").strip()
    project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    local_tessdata = os.path.join(project_root, "tessdata")
    if os.path.isfile(os.path.join(local_tessdata, "eng.traineddata")):
        os.environ["TESSDATA_PREFIX"] = local_tessdata

    candidates = [
        configured,
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    ]

    for candidate in candidates:
        if not candidate or not os.path.isfile(candidate):
            continue

        pytesseract.pytesseract.tesseract_cmd = candidate
        os.environ["TESSERACT_CMD"] = candidate
        if os.path.dirname(candidate):
            current_path = os.environ.get("PATH", "")
            candidate_dir = os.path.dirname(candidate)
            if candidate_dir not in current_path.split(os.pathsep):
                os.environ["PATH"] = current_path + os.pathsep + candidate_dir

        tessdata_dir = os.environ.get("TESSDATA_PREFIX") or local_tessdata
        if not os.path.isdir(tessdata_dir):
            tessdata_dir = os.path.join(os.path.dirname(candidate), "tessdata")
        if os.path.isdir(tessdata_dir) and os.path.isfile(os.path.join(tessdata_dir, "eng.traineddata")):
            os.environ["TESSDATA_PREFIX"] = tessdata_dir
            return candidate

        if os.path.isdir(local_tessdata) and os.path.isfile(os.path.join(local_tessdata, "eng.traineddata")):
            os.environ["TESSDATA_PREFIX"] = local_tessdata
            return candidate

    return ""


configure_tesseract()

# =====================================================
# WEBSITE
# =====================================================

import requests
from bs4 import BeautifulSoup

# =====================================================
# YOUTUBE
# =====================================================

from youtube_transcript_api import (
    YouTubeTranscriptApi
)

# =====================================================
# LANGUAGE
# =====================================================

from langdetect import detect

# =====================================================
# PDF EXPORT
# =====================================================

from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Flowable
)

# =====================================================
# BLUEPRINT
# =====================================================

summarizer = Blueprint(
    "summarizer",
    __name__
)

# Use a local summarizer by default (legacy OpenAI hooks removed)
MODEL = "local"
# =====================================================
# SUPPORTED FILE TYPES
# =====================================================

ALLOWED_EXTENSIONS = {
    "pdf",
    "docx",
    "pptx",
    "txt",
    "png",
    "jpg",
    "jpeg",
    "bmp",
    "tiff",
    "webp"
}

# =====================================================
# SUPPORTED LANGUAGES
# =====================================================

SUPPORTED_LANGUAGES = TRANSLATION_LANGUAGES

# =====================================================
# HELPER FUNCTIONS
# =====================================================

def allowed_file(filename, extensions=None):
    """
    Check whether a filename has an allowed extension.
    """
    if extensions is None:
        extensions = ALLOWED_EXTENSIONS

    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in extensions
    )


def detect_language(text):
    """Detect the input language, defaulting to English for short text."""
    try:
        return detect(text) if text and text.strip() else "en"
    except Exception:
        return "en"


def clean_text(text):
    """Normalize whitespace and return a plain text string."""
    if text is None:
        return ""
    return " ".join(str(text).split())


def save_summary(
    user_id,
    title,
    original_text,
    summarized_text,
    language
):
    """
    Save summary to database.
    """

    record = Summary()
    record.user_id = user_id
    record.title = title
    record.original_text = original_text
    record.summarized_text = summarized_text
    record.language = language

    db.session.add(record)
    db.session.commit()

    return record


def get_summary_or_none(summary_id):
    """
    Return summary or None.
    """

    return Summary.query.filter_by(
        id=summary_id
    ).first()

# =====================================================
# END OF PART 1
# =====================================================
# =====================================================
# PART 2
# OPENAI SUMMARY ENGINE
# =====================================================

def split_into_sections(text, max_section_length=6000):
    """Find natural sections without relying on a fixed topic list."""
    normalized = str(text or "").replace("\r\n", "\n").strip()
    if not normalized:
        return []

    blocks = [block.strip() for block in normalized.split("\n\n") if block.strip()]
    sections = []
    current = []
    current_length = 0

    for block in blocks:
        is_heading = "\n" not in block and len(block) <= 120 and (
            block.endswith(":") or block.isupper() or block.istitle()
        )
        pieces = [block]
        if len(block) > max_section_length and not is_heading:
            sentences = re.split(r"(?<=[.!?。！？])\s+", block)
            pieces = []
            piece = []
            piece_length = 0
            for sentence in sentences:
                if piece and piece_length + len(sentence) + 1 > max_section_length:
                    pieces.append(" ".join(piece))
                    piece = []
                    piece_length = 0
                piece.append(sentence)
                piece_length += len(sentence) + 1
            if piece:
                pieces.append(" ".join(piece))
            if len(pieces) == 1 and len(pieces[0]) > max_section_length:
                words = block.split()
                pieces = [
                    " ".join(words[index:index + 900])
                    for index in range(0, len(block.split()), 900)
                ]

        for piece in pieces:
            starts_with_heading = len(current) == 1 and current[0].endswith(":")
            if current and (is_heading or (
                current_length + len(piece) > max_section_length and not starts_with_heading
            )):
                sections.append("\n\n".join(current))
                current = []
                current_length = 0
            current.append(piece)
            current_length += len(piece) + 2

    if current:
        sections.append("\n\n".join(current))

    return sections or [normalized]


def _summarize_section(text, language="en"):
    summary = local_summarize_text(text, max_sentences=8)
    if not text:
        return ""

    detected_language = detect_language(text)
    if language and language != detected_language:
        try:
            from backend.ai_client import get_client, get_model
            language_name = SUPPORTED_LANGUAGES.get(language, language)
            response = get_client().chat.completions.create(
                model=get_model(),
                messages=[{
                    "role": "user",
                    "content": (
                        f"Summarize and translate the following source faithfully into {language_name}. "
                        "Return only the summary and preserve important facts while keeping clear topic structure.\n\n"
                        f"{text}"
                    )
                }],
                max_tokens=700
            )
            translated_summary = (response.choices[0].message.content or "").strip()
            if translated_summary:
                return translated_summary
        except Exception:
            pass
    return summary


def _is_topic_heading(line):
    """Identify section titles such as 'Data Structures' or 'Algorithms'."""
    value = str(line or "").strip()
    if not value or len(value) > 120:
        return False
    if value.endswith((":", ".", "!", "?")):
        return False
    if value.isupper() or value.istitle():
        return True
    if re.search(r"\b(?:chapter|section|topic|unit|module|lesson|part|summary)\b", value, re.I):
        return True
    if len(value.split()) <= 8 and not re.search(r"\b(?:is|are|the|this|that|these|those)\b", value, re.I):
        return True
    return False


def _organize_sections_by_topic(text):
    """Group similar content under discovered headings for easier multi-topic summaries."""
    normalized = str(text or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not normalized:
        return []

    chunks = re.split(r"\n\s*\n+", normalized)
    sections = []
    current_heading = "Overview"
    current_parts = []

    def flush():
        nonlocal current_heading, current_parts
        cleaned = "\n".join(part.strip() for part in current_parts if part and part.strip())
        if cleaned:
            sections.append((current_heading, cleaned))
        current_heading = "Overview"
        current_parts = []

    for chunk in chunks:
        lines = [line.strip() for line in chunk.splitlines() if line.strip()]
        if not lines:
            continue

        first_line = lines[0]
        if len(lines) == 1 and _is_topic_heading(first_line):
            flush()
            current_heading = first_line.strip()
            continue

        if len(lines) > 1 and _is_topic_heading(first_line):
            flush()
            current_heading = first_line.strip()
            current_parts.extend(lines[1:])
            continue

        if not current_parts and current_heading == "Overview":
            current_heading = "Overview"
        current_parts.append(chunk.strip())

    flush()

    grouped = {}
    for heading, content in sections:
        key = re.sub(r"\s+", " ", heading).strip() or "Overview"
        grouped.setdefault(key, [])
        grouped[key].append(content)

    ordered = []
    for heading in grouped:
        ordered.append((heading, "\n\n".join(grouped[heading])))

    if not ordered:
        return [("Overview", normalized)]

    if len(ordered) == 1 and ordered[0][0] == "Overview" and len(chunks) > 1:
        return [
            (f"Topic {index}", chunk.strip())
            for index, chunk in enumerate(chunks, start=1)
            if chunk.strip()
        ]

    return ordered


def _infer_concept_sections(text):
    """Name paragraph-sized concepts when the source has no headings."""
    paragraphs = [part.strip() for part in re.split(r"\n\s*\n+", str(text or "")) if part.strip()]
    if len(paragraphs) < 2:
        return []

    concept_cue = re.compile(
        r"^(?P<name>[A-Z][A-Za-z0-9 &'()/+-]{2,60})\s+"
        r"(?:is|are|refers to|means|describes|explains|involves|uses|"
        r"consists of|can|helps|allows|provides)\b"
    )
    sections = []
    for index, paragraph in enumerate(paragraphs, start=1):
        first_sentence = re.split(r"(?<=[.!?])\s+", paragraph, maxsplit=1)[0]
        match = concept_cue.match(first_sentence)
        name = match.group("name").strip(" .:-") if match else f"Concept {index}"
        if len(name.split()) > 8:
            name = f"Concept {index}"
        sections.append((name, paragraph))
    return sections


def normalize_language(language):
    """Accept either a supported language code or its display name."""
    value = str(language or "en").strip().lower()
    if value in SUPPORTED_LANGUAGES:
        return value
    for code, name in SUPPORTED_LANGUAGES.items():
        if value == name.lower():
            return code
    return "en"


def generate_summary(text, language="en"):
    text = str(text or "").strip()

    if not text:
        raise ValueError("No text available.")
    if is_interface_only_text(text):
        raise ValueError("This input contains application interface text, not academic study material.")

    language = normalize_language(language)

    topic_sections = _organize_sections_by_topic(text)
    generic_topic_sections = topic_sections and all(
        re.fullmatch(r"Topic \d+", heading) for heading, _ in topic_sections
    )
    if (
        (len(topic_sections) == 1 and topic_sections[0][0] == "Overview")
        or generic_topic_sections
    ):
        inferred_sections = _infer_concept_sections(text)
        if inferred_sections:
            topic_sections = inferred_sections
    if len(topic_sections) > 1:
        section_summaries = []
        for heading, content in topic_sections:
            if heading.lower() == "overview" and len(topic_sections) == 1:
                continue
            summary = _summarize_section(content, language)
            if summary:
                heading_text = _translate_heading(heading, language)
                section_summaries.append(f"## {heading_text}\n{summary.strip()}")

        if section_summaries:
            key_points = []
            for heading, content in topic_sections:
                if heading.lower() == "overview":
                    continue
                condensed = _summarize_section(content, language)
                if condensed:
                    first_line = condensed.strip().splitlines()[0].strip()
                    if first_line:
                        key_points.append(f"- {_translate_heading(heading, language)}: {first_line}")
            if key_points:
                key_points_heading = _translate_heading("Key points", language)
                section_summaries.append(f"## {key_points_heading}\n" + "\n".join(key_points[:6]))
            return "\n\n".join(section_summaries).strip()

    sections = split_into_sections(text)
    summaries = [_summarize_section(section, language) for section in sections]
    usable_summaries = [summary.strip() for summary in summaries if summary and summary.strip()]
    if len(usable_summaries) > 1:
        topic_heading = _translate_heading("Topic", language)
        return "\n\n".join(
            f"## {topic_heading} {index}\n{summary}"
            for index, summary in enumerate(usable_summaries, start=1)
        ).strip()
    return usable_summaries[0] if usable_summaries else ""


def _translate_heading(heading, language="en"):
    if language == "hi":
        mapping = {
            "Overview": "सारांश",
            "Introduction": "परिचय",
            "Key points": "मुख्य बिंदु",
            "Data structures": "डेटा संरचनाएँ",
            "Algorithms": "एल्गोरिदम",
            "Conclusion": "निष्कर्ष",
        }
        return mapping.get(heading.strip(), heading)
    return heading


def generate_explanation(prompt, language="en"):
    """Explain the user's actual topic or question without topic mappings."""
    prompt = clean_text(prompt)
    if not prompt:
        raise ValueError("Topic or question cannot be empty")

    try:
        from backend.ai_client import get_client, get_model
        language_name = SUPPORTED_LANGUAGES.get(language, language or "English")
        response = get_client().chat.completions.create(
            model=get_model(),
            messages=[{
                "role": "user",
                "content": (
                    f"Give a clear educational explanation of this topic or question: {prompt}\n"
                    f"Answer in {language_name}. Correct minor spelling mistakes and informal phrasing. "
                    "Use definitions, key ideas, and a simple example when useful."
                )
            }],
            max_tokens=900
        )
        explanation = (response.choices[0].message.content or "").strip()
        if explanation:
            return explanation
    except Exception:
        pass

    from backend.local_ai import answer_question
    explanation = answer_question(prompt)
    return translate_text(explanation, language) if language != "en" else explanation


@summarizer.route("/api/explain", methods=["POST"])
def explain_topic():
    if "user_id" not in session:
        return jsonify({"success": False, "message": "Login required"}), 401

    data = request.get_json(silent=True) or {}
    prompt = str(data.get("topic", data.get("question", ""))).strip()
    language = str(data.get("language", "en")).strip() or "en"
    if not prompt:
        return jsonify({"success": False, "message": "Topic or question cannot be empty"}), 400

    try:
        explanation = generate_explanation(prompt, language)
        return jsonify({"success": True, "explanation": explanation, "language": language})
    except Exception as error:
        return jsonify({"success": False, "message": str(error)}), 500


def build_local_syllabus_notes(content, source=False):
    """Build useful study notes from a topic or extracted source without a model."""
    from backend.local_ai import answer_question

    content = clean_text(content)
    if source:
        title = "Uploaded study material"
        summary = local_summarize_text(content, max_sentences=10)
        core_idea = summary or "The uploaded material did not contain enough readable text for a detailed summary."
    else:
        title = content[:100]
        core_idea = answer_question(content).strip()

    key_points = [line.lstrip("- ").strip() for line in core_idea.splitlines() if line.strip() and not line.startswith("#")]
    key_points = key_points[:6] or [core_idea]
    example_points = [point for point in key_points if re.search(r"\b(example|for instance|e\.g\.)\b", point, re.I)]
    return (
        f"Definition / core idea\n{core_idea}\n\n"
        "Key ideas\n" + "\n".join(f"- {point}" for point in key_points) + "\n\n"
        + ("Example\n" + "\n".join(f"- {point}" for point in example_points) + "\n\n" if example_points else "")
        + "Study checklist\n"
        "- Identify the definition and purpose.\n"
        "- Connect the main terms, steps, or properties.\n"
        "- Check every example against the supplied material.\n"
        "- Review applications and common mistakes.\n"
        "- Test yourself without looking at the notes."
    )


def generate_structured_syllabus_notes(content, language="en", source=False):
    """Generate structured, source-grounded notes with useful study aids."""
    language_name = SUPPORTED_LANGUAGES.get(language, language)
    instruction = (
        "Create complete, accurate study notes from the supplied source material."
        if source else
        "Create a complete, accurate study guide for the supplied syllabus topic."
    )
    prompt = (
        f"{instruction} Write in {language_name}. Use the headings Definition, Core idea, "
        "Key ideas, Important terms or formulas, Worked example, Applications, Common mistakes, "
        "and Quick revision when relevant. Identify the actual concepts in the input and explain "
        "each concept separately. Preserve formulas, units, conditions, relationships, and order "
        "exactly when they appear in the source. Include an example only when it is in the source "
        "or is a standard example that can be stated with confidence; label it clearly. Include a "
        "step-by-step flowchart only for a process or sequence supported by the input. Never invent "
        "facts, citations, figures, formulas, examples, or diagrams, and never use generic filler. "
        "Return plain text with readable headings, not JSON or markdown tables.\n\nInput:\n" + clean_text(content)
    )
    try:
        from backend.ai_client import get_client, get_model
        response = get_client().chat.completions.create(
            model=get_model(),
            messages=[{"role": "user", "content": prompt}],
            max_tokens=1600
        )
        explanation = (response.choices[0].message.content or "").strip()
        if explanation:
            return explanation
    except Exception:
        pass

    explanation = build_local_syllabus_notes(content, source=source)
    return translate_text(explanation, language) if language != "en" else explanation


INTERFACE_TEXT_MARKERS = (
    "ai summarizer", "syllabus explanation", "summary result", "choose file",
    "no file chosen", "upload", "download", "copy", "clear", "language",
    "your summary", "your structured explanation", "student dashboard",
)


def is_interface_only_text(content):
    """Detect OCR or pasted application chrome instead of study material."""
    normalized = re.sub(r"[^a-z0-9 ]", " ", clean_text(content).lower())
    marker_count = sum(marker in normalized for marker in INTERFACE_TEXT_MARKERS)
    academic_markers = re.search(
        r"\b(definition|theory|theorem|formula|equation|concept|principle|" 
        r"experiment|chapter|unit|lesson|algorithm|process|example)\b",
        normalized,
    )
    return marker_count >= 3 and not academic_markers


def enrich_syllabus_study_aids(explanation, content, include_images=False):
    """Add only study aids that can be derived from the supplied material."""
    source = clean_text(content)
    def is_interface_fragment(point):
        normalized = re.sub(r"[^a-z0-9 ]", " ", point.lower())
        marker_count = sum(marker in normalized for marker in INTERFACE_TEXT_MARKERS)
        return marker_count >= 1 or len(normalized.split()) < 5

    points = _unique_points(
        point for point in extract_key_sentences(source, limit=10)
        if not is_interface_fragment(point)
    )
    additions = []

    formulas = _source_formulas(source)
    if formulas and "Formula / rule:" not in explanation:
        additions.extend(["\n\nFormula / rule:", *[f"- {formula}" for formula in formulas]])

    code_examples = _source_code_examples(source)
    if code_examples and "Code example:" not in explanation:
        additions.extend(["\n\nCode example:", "```python", *code_examples, "```"])

    if len(points) >= 3 and re.search(
        r"\b(step|steps|process|workflow|pipeline|algorithm|cycle|procedure|lifecycle|stage|stages)\b",
        source,
        re.IGNORECASE,
    ) and "flowchart" not in explanation.lower():
        flowchart = _mermaid_topic_flowchart(points[:5])
        if flowchart:
            additions.extend(["\n\nDiagram / flowchart:", "```mermaid", flowchart, "```"])

    if include_images:
        image_references = _google_image_references(source[:120])
        if image_references:
            additions.extend([
                "\n\nRelated educational images (Google):",
                *[f"- [{image['title']}]({image['url']})" for image in image_references],
            ])

    return explanation.strip() + "\n".join(additions)


@summarizer.route("/api/syllabus/explain", methods=["POST"])
def explain_syllabus_topic():
    """Generate a complete, structured explanation for the supplied topic."""
    if "user_id" not in session:
        return jsonify({"success": False, "message": "Login required"}), 401

    data = request.get_json(silent=True) or {}
    topic = clean_text(data.get("topic", ""))
    language = str(data.get("language", "en")).strip() or "en"
    if not topic:
        return jsonify({"success": False, "message": "Enter a syllabus topic"}), 400
    if is_interface_only_text(topic):
        return jsonify({
            "success": False,
            "message": "This is application interface text, not a syllabus topic. Enter an academic topic or question."
        }), 422

    explanation = generate_structured_syllabus_notes(topic, language)
    explanation = enrich_syllabus_study_aids(explanation, topic, include_images=True)
    note = save_notes(
        session["user_id"],
        topic[:255],
        topic,
        explanation,
        language,
        topic=topic,
        prompt="Syllabus topic explanation"
    )

    return jsonify({
        "success": True,
        "topic": topic,
        "language": language,
        "explanation": explanation,
        "notes_id": note.id
    })


@summarizer.route("/api/syllabus/explain-file", methods=["POST"])
def explain_syllabus_file():
    if "user_id" not in session:
        return jsonify({"success": False, "message": "Login required"}), 401
    uploaded = request.files.get("file")
    if not uploaded or not uploaded.filename:
        return jsonify({"success": False, "message": "Choose a file first"}), 400

    extension = uploaded.filename.rsplit(".", 1)[-1].lower()
    try:
        if extension == "pdf":
            reader = PyPDF2.PdfReader(uploaded.stream)
            source = "\n".join(page.extract_text() or "" for page in reader.pages)
        elif extension == "docx":
            document = Document(uploaded.stream)
            source = "\n".join(paragraph.text for paragraph in document.paragraphs)
        elif extension in {"png", "jpg", "jpeg", "bmp", "tiff", "webp"}:
            source = pytesseract.image_to_string(Image.open(uploaded.stream))
        else:
            return jsonify({"success": False, "message": "Only PDF, DOCX, or image files are supported"}), 400

        topic = clean_text(source)
        if not topic:
            return jsonify({"success": False, "message": "No readable text found in the file"}), 400
        if is_interface_only_text(topic):
            return jsonify({
                "success": False,
                "message": "This file contains application interface text, not academic study material. Upload a syllabus or study document."
            }), 422
        language = str(request.form.get("language", "en")).strip() or "en"
        explanation = generate_structured_syllabus_notes(topic[:12000], language, source=True)
        explanation = enrich_syllabus_study_aids(explanation, topic[:12000], include_images=True)
        title = uploaded.filename.rsplit(".", 1)[0].strip() or "Uploaded study material"
        note = save_notes(
            session["user_id"],
            title[:255],
            topic[:30000],
            explanation,
            language,
            topic=title,
            prompt="Syllabus explanation from uploaded material"
        )
        return jsonify({
            "success": True,
            "data": {"explanation": explanation, "notes_id": note.id},
            "explanation": explanation,
            "notes_id": note.id
        })
    except Exception as error:
        return jsonify({"success": False, "message": str(error)}), 500


@summarizer.route("/api/syllabus/explanation/export", methods=["POST"])
def export_syllabus_explanation():
    if "user_id" not in session:
        return jsonify({"success": False, "message": "Login required"}), 401
    data = request.get_json(silent=True) or {}
    explanation = str(data.get("explanation", "")).strip()
    export_format = str(data.get("format", "txt")).lower()
    if not explanation:
        return jsonify({"success": False, "message": "Explanation cannot be empty"}), 400

    if export_format == "json":
        import json
        content = json.dumps({"explanation": explanation, "language": data.get("language", "en")}, ensure_ascii=False, indent=2).encode("utf-8")
        return send_file(io.BytesIO(content), as_attachment=True, download_name="syllabus-explanation.json", mimetype="application/json")
    if export_format == "docx":
        document = Document()
        for line in explanation.splitlines():
            document.add_paragraph(line)
        output = io.BytesIO()
        document.save(output)
        output.seek(0)
        return send_file(output, as_attachment=True, download_name="syllabus-explanation.docx", mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
    if export_format == "pdf":
        from reportlab.lib.pagesizes import letter
        from reportlab.pdfgen.canvas import Canvas
        output = io.BytesIO()
        canvas = Canvas(output, pagesize=letter)
        text = canvas.beginText(54, 750)
        text.setLeading(16)
        for line in explanation.splitlines():
            if text.getY() < 54:
                canvas.drawText(text)
                canvas.showPage()
                text = canvas.beginText(54, 750)
                text.setLeading(16)
            text.textLine(line[:110])
        canvas.drawText(text)
        canvas.save()
        output.seek(0)
        return send_file(output, as_attachment=True, download_name="syllabus-explanation.pdf", mimetype="application/pdf")
    if export_format != "txt":
        return jsonify({"success": False, "message": "Unsupported export format"}), 400
    return send_file(io.BytesIO(explanation.encode("utf-8")), as_attachment=True, download_name="syllabus-explanation.txt", mimetype="text/plain")


# =====================================================
# TEXT SUMMARIZER
# =====================================================

@summarizer.route(
    "/api/summarize/text",
    methods=["POST"]
)
def summarize_text():

    if "user_id" not in session:

        return jsonify({

            "success": False,
            "message": "Login required"

        }), 401

    data = request.get_json(silent=True)

    if not data:

        return jsonify({

            "success": False,
            "message": "Invalid JSON"

        }), 400

    title = data.get(

        "title",
        "Untitled"

    ).strip()

    text = data.get(

        "text",
        ""

    ).strip()

    language = data.get(

        "language",
        "en"

    )

    if text == "":

        return jsonify({

            "success": False,
            "message": "Text cannot be empty"

        }), 400

    try:

        summary = generate_summary(text, language)

        record = save_summary(

            user_id=session["user_id"],

            title=title,

            original_text=text,

            summarized_text=summary,

            language=language

        )

        return jsonify({

            "success": True,

            "summary_id": record.id,

            "title": record.title,

            "summary": record.summarized_text,

            "language": record.language,

            "characters": len(text)

        })

    except Exception as e:

        db.session.rollback()

        return jsonify({

            "success": False,
            "message": str(e)

        }), 500


# =====================================================
# END OF PART 2
# =====================================================
# =====================================================
# PART 3
# PDF SUMMARIZER
# =====================================================

@summarizer.route(
    "/api/summarize/pdf",
    methods=["POST"]
)
def summarize_pdf():

    # ------------------------------------
    # Login Required
    # ------------------------------------

    if "user_id" not in session:

        return jsonify({

            "success": False,
            "message": "Login required"

        }), 401

    # ------------------------------------
    # File Validation
    # ------------------------------------

    if "file" not in request.files:

        return jsonify({

            "success": False,
            "message": "No file uploaded"

        }), 400

    file = request.files["file"]

    if file.filename == "":

        return jsonify({

            "success": False,
            "message": "Please select a PDF"

        }), 400

    if not allowed_file(file.filename, {"pdf"}):

        return jsonify({

            "success": False,
            "message": "Only PDF files are allowed"

        }), 400

    filename = secure_filename(file.filename or "")

    temp = tempfile.NamedTemporaryFile(
        delete=False,
        suffix=".pdf"
    )

    file.save(temp.name)

    pdf_path = temp.name

    try:

        extracted_text = ""
        extraction_method = ""

        # ------------------------------------
        # Try pdfplumber
        # ------------------------------------

        try:

            with pdfplumber.open(pdf_path) as pdf:

                for page in pdf.pages:

                    page_text = page.extract_text()

                    if page_text:

                        extracted_text += page_text + "\n"

            extraction_method = "pdfplumber"

        except Exception:

            extracted_text = ""

        # ------------------------------------
        # Fallback: PyPDF2
        # ------------------------------------

        if not extracted_text.strip():

            try:

                with open(pdf_path, "rb") as pdf_file:

                    reader = PyPDF2.PdfReader(pdf_file)

                    for page in reader.pages:

                        page_text = page.extract_text()

                        if page_text:

                            extracted_text += page_text + "\n"

                extraction_method = "PyPDF2"

            except Exception as e:

                return jsonify({

                    "success": False,
                    "message": f"Unable to read PDF: {str(e)}"

                }), 500

        extracted_text = clean_text(extracted_text)

        if extracted_text == "":

            return jsonify({

                "success": False,
                "message": "No readable text found in PDF."

            }), 400

        # Limit OpenAI input

        if len(extracted_text) > 20000:

            extracted_text = extracted_text[:20000]

        # ------------------------------------
        # Generate Summary
        # ------------------------------------

        language = request.form.get("language", "") or detect_language(extracted_text)
        summary = generate_summary(extracted_text, language)

        language = language or detect_language(extracted_text)

        record = save_summary(

            user_id=session["user_id"],

            title=filename,

            original_text=extracted_text,

            summarized_text=summary,

            language=language

        )

        return jsonify({

            "success": True,

            "summary_id": record.id,

            "title": record.title,

            "summary": record.summarized_text,

            "language": record.language,

            "characters": len(extracted_text),

            "method": extraction_method

        })

    except Exception as e:

        db.session.rollback()

        return jsonify({

            "success": False,
            "message": str(e)

        }), 500

    finally:

        try:

            if os.path.exists(pdf_path):

                os.remove(pdf_path)

        except Exception:

            pass

# =====================================================
# END OF PART 3
# =====================================================
# =====================================================
# PART 4
# DOCX SUMMARIZER
# =====================================================

@summarizer.route(
    "/api/summarize/docx",
    methods=["POST"]
)
def summarize_docx():

    # ------------------------------------
    # Login Required
    # ------------------------------------

    if "user_id" not in session:

        return jsonify({

            "success": False,
            "message": "Login required"

        }), 401

    # ------------------------------------
    # Validate Upload
    # ------------------------------------

    if "file" not in request.files:

        return jsonify({

            "success": False,
            "message": "No file uploaded"

        }), 400

    file = request.files["file"]

    if file.filename == "":

        return jsonify({

            "success": False,
            "message": "Please choose a DOCX file"

        }), 400

    if not allowed_file(file.filename, {"docx"}):

        return jsonify({

            "success": False,
            "message": "Only DOCX files are allowed"

        }), 400

    filename = secure_filename(file.filename or "")

    temp = tempfile.NamedTemporaryFile(
        delete=False,
        suffix=".docx"
    )

    file.save(temp.name)

    docx_path = temp.name

    try:

        document = Document(docx_path)

        extracted_text = ""

        # ------------------------------------
        # Extract Paragraphs
        # ------------------------------------

        for paragraph in document.paragraphs:

            text = paragraph.text.strip()

            if text:

                extracted_text += text + "\n"

        # ------------------------------------
        # Extract Tables
        # ------------------------------------

        for table in document.tables:

            for row in table.rows:

                row_data = []

                for cell in row.cells:

                    cell_text = cell.text.strip()

                    if cell_text:

                        row_data.append(cell_text)

                if row_data:

                    extracted_text += " | ".join(row_data) + "\n"

        extracted_text = clean_text(extracted_text)

        if extracted_text == "":

            return jsonify({

                "success": False,
                "message": "No readable text found in DOCX."

            }), 400

        # Prevent huge prompts

        if len(extracted_text) > 20000:

            extracted_text = extracted_text[:20000]

        # ------------------------------------
        # AI Summary
        # ------------------------------------

        language = request.form.get("language", "") or detect_language(extracted_text)
        summary = generate_summary(extracted_text, language)

        language = language or detect_language(extracted_text)

        record = save_summary(

            user_id=session["user_id"],

            title=filename,

            original_text=extracted_text,

            summarized_text=summary,

            language=language

        )

        return jsonify({

            "success": True,

            "summary_id": record.id,

            "title": record.title,

            "summary": record.summarized_text,

            "language": record.language,

            "characters": len(extracted_text),

            "method": "python-docx"

        })

    except Exception as e:

        db.session.rollback()

        return jsonify({

            "success": False,
            "message": str(e)

        }), 500

    finally:

        try:

            if os.path.exists(docx_path):

                os.remove(docx_path)

        except Exception:

            pass

# =====================================================
# END OF PART 4
# =====================================================
# =====================================================
# PART 5
# PPTX SUMMARIZER
# =====================================================

@summarizer.route(
    "/api/summarize/pptx",
    methods=["POST"]
)
def summarize_pptx():

    # ------------------------------------
    # Login Required
    # ------------------------------------

    if "user_id" not in session:

        return jsonify({

            "success": False,
            "message": "Login required"

        }), 401

    # ------------------------------------
    # Validate Upload
    # ------------------------------------

    if "file" not in request.files:

        return jsonify({

            "success": False,
            "message": "No file uploaded"

        }), 400

    file = request.files["file"]

    if file.filename == "":

        return jsonify({

            "success": False,
            "message": "Please choose a PPTX file"

        }), 400

    if not allowed_file(file.filename, {"pptx"}):

        return jsonify({

            "success": False,
            "message": "Only PPTX files are allowed"

        }), 400

    filename = secure_filename(file.filename or "")

    temp = tempfile.NamedTemporaryFile(
        delete=False,
        suffix=".pptx"
    )

    file.save(temp.name)

    ppt_path = temp.name

    try:

        presentation = Presentation(ppt_path)

        extracted_text = ""
        slide_count = 0

        # ------------------------------------
        # Read Slides
        # ------------------------------------

        for slide in presentation.slides:

            slide_count += 1

            extracted_text += f"\n----- Slide {slide_count} -----\n"

            for shape in slide.shapes:

                shape_text = getattr(shape, "text", "")

                if shape_text:

                    text = shape_text.strip()

                    if text:

                        extracted_text += text + "\n"

        extracted_text = clean_text(extracted_text)

        if extracted_text == "":

            return jsonify({

                "success": False,
                "message": "No readable text found in presentation."

            }), 400

        # Prevent oversized prompts

        if len(extracted_text) > 20000:

            extracted_text = extracted_text[:20000]

        # ------------------------------------
        # AI Summary
        # ------------------------------------

        language = request.form.get("language", "") or detect_language(extracted_text)
        summary = generate_summary(extracted_text, language)

        language = language or detect_language(extracted_text)

        record = save_summary(

            user_id=session["user_id"],

            title=filename,

            original_text=extracted_text,

            summarized_text=summary,

            language=language

        )

        return jsonify({

            "success": True,

            "summary_id": record.id,

            "title": record.title,

            "summary": record.summarized_text,

            "language": record.language,

            "slides": slide_count,

            "characters": len(extracted_text),

            "method": "python-pptx"

        })

    except Exception as e:

        db.session.rollback()

        return jsonify({

            "success": False,
            "message": str(e)

        }), 500

    finally:

        try:

            if os.path.exists(ppt_path):

                os.remove(ppt_path)

        except Exception:

            pass

# =====================================================
# END OF PART 5
# =====================================================
# =====================================================
# PART 6A
# TXT SUMMARIZER
# =====================================================

@summarizer.route(
    "/api/summarize/txt",
    methods=["POST"]
)
def summarize_txt():

    # ------------------------------------
    # Login Required
    # ------------------------------------

    if "user_id" not in session:

        return jsonify({

            "success": False,
            "message": "Login required"

        }), 401

    # ------------------------------------
    # Validate Upload
    # ------------------------------------

    if "file" not in request.files:

        return jsonify({

            "success": False,
            "message": "No file uploaded"

        }), 400

    file = request.files["file"]

    if file.filename == "":

        return jsonify({

            "success": False,
            "message": "Please choose a TXT file"

        }), 400

    if not allowed_file(file.filename, {"txt"}):

        return jsonify({

            "success": False,
            "message": "Only TXT files are allowed"

        }), 400

    filename = secure_filename(file.filename or "")

    temp = tempfile.NamedTemporaryFile(
        delete=False,
        suffix=".txt"
    )

    file.save(temp.name)

    txt_path = temp.name

    try:

        # ------------------------------------
        # Read File
        # ------------------------------------

        try:

            with open(
                txt_path,
                "r",
                encoding="utf-8"
            ) as f:

                extracted_text = f.read()

        except UnicodeDecodeError:

            with open(
                txt_path,
                "r",
                encoding="latin-1"
            ) as f:

                extracted_text = f.read()

        extracted_text = clean_text(extracted_text)

        if extracted_text == "":

            return jsonify({

                "success": False,
                "message": "TXT file is empty."

            }), 400

        # Prevent oversized prompts

        if len(extracted_text) > 20000:

            extracted_text = extracted_text[:20000]

        # ------------------------------------
        # Generate AI Summary
        # ------------------------------------

        language = request.form.get("language", "") or detect_language(extracted_text)
        summary = generate_summary(extracted_text, language)

        language = language or detect_language(extracted_text)

        record = save_summary(

            user_id=session["user_id"],

            title=filename,

            original_text=extracted_text,

            summarized_text=summary,

            language=language

        )

        return jsonify({

            "success": True,

            "summary_id": record.id,

            "title": record.title,

            "summary": record.summarized_text,

            "language": record.language,

            "characters": len(extracted_text),

            "method": "Text File"

        })

    except Exception as e:

        db.session.rollback()

        return jsonify({

            "success": False,
            "message": str(e)

        }), 500

    finally:

        try:

            if os.path.exists(txt_path):

                os.remove(txt_path)

        except Exception:

            pass


# =====================================================
# END OF PART 6A
# =====================================================
# =====================================================
# PART 6B
# IMAGE OCR SUMMARIZER
# =====================================================

@summarizer.route(
    "/api/summarize/image",
    methods=["POST"]
)
def summarize_image():

    # ------------------------------------
    # Login Required
    # ------------------------------------

    if "user_id" not in session:

        return jsonify({

            "success": False,
            "message": "Login required"

        }), 401

    # ------------------------------------
    # Validate Upload
    # ------------------------------------

    if "file" not in request.files:

        return jsonify({

            "success": False,
            "message": "No image uploaded"

        }), 400

    file = request.files["file"]

    if file.filename == "":

        return jsonify({

            "success": False,
            "message": "Please choose an image"

        }), 400

    if not allowed_file(

        file.filename,

        {

            "png",
            "jpg",
            "jpeg",
            "bmp",
            "tiff",
            "webp"

        }

    ):

        return jsonify({

            "success": False,
            "message": "Unsupported image format"

        }), 400

    filename = secure_filename(file.filename or "")

    extension = os.path.splitext(filename)[1]

    temp = tempfile.NamedTemporaryFile(

        delete=False,

        suffix=extension

    )

    file.save(temp.name)

    image_path = temp.name

    try:

        # ------------------------------------
        # OCR Extraction
        # ------------------------------------

        if not configure_tesseract():
            return jsonify({
                "success": False,
                "message": "Image text extraction requires Tesseract OCR with tessdata\\eng.traineddata. Install the English language data or set TESSERACT_CMD to a complete installation."
            }), 503

        image = Image.open(image_path)

        extracted_text = pytesseract.image_to_string(

            image,

            lang="eng"

        )

        extracted_text = clean_text(extracted_text)

        if not extracted_text:

            return jsonify({

                "success": False,
                "message": "No readable text found in image."

            }), 400

        # Limit prompt size

        if len(extracted_text) > 20000:

            extracted_text = extracted_text[:20000]

        # ------------------------------------
        # Generate Summary
        # ------------------------------------

        language = request.form.get("language", "") or detect_language(extracted_text)
        summary = generate_summary(extracted_text, language)

        language = language or detect_language(extracted_text)

        record = save_summary(

            user_id=session["user_id"],

            title=filename,

            original_text=extracted_text,

            summarized_text=summary,

            language=language

        )

        return jsonify({

            "success": True,

            "summary_id": record.id,

            "title": record.title,

            "summary": record.summarized_text,

            "language": record.language,

            "characters": len(extracted_text),

            "method": "Tesseract OCR"

        })

    except Exception as e:

        db.session.rollback()

        return jsonify({

            "success": False,
            "message": str(e)

        }), 500

    finally:

        try:

            if os.path.exists(image_path):

                os.remove(image_path)

        except Exception:

            pass


# =====================================================
# END OF PART 6B
# =====================================================
# =====================================================
# PART 6C
# WEBSITE SUMMARIZER
# =====================================================

@summarizer.route(
    "/api/summarize/website",
    methods=["POST"]
)
def summarize_website():

    # ------------------------------------
    # Login Required
    # ------------------------------------

    if "user_id" not in session:

        return jsonify({

            "success": False,
            "message": "Login required"

        }), 401

    # ------------------------------------
    # Read Request
    # ------------------------------------

    data = request.get_json(silent=True)

    if not data:

        return jsonify({

            "success": False,
            "message": "Invalid request"

        }), 400

    url = data.get(

        "url",

        ""

    ).strip()

    if not url:

        return jsonify({

            "success": False,
            "message": "Website URL is required"

        }), 400

    try:

        # ------------------------------------
        # Download Website
        # ------------------------------------

        headers = {

            "User-Agent":
            "EduSummarizer AI"

        }

        response = requests.get(

            url,

            headers=headers,

            timeout=20

        )

        response.raise_for_status()

        # ------------------------------------
        # Parse HTML
        # ------------------------------------

        soup = BeautifulSoup(

            response.text,

            "html.parser"

        )

        # Remove unwanted tags

        for tag in soup([

            "script",
            "style",
            "header",
            "footer",
            "nav",
            "aside",
            "noscript"

        ]):

            tag.decompose()

        extracted_text = clean_text(

            soup.get_text(separator=" ")

        )

        if not extracted_text:

            return jsonify({

                "success": False,
                "message": "No readable text found."

            }), 400

        # Limit prompt size

        if len(extracted_text) > 20000:

            extracted_text = extracted_text[:20000]

        # ------------------------------------
        # AI Summary
        # ------------------------------------

        language = detect_language(
            extracted_text
        )
        requested_language = str(data.get("language", "")).strip()
        language = requested_language or language
        summary = generate_summary(extracted_text, language)

        title = (

            soup.title.string.strip()

            if soup.title and soup.title.string

            else "Website Summary"

        )

        record = save_summary(

            user_id=session["user_id"],

            title=title,

            original_text=extracted_text,

            summarized_text=summary,

            language=language

        )

        return jsonify({

            "success": True,

            "summary_id": record.id,

            "title": record.title,

            "summary": record.summarized_text,

            "language": record.language,

            "characters": len(extracted_text),

            "source": url,

            "method": "BeautifulSoup"

        })

    except requests.exceptions.Timeout:

        return jsonify({

            "success": False,
            "message": "Website request timed out."

        }), 408

    except requests.exceptions.RequestException as e:

        return jsonify({

            "success": False,
            "message": f"Unable to access website: {str(e)}"

        }), 400

    except Exception as e:

        db.session.rollback()

        return jsonify({

            "success": False,
            "message": str(e)

        }), 500


# =====================================================
# END OF PART 6C
# =====================================================
# =====================================================
# PART 6D
# YOUTUBE SUMMARIZER
# =====================================================

# ------------------------------------
# Extract Video ID
# ------------------------------------

def extract_video_id(url):

    if "watch?v=" in url:

        return url.split("watch?v=")[1].split("&")[0]

    if "youtu.be/" in url:

        return url.split("youtu.be/")[1].split("?")[0]

    if "shorts/" in url:

        return url.split("shorts/")[1].split("?")[0]

    return None


# =====================================================
# YOUTUBE SUMMARIZER API
# =====================================================

@summarizer.route(
    "/api/summarize/youtube",
    methods=["POST"]
)
def summarize_youtube():

    # ------------------------------------
    # Login Required
    # ------------------------------------

    if "user_id" not in session:

        return jsonify({

            "success": False,
            "message": "Login required"

        }), 401

    # ------------------------------------
    # Read Request
    # ------------------------------------

    data = request.get_json(silent=True)

    if not data:

        return jsonify({

            "success": False,
            "message": "Invalid request"

        }), 400

    url = data.get(

        "url",

        ""

    ).strip()

    if not url:

        return jsonify({

            "success": False,
            "message": "YouTube URL required"

        }), 400

    # ------------------------------------
    # Extract Video ID
    # ------------------------------------

    video_id = extract_video_id(url)

    if not video_id:

        return jsonify({

            "success": False,
            "message": "Invalid YouTube URL"

        }), 400

    try:

        # ------------------------------------
        # Download Transcript
        # ------------------------------------

        transcript = YouTubeTranscriptApi.get_transcript(

            video_id

        )

        transcript_text = clean_text(

            " ".join(

                item["text"]

                for item in transcript

            )

        )

        if not transcript_text:

            return jsonify({

                "success": False,
                "message": "Transcript unavailable."

            }), 400

        # Limit Input

        if len(transcript_text) > 20000:

            transcript_text = transcript_text[:20000]

        # ------------------------------------
        # AI Summary
        # ------------------------------------

        language = (request.get_json(silent=True) or {}).get("language", "")
        language = language or detect_language(transcript_text)
        summary = generate_summary(transcript_text, language)

        language = language or detect_language(transcript_text)

        record = save_summary(

            user_id=session["user_id"],

            title=f"YouTube {video_id}",

            original_text=transcript_text,

            summarized_text=summary,

            language=language

        )

        return jsonify({

            "success": True,

            "summary_id": record.id,

            "video_id": video_id,

            "summary": record.summarized_text,

            "language": record.language,

            "characters": len(transcript_text),

            "method": "YouTube Transcript API"

        })

    except Exception as e:

        db.session.rollback()

        return jsonify({

            "success": False,
            "message": str(e)

        }), 500


# =====================================================
# AVAILABLE YOUTUBE LANGUAGES
# =====================================================

@summarizer.route(
    "/api/youtube/languages",
    methods=["POST"]
)
def youtube_languages():

    data = request.get_json(silent=True)

    if not data:

        return jsonify({

            "success": False,
            "message": "Invalid request"

        }), 400

    video_id = extract_video_id(

        data.get(

            "url",

            ""

        )

    )

    if not video_id:

        return jsonify({

            "success": False,
            "message": "Invalid YouTube URL"

        }), 400

    try:

        transcript_list = YouTubeTranscriptApi.list_transcripts(

            video_id

        )

        languages = []

        for transcript in transcript_list:

            languages.append({

                "language": transcript.language,

                "code": transcript.language_code,

                "generated": transcript.is_generated

            })

        return jsonify({

            "success": True,

            "languages": languages

        })

    except Exception as e:

        return jsonify({

            "success": False,
            "message": str(e)

        }), 500


# =====================================================
# END OF PART 6D
# =====================================================
# =====================================================
# PART 7
# LANGUAGE DETECTION & TRANSLATION APIs
# =====================================================

# =====================================================
# DETECT LANGUAGE
# =====================================================

@summarizer.route(
    "/api/language/detect",
    methods=["POST"]
)
def detect_text_language():

    data = request.get_json(silent=True)

    if not data:

        return jsonify({

            "success": False,
            "message": "Invalid request"

        }), 400

    text = data.get(

        "text",

        ""

    ).strip()

    if not text:

        return jsonify({

            "success": False,
            "message": "Text is required"

        }), 400

    try:

        language = detect_language(

            text

        )

        return jsonify({

            "success": True,

            "language_code": language,

            "language_name": SUPPORTED_LANGUAGES.get(

                language,

                language

            )

        })

    except Exception as e:

        return jsonify({

            "success": False,

            "message": str(e)

        }), 500


# =====================================================
# TRANSLATE TEXT
# =====================================================

@summarizer.route(
    "/api/translate",
    methods=["POST"]
)
def translate_summary():

    data = request.get_json(silent=True)

    if not data:

        return jsonify({

            "success": False,
            "message": "Invalid request"

        }), 400

    text = data.get(

        "text",

        ""

    )

    destination = data.get(

        "language",

        "en"

    )

    if not text:

        return jsonify({

            "success": False,
            "message": "Text is required"

        }), 400

    try:

        translated = translate_text(

            text,

            destination

        )

        return jsonify({

            "success": True,

            "translated_text": translated,

            "language": destination,

            "language_name": SUPPORTED_LANGUAGES.get(

                destination,

                destination

            )

        })

    except Exception as e:

        return jsonify({

            "success": False,

            "message": str(e)

        }), 500


# =====================================================
# TRANSLATE SAVED SUMMARY
# =====================================================

@summarizer.route(
    "/api/summaries/<int:summary_id>/translate",
    methods=["POST"]
)
def translate_saved_summary(summary_id):

    if "user_id" not in session:

        return jsonify({

            "success": False,
            "message": "Login required"

        }), 401

    summary = Summary.query.get_or_404(

        summary_id

    )

    if summary.user_id != session["user_id"]:

        return jsonify({

            "success": False,
            "message": "Unauthorized"

        }), 403

    data = request.get_json(silent=True)

    language = "en"

    if data:

        language = data.get(

            "language",

            "en"

        )

    try:

        translated = translate_text(

            summary.summarized_text,

            language

        )

        return jsonify({

            "success": True,

            "summary_id": summary.id,

            "title": summary.title,

            "language": language,

            "translated_summary": translated

        })

    except Exception as e:

        return jsonify({

            "success": False,

            "message": str(e)

        }), 500


# =====================================================
# AVAILABLE LANGUAGES
# =====================================================

@summarizer.route(
    "/api/languages",
    methods=["GET"]
)
def available_languages():

    return jsonify({

        "success": True,

        "count": len(SUPPORTED_LANGUAGES),

        "languages": SUPPORTED_LANGUAGES

    })


# =====================================================
# END OF PART 7
# =====================================================
# =====================================================
# PART 8
# EXPORT SUMMARY APIs
# =====================================================

import io

@summarizer.route("/api/summaries/<int:summary_id>", methods=["PUT"])
def update_summary(summary_id):
    if "user_id" not in session:
        return jsonify({"success": False, "message": "Login required"}), 401

    summary = Summary.query.get_or_404(summary_id)
    if summary.user_id != session["user_id"]:
        return jsonify({"success": False, "message": "Unauthorized"}), 403

    data = request.get_json(silent=True) or {}
    updated_text = str(data.get("summary", "")).strip()
    if not updated_text:
        return jsonify({"success": False, "message": "Summary cannot be empty"}), 400

    summary.summarized_text = updated_text
    db.session.commit()
    return jsonify({"success": True, "summary": summary.summarized_text})

# =====================================================
# EXPORT SUMMARY AS TXT
# =====================================================

@summarizer.route(
    "/api/export/txt/<int:summary_id>",
    methods=["GET"]
)
def export_txt(summary_id):

    if "user_id" not in session:

        return jsonify({

            "success": False,
            "message": "Login required"

        }), 401

    summary = Summary.query.get_or_404(summary_id)

    if summary.user_id != session["user_id"]:

        return jsonify({

            "success": False,
            "message": "Unauthorized"

        }), 403

    output = io.BytesIO()

    output.write(

        summary.summarized_text.encode("utf-8")

    )

    output.seek(0)

    return send_file(

        output,

        as_attachment=True,

        download_name=f"{summary.title}.txt",

        mimetype="text/plain"

    )


# =====================================================
# EXPORT SUMMARY AS PDF
# =====================================================

@summarizer.route(
    "/api/export/pdf/<int:summary_id>",
    methods=["GET"]
)
def export_pdf(summary_id):

    if "user_id" not in session:

        return jsonify({

            "success": False,
            "message": "Login required"

        }), 401

    summary = Summary.query.get_or_404(summary_id)

    if summary.user_id != session["user_id"]:

        return jsonify({

            "success": False,
            "message": "Unauthorized"

        }), 403

    pdf_buffer = io.BytesIO()

    document = SimpleDocTemplate(

        pdf_buffer,

        pagesize=letter

    )

    styles = getSampleStyleSheet()

    story = [

        Paragraph(

            f"<b>{summary.title}</b>",

            styles["Heading1"]

        ),

        Paragraph(

            summary.summarized_text.replace(

                "\n",

                "<br/>"

            ),

            styles["BodyText"]

        )

    ]

    document.build(cast(list[Flowable], story))

    pdf_buffer.seek(0)

    return send_file(

        pdf_buffer,

        as_attachment=True,

        download_name=f"{summary.title}.pdf",

        mimetype="application/pdf"

    )


# =====================================================
# EXPORT SUMMARY AS DOCX
# =====================================================

@summarizer.route(
    "/api/export/docx/<int:summary_id>",
    methods=["GET"]
)
def export_docx(summary_id):

    if "user_id" not in session:

        return jsonify({

            "success": False,
            "message": "Login required"

        }), 401

    summary = Summary.query.get_or_404(summary_id)

    if summary.user_id != session["user_id"]:

        return jsonify({

            "success": False,
            "message": "Unauthorized"

        }), 403

    doc = Document()

    doc.add_heading(

        summary.title,

        level=1

    )

    doc.add_paragraph(

        summary.summarized_text

    )

    output = io.BytesIO()

    doc.save(output)

    output.seek(0)

    return send_file(

        output,

        as_attachment=True,

        download_name=f"{summary.title}.docx",

        mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document"

    )


# =====================================================
# EXPORT SUMMARY AS JSON
# =====================================================

@summarizer.route(
    "/api/export/json/<int:summary_id>",
    methods=["GET"]
)
def export_json(summary_id):

    if "user_id" not in session:

        return jsonify({

            "success": False,
            "message": "Login required"

        }), 401

    summary = Summary.query.get_or_404(summary_id)

    if summary.user_id != session["user_id"]:

        return jsonify({

            "success": False,
            "message": "Unauthorized"

        }), 403

    return jsonify({

        "success": True,

        "summary": {

            "id": summary.id,

            "title": summary.title,

            "language": summary.language,

            "original_text": summary.original_text,

            "summary_text": summary.summarized_text,

            "created_at": summary.created_at.strftime(

                "%d-%m-%Y %H:%M"

            )

        }

    })


# =====================================================
# END OF PART 8
# =====================================================
# =====================================================
# PART 9
# SUMMARY HISTORY & DASHBOARD APIs
# =====================================================

# =====================================================
# GET ALL USER SUMMARIES
# =====================================================

@summarizer.route(
    "/api/summaries",
    methods=["GET"]
)
def summary_history():

    if "user_id" not in session:

        return jsonify({

            "success": False,
            "message": "Login required"

        }), 401

    summaries = Summary.query.filter_by(

        user_id=session["user_id"]

    ).order_by(

        Summary.created_at.desc()

    ).all()

    return jsonify({

        "success": True,

        "count": len(summaries),

        "summaries": [

            {

                "id": summary.id,

                "title": summary.title,

                "language": summary.language,

                "created_at": summary.created_at.strftime(
                    "%d-%m-%Y %H:%M"
                )

            }

            for summary in summaries

        ]

    })


# =====================================================
# GET SINGLE SUMMARY
# =====================================================

@summarizer.route(
    "/api/summaries/<int:summary_id>",
    methods=["GET"]
)
def get_summary(summary_id):

    if "user_id" not in session:

        return jsonify({

            "success": False,
            "message": "Login required"

        }), 401

    summary = Summary.query.get_or_404(summary_id)

    if summary.user_id != session["user_id"]:

        return jsonify({

            "success": False,
            "message": "Unauthorized"

        }), 403

    return jsonify({

        "success": True,

        "summary": {

            "id": summary.id,

            "title": summary.title,

            "original_text": summary.original_text,

            "summary_text": summary.summarized_text,

            "language": summary.language,

            "created_at": summary.created_at.strftime(
                "%d-%m-%Y %H:%M"
            )

        }

    })


# =====================================================
# DELETE SINGLE SUMMARY
# =====================================================

@summarizer.route(
    "/api/summaries/<int:summary_id>",
    methods=["DELETE"]
)
def delete_summary(summary_id):

    if "user_id" not in session:

        return jsonify({

            "success": False,
            "message": "Login required"

        }), 401

    summary = Summary.query.get_or_404(summary_id)

    if summary.user_id != session["user_id"]:

        return jsonify({

            "success": False,
            "message": "Unauthorized"

        }), 403

    db.session.delete(summary)

    db.session.commit()

    return jsonify({

        "success": True,

        "message": "Summary deleted successfully."

    })


# =====================================================
# SEARCH SUMMARIES
# =====================================================

@summarizer.route(
    "/api/summaries/search",
    methods=["GET"]
)
def search_summaries():

    if "user_id" not in session:

        return jsonify({

            "success": False,
            "message": "Login required"

        }), 401

    keyword = request.args.get(

        "q",

        ""

    ).strip()

    query = Summary.query.filter_by(

        user_id=session["user_id"]

    )

    if keyword:

        query = query.filter(

            Summary.title.ilike(f"%{keyword}%")

        )

    summaries = query.order_by(

        Summary.created_at.desc()

    ).all()

    return jsonify({

        "success": True,

        "count": len(summaries),

        "summaries": [

            {

                "id": summary.id,

                "title": summary.title,

                "language": summary.language,

                "created_at": summary.created_at.strftime(
                    "%d-%m-%Y %H:%M"
                )

            }

            for summary in summaries

        ]

    })


# =====================================================
# RECENT SUMMARIES
# =====================================================

@summarizer.route(
    "/api/summaries/recent",
    methods=["GET"]
)
def recent_summaries():

    if "user_id" not in session:

        return jsonify({

            "success": False,
            "message": "Login required"

        }), 401

    summaries = Summary.query.filter_by(

        user_id=session["user_id"]

    ).order_by(

        Summary.created_at.desc()

    ).limit(10).all()

    return jsonify({

        "success": True,

        "recent": [

            {

                "id": summary.id,

                "title": summary.title,

                "language": summary.language,

                "created_at": summary.created_at.strftime(
                    "%d-%m-%Y %H:%M"
                )

            }

            for summary in summaries

        ]

    })


# =====================================================
# DELETE ALL SUMMARIES
# =====================================================

@summarizer.route(
    "/api/summaries/delete-all",
    methods=["DELETE"]
)
def delete_all_summaries():

    if "user_id" not in session:

        return jsonify({

            "success": False,
            "message": "Login required"

        }), 401

    Summary.query.filter_by(

        user_id=session["user_id"]

    ).delete()

    db.session.commit()

    return jsonify({

        "success": True,

        "message": "All summaries deleted successfully."

    })


# =====================================================
# DASHBOARD
# =====================================================

@summarizer.route(
    "/api/summaries/dashboard",
    methods=["GET"]
)
def summary_dashboard():

    if "user_id" not in session:

        return jsonify({

            "success": False,
            "message": "Login required"

        }), 401

    summaries = Summary.query.filter_by(

        user_id=session["user_id"]

    ).all()

    return jsonify({

        "success": True,

        "total_summaries": len(summaries),

        "total_original_characters": sum(

            len(summary.original_text or "")

            for summary in summaries

        ),

        "total_summary_characters": sum(

            len(summary.summarized_text or "")

            for summary in summaries

        ),

        "languages": list({

            summary.language

            for summary in summaries

            if summary.language

        })

    })


# =====================================================
# SUMMARIZER STATISTICS
# =====================================================

@summarizer.route(
    "/api/summarizer/statistics",
    methods=["GET"]
)
def summarizer_statistics():

    if "user_id" not in session:

        return jsonify({

            "success": False,
            "message": "Login required"

        }), 401

    summaries = Summary.query.filter_by(

        user_id=session["user_id"]

    ).all()

    total_original = sum(

        len(summary.original_text or "")

        for summary in summaries

    )

    total_summary = sum(

        len(summary.summarized_text or "")

        for summary in summaries

    )

    compression = 0

    if total_original > 0:

        compression = round(

            (total_summary / total_original) * 100,

            2

        )

    return jsonify({

        "success": True,

        "total_summaries": len(summaries),

        "total_original_characters": total_original,

        "total_summary_characters": total_summary,

        "compression_percentage": compression

    })


# =====================================================
# END OF PART 9
# =====================================================
# =====================================================
# PART 10
# SYSTEM APIs, ERROR HANDLERS & REQUEST HOOKS
# =====================================================

# =====================================================
# MODEL INFORMATION
# =====================================================

@summarizer.route(
    "/api/summarizer/model",
    methods=["GET"]
)
def model_information():

    return jsonify({

        "success": True,

        "provider": "OpenAI",

        "model": MODEL,

        "status": "Ready"

    })


# =====================================================
# HEALTH CHECK
# =====================================================

@summarizer.route(
    "/api/summarizer/health",
    methods=["GET"]
)
def summarizer_health():

    return jsonify({

        "success": True,

        "service": "EduSummarizer AI",

        "status": "Running",

        "model": MODEL

    })


# =====================================================
# OPENAI CONNECTION TEST
# =====================================================

@summarizer.route(
    "/api/summarizer/test",
    methods=["GET"]
)
def test_openai():

    try:

        from backend.ai_client import get_client, get_model
        response = get_client().chat.completions.create(

            model=get_model(),

            messages=[

                {

                    "role": "user",

                    "content": "Reply only with OK"

                }

            ],

            max_tokens=5

        )

        return jsonify({

            "success": True,

            "response": response.choices[0].message.content

        })

    except Exception as e:

        return jsonify({

            "success": False,

            "message": str(e)

        }), 500


# =====================================================
# ERROR HANDLERS
# =====================================================

@summarizer.errorhandler(400)
def bad_request(error):

    return jsonify({

        "success": False,

        "message": "Bad Request"

    }), 400


@summarizer.errorhandler(401)
def unauthorized(error):

    return jsonify({

        "success": False,

        "message": "Unauthorized"

    }), 401


@summarizer.errorhandler(403)
def forbidden(error):

    return jsonify({

        "success": False,

        "message": "Forbidden"

    }), 403


@summarizer.errorhandler(404)
def not_found(error):

    return jsonify({

        "success": False,

        "message": "API Not Found"

    }), 404


@summarizer.errorhandler(405)
def method_not_allowed(error):

    return jsonify({

        "success": False,

        "message": "Method Not Allowed"

    }), 405


@summarizer.errorhandler(413)
def request_too_large(error):

    return jsonify({

        "success": False,

        "message": "Uploaded file is too large"

    }), 413


@summarizer.errorhandler(500)
def internal_server_error(error):

    db.session.rollback()

    return jsonify({

        "success": False,

        "message": "Internal Server Error"

    }), 500


# =====================================================
# REQUEST HOOKS
# =====================================================

@summarizer.before_request
def before_request():

    # Add authentication, logging,
    # rate limiting, etc. here if needed.
    pass


@summarizer.after_request
def after_request(response):

    response.headers["Cache-Control"] = "no-store"

    response.headers["Pragma"] = "no-cache"

    response.headers["Expires"] = "0"

    response.headers["X-Content-Type-Options"] = "nosniff"

    response.headers["X-Frame-Options"] = "DENY"

    return response


# =====================================================
# ROOT API
# =====================================================

@summarizer.route(
    "/api",
    methods=["GET"]
)
def api_home():

    return jsonify({

        "success": True,

        "application": "EduSummarizer AI",

        "version": "1.0",

        "status": "Running"

    })


# =====================================================
# END OF backend/summarizer.py
# =====================================================