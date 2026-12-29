# =====================================================
# EduSummerizer Student Dashboard Routes
# backend/student_routes.py
# Part 1 - Imports, Blueprint, Profile & Dashboard
# =====================================================

import os
import re

from flask import (
    Blueprint,
    jsonify,
    request,
    send_file,
    session,
    url_for
)

from database.models import (
    db,
    User,
    UploadedFile,
    Summary,
    Notes,
    Performance,
    Attendance,
    QuizResult,
    StudentActivity
)
from database.models import FacultyUpload, FacultyProfile, StudentProfile

# =====================================================
# Blueprint
# =====================================================

student = Blueprint(
    "student",
    __name__
)

# =====================================================
# Helper
# =====================================================

def get_student_id():
    return session.get("user_id")


def login_required():

    student_id = get_student_id()

    if not student_id:
        return None

    return student_id


# =====================================================
# STUDENT PROFILE
# =====================================================

@student.route(
    "/api/student/profile",
    methods=["GET"]
)
def profile():

    student_id = login_required()

    if not student_id:
        return jsonify({
            "success": False,
            "message": "Login required"
        }), 401

    user = User.query.get(student_id)

    if user is None:

        return jsonify({
            "success": False,
            "message": "Student not found"
        }), 404

    profile = None
    try:
        from database.models import StudentProfile
        profile = StudentProfile.query.filter_by(user_id=student_id).first()
    except Exception:
        profile = None

    return jsonify({

        "success": True,

        "profile": {

            "id": user.id,
            "name": user.name,
            "email": user.email,
            "mobile": user.mobile or "",
            "role": user.role,
            "college": profile.college if profile else "",
            "department": profile.department if profile else "",
            "year": profile.year if profile else "",
            "degree": profile.degree if profile else "",
            "roll_number": profile.roll_number if profile else "",
            "created_at": (
                user.created_at.strftime("%d-%m-%Y %H:%M")
                if user.created_at else ""
            )

        }

    })


# =====================================================
# STUDENT DASHBOARD
# =====================================================

@student.route(
    "/api/student/dashboard",
    methods=["GET"]
)
def dashboard():

    student_id = login_required()

    if not student_id:
        return jsonify({
            "success": False,
            "message": "Login required"
        }), 401

    total_files = UploadedFile.query.filter_by(
        user_id=student_id
    ).count()

    total_summaries = Summary.query.filter_by(
        user_id=student_id
    ).count()

    total_notes = Notes.query.filter_by(
        user_id=student_id
    ).count()

    performance = Performance.query.filter_by(
        student_id=student_id
    ).first()

    attendance_present = Attendance.query.filter_by(
        student_id=student_id,
        status="present"
    ).count()
    attendance_total = Attendance.query.filter_by(student_id=student_id).count()
    quiz_results = QuizResult.query.filter_by(student_id=student_id).order_by(
        QuizResult.attempted_at.desc()
    ).all()
    quiz_average = round(sum(item.score for item in quiz_results) / len(quiz_results), 2) if quiz_results else 0
    profile = StudentProfile.query.filter_by(user_id=student_id).first()
    college = (profile.college or "").strip() if profile else ""
    shared_materials = FacultyUpload.query.filter_by(college=college).count() if college else 0

    progress = 0
    score = 0
    completed_tasks = 0

    if performance:

        progress = performance.learning_progress
        score = performance.quiz_score
        completed_tasks = performance.completed_tasks

    return jsonify({

        "success": True,

        "statistics": {

            "files": total_files,

            "summaries": total_summaries,

            "notes": total_notes,

            "progress": progress,

            "score": score,

            "completed_tasks": completed_tasks,
            "attendance_present": attendance_present,
            "attendance_total": attendance_total,
            "attendance_rate": round((attendance_present / attendance_total) * 100, 2) if attendance_total else 0,
            "quiz_average": quiz_average,
            "latest_quiz_score": quiz_results[0].score if quiz_results else 0,
            "quizzes_taken": len(quiz_results),
            "shared_materials": shared_materials

        }

    })


