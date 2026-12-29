# =====================================================
# EduSummerizer AI
# routes/api_routes.py
# =====================================================

import io
import json
import os
import re
import tempfile

import PyPDF2
from docx import Document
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
            pytesseract.pytesseract.tessdata_dir_config = f"--tessdata-dir {tessdata_dir}"
            return candidate

        if os.path.isdir(local_tessdata) and os.path.isfile(os.path.join(local_tessdata, "eng.traineddata")):
            os.environ["TESSDATA_PREFIX"] = local_tessdata
            pytesseract.pytesseract.tessdata_dir_config = f"--tessdata-dir {local_tessdata}"
            return candidate

    return ""


configure_tesseract()

from flask import (
    Blueprint,
    request,
    jsonify,
    send_file,
    current_app,
    session
)

from werkzeug.utils import secure_filename

# =====================================================
# Database Models
# =====================================================

from database.models import (
    db,
    UploadedFile,
    Summary,
    Notes
)

# =====================================================
# Backend Modules
# =====================================================

from backend.summarizer import (
    generate_summary,
    generate_explanation,
    save_summary
)

from backend.notes_generator import (
    notes_generator,
    generate_ai_notes,
    save_notes
)
    


from backend.chatbot import chatbot_service

from backend.translate import SUPPORTED_LANGUAGES, translate_texts

from backend.performance import (
    get_student_performance,
    faculty_statistics,
    student_ranking
)

# =====================================================
# Blueprint
# =====================================================

api = Blueprint(
    "api",
    __name__,
    url_prefix="/api"
)


@api.route("/translate-ui", methods=["POST"])
def translate_ui():
    payload = request.get_json(silent=True) or {}
    target = str(payload.get("target", "en")).lower()
    texts = payload.get("texts", [])

    if target not in SUPPORTED_LANGUAGES:
        return error_response("Unsupported language", 400)
    if not isinstance(texts, list) or len(texts) > 60:
        return error_response("Invalid translation batch", 400)

    clean_texts = [str(text).strip() for text in texts if str(text).strip()]
    if any(len(text) > 2000 for text in clean_texts):
        return error_response("Translation text is too long", 400)

    return success_response({"translations": translate_texts(clean_texts, target)})

# =====================================================
# Helper Functions
# =====================================================

def success_response(data=None, message="Success"):

    response = {
        "success": True,
        "message": message
    }

    if data is not None:
        response["data"] = data

    return jsonify(response)


def error_response(message, status=400):

    return jsonify({
        "success": False,
        "message": message
    }), status


# =====================================================
# Allowed Upload Types
# =====================================================

ALLOWED_UPLOADS = {
    "pdf",
    "doc",
    "docx",
    "ppt",
    "pptx",
    "txt",
    "rtf",
    "xls",
    "xlsx",
    "csv",
    "png",
    "jpg",
    "jpeg",
    "bmp",
    "webp",
    "tiff",
    "gif",
    "mp4",
    "avi",
    "mkv",
    "mov",
    "webm",
    "py",
    "exe"
}


def allowed_file(filename):

    return (
        "." in filename and
        filename.rsplit(".", 1)[1].lower() in ALLOWED_UPLOADS
    )
# =====================================================
# FILE UPLOAD
# =====================================================

@api.route("/upload", methods=["POST"])
def upload_file():

    # Require login before allowing uploads
    if "user_id" not in session:
        return error_response("Login required", 401)

    if "file" not in request.files:
        return error_response("No file uploaded")

    file = request.files["file"]

    if file.filename == "":
        return error_response("No selected file")

    if not allowed_file(file.filename):
        return error_response("Unsupported file type")

    upload_folder = current_app.config.get(
        "UPLOAD_FOLDER",
        "uploads"
    )

    os.makedirs(upload_folder, exist_ok=True)

    filename = secure_filename(file.filename)

    filepath = os.path.join(
        upload_folder,
        filename
    )

    file.save(filepath)

    uploaded = UploadedFile(
        user_id=session["user_id"],
        filename=filename,
        file_path=filepath,
        file_type=file.content_type,
        file_size=os.path.getsize(filepath)
    )

    db.session.add(uploaded)
    db.session.commit()

    return success_response(
        uploaded.to_dict(),
        "File uploaded successfully"
    )


# =====================================================
# LIST FILES
# =====================================================

@api.route("/uploads", methods=["GET"])
def list_uploads():

    files = UploadedFile.query.order_by(
        UploadedFile.id.desc()
    ).all()

    return success_response(
        [f.to_dict() for f in files]
    )


# =====================================================
# GET FILE
# =====================================================

@api.route("/uploads/<int:file_id>", methods=["GET"])
def get_file(file_id):

    file = UploadedFile.query.get(file_id)

    if not file:
        return error_response(
            "File not found",
            404
        )

    return success_response(
        file.to_dict()
    )


# =====================================================
# DELETE FILE
# =====================================================

@api.route("/uploads/<int:file_id>", methods=["DELETE"])
def delete_file(file_id):

    file = UploadedFile.query.get(file_id)

    if not file:
        return error_response(
            "File not found",
            404
        )

    try:
        if os.path.exists(file.file_path):
            os.remove(file.file_path)
    except Exception:
        pass

    db.session.delete(file)
    db.session.commit()

    return success_response(
        message="File deleted successfully"
    )
# =====================================================
# SUMMARIZER APIs
# =====================================================

# =====================================================
# NOTES APIs
# =====================================================

# -----------------------------------------------------
# GENERATE NOTES
# -----------------------------------------------------

