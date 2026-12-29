# =====================================================
# EduSummerizer AI Chatbot
# backend/chatbot.py
# Part 1 - Imports & Initialization
# =====================================================

import logging
import os
import re

from flask import (
    Blueprint,
    request,
    jsonify,
    session
)

from backend.local_ai import answer_question
from backend.translate import translate_text

from database.models import (
    db,
    ChatHistory
)

logger = logging.getLogger(__name__)

# =====================================================
# Blueprint
# =====================================================

chatbot = Blueprint(
    "chatbot",
    __name__
)

# Local AI model identifier
MODEL_NAME = "local-ai"
SENSITIVE_QUESTION_RE = re.compile(
    r"password|passcode|otp|one[- ]time|token|secret|private|personal details?|"
    r"authentication|credentials?|login details?",
    re.IGNORECASE
)


def project_answer(question, role=None):
    """Answer common product questions without exposing account data."""
    normalized = question.lower()
    if any(term in normalized for term in ["my notes", "notes", "note generation", "generate notes"]):
        return "To create notes, open Notes Generator from the student sidebar. You can paste a question, lesson, passage, syllabus, formula, or code, or upload a PDF, DOCX, PPTX, TXT, PNG, JPG, BMP, TIFF, or WEBP file. Choose 1 to 50 marks and select Generate Notes. The material is split into units and individual topics; every topic receives a mark-appropriate answer, key points, a topic-based diagram, and a flowchart. Use Build Study Pack for a syllabus quiz and performance tracking. Open My Notes to review or download saved notes."
    if any(term in normalized for term in ["how does this work", "how it works", "how to use", "how can i use", "what is edusummerizer", "what can edusummerizer"]):
        return "EduSummerizer helps you learn from text, PDFs, DOCX files, PPT files, images, videos, websites, and YouTube links. From your current dashboard, choose a tool, provide learning material, select an output language, generate the result, and review or download it. The platform includes summaries, topic-wise notes, quizzes, flashcards, syllabus explanations, roadmaps, progress tracking, and AI Assistant help."
    if any(term in normalized for term in ["summarizer", "summerizer"]) and any(term in normalized for term in ["open", "use", "go", "find"]):
        return "From your current dashboard, select AI Summarizer in the sidebar. Paste text or upload supported learning material, choose the output language, and select Generate Summary. Your saved result is available in My Summaries."
    if any(term in normalized for term in ["how to open", "next page", "another page", "go to page", "open page", "navigate"]):
        pages = {
            "student": "AI Summarizer, My Summaries, Notes Generator, My Notes, My Profile, Syllabus Explanation, Performance, Quiz, or Settings",
            "faculty": "Students, Attendance, Student Activity, Login Credentials, Syllabus, Materials / Uploads, or Settings",
            "admin": "Students, Faculty, Learning Materials, Summaries, Quizzes, Performance, Reports, System Activity, or Settings",
        }
        available_pages = pages.get(role, "the pages available in your current dashboard")
        return f"Use the sidebar on your current dashboard to open another page. You can choose {available_pages}. I will not open or switch to another user's dashboard."
    if any(term in normalized for term in ["summarizer", "summarize", "summary"]):
        return "Use AI Summarizer from the dashboard to summarize pasted text or supported study files. Select an output language before generating the summary."
    if "syllabus" in normalized or "study guide" in normalized:
        return "Syllabus Explanation creates a focused study guide from one topic or uploaded source material, including key ideas, examples, applications, and revision points."
    if "quiz" in normalized:
        return "Quiz lets students practice with questions generated from their learning material and review their performance."
    if "performance" in normalized or "progress" in normalized:
        return "Performance shows learning progress and available student activity statistics. Faculty can review permitted student activity from the faculty dashboard."
    if any(term in normalized for term in ["faculty dashboard", "faculty page", "teacher"]):
        return "Faculty Dashboard provides student lists, attendance, activity, syllabus management, and material uploads."
    if any(term in normalized for term in ["student dashboard", "student page", "navigate"]):
        return "The Student Dashboard links to AI Summarizer, saved summaries, Notes Generator, My Notes, profile, Syllabus Explanation, Performance, Quiz, Settings, and the floating AI Assistant."
    if "feature" in normalized or "what can" in normalized or "what does" in normalized:
        return "EduSummerizer supports AI summaries, structured syllabus explanations, notes, quizzes, performance tracking, file uploads, multilingual output, and an AI Assistant."
    return ""


