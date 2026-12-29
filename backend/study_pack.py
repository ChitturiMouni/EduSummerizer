import os
import re
import tempfile
import fitz
import pytesseract
from docx import Document
from PIL import Image
from pptx import Presentation

from flask import Blueprint, jsonify, request, session

from backend.local_ai import extract_key_sentences
from backend.notes_generator import ALLOWED_EXTENSIONS, _parse_note_units, _parse_unit_topics, generate_ai_notes, save_notes
from backend.quiz_generator import generate_quiz
from backend.translate import SUPPORTED_LANGUAGES, translate_text
from database.models import db, Performance, Quiz, QuizQuestion, QuizResult


study_pack = Blueprint("study_pack", __name__)


def _clean_lines(text):
    return [line.strip() for line in str(text or "").splitlines() if line.strip()]


def _extract_formulas(lines):
    formula_pattern = re.compile(r"(?:[A-Za-z][A-Za-z0-9_]*\s*[=<>]\s*[^.]{2,}|[A-Za-z]\s*[²^]\s*\d|∑|√|∫|Δ|π)")
    return [line for line in lines if formula_pattern.search(line)][:12]


def _extract_code(lines):
    code = []
    in_fence = False
    for line in lines:
        if line.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            code.append(line)
    if code:
        return code[:30]

    code_pattern = re.compile(r"(^\s*(def |class |import |from |for |while |if |return |const |let |function )|=>|\{.*\})")
    return [line for line in lines if code_pattern.search(line)][:30]


def _build_flowchart(text):
    sentences = extract_key_sentences(text, limit=5)
    if len(sentences) < 3 or not re.search(
        r"\b(step|steps|process|workflow|pipeline|architecture|algorithm|cycle|input|output|flow|stages?)\b",
        text,
        re.IGNORECASE,
    ):
        return ""
    labels = [re.sub(r"[^A-Za-z0-9 ]", "", sentence)[:42].strip() for sentence in sentences]
    labels = [label for label in labels if label][:5]
    if len(labels) < 3:
        return ""
    nodes = [f'    N{index}["{label}"]' for index, label in enumerate(labels, 1)]
    edges = [f"    N{index} --> N{index + 1}" for index in range(1, len(labels))]
    return "flowchart TD\n" + "\n".join(nodes + edges)


def _create_quiz(user_id, title, questions):
    quiz = Quiz(title=title, description="Generated from a syllabus study pack", created_by=user_id)
    db.session.add(quiz)
    db.session.flush()
    for item in questions:
        options = item.get("options") or []
        answer = str(item.get("answer", "A")).upper()
        db.session.add(QuizQuestion(
            quiz_id=quiz.id,
            question=str(item.get("question", "")),
            option_a=str(options[0]) if len(options) > 0 else "",
            option_b=str(options[1]) if len(options) > 1 else "",
            option_c=str(options[2]) if len(options) > 2 else "",
            option_d=str(options[3]) if len(options) > 3 else "",
            correct_answer=answer,
        ))
    return quiz


def _extract_study_pack_files(files):
    extracted_parts = []
    for uploaded_file in files:
        filename = uploaded_file.filename or "uploaded-file"
        extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
        if extension not in ALLOWED_EXTENSIONS:
            raise ValueError(f"Unsupported file type: {filename}")
        temporary_file = tempfile.NamedTemporaryFile(delete=False, suffix=f".{extension}")
        try:
            uploaded_file.save(temporary_file.name)
            if extension == "pdf":
                document = fitz.open(temporary_file.name)
                extracted = "\n".join(page.get_text() for page in document)
                document.close()
            elif extension == "docx":
                document = Document(temporary_file.name)
                extracted = "\n".join(paragraph.text for paragraph in document.paragraphs)
                extracted += "\n" + "\n".join(cell.text for table in document.tables for row in table.rows for cell in row.cells)
            elif extension == "pptx":
                presentation = Presentation(temporary_file.name)
                extracted = "\n".join(getattr(shape, "text", "") for slide in presentation.slides for shape in slide.shapes if getattr(shape, "text", "").strip())
            elif extension == "txt":
                with open(temporary_file.name, "r", encoding="utf-8", errors="replace") as source_file:
                    extracted = source_file.read()
            else:
                extracted = pytesseract.image_to_string(Image.open(temporary_file.name))
            if extracted.strip():
                extracted_parts.append(f"\n--- Source: {filename} ---\n{extracted.strip()}")
        finally:
            temporary_file.close()
            if os.path.exists(temporary_file.name):
                os.remove(temporary_file.name)
    return "\n".join(extracted_parts).strip()