# NOTE: Notes text generation is handled by the dedicated notes blueprint to avoid duplicate
# endpoint registration between backend/notes_generator.py and this file.


def generate_dynamic_syllabus_notes(subject, topics):
    """Generate structured, topic-specific notes through the configured AI provider."""
    from backend.ai_client import get_client, get_model

    topic_text = "\n".join(f"{index}. {topic}" for index, topic in enumerate(topics, start=1))
    prompt = f"""
Create accurate study notes for the subject "{subject}" and these syllabus topics:
{topic_text}

Return valid JSON only in this exact shape:
{{
    "title": "accurate study-map title",
    "quick_revision_plan": ["step 1", "step 2", "step 3"],
  "topics": [
    {{
      "topic": "topic name",
      "definition": "accurate definition",
      "purpose": "what it is used for",
      "key_concepts": ["concept 1", "concept 2"],
      "syntax": "syntax or Not applicable",
      "example": "a simple example",
      "output": "the example output or expected result",
      "important_points": ["important point 1", "important point 2"],
      "common_mistakes": ["common mistake 1", "common mistake 2"],
      "revision_question": "one topic-specific revision question",
      "flow_steps": ["topic", "concept", "application", "result"]
    }}
  ]
}}

Rules:
- Generate one object for every supplied topic, in the same order.
- Keep every definition accurate to the topic and subject.
- If syntax does not apply, use exactly "Not applicable".
- Use real syntax and a correct output for programming, SQL, mathematics, science, or technical topics.
- Do not describe a topic as a generic syllabus concept.
- Do not replace a topic with another topic.
- Make the title reflect the actual subject and topics, not a mismatched generic subject.
- Make the quick revision plan specific to the supplied subject and topics.
"""
    request_args = {
        "model": get_model(),
        "messages": [
            {"role": "system", "content": "You create accurate, exam-ready educational notes."},
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.2,
    }
    try:
        response = get_client().chat.completions.create(
            **request_args,
            response_format={"type": "json_object"}
        )
    except Exception:
        # Some OpenAI-compatible providers do not support response_format.
        response = get_client().chat.completions.create(**request_args)
    raw_content = response.choices[0].message.content or ""
    payload = json.loads(raw_content)
    generated_topics = payload.get("topics")
    if not isinstance(generated_topics, list) or len(generated_topics) != len(topics):
        raise ValueError("The AI returned incomplete topic notes.")

    title = str(payload.get("title") or f"{subject} - Syllabus Study Notes").strip()
    quick_revision_plan = payload.get("quick_revision_plan")
    if not isinstance(quick_revision_plan, list) or not quick_revision_plan:
        raise ValueError("The AI returned no topic-specific revision plan.")

    sections = [title, "=" * max(40, len(title)), ""]
    flowchart = []
    for index, item in enumerate(generated_topics, start=1):
        topic = str(item.get("topic") or topics[index - 1]).strip()
        sections.extend([
            f"{index}. {topic}",
            "-" * (len(topic) + 3),
            f"Definition: {item.get('definition', 'Not provided.')}",
            f"Purpose: {item.get('purpose', 'Not provided.')}",
            "Key concepts:",
        ])
        sections.extend(f"- {value}" for value in item.get("key_concepts", []))
        sections.extend([
            f"Syntax: {item.get('syntax', 'Not applicable')}",
            f"Example: {item.get('example', 'Not provided.')}",
            f"Output: {item.get('output', 'Not provided.')}",
            "Important points:",
        ])
        sections.extend(f"- {value}" for value in item.get("important_points", []))
        sections.append("Common mistakes:")
        sections.extend(f"- {value}" for value in item.get("common_mistakes", []))
        if not all(item.get(field) for field in ["definition", "purpose", "example", "output", "revision_question"]):
            raise ValueError(f"The AI returned incomplete notes for {topic}.")
        sections.extend([
            f"Revision question: {item['revision_question']}",
            "",
        ])
        steps = [str(value).strip() for value in item.get("flow_steps", []) if str(value).strip()]
        flowchart.append({"topic": topic, "steps": steps or [topic, "Key concepts", "Example", "Revision"]})

    sections.extend(["Quick Revision Plan", *[f"- {step}" for step in quick_revision_plan]])
    return "\n".join(sections), flowchart, title, quick_revision_plan


def build_syllabus_notes(subject, topics):
    """Create useful study notes for each syllabus topic."""
    sections = [f"{subject} - Syllabus Study Notes", "=" * 40, ""]
    subject_is_data_structures = "data structure" in subject.lower()

    for index, topic in enumerate(topics, start=1):
        normalized = topic.lower()
        sections.extend([f"{index}. {topic}", "-" * (len(topic) + 3)])

        if normalized == "sql":
            sections.extend([
                "Definition: SQL (Structured Query Language) is a language used to create, manage, retrieve, and manipulate data stored in relational databases.",
                "Study points:",
                "- Identify the main purpose and uses of SQL.",
                "- Learn SELECT, INSERT, UPDATE, DELETE, and CREATE commands.",
                "- Understand tables, rows, columns, primary keys, foreign keys, and relationships.",
                "- Learn WHERE, ORDER BY, GROUP BY, and HAVING clauses.",
                "- Example: SELECT * FROM students; retrieves all records from the students table.",
                "Revision question: What is SQL, and when would you use it?",
            ])
        elif normalized == "python":
            sections.extend([
                "Definition: Python is a high-level, interpreted programming language used for software development, data analysis, artificial intelligence, automation, and web development.",
                "Study points:",
                "- Identify the main purpose and features of Python.",
                "- Learn variables, data types, operators, conditions, loops, functions, lists, tuples, sets, and dictionaries.",
                "- Understand Python syntax and basic programming rules.",
                "- Example: print(\"Hello, world!\") displays a message using Python.",
                "Revision question: What is Python, and where would you use it?",
            ])
        elif normalized == "html":
            sections.extend([
                "Definition: HTML (HyperText Markup Language) is the standard markup language used to create and structure the content of web pages.",
                "Study points:",
                "- Identify the main purpose of HTML.",
                "- Learn headings, paragraphs, links, images, lists, tables, forms, and buttons.",
                "- Understand tags, attributes, elements, and HTML document structure.",
                "- Example: <h1>Welcome</h1> creates a main heading on a web page.",
                "Revision question: What is HTML, and when would you use it?",
            ])
        elif normalized == "css":
            sections.extend([
                "Definition: CSS (Cascading Style Sheets) is a stylesheet language used to control the appearance, layout, and presentation of HTML web pages.",
                "Study points:",
                "- Identify the main purpose of CSS.",
                "- Learn selectors, properties, values, colors, fonts, margins, padding, borders, and layouts.",
                "- Understand the box model, Flexbox, and Grid.",
                "- Example: body { color: blue; } changes the text color on a page.",
                "Revision question: What is CSS, and when would you use it?",
            ])
        elif subject_is_data_structures and "array" in normalized:
            sections.extend([
                "Definition: An array stores elements in an ordered sequence and uses an index to access each element.",
                "Key points:",
                "- Elements are stored in positions such as 0, 1, 2, and so on.",
                "- Reading or updating an item by index is typically O(1).",
                "- Inserting or deleting in the middle can be O(n) because later elements may move.",
                "Example: In [10, 20, 30], array[1] is 20.",
                "Remember: Arrays are useful when fast indexed access matters.",
            ])
        elif subject_is_data_structures and "linked" in normalized:
            sections.extend([
                "Definition: A linked list is a sequence of nodes where each node stores data and a link to another node.",
                "Key points:",
                "- The first node is called the head; the final node points to null.",
                "- Traversal and searching take O(n).",
                "- Inserting or deleting is O(1) when the correct node position is already known.",
                "Example: head -> 10 -> 20 -> 30 -> null.",
                "Remember: Linked lists trade fast indexing for flexible insertion and deletion.",
            ])
        elif subject_is_data_structures and normalized.strip() == "list":
            sections.extend([
                "Definition: A list is an ordered, changeable collection of elements.",
                "Key points:",
                "- Lists can contain duplicate values and usually preserve insertion order.",
                "- Indexing reads an item by position; appending adds an item at the end.",
                "- Searching an unsorted list generally takes O(n).",
                "Example: numbers = [4, 8, 15]; numbers.append(16).",
                "Remember: Use a list when you need an ordered collection that can grow or change.",
            ])
        else:
            sections.extend([
                f"Definition: {topic} should be understood through its meaning, purpose, parts, and practical use in {subject}.",
                "Study points:",
                f"- Identify the main purpose of {topic}.",
                f"- Write down its important terms, steps, rules, or formulas.",
                f"- Add one example showing how {topic} is used.",
                f"Revision question: What is {topic}, and when would you use it?",
            ])

        sections.append("")

    sections.extend([
        "Quick Revision Plan",
        "- Define each topic in one sentence.",
        "- Compare related topics and note one difference.",
        "- Solve or write one example for every topic.",
    ])
    return "\n".join(sections)


def build_structured_local_syllabus_notes(subject, topics):
    """Provide useful offline notes when no AI provider key is configured."""
    sections = [f"{subject} - Syllabus Study Notes", "=" * 40, ""]
    flowchart = []

    for index, topic in enumerate(topics, start=1):
        normalized = topic.lower().strip()
        item = {
            "definition": f"{topic} is a topic in {subject} that should be understood through its meaning, purpose, and practical use.",
            "purpose": f"The purpose of {topic} is determined by how it is used in {subject}.",
            "key_concepts": [f"Main idea of {topic}", f"Important terms and rules in {topic}"],
            "syntax": "Not applicable",
            "example": f"Write one simple {topic} example from your lesson.",
            "output": "The result should demonstrate the topic correctly.",
            "important_points": [f"Connect {topic} to the surrounding syllabus topics.", "Check the definition and usage before revision."],
            "common_mistakes": [f"Confusing {topic} with a related concept.", "Memorizing steps without understanding their purpose."],
            "revision_question": f"What is {topic}, what is its purpose, and how would you use it?",
            "flow_steps": [topic, "Definition", "Purpose", "Example", "Revision"],
        }

        if "loop" in normalized and "python" in subject.lower():
            item.update({
                "definition": "A loop repeatedly executes a block of Python code while iterating over data or checking a condition.",
                "purpose": "Loops automate repeated work without writing the same statements again.",
                "key_concepts": ["for loop", "while loop", "range()", "break", "continue"],
                "syntax": "for item in range(start, stop):\n    statement\n\nwhile condition:\n    statement",
                "example": "for number in range(3):\n    print(number)",
                "output": "0\n1\n2",
                "important_points": ["range() stops before its stop value.", "break exits the loop.", "continue skips to the next iteration."],
                "common_mistakes": ["Creating an infinite while loop.", "Using the wrong range stop value.", "Indenting the loop body incorrectly."],
                "revision_question": "When would you use a for loop, a while loop, break, or continue in Python?",
                "flow_steps": [topic, "for / while", "range()", "break / continue", "Output"],
            })
        elif ("conditional" in normalized or "if statement" in normalized) and "python" in subject.lower():
            item.update({
                "definition": "Conditional statements control which Python code runs based on whether a condition is true or false.",
                "purpose": "They let a program make decisions and choose different actions for different inputs.",
                "key_concepts": ["if", "if-else", "elif", "nested conditions", "Boolean expressions"],
                "syntax": "if condition:\n    statement\nelif other_condition:\n    statement\nelse:\n    statement",
                "example": "score = 75\nif score >= 50:\n    print(\"Pass\")\nelse:\n    print(\"Fail\")",
                "output": "Pass",
                "important_points": ["Conditions evaluate to True or False.", "elif checks another condition when earlier conditions are false.", "Nested conditions place one decision inside another."],
                "common_mistakes": ["Using = instead of == for comparison.", "Forgetting the colon.", "Incorrect indentation."],
                "revision_question": "How do if, if-else, elif, and nested conditions choose Python execution paths?",
                "flow_steps": [topic, "if", "elif / else", "Nested condition", "Decision output"],
            })

        sections.extend([
            f"{index}. {topic}", "-" * (len(topic) + 3),
            f"Definition: {item['definition']}",
            f"Purpose: {item['purpose']}",
            "Key concepts:",
            *[f"- {value}" for value in item["key_concepts"]],
            f"Syntax: {item['syntax']}",
            f"Example: {item['example']}",
            f"Output: {item['output']}",
            "Important points:",
            *[f"- {value}" for value in item["important_points"]],
            "Common mistakes:",
            *[f"- {value}" for value in item["common_mistakes"]],
            f"Revision question: {item['revision_question']}", "",
        ])
        flowchart.append({"topic": topic, "steps": item["flow_steps"]})

    sections.extend([
        "Quick Revision Plan",
        "- Define each topic in one sentence.",
        "- Compare related topics and note one key difference.",
        "- Write or solve one example for every topic.",
    ])
    return "\n".join(sections), flowchart


def clean_syllabus_source(text):
    """Remove interface artifacts and document metadata before topic parsing."""
    cleaned = []
    skip_metadata = False
    metadata_start = re.compile(r"^(course\s+(?:objectives?|outcomes?|description|code|title)|pre[- ]?requisites?|prerequisites?|instructor|semester|department|college|university|page\s+\d+)", re.I)
    unit_start = re.compile(r"^(unit|module|chapter|part)\s*[-: ]?\s*(?:[ivxlcdm]+|\d+)?", re.I)
    for raw_line in str(text).replace("\r", "").split("\n"):
        line = re.sub(r"<[^>]+>", " ", raw_line).strip()
        line = re.sub(r"\s+", " ", line)
        if not line:
            continue
        if metadata_start.match(line):
            skip_metadata = True
            continue
        if unit_start.match(line):
            skip_metadata = False
        if skip_metadata and not unit_start.match(line):
            continue
        if re.fullmatch(r"[\W_]*", line) or re.fullmatch(r"[\"']?example[\"']?", line, re.I):
            continue
        if line.lower() in {"e.g. data structures", "arrays and linked lists", "stacks and queues", "trees and graphs", "sorting and searching"}:
            continue
        if len(re.findall(r"[A-Za-z0-9]", line)) < 3:
            continue
        cleaned.append(line)
    return "\n".join(cleaned)


def parse_syllabus_hierarchy(text, default_subject="Syllabus"):
    """Extract units, topics, and subtopics from arbitrary syllabus text."""
    lines = [line for line in clean_syllabus_source(text).split("\n") if line.strip()]
    units = []
    current_unit = {"name": "UNIT-I", "topics": [], "awaiting_name": False}
    unit_pattern = re.compile(r"^(unit|module|chapter|part)\s*[-: ]?\s*([ivxlcdm]+|\d+)?\s*[:\-]?\s*(.*)$", re.I)
    topic_pattern = re.compile(r"^(?:\d+[.)]|[a-z][.)]|[-*])\s+(.*)$", re.I)

    for line in lines:
        leading_whitespace = bool(line[:1].isspace())
        line = line.strip()
        unit_match = unit_pattern.match(line)
        if unit_match:
            if current_unit["topics"] or units:
                units.append(current_unit)
            label = unit_match.group(2) or str(len(units) + 1)
            name = unit_match.group(3).strip()
            current_unit = {"name": f"UNIT-{label.upper()}: {name}" if name else f"UNIT-{label.upper()}", "topics": [], "awaiting_name": not bool(name)}
            continue

        topic_match = topic_pattern.match(line)
        value = topic_match.group(1).strip() if topic_match else line
        if not value or value.lower() in {"topics", "syllabus", "contents", "...", "…"}:
            continue
        if current_unit.get("awaiting_name"):
            current_unit["name"] = f"{current_unit['name']}: {value}"
            current_unit["awaiting_name"] = False
            continue
        if current_unit["topics"] and leading_whitespace:
            current_unit["topics"][-1]["subtopics"].append(value)
        else:
            current_unit["topics"].append({"name": value, "subtopics": []})

    if current_unit["topics"] or not units:
        units.append(current_unit)
    topic_number = 1
    for unit in units:
        for topic in unit["topics"]:
            topic["number"] = topic_number
            topic_number += 1
    return units


def build_hierarchical_local_notes(subject, source_text):
    """Build per-topic study records from the supplied syllabus content."""
    units = parse_syllabus_hierarchy(source_text, subject)
    sections = [f"{subject} - Structured Syllabus Notes", "=" * 44, ""]
    flowchart = []
    all_topics = []
    topic_details = []
    for unit in units:
        sections.extend([unit["name"], "-" * len(unit["name"])])
        unit_steps = [unit["name"]]
        for topic in unit["topics"]:
            name = topic["name"]
            subtopics = topic["subtopics"]
            lower_name = name.lower()
            is_process = bool(subtopics) or any(word in lower_name for word in [
                "process", "procedure", "algorithm", "lifecycle", "cycle", "stages", "steps", "architecture", "classification", "evolution", "workflow", "operation"
            ])
            is_math = any(word in lower_name for word in ["math", "equation", "calculus", "algebra", "matrix", "probability", "statistics", "numerical"])
            is_code = any(word in lower_name for word in ["python", "program", "coding", "algorithm", "data structure", "database", "sql", "javascript"])
            is_comparison = " vs " in f" {lower_name} " or "comparison" in lower_name or "difference" in lower_name
            is_theorem = "theorem" in lower_name or "law" in lower_name or "proof" in lower_name
            detail = {
                "number": topic["number"],
                "name": name,
                "unit": unit["name"],
                "subtopics": subtopics,
                "answer_format": "10-mark" if is_process or len(subtopics) > 2 or len(name) > 42 else "5-mark",
                "answer": (
                    f"{name} is explained by its purpose, main components, and relationship to the surrounding topics in {unit['name']}. "
                    + (f"The sequence is: {'; '.join(subtopics)}." if subtopics else "Use the definition and key points below to construct the exam answer.")
                ),
                "definition": f"{name} is the concept identified in the {unit['name']} section of the supplied syllabus.",
                "key_points": subtopics or [f"Meaning and purpose of {name}", f"Main characteristics of {name}"],
                "explanation": (
                    f"Study {name} within {unit['name']}: begin with its definition, connect each key point, and relate it to the example or application given in the course material."
                ),
                "examples": [f"Use a course-specific example that demonstrates {name} and explain why it belongs to this topic."],
                "applications": [],
                "exam_points": [f"State the definition and purpose of {name}.", "Explain the key points in a logical order.", f"Relate the answer to {unit['name']} and avoid unrelated topics."],
            }
            if is_process:
                detail["flowchart"] = [name] + (subtopics or ["Inputs", "Main stages", "Result"])
            if is_math:
                detail["formula"] = "Include the formula from the supplied material and define each symbol."
                detail["mathematical_calculation"] = "Show the known values, substitute them into the relevant formula, and verify the result."
            if is_theorem:
                detail["theorem"] = "State the theorem and include its conditions and proof only when they appear in the supplied material."
            if is_code:
                detail["program"] = "Include a short program or algorithm only when code is part of this topic's source material."
            if is_comparison:
                detail["comparison"] = "Compare the topic's related concepts by definition, characteristics, advantages, and limitations."
            if "system" in lower_name or "structure" in lower_name or "network" in lower_name or "component" in lower_name:
                detail["diagram"] = "Show the topic's components and their relationships using a labeled diagram."
            topic_details.append(detail)
            sections.extend([f"{topic['number']}. {name}", f"{detail['answer_format'].title()} Answer: {detail['answer']}", f"Definition: {detail['definition']}", "Key Points:", *[f"- {item}" for item in detail["key_points"]], f"Explanation: {detail['explanation']}", "Examples:", *[f"- {item}" for item in detail["examples"]], "Exam Important Points:", *[f"- {item}" for item in detail["exam_points"]]])
            for field, label in [("diagram", "Diagram"), ("formula", "Formula"), ("theorem", "Theorem"), ("mathematical_calculation", "Mathematical calculation"), ("program", "Program/code"), ("comparison", "Comparison")]:
                if field in detail:
                    sections.append(f"{label}: {detail[field]}")
            if "flowchart" in detail:
                sections.extend(["Topic Flowchart:", " -> ".join(detail["flowchart"])])
            sections.append("")
            all_topics.append(name)
            unit_steps.append(name)
            unit_steps.extend(subtopics)
        flowchart.append({"topic": unit["name"], "steps": unit_steps})
    sections.extend(["Overall Study Path", "- " + " -> ".join(unit["name"] for unit in units)])
    important_topics = [item["name"] for item in topic_details if item.get("flowchart") or len(item.get("key_points", [])) > 1]
    return "\n".join(sections), flowchart, units, all_topics, topic_details, important_topics


def generate_hierarchical_ai_notes(subject, source_text):
    """Generate source-grounded notes for every detected topic through the AI provider."""
    from backend.ai_client import get_client, get_model

    hierarchy = parse_syllabus_hierarchy(source_text, subject)
    topic_count = sum(len(unit["topics"]) for unit in hierarchy)
    if not topic_count:
        raise ValueError("No syllabus topics were detected")
    structure = json.dumps(hierarchy, ensure_ascii=False)
    prompt = f"""Use ONLY the supplied syllabus paper as the factual source.
Create one note object for every detected topic in this hierarchy, preserving unit and topic order.
Choose exactly one answer_format: 5-mark or 10-mark. Include optional fields only when relevant.
Return JSON only:
{{"title":"{subject} study notes","units":[{{"name":"UNIT-I: ...","topics":[{{
"name":"...","subtopics":[],"answer_format":"5-mark","answer":"actual exam-ready answer grounded in the source",
"definition":"...","explanation":"...","key_points":[],"examples":[],"applications":[],
"exam_points":[],"flowchart":[],"diagram":"","formula":"","theorem":"","mathematical_calculation":"",
"program":"","comparison":"","related_topics":[]}}]}}],"important_topics":[]}}
Rules: Every topic must have an actual answer, definition, explanation, key_points, examples, and exam_points.
For processes, architectures, sequences, lifecycles, classifications, steps, or relationships, flowchart must contain ordered stages.
Leave irrelevant optional fields as empty strings or empty arrays. Do not invent topics, facts, or generic whole-syllabus answers.
Syllabus hierarchy detected by the parser:
{structure}

Uploaded syllabus paper:
{source_text[:30000]}"""
    response = get_client().chat.completions.create(
        model=get_model(),
        messages=[{"role": "system", "content": "You create accurate source-grounded exam notes."}, {"role": "user", "content": prompt}],
        temperature=0.1,
        response_format={"type": "json_object"}
    )
    payload = json.loads(response.choices[0].message.content or "{}")
    units = payload.get("units")
    if not isinstance(units, list) or sum(len(unit.get("topics", [])) for unit in units if isinstance(unit, dict)) != topic_count:
        raise ValueError("AI returned an incomplete topic structure")
    details = []
    flowchart = []
    topic_names = []
    sections = [str(payload.get("title") or f"{subject} - Structured Syllabus Notes"), "=" * 44, ""]
    number = 1
    for unit in units:
        unit_name = str(unit.get("name") or "Unit").strip()
        sections.extend([unit_name, "-" * len(unit_name)])
        unit_steps = [unit_name]
        for item in unit.get("topics", []):
            name = str(item.get("name") or "").strip()
            required = [item.get("answer"), item.get("definition"), item.get("explanation"), item.get("key_points"), item.get("examples"), item.get("exam_points")]
            if not name or not all(required):
                raise ValueError(f"AI returned incomplete notes for topic {name or number}")
            item["number"] = number
            item["unit"] = unit_name
            item["answer_format"] = "10-mark" if item.get("answer_format") == "10-mark" else "5-mark"
            item["subtopics"] = item.get("subtopics") if isinstance(item.get("subtopics"), list) else []
            details.append(item)
            topic_names.append(name)
            sections.extend([f"{number}. {name}", f"{item['answer_format'].title()} Answer: {item['answer']}", f"Definition: {item['definition']}", "Key Points:", *[f"- {value}" for value in item["key_points"]], f"Explanation: {item['explanation']}", "Examples:", *[f"- {value}" for value in item["examples"]], "Exam Important Points:", *[f"- {value}" for value in item["exam_points"]]])
            if item.get("flowchart"):
                sections.append("Topic Flowchart: " + " -> ".join(item["flowchart"]))
            for key, label in [("diagram", "Diagram"), ("formula", "Formula"), ("theorem", "Theorem"), ("mathematical_calculation", "Mathematical calculation"), ("program", "Program/code"), ("comparison", "Comparison"), ("applications", "Applications")]:
                value = item.get(key)
                if value:
                    sections.append(f"{label}: {value if isinstance(value, str) else '; '.join(value)}")
            sections.append("")
            number += 1
            unit_steps.append(name)
            unit_steps.extend(item["subtopics"])
        flowchart.append({"topic": unit_name, "steps": unit_steps})
    sections.append("Overall Study Path\n- " + " -> ".join(unit["topic"] for unit in flowchart))
    important = payload.get("important_topics") if isinstance(payload.get("important_topics"), list) else []
    return "\n".join(sections), flowchart, units, topic_names, details, important


# NOTE: Syllabus note generation is handled by the dedicated summarizer blueprint and the
# syllabus explanation utilities to avoid duplicate implementations between this file and
# backend/summarizer.py.


def generate_comprehensive_syllabus_notes(syllabus_text, title="Syllabus Study Notes"):
    """Parse syllabus into units/topics and generate comprehensive study notes for each."""
    try:
        from backend.ai_client import get_client, get_model
        
        prompt = f"""Parse and structure this syllabus into UNITS and TOPICS. 
For EVERY topic identified, generate comprehensive study notes including:
- Topic name
- 5-mark answer (2-3 sentences, exam-style)
- 10-mark answer (detailed explanation, 5-7 sentences)
- Definition
- Key Points (3-5 bullet points)
- Explanation
- Diagram (ASCII or description, only if applicable)
- Flowchart (text-based, only if applicable)
- Theorems (only if applicable)
- Formulas (only if applicable)
- Programs/Code (only for CS/DSA topics)
- Mathematical Solution (only if applicable)
- Examples (2-3 relevant examples)
- Important Exam Points (5-7 bullet points for exam preparation)

Structure the output as:
UNIT-I
  1. Topic Name
     5 Marks: [...]
     10 Marks: [...]
     Definition: [...]
     Key Points:
     - [...]
     Explanation: [...]
     Examples: [...]
     Important Exam Points:
     - [...]
  2. Next Topic Name
     [...]

UNIT-II
  3. Topic Name
     [...]

Continue for all units and topics. Use ONLY information from the provided syllabus.
If a concept appears in multiple units, cross-reference it.
Return ONLY the structured notes, no additional text.

Syllabus Content:
{syllabus_text}"""
        
        response = get_client().chat.completions.create(
            model=get_model(),
            messages=[{"role": "user", "content": prompt}],
            max_tokens=4000
        )
        comprehensive_notes = (response.choices[0].message.content or "").strip()
        
        if not comprehensive_notes:
            raise ValueError("AI could not generate comprehensive notes.")
        
        # Generate visual study path from units
        units_match = re.findall(r"UNIT-([A-Z0-9]+)\s+\n\s+(\d+\.\s+[^\n]+)", comprehensive_notes)
        unit_list = sorted(set(match[0] for match in units_match))
        flowchart = [{"topic": f"UNIT-{unit}", "steps": [f"UNIT-{unit}"]} for unit in unit_list]
        topics_list = [match[1].replace(f"{match[1].split('.')[0]}.", "").strip() for match in units_match]
        
        return comprehensive_notes, flowchart, title, topics_list
    except Exception as error:
        current_app.logger.error("Comprehensive syllabus generation failed: %s", error)
        return None, [], title, []


@api.route("/notes/syllabus-file", methods=["POST"])
def api_generate_syllabus_file_notes():
    """Extract a syllabus source file and generate comprehensive unit-based study notes."""
    if "user_id" not in session:
        return error_response("Login required", 401)
    if "file" not in request.files or not request.files["file"].filename:
        return error_response("Choose a PDF, DOC, DOCX, or image file")

    file = request.files["file"]
    filename = secure_filename(file.filename or "syllabus")
    extension = os.path.splitext(filename)[1].lower()
    allowed = {".pdf", ".doc", ".docx", ".png", ".jpg", ".jpeg", ".bmp", ".tiff", ".webp"}
    if extension not in allowed:
        return error_response("Unsupported file type. Use PDF, DOC, DOCX, or an image")

    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as temporary:
            file.save(temporary.name)
            temporary_path = temporary.name

        if extension == ".pdf":
            reader = PyPDF2.PdfReader(temporary_path)
            extracted = "\n".join(page.extract_text() or "" for page in reader.pages)
        elif extension in {".doc", ".docx"}:
            if extension == ".doc":
                with open(temporary_path, "rb") as source:
                    raw = source.read().decode("utf-8", errors="ignore")
                extracted = re.sub(r"[^\x20-\x7e\n]+", " ", raw)
            else:
                document = Document(temporary_path)
                paragraphs = [paragraph.text for paragraph in document.paragraphs if paragraph.text.strip()]
                tables = [" | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                          for table in document.tables for row in table.rows]
                extracted = "\n".join(paragraphs + [row for row in tables if row])
        else:
            if not configure_tesseract():
                return error_response(
                    "Image text extraction requires Tesseract OCR with tessdata\\eng.traineddata. Install the English language data or set TESSERACT_CMD to a complete installation.",
                    503
                )
            extracted = pytesseract.image_to_string(Image.open(temporary_path), lang="eng")

        extracted = re.sub(r"[ \t]+", " ", extracted)
        extracted = re.sub(r"\n{2,}", "\n", extracted).strip()
        if not extracted:
            return error_response("No readable text found in the uploaded file")

        extracted = clean_syllabus_source(extracted)
        subject = os.path.splitext(filename)[0] or "Uploaded syllabus"
        try:
            notes, flowchart, hierarchy, topics, topic_details, important_topics = generate_hierarchical_ai_notes(subject, extracted)
        except Exception as ai_error:
            current_app.logger.warning("Source-grounded file AI generation unavailable: %s", ai_error)
            notes, flowchart, hierarchy, topics, topic_details, important_topics = build_hierarchical_local_notes(subject, extracted)
        
        content = f"Syllabus Study Notes: {subject}\n\n{notes}"
        note = Notes(
            user_id=session["user_id"], title=subject, topic=subject,
            prompt="Comprehensive syllabus file notes", original_text=extracted,
            generated_notes=content, notes_content=content,
            language=request.form.get("language", "en")
        )
        db.session.add(note)
        db.session.commit()
        return success_response({
            "id": note.id, "title": subject, "notes": notes,
            "topics": topics, "flowchart": flowchart,
            "units": hierarchy,
            "topic_details": topic_details,
            "important_topics": important_topics,
            "created_at": str(note.created_at)
        }, "Comprehensive syllabus notes generated from file")
    except Exception as error:
        db.session.rollback()
        return error_response(str(error), 500)
    finally:
        if temporary_path and os.path.exists(temporary_path):
            os.remove(temporary_path)


@api.route("/syllabus/explain-file", methods=["POST"])
def api_explain_syllabus_file():
    """Extract an uploaded syllabus source and explain its contents."""
    if "user_id" not in session:
        return error_response("Login required", 401)
    if "file" not in request.files or not request.files["file"].filename:
        return error_response("Choose a PDF, DOC, DOCX, or image file")

    file = request.files["file"]
    filename = secure_filename(file.filename or "syllabus")
    extension = os.path.splitext(filename)[1].lower()
    allowed = {".pdf", ".doc", ".docx", ".png", ".jpg", ".jpeg", ".bmp", ".tiff", ".webp"}
    if extension not in allowed:
        return error_response("Unsupported file type. Use PDF, DOC, DOCX, or an image")

    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as temporary:
            file.save(temporary.name)
            temporary_path = temporary.name

        if extension == ".pdf":
            reader = PyPDF2.PdfReader(temporary_path)
            extracted = "\n".join(page.extract_text() or "" for page in reader.pages)
        elif extension == ".docx":
            document = Document(temporary_path)
            extracted = "\n".join(paragraph.text for paragraph in document.paragraphs if paragraph.text.strip())
        elif extension == ".doc":
            with open(temporary_path, "rb") as source:
                extracted = source.read().decode("utf-8", errors="ignore")
            extracted = re.sub(r"[^\x20-\x7e\n]+", " ", extracted)
        else:
            if not configure_tesseract():
                return error_response("Image text extraction requires Tesseract OCR.", 503)
            extracted = pytesseract.image_to_string(Image.open(temporary_path), lang="eng")

        extracted = re.sub(r"[ \t]+", " ", extracted)
        extracted = re.sub(r"\n{2,}", "\n", extracted).strip()
        if not extracted:
            return error_response("No readable text found in the uploaded file")

        language = request.form.get("language", "en").strip() or "en"
        explanation = generate_explanation(extracted[:30000], language)
        return success_response({
            "title": os.path.splitext(filename)[0] or "Uploaded syllabus",
            "explanation": explanation,
            "language": language
        }, "Explanation generated from file")
    except Exception as error:
        return error_response(str(error), 500)
    finally:
        if temporary_path and os.path.exists(temporary_path):
            os.remove(temporary_path)


@api.route("/syllabus/explanation/export", methods=["POST"])
def export_syllabus_explanation():
    """Export the currently edited syllabus explanation in the requested format."""
    if "user_id" not in session:
        return error_response("Login required", 401)

    data = request.get_json(silent=True) or {}
    explanation = str(data.get("explanation", "")).strip()
    export_format = str(data.get("format", "txt")).lower().strip()
    if not explanation:
        return error_response("Generate an explanation before downloading")
    if export_format not in {"txt", "pdf", "docx", "json"}:
        return error_response("Unsupported download format")

    if export_format == "json":
        response = jsonify({"success": True, "explanation": explanation, "language": data.get("language", "en")})
        response.headers["Content-Disposition"] = "attachment; filename=syllabus-explanation.json"
        return response

    output = io.BytesIO()
    if export_format == "txt":
        output.write(explanation.encode("utf-8"))
        mimetype = "text/plain; charset=utf-8"
    elif export_format == "pdf":
        from reportlab.lib.pagesizes import letter
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.platypus import SimpleDocTemplate, Paragraph
        from xml.sax.saxutils import escape
        document = SimpleDocTemplate(output, pagesize=letter)
        document.build([Paragraph(escape(line), getSampleStyleSheet()["BodyText"]) for line in explanation.splitlines() if line.strip()])
        mimetype = "application/pdf"
    else:
        from docx import Document
        document = Document()
        for line in explanation.splitlines():
            document.add_paragraph(line)
        document.save(output)
        mimetype = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

    output.seek(0)
    return send_file(output, as_attachment=True, download_name=f"syllabus-explanation.{export_format}", mimetype=mimetype)


# -----------------------------------------------------
# GET ALL NOTES
# -----------------------------------------------------

@api.route("/notes", methods=["GET"])
def get_notes():

    notes = Notes.query.order_by(
        Notes.created_at.desc()
    ).all()

    return success_response([

        {
            "id": note.id,
            "title": note.title,
            "preview": (
                note.generated_notes[:200] + "..."
                if len(note.generated_notes) > 200
                else note.generated_notes
            ),
            "created_at": str(note.created_at)
        }

        for note in notes

    ])


# -----------------------------------------------------
# GET SINGLE NOTE
# -----------------------------------------------------

@api.route("/notes/<int:note_id>", methods=["GET"])
def get_note(note_id):

    note = Notes.query.get(note_id)

    if not note:

        return error_response(
            "Note not found",
            404
        )

    return success_response({

        "id": note.id,

        "title": note.title,

        "original_text": note.original_text,

        "generated_notes": note.generated_notes,

        "created_at": str(note.created_at)

    })


# -----------------------------------------------------
# UPDATE NOTE
# -----------------------------------------------------

@api.route("/notes/<int:note_id>", methods=["PUT"])
def update_note(note_id):

    note = Notes.query.get(note_id)

    if not note:

        return error_response(
            "Note not found",
            404
        )

    data = request.get_json(silent=True)

    if not data:

        return error_response(
            "Invalid request body"
        )

    if "title" in data:

        note.title = data["title"]

    if "generated_notes" in data:

        note.generated_notes = data["generated_notes"]

    try:

        db.session.commit()

        return success_response(

            {
                "id": note.id,
                "title": note.title,
                "generated_notes": note.generated_notes
            },

            "Note updated successfully"

        )

    except Exception as e:

        db.session.rollback()

        return error_response(str(e), 500)


# -----------------------------------------------------
# DELETE NOTE
# -----------------------------------------------------

@api.route("/notes/<int:note_id>", methods=["DELETE"])
def delete_note(note_id):

    note = Notes.query.get(note_id)

    if not note:

        return error_response(
            "Note not found",
            404
        )

    db.session.delete(note)

    db.session.commit()

    return success_response(
        message="Note deleted successfully"
    )


# -----------------------------------------------------
# DELETE ALL NOTES
# -----------------------------------------------------

@api.route("/notes", methods=["DELETE"])
def delete_all_notes():

    Notes.query.delete()

    db.session.commit()

    return success_response(
        message="All notes deleted successfully"
    )


# -----------------------------------------------------
# NOTES STATISTICS
# -----------------------------------------------------

@api.route("/notes/statistics", methods=["GET"])
def notes_statistics():

    total_notes = Notes.query.count()

    notes = Notes.query.all()

    total_characters = sum(

        len(note.generated_notes or "")

        for note in notes

    )

    total_words = sum(

        len((note.generated_notes or "").split())

        for note in notes

    )

    return success_response({

        "total_notes": total_notes,

        "total_characters": total_characters,

        "total_words": total_words

    })


# =====================================================
# END OF PART 4
# =====================================================