def build_tutor_payload(question, answer):
    """Separate visible learning steps from the existing generated answer."""
    normalized = re.sub(r"[^a-z0-9 ]", "", question.lower())
    normalized = normalized.replace("powebi", "power bi").replace("powerbi", "power bi")
    normalized = normalized.replace("matplotlb", "matplotlib").replace("matplot lib", "matplotlib")
    topic_steps = {
        "math": ["Identify the values and operation.", "Apply BODMAS/PEMDAS in order.", "Write each intermediate result.", "Check the final result."],
        "python": ["Identify the input and required output.", "Choose the Python concept needed.", "Write and test the smallest solution.", "Check the result and explain the important lines."],
        "numpy": ["Understand that NumPy provides fast numerical arrays.", "Learn how to import NumPy as `np`.", "Create and inspect one-dimensional and two-dimensional arrays.", "Practice vectorized calculations and common array operations.", "Use NumPy with data-analysis and scientific Python code."],
        "pandas": ["Understand that Pandas works with tabular data.", "Learn how to import Pandas and create a DataFrame.", "Load or enter rows and columns.", "Filter, transform, and summarize the data.", "Practice with a small dataset."],
        "machine learning": ["Understand how machine learning learns patterns from data.", "Learn the difference between features and targets.", "Study supervised, unsupervised, and reinforcement learning.", "Train a model and evaluate its predictions.", "Practice with a small dataset and improve the model."],
        "science": ["Identify the scientific concept being asked about.", "Learn its definition and the process involved.", "Understand the causes, effects, or key parts.", "Connect the concept to an everyday example.", "Review the idea using a simple question."],
        "matplotlib": ["Understand what Matplotlib is.", "Learn how to import Matplotlib.", "Learn how to create basic plots.", "Learn labels, titles, legends, and chart types.", "Practice creating charts with Python."],
        "html": ["Identify the page structure needed.", "Choose suitable semantic elements.", "Add content such as headings, links, and lists.", "Open the page in a browser and check it."],
        "css": ["Identify the element to style.", "Write a selector for it.", "Add layout, spacing, color, and typography rules.", "Preview the result on different screen sizes."],
        "javascript": ["Identify the required behavior or calculation.", "Choose variables, functions, or events.", "Write and run a small testable block.", "Inspect the result and handle edge cases."],
        "excel": ["Identify the cells or data range.", "Choose the correct formula or function.", "Enter the formula beginning with `=`.", "Test and format the result."],
        "power bi": ["Identify the data source and business question.", "Clean data with Power Query.", "Create relationships and a data model.", "Use DAX measures and suitable visuals."],
        "sql": ["Identify the tables, columns, and result.", "Choose SELECT, filtering, grouping, or joins.", "Run the query on a small sample.", "Check the result and improve it if needed."]
    }
    if re.search(r"\d\s*[+\-*/]\s*\d", question) or re.search(r"\(?[a-z]\s*[+\-]\s*[a-z]\)?\s*\^?2\b", question, re.IGNORECASE) or any(token in normalized for token in ["math", "maths", "mathematics", "equation", "calculate", "solve"]):
        topic = "math"
    elif "power bi" in normalized:
        topic = "power bi"
    elif "excel" in normalized or "spreadsheet" in normalized:
        topic = "excel"
    elif "sql" in normalized or "query" in normalized:
        topic = "sql"
    elif "javascript" in normalized or " js " in f" {normalized} ":
        topic = "javascript"
    elif "html" in normalized:
        topic = "html"
    elif "css" in normalized:
        topic = "css"
    elif "matplotlib" in normalized:
        topic = "matplotlib"
    elif "pandas" in normalized:
        topic = "pandas"
    elif "machine learning" in normalized or "ml" in f" {normalized} ":
        topic = "machine learning"
    elif "numpy" in normalized:
        topic = "numpy"
    elif any(term in normalized for term in ["science", "photosynthesis", "gravity", "atom", "cell", "chemical", "physics", "biology"]):
        topic = "science"
    elif "python" in normalized or "program" in normalized or "code" in normalized:
        topic = "python"
    else:
        topic = "general"
    roadmap = topic_steps.get(topic, ["Identify the key concept.", "Break it into main parts.", "Apply it to an example.", "Review the result."])
    answer_text = answer.strip()
    answer_match = re.search(r"(?:^|\n)Answer(?:\s*/\s*Code)?:?\s*\n?", answer_text, re.IGNORECASE)
    if answer_match:
        answer_text = answer_text[answer_match.end():].strip()
    trailing_steps = re.search(r"(?:^|\n)(?:How to solve|How to learn|Explanation|Steps):?\s*\n?", answer_text, re.IGNORECASE)
    if trailing_steps:
        answer_text = answer_text[:trailing_steps.start()].strip()
    return {"roadmap": "\n".join(f"{index}. {step}" for index, step in enumerate(roadmap, start=1)), "answer": answer_text or answer.strip()}