@student.route("/api/student/materials", methods=["GET"])
def shared_materials():
    student_id = login_required()
    if not student_id:
        return jsonify({"success": False, "message": "Login required"}), 401

    profile = StudentProfile.query.filter_by(user_id=student_id).first()
    college = (profile.college or "").strip() if profile else ""
    records = FacultyUpload.query.filter_by(college=college).order_by(
        FacultyUpload.created_at.desc()
    ).all() if college else []
    return jsonify({
        "success": True,
        "college": college,
        "materials": [
            {
                **record.to_dict(),
                "view_url": url_for("student.material_file", item_id=record.id),
                "download_url": url_for("student.material_file", item_id=record.id, download="1")
            }
            for record in records
        ]
    })


@student.route("/api/student/materials/<int:item_id>/file", methods=["GET"])
def material_file(item_id):
    student_id = login_required()
    if not student_id:
        return jsonify({"success": False, "message": "Login required"}), 401

    profile = StudentProfile.query.filter_by(user_id=student_id).first()
    college = (profile.college or "").strip() if profile else ""
    record = FacultyUpload.query.filter_by(id=item_id, college=college).first()
    if not record:
        return jsonify({"success": False, "message": "Material not found"}), 404
    if not record.file_path or not os.path.isfile(record.file_path):
        return jsonify({"success": False, "message": "Material file is unavailable"}), 404

    return send_file(
        record.file_path,
        as_attachment=request.args.get("download") == "1",
        download_name=record.filename
    )


# =====================================================
# QUICK STATS
# =====================================================

@student.route(
    "/api/student/stats",
    methods=["GET"]
)
def stats():

    student_id = login_required()

    if not student_id:
        return jsonify({
            "success": False,
            "message": "Login required"
        }), 401

    total_uploads = UploadedFile.query.filter_by(
        user_id=student_id
    ).count()

    total_notes = Notes.query.filter_by(
        user_id=student_id
    ).count()

    total_summaries = Summary.query.filter_by(
        user_id=student_id
    ).count()

    return jsonify({

        "success": True,

        "stats": {

            "uploads": total_uploads,

            "notes": total_notes,

            "summaries": total_summaries

        }

    })


# =====================================================
# END OF PART 1
# =====================================================
# =====================================================
# UPLOAD HISTORY
# =====================================================

@student.route(
    "/api/student/uploads",
    methods=["GET"]
)
def uploads():

    student_id = login_required()

    if not student_id:
        return jsonify({
            "success": False,
            "message": "Login required"
        }), 401

    uploads = UploadedFile.query.filter_by(
        user_id=student_id
    ).order_by(
        UploadedFile.uploaded_at.desc()
    ).all()

    data = []

    for file in uploads:

        data.append({

            "id": file.id,

            "filename": file.filename,

            "file_type": file.file_type,

            "file_size": file.file_size,

            "uploaded_at": (
                file.uploaded_at.strftime("%d-%m-%Y %H:%M")
                if file.uploaded_at else ""
            )

        })

    return jsonify({

        "success": True,

        "uploads": data

    })


# =====================================================
# SINGLE UPLOAD DETAILS
# =====================================================

@student.route(
    "/api/student/uploads/<int:file_id>",
    methods=["GET"]
)
def upload_details(file_id):

    student_id = login_required()

    if not student_id:
        return jsonify({
            "success": False,
            "message": "Login required"
        }), 401

    file = UploadedFile.query.filter_by(
        id=file_id,
        user_id=student_id
    ).first()

    if file is None:

        return jsonify({

            "success": False,

            "message": "File not found"

        }), 404

    return jsonify({

        "success": True,

        "file": {

            "id": file.id,

            "filename": file.filename,

            "path": file.file_path,

            "type": file.file_type,

            "size": file.file_size,

            "uploaded_at": (
                file.uploaded_at.strftime("%d-%m-%Y %H:%M")
                if file.uploaded_at else ""
            )

        }

    })


# =====================================================
# SUMMARY HISTORY
# =====================================================

@student.route(
    "/api/student/summaries",
    methods=["GET"]
)
def summaries():

    student_id = login_required()

    if not student_id:
        return jsonify({
            "success": False,
            "message": "Login required"
        }), 401

    summaries = Summary.query.filter_by(
        user_id=student_id
    ).order_by(
        Summary.created_at.desc()
    ).all()

    data = []

    for item in summaries:

        data.append({

            "id": item.id,

            "title": item.title,

            "language": item.language,

            "summary": item.summarized_text,

            "created_at": (
                item.created_at.strftime("%d-%m-%Y %H:%M")
                if item.created_at else ""
            )

        })

    return jsonify({

        "success": True,

        "summaries": data

    })