@study_pack.route("/api/study-pack/generate", methods=["POST"])
def generate_study_pack():
    if "user_id" not in session:
        return jsonify({"success": False, "message": "Login required"}), 401
    data = request.get_json(silent=True) or {}
    uploaded_files = [uploaded_file for uploaded_file in request.files.getlist("file") if uploaded_file.filename]
    if uploaded_files:
        text = _extract_study_pack_files(uploaded_files)
        data = request.form
    else:
        text = str(data.get("text", "")).strip()
    title = str(data.get("title", "Syllabus Study Pack")).strip() or "Syllabus Study Pack"
    marks = data.get("marks", 5)
    language = str(data.get("language", "en")).strip().lower()
    if language not in SUPPORTED_LANGUAGES:
        language = next((code for code, name in SUPPORTED_LANGUAGES.items() if name.lower() == language), "en")
    try:
        question_count = max(3, min(20, int(data.get("questions", 8))))
    except (TypeError, ValueError):
        question_count = 8
    if not text:
        return jsonify({"success": False, "message": "Syllabus text cannot be empty"}), 400
    if len(text) > 50000:
        return jsonify({"success": False, "message": "Syllabus text is too long"}), 400

    lines = _clean_lines(text)
    formulas = _extract_formulas(lines)
    code = _extract_code(lines)
    notes = generate_ai_notes(text, language=language, marks=marks)
    if language != "en":
        notes = translate_text(notes, language, source="en")
    quiz = generate_quiz(text, question_count)
    flowchart = _build_flowchart(text)
    topic_names = [topic_name for _, unit_text in _parse_note_units(text) for topic_name, _ in _parse_unit_topics(unit_text)]
    important_questions = [f"Explain {topic_name} for {marks} marks using the supplied material." for topic_name in topic_names[:20]]
    pack_sections = ["# Study Pack", notes]
    if formulas:
        pack_sections.append("## Formulas and rules\n" + "\n".join(f"- {formula}" for formula in formulas))
    if code:
        pack_sections.append("## Code examples\n```text\n" + "\n".join(code) + "\n```")
    if flowchart:
        pack_sections.append("## Diagram and flowchart\n```mermaid\n" + flowchart + "\n```")
    if important_questions:
        pack_sections.append("## Important questions\n" + "\n".join(f"- {question}" for question in important_questions))
    if topic_names:
        pack_sections.append("## Quick revision\n" + "\n".join(f"- Revise: {topic_name}" for topic_name in topic_names))
    enhanced_notes = "\n\n".join(pack_sections)
    try:
        record = save_notes(session["user_id"], title, text, enhanced_notes, SUPPORTED_LANGUAGES.get(language, language), topic="Syllabus")
        quiz_record = _create_quiz(session["user_id"], title + " Quiz", quiz)
        db.session.commit()
        return jsonify({"success": True, "notes_id": record.id, "quiz_id": quiz_record.id, "title": title, "notes": enhanced_notes, "quiz": quiz, "formulas": formulas, "code": code, "flowchart": flowchart, "language": SUPPORTED_LANGUAGES.get(language, language), "topics": topic_names})
    except Exception as error:
        db.session.rollback()
        return jsonify({"success": False, "message": str(error)}), 500


@study_pack.route("/api/study-pack/submit", methods=["POST"])
def submit_study_pack():
    if "user_id" not in session:
        return jsonify({"success": False, "message": "Login required"}), 401
    data = request.get_json(silent=True) or {}
    try:
        quiz_id = int(data.get("quiz_id"))
    except (TypeError, ValueError):
        return jsonify({"success": False, "message": "A valid quiz is required"}), 400
    quiz = Quiz.query.filter_by(id=quiz_id, created_by=session["user_id"]).first()
    if not quiz:
        return jsonify({"success": False, "message": "Quiz not found"}), 404
    answers = data.get("answers") or {}
    questions = QuizQuestion.query.filter_by(quiz_id=quiz.id).all()
    correct = sum(
        1
        for index, question in enumerate(questions)
        if str(answers.get(str(question.id), answers.get(str(index), ""))).upper() == str(question.correct_answer).upper()
    )
    total = len(questions)
    score = round((correct / total) * 100, 2) if total else 0
    result = QuizResult(quiz_id=quiz.id, student_id=session["user_id"], score=score, total_questions=total)
    performance = Performance.query.filter_by(student_id=session["user_id"]).first()
    if performance is None:
        performance = Performance(student_id=session["user_id"])
        db.session.add(performance)
    previous = QuizResult.query.filter_by(student_id=session["user_id"]).all()
    performance.quiz_score = round((sum(item.score for item in previous) + score) / (len(previous) + 1), 2)
    performance.total_tasks = max(performance.total_tasks or 0, 1)
    performance.completed_tasks = min(performance.total_tasks, (performance.completed_tasks or 0) + 1)
    performance.learning_progress = round((performance.completed_tasks / performance.total_tasks) * 100, 2)
    db.session.add(result)
    db.session.commit()
    return jsonify({"success": True, "score": score, "correct": correct, "total": total, "performance": performance.to_dict()})