def provider_answer(question, language="en"):
    """Answer open-ended questions with the configured general-purpose model."""
    try:
        from backend.ai_client import get_client, get_model

        language_instruction = "Answer in English."
        if language and language != "en":
            language_instruction = f"Answer in the language represented by the code '{language}'."

        response = get_client().chat.completions.create(
            model=get_model(),
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are EduSummerizer AI Assistant, a helpful general-purpose assistant. "
                        "Answer the user's actual question directly, whether it is educational, technical, "
                        "practical, creative, or conversational. Do not force every answer into a study roadmap. "
                        "Be concise but complete, state uncertainty when needed, and ask a clarifying question "
                        "when the request is genuinely ambiguous. Do not claim to have performed actions you did not perform. "
                        f"{language_instruction}"
                    )
                },
                {"role": "user", "content": question}
            ],
            max_tokens=700,
            temperature=0.3
        )
        return (response.choices[0].message.content or "").strip()
    except Exception as exc:
        logger.warning("General AI answer unavailable: %s", str(exc))
        return ""


def is_generic_local_answer(answer):
    normalized = (answer or "").lower()
    return (
        "can be understood by breaking it into its main meaning" in normalized
        or "here is a simple study answer" in normalized
        or "cannot answer this question in full detail" in normalized
    )

# =====================================================
# AI Chat Function
# =====================================================

def chatbot_service(prompt, language="en"):

    if not prompt:
        return False, "Please enter your question."

    if SENSITIVE_QUESTION_RE.search(prompt):
        refusal = "This request is blocked because it asks for private account or personal information. I cannot reveal, search, or access personal details. Use the secure account settings or support flow."
        return True, translate_text(refusal, language) if language != "en" else refusal

    try:
        answer = project_answer(prompt, session.get("role")) or answer_question(prompt)
        if is_generic_local_answer(answer):
            answer = provider_answer(prompt, language) or answer
        if language != "en":
            answer = translate_text(answer, language)
        return True, answer.strip()

    except Exception as e:
        logger.error("Unexpected AI Tutor error: %s", str(e), exc_info=True)
        return False, "AI Tutor is temporarily unavailable. Please try again later."

# =====================================================
# Save Chat History
# =====================================================

def save_chat(user_id, question, answer):

    try:
        chat = ChatHistory()
        chat.user_id = user_id
        chat.message = question
        chat.response = answer

        db.session.add(chat)
        db.session.commit()

        return True

    except Exception:

        db.session.rollback()
        logger.exception("Failed to save AI Tutor chat history for user %s", user_id)

        return False

# =====================================================
# Helper
# =====================================================

def get_user_id():

    return session.get("user_id")

# =====================================================
# END OF PART 1
# =====================================================
# =====================================================
# CHAT API
# =====================================================