# =====================================================
# SINGLE SUMMARY
# =====================================================

@student.route(
    "/api/student/summaries/<int:summary_id>",
    methods=["GET"]
)
def summary_details(summary_id):

    student_id = login_required()

    if not student_id:
        return jsonify({
            "success": False,
            "message": "Login required"
        }), 401

    summary = Summary.query.filter_by(
        id=summary_id,
        user_id=student_id
    ).first()

    if summary is None:

        return jsonify({

            "success": False,

            "message": "Summary not found"

        }), 404

    return jsonify({

        "success": True,

        "summary": {

            "id": summary.id,

            "title": summary.title,

            "language": summary.language,

            "original_text": summary.original_text,

            "summarized_text": summary.summarized_text,

            "created_at": (
                summary.created_at.strftime("%d-%m-%Y %H:%M")
                if summary.created_at else ""
            )

        }

    })


# =====================================================
# RECENT ACTIVITY
# =====================================================

@student.route(
    "/api/student/recent",
    methods=["GET"]
)
def recent_activity():

    student_id = login_required()

    if not student_id:
        return jsonify({
            "success": False,
            "message": "Login required"
        }), 401

    uploads = UploadedFile.query.filter_by(
        user_id=student_id
    ).count()

    summaries = Summary.query.filter_by(
        user_id=student_id
    ).count()

    notes = Notes.query.filter_by(
        user_id=student_id
    ).count()

    return jsonify({

        "success": True,

        "recent": {

            "uploads": uploads,

            "summaries": summaries,

            "notes": notes

        }

    })


# =====================================================
# END OF PART 2
# =====================================================
# =====================================================
# NOTES HISTORY
# =====================================================

@student.route(
    "/api/student/notes",
    methods=["GET"]
)
def notes():

    student_id = login_required()

    if not student_id:
        return jsonify({
            "success": False,
            "message": "Login required"
        }), 401

    notes = Notes.query.filter_by(
        user_id=student_id
    ).order_by(
        Notes.created_at.desc()
    ).all()

    data = []

    for note in notes:

        data.append({

            "id": note.id,

            "title": note.title,

            "notes": note.generated_notes,

            "language": note.language,

            "created_at": (
                note.created_at.strftime("%d-%m-%Y %H:%M")
                if note.created_at else ""
            )

        })

    return jsonify({

        "success": True,

        "notes": data

    })


# =====================================================
# SINGLE NOTE
# =====================================================

@student.route(
    "/api/student/notes/<int:note_id>",
    methods=["GET"]
)
def note_details(note_id):

    student_id = login_required()

    if not student_id:
        return jsonify({
            "success": False,
            "message": "Login required"
        }), 401

    note = Notes.query.filter_by(
        id=note_id,
        user_id=student_id
    ).first()

    if note is None:

        return jsonify({

            "success": False,

            "message": "Note not found"

        }), 404

    return jsonify({

        "success": True,

        "note": {

            "id": note.id,

            "title": note.title,

            "original_text": note.original_text,

            "generated_notes": note.generated_notes,

            "language": note.language,

            "created_at": (
                note.created_at.strftime("%d-%m-%Y %H:%M")
                if note.created_at else ""
            )

        }

    })


# =====================================================
# PERFORMANCE
# =====================================================

@student.route(
    "/api/student/performance",
    methods=["GET"]
)
def performance():

    student_id = login_required()

    if not student_id:
        return jsonify({
            "success": False,
            "message": "Login required"
        }), 401

    result = Performance.query.filter_by(
        student_id=student_id
    ).first()

    if result is None:

        attendance_present = Attendance.query.filter_by(
            student_id=student_id,
            status="present"
        ).count()

        attendance_total = Attendance.query.filter_by(
            student_id=student_id
        ).count()

        return jsonify({

            "success": True,

            "performance": {

                "progress": 0,

                "score": 0,

                "tasks": 0,

                "total_tasks": 0,

                "attendance_present": attendance_present,

                "attendance_total": attendance_total,

                "attendance_rate": 0,

                "quiz_average": 0,

                "quizzes_taken": 0,

                "latest_quiz_score": 0,

                "overall_score": 0

            }

        })

    attendance_present = Attendance.query.filter_by(
        student_id=student_id,
        status="present"
    ).count()

    attendance_total = Attendance.query.filter_by(
        student_id=student_id
    ).count()

    quiz_results = QuizResult.query.filter_by(
        student_id=student_id
    ).order_by(
        QuizResult.attempted_at.desc()
    ).all()

    quiz_count = len(quiz_results)
    quiz_average = 0
    latest_quiz_score = 0

    if quiz_count:
        quiz_average = round(
            sum(result.score for result in quiz_results) / quiz_count,
            2
        )
        latest_quiz_score = quiz_results[0].score

    overall_score = result.learning_progress
    if quiz_count:
        overall_score = round((result.learning_progress + quiz_average) / 2, 2)

    attendance_rate = (
        round((attendance_present / attendance_total) * 100, 2)
        if attendance_total else 0
    )

    return jsonify({

        "success": True,

        "performance": {

            "progress": result.learning_progress,

            "score": result.quiz_score,

            "tasks": result.completed_tasks,

            "total_tasks": result.total_tasks,

            "attendance_present": attendance_present,

            "attendance_total": attendance_total,

            "attendance_rate": attendance_rate,

            "quiz_average": quiz_average,

            "quizzes_taken": quiz_count,

            "latest_quiz_score": latest_quiz_score,

            "overall_score": overall_score

        }

    })


# =====================================================
# LEARNING PROGRESS
# =====================================================

@student.route(
    "/api/student/progress",
    methods=["GET"]
)
def learning_progress():

    student_id = login_required()

    if not student_id:
        return jsonify({
            "success": False,
            "message": "Login required"
        }), 401

    performance = Performance.query.filter_by(
        student_id=student_id
    ).first()

    if performance:

        return jsonify({

            "success": True,

            "progress": {

                "learning_progress": performance.learning_progress,

                "quiz_score": performance.quiz_score,

                "completed_tasks": performance.completed_tasks

            }

        })

    return jsonify({

        "success": True,

        "progress": {

            "learning_progress": 0,

            "quiz_score": 0,

            "completed_tasks": 0

        }

    })


# =====================================================
# PERSONALIZED LEARNING ASSISTANT
# =====================================================

TOPIC_PATTERNS = {
    "python": ["python", "function", "loop", "class", "syntax", "list", "dictionary", "variable"],
    "data structures": ["array", "linked list", "stack", "queue", "tree", "graph", "hash", "sorting"],
    "database": ["sql", "database", "query", "table", "join", "normalization", "schema"],
    "web development": ["html", "css", "javascript", "frontend", "dom", "api", "web"],
    "machine learning": ["machine learning", "ml", "model", "dataset", "classification", "regression", "training"],
    "mathematics": ["math", "algebra", "calculus", "probability", "equation", "derivative", "integration"],
    "science": ["biology", "physics", "chemistry", "photosynthesis", "cell", "atom", "reaction"],
    "revision": ["revision", "exam", "practice", "test", "review", "summary"],
}


def _match_topic_from_text(text):
    text = (text or "").lower()
    matches = []
    for topic, patterns in TOPIC_PATTERNS.items():
        score = 0
        for pattern in patterns:
            if pattern in text:
                score += 1
        if score:
            matches.append((topic, score))
    if not matches:
        return "general revision"
    return max(matches, key=lambda item: item[1])[0]