@chatbot.route("/api/chat", methods=["GET", "POST"])
@chatbot.route("/api/chat/", methods=["GET"])
def chat():

    if request.method != "POST":
        return jsonify({
            "success": False,
            "message": "Chat endpoint only accepts POST requests. Use POST /api/chat."
        }), 405

    user_id = get_user_id()

    data = request.get_json()

    if not data:

        return jsonify({
            "success": False,
            "message": "Invalid request"
        }), 400

    question = data.get("message", "").strip()
    language = str(data.get("language", "en")).strip().lower() or "en"

    if question == "":

        return jsonify({
            "success": False,
            "message": "Question cannot be empty"
        }), 400

    success, answer = chatbot_service(question, language)
    tutor_payload = build_tutor_payload(question, answer)

    history_saved = None
    if success and user_id:
        history_saved = save_chat(
            user_id=user_id,
            question=question,
            answer=answer
        )

    if success:
        return jsonify({
            "success": True,
            "question": question,
            "roadmap": tutor_payload["roadmap"],
            "answer": tutor_payload["answer"],
            "history_saved": history_saved
        })

    return jsonify({
        "success": False,
        "message": answer
    }), 503


# =====================================================
# CHAT HISTORY
# =====================================================

@chatbot.route("/api/chat/history", methods=["GET"])
def chat_history():

    user_id = get_user_id()

    if not user_id:

        return jsonify({
            "success": False,
            "message": "Login required"
        }), 401

    history = ChatHistory.query.filter_by(
        user_id=user_id
    ).order_by(
        ChatHistory.created_at.desc()
    ).all()

    data = []

    for chat in history:

        data.append({

            "id": chat.id,

            "question": chat.message,

            **build_tutor_payload(chat.message, chat.response),

            "created_at": (
                chat.created_at.strftime("%d-%m-%Y %H:%M")
                if chat.created_at else ""
            )

        })

    return jsonify({

        "success": True,

        "history": data

    })


# =====================================================
# GET SINGLE CHAT
# =====================================================

@chatbot.route("/api/chat/<int:chat_id>", methods=["GET"])
def get_chat(chat_id):

    user_id = get_user_id()

    if not user_id:

        return jsonify({
            "success": False,
            "message": "Login required"
        }), 401

    chat = ChatHistory.query.filter_by(
        id=chat_id,
        user_id=user_id
    ).first()

    if chat is None:

        return jsonify({
            "success": False,
            "message": "Chat not found"
        }), 404

    return jsonify({

        "success": True,

        "chat": {

            "id": chat.id,

            "question": chat.message,

            **build_tutor_payload(chat.message, chat.response),

            "created_at": (
                chat.created_at.strftime("%d-%m-%Y %H:%M")
                if chat.created_at else ""
            )

        }

    })


# =====================================================
# END OF PART 2
# =====================================================
# =====================================================
# DELETE SINGLE CHAT
# =====================================================

@chatbot.route("/api/chat/<int:chat_id>", methods=["DELETE"])
def delete_chat(chat_id):

    user_id = get_user_id()

    if not user_id:
        return jsonify({
            "success": False,
            "message": "Login required"
        }), 401

    chat = ChatHistory.query.filter_by(
        id=chat_id,
        user_id=user_id
    ).first()

    if chat is None:
        return jsonify({
            "success": False,
            "message": "Chat not found"
        }), 404

    try:

        db.session.delete(chat)
        db.session.commit()

        return jsonify({
            "success": True,
            "message": "Chat deleted successfully"
        })

    except Exception as e:

        db.session.rollback()

        return jsonify({
            "success": False,
            "message": str(e)
        }), 500


# =====================================================
# CLEAR CHAT HISTORY
# =====================================================

@chatbot.route("/api/chat/clear", methods=["DELETE"])
def clear_chat_history():

    user_id = get_user_id()

    if not user_id:
        return jsonify({
            "success": False,
            "message": "Login required"
        }), 401

    try:

        ChatHistory.query.filter_by(
            user_id=user_id
        ).delete()

        db.session.commit()

        return jsonify({
            "success": True,
            "message": "Chat history cleared successfully"
        })

    except Exception as e:

        db.session.rollback()

        return jsonify({
            "success": False,
            "message": str(e)
        }), 500


# =====================================================
# CHAT STATISTICS
# =====================================================