def _build_student_recommendations(student_id):
    performance = Performance.query.filter_by(student_id=student_id).first()
    quiz_results = QuizResult.query.filter_by(student_id=student_id).order_by(QuizResult.attempted_at.desc()).limit(10).all()
    activities = StudentActivity.query.filter_by(student_id=student_id).order_by(StudentActivity.created_at.desc()).limit(20).all()

    activity_topics = {}
    for record in activities:
        topic = _match_topic_from_text((record.activity_type or "") + " " + (record.detail or ""))
        activity_topics[topic] = activity_topics.get(topic, 0) + 1

    focus_topic = "general revision"
    if activity_topics:
        focus_topic = max(activity_topics.items(), key=lambda item: item[1])[0]

    performance_score = (performance.quiz_score if performance else 0)
    learning_progress = (performance.learning_progress if performance else 0)
    quiz_average = 0
    if quiz_results:
        quiz_average = round(sum(item.score for item in quiz_results) / len(quiz_results), 2)

    weak_topics = []
    if performance_score < 60 or quiz_average < 60:
        weak_topics.append("Core concepts and fundamentals")
    if learning_progress < 60:
        weak_topics.append("Revision planning and topic consolidation")
    if focus_topic != "general revision":
        weak_topics.append(focus_topic.title())

    if not weak_topics:
        weak_topics = ["Daily practice and quick recap sessions"]

    recommendations = []
    if performance_score < 60 or quiz_average < 60:
        recommendations.append({
            "title": "Revisit high-risk fundamentals",
            "reason": "Your recent quiz performance suggests weaker concept recall. Rebuild confidence with short, focused review sessions.",
            "action": "Generate a topic summary + 5-question quiz on the weak area and review the explanations before retesting.",
            "priority": "high"
        })
    if learning_progress < 70:
        recommendations.append({
            "title": "Use a structured study cycle",
            "reason": "Progress is below the target range, so a consistent review loop will improve retention more than random reading.",
            "action": "Study 20 minutes on the topic, answer a quiz, then revisit the key notes and flashcards before moving on.",
            "priority": "high"
        })
    recommendations.append({
        "title": "Practice with active recall",
        "reason": "Recent activity shows a pattern of learning but limited consolidation. Active recall is the fastest way to strengthen recall and confidence.",
        "action": "Turn the weak topic into summary notes, flashcards, and a short quiz before your next revision block.",
        "priority": "medium"
    })

    study_plan = [
        "Start with the weakest topic and review the concept explanation.",
        "Convert the topic into short notes and 5-10 flashcards.",
        "Attempt a mini-quiz and review the incorrect answers immediately.",
        "Repeat the cycle with a different topic only after the score improves."
    ]

    return {
        "focus_area": focus_topic.replace("-", " ").title(),
        "weak_topics": list(dict.fromkeys(weak_topics)),
        "recommendations": recommendations,
        "study_plan": study_plan,
        "learning_progress": learning_progress,
        "quiz_score": performance_score,
        "multilingual_support": ["English", "Hindi", "Telugu", "Tamil", "Kannada", "Malayalam"],
        "supported_inputs": ["text", "pdf", "docx", "pptx", "image", "website", "youtube"],
        "next_study_block": f"Begin with {focus_topic.title()} and spend the next 20-25 minutes on explanation, notes, flashcards, and one quick quiz.",
        "revision_suggestions": [
            "Review the previous summary for clarity.",
            "Create one-page notes for the weak topic.",
            "Practice a short quiz before the next study session."
        ]
    }


@student.route("/api/student/assistant", methods=["GET"])
def student_learning_assistant():
    student_id = login_required()

    if not student_id:
        return jsonify({
            "success": False,
            "message": "Login required"
        }), 401

    summary = _build_student_recommendations(student_id)
    return jsonify({
        "success": True,
        **summary
    })


# =====================================================
# DELETE NOTE
# =====================================================

@student.route(
    "/api/student/summary",
    methods=["GET"]
)
def student_summary():
    student_id = login_required()

    if not student_id:
        return jsonify({
            "success": False,
            "message": "Login required"
        }), 401

    assistant = _build_student_recommendations(student_id)
    performance = Performance.query.filter_by(student_id=student_id).first()
    notes_count = Notes.query.filter_by(user_id=student_id).count()
    summary_count = Summary.query.filter_by(user_id=student_id).count()

    return jsonify({
        "success": True,
        "summary": {
            "learning_progress": assistant["learning_progress"],
            "quiz_score": assistant["quiz_score"],
            "notes_count": notes_count,
            "summary_count": summary_count,
            "focus_area": assistant["focus_area"],
            "weak_topics": assistant["weak_topics"],
            "recommendations": assistant["recommendations"],
            "study_plan": assistant["study_plan"],
            "next_study_block": assistant["next_study_block"],
            "revision_suggestions": assistant["revision_suggestions"],
            "progress_snapshot": {
                "completed_tasks": performance.completed_tasks if performance else 0,
                "total_tasks": performance.total_tasks if performance else 0,
                "attendance_rate": round((Attendance.query.filter_by(student_id=student_id, status="present").count() / Attendance.query.filter_by(student_id=student_id).count()) * 100, 2) if Attendance.query.filter_by(student_id=student_id).count() else 0
            }
        }
    })


@student.route(
    "/api/student/notes/<int:note_id>",
    methods=["DELETE"]
)
def delete_note(note_id):

    student_id = login_required()

    if not student_id:
        return jsonify({
            "success": False,
            "message": "Login required"
        }), 401

    note = Notes.query.filter_by(
        id=note_id,
        user_id=student_id
    ).first()

    if note is None:
        return jsonify({
            "success": False,
            "message": "Note not found"
        }), 404

    try:
        db.session.delete(note)
        db.session.commit()

        return jsonify({
            "success": True,
            "message": "Note deleted successfully"
        })

    except Exception as e:
        db.session.rollback()

        return jsonify({
            "success": False,
            "message": str(e)
        }), 500


# =====================================================
# DELETE SUMMARY
# =====================================================

@student.route(
    "/api/student/summaries/<int:summary_id>",
    methods=["DELETE"]
)
def delete_summary(summary_id):

    student_id = login_required()

    if not student_id:
        return jsonify({
            "success": False,
            "message": "Login required"
        }), 401

    summary = Summary.query.filter_by(
        id=summary_id,
        user_id=student_id
    ).first()

    if summary is None:
        return jsonify({
            "success": False,
            "message": "Summary not found"
        }), 404

    try:
        db.session.delete(summary)
        db.session.commit()

        return jsonify({
            "success": True,
            "message": "Summary deleted successfully"
        })

    except Exception as e:
        db.session.rollback()

        return jsonify({
            "success": False,
            "message": str(e)
        }), 500


# =====================================================
# DELETE UPLOADED FILE
# =====================================================

@student.route(
    "/api/student/uploads/<int:file_id>",
    methods=["DELETE"]
)
def delete_upload(file_id):

    student_id = login_required()

    if not student_id:
        return jsonify({
            "success": False,
            "message": "Login required"
        }), 401

    file = UploadedFile.query.filter_by(
        id=file_id,
        user_id=student_id
    ).first()

    if file is None:
        return jsonify({
            "success": False,
            "message": "File not found"
        }), 404

    try:

        import os

        if file.file_path and os.path.exists(file.file_path):
            os.remove(file.file_path)

        db.session.delete(file)
        db.session.commit()

        return jsonify({
            "success": True,
            "message": "File deleted successfully"
        })

    except Exception as e:
        db.session.rollback()

        return jsonify({
            "success": False,
            "message": str(e)
        }), 500


# =====================================================
# STUDENT ACCOUNT SUMMARY
# =====================================================

@student.route(
    "/api/student/account",
    methods=["GET"]
)
def account_summary():

    student_id = login_required()

    if not student_id:
        return jsonify({
            "success": False,
            "message": "Login required"
        }), 401

    user = User.query.get(student_id)

    if not user:
        return jsonify({
            "success": False,
            "message": "User not found"
        }), 404

    return jsonify({

        "success": True,

        "account": {

            "id": user.id,
            "name": user.name,
            "email": user.email,
            "role": user.role,
            "joined": (
                user.created_at.strftime("%d-%m-%Y")
                if user.created_at else ""
            ),
            "total_uploads": UploadedFile.query.filter_by(user_id=student_id).count(),
            "total_notes": Notes.query.filter_by(user_id=student_id).count(),
            "total_summaries": Summary.query.filter_by(user_id=student_id).count()

        }

    })


# =====================================================
# HEALTH CHECK
# =====================================================

@student.route(
    "/api/student/health",
    methods=["GET"]
)
def student_health():

    return jsonify({

        "success": True,

        "service": "Student Dashboard",

        "status": "Running"

    })


# =====================================================
# END OF backend/student_routes.py
# =====================================================