@chatbot.route("/api/chat/statistics", methods=["GET"])
def chat_statistics():

    user_id = get_user_id()

    if not user_id:
        return jsonify({
            "success": False,
            "message": "Login required"
        }), 401

    total_chats = ChatHistory.query.filter_by(
        user_id=user_id
    ).count()

    latest = ChatHistory.query.filter_by(
        user_id=user_id
    ).order_by(
        ChatHistory.created_at.desc()
    ).first()

    return jsonify({
        "success": True,
        "statistics": {
            "total_chats": total_chats,
            "latest_chat": (
                latest.created_at.strftime("%d-%m-%Y %H:%M")
                if latest and latest.created_at
                else None
            )
        }
    })


# =====================================================
# RECENT CHATS
# =====================================================

@chatbot.route("/api/chat/recent", methods=["GET"])
def recent_chats():

    user_id = get_user_id()

    if not user_id:
        return jsonify({
            "success": False,
            "message": "Login required"
        }), 401

    chats = ChatHistory.query.filter_by(
        user_id=user_id
    ).order_by(
        ChatHistory.created_at.desc()
    ).limit(10).all()

    result = []

    for chat in chats:

        result.append({
            "id": chat.id,
            "question": chat.message,
            "answer": (
                chat.response[:200] + "..."
                if chat.response and len(chat.response) > 200
                else chat.response
            ),
            "created_at": (
                chat.created_at.strftime("%d-%m-%Y %H:%M")
                if chat.created_at else ""
            )
        })

    return jsonify({
        "success": True,
        "recent_chats": result
    })


# =====================================================
# END OF PART 3
# =====================================================
# =====================================================
# SEARCH CHAT HISTORY
# =====================================================

@chatbot.route("/api/chat/search", methods=["GET"])
def search_chat():

    user_id = get_user_id()

    if not user_id:
        return jsonify({
            "success": False,
            "message": "Login required"
        }), 401

    keyword = request.args.get("q", "").strip()

    if keyword == "":
        return jsonify({
            "success": False,
            "message": "Search keyword required"
        }), 400

    chats = ChatHistory.query.filter(
        ChatHistory.user_id == user_id,
        ChatHistory.message.ilike(f"%{keyword}%")
    ).order_by(
        ChatHistory.created_at.desc()
    ).all()

    results = []

    for chat in chats:
        results.append({
            "id": chat.id,
            "question": chat.message,
            "answer": chat.response,
            "created_at": (
                chat.created_at.strftime("%d-%m-%Y %H:%M")
                if chat.created_at else ""
            )
        })

    return jsonify({
        "success": True,
        "count": len(results),
        "results": results
    })


# =====================================================
# CHATBOT HEALTH
# =====================================================

@chatbot.route("/api/chat/health", methods=["GET"])
def chatbot_health():

    return jsonify({
        "success": True,
        "service": "EduSummerizer Chatbot",
        "status": "Running",
        "model": MODEL_NAME,
        "ai_available": True
    })


# =====================================================
# MODEL INFORMATION
# =====================================================

@chatbot.route("/api/chat/model", methods=["GET"])
def model_information():

    return jsonify({
        "success": True,
        "model": MODEL_NAME,
        "provider": "local",
        "features": [
            "AI Chat",
            "Conversation History",
            "Search History",
            "Recent Chats",
            "Statistics"
        ]
    })


# =====================================================
# DELETE ALL CHATS (ADMIN)
# =====================================================

@chatbot.route("/api/chat/delete-all", methods=["DELETE"])
def delete_all_chats():

    user_id = get_user_id()

    if not user_id:
        return jsonify({
            "success": False,
            "message": "Login required"
        }), 401

    try:

        ChatHistory.query.filter_by(
            user_id=user_id
        ).delete()

        db.session.commit()

        return jsonify({
            "success": True,
            "message": "All chats deleted successfully"
        })

    except Exception as e:

        db.session.rollback()

        return jsonify({
            "success": False,
            "message": str(e)
        }), 500


# =====================================================
# DEFAULT ROUTE
# =====================================================

@chatbot.route("/health", methods=["GET"])
def chatbot_home():

    return jsonify({
        "success": True,
        "message": "EduSummerizer Chatbot API",
        "version": "1.0"
    })


# =====================================================
# END OF backend/chatbot.py
# =====================================================