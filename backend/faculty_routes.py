# =====================================================
# EduSummerizer Faculty Routes
# backend/faculty_routes.py
# Part 1 - Imports, Blueprint & Dashboard
# =====================================================

from flask import (
    Blueprint,
    jsonify,
    session,
    request
)

from sqlalchemy import false, func

from database.models import (
    db,
    User,
    StudentProfile,
    FacultyProfile,
    UploadedFile,
    Summary,
    Notes,
    Performance,
    Attendance,
    StudentActivity,
    QuizResult,
    WebUsage,
    Syllabus,
    FacultyUpload
)
from backend.utils import college_match_values, normalize_college

faculty = Blueprint(
    "faculty",
    __name__
)


# =====================================================
# LOGIN CHECK
# =====================================================

def faculty_login():

    user_id = session.get("user_id")
    role = session.get("role")

    if not user_id or role != "faculty":
        return None

    return user_id


def faculty_student_query(faculty_id):
    faculty_profile = FacultyProfile.query.filter_by(
        user_id=faculty_id
    ).first()
    base_query = User.query.join(
        StudentProfile,
        StudentProfile.user_id == User.id
    ).filter(User.role == "student")

    if not faculty_profile or not (faculty_profile.college or "").strip():
        return base_query.filter(false()), ""

    faculty_college = normalize_college(faculty_profile.college)

    return base_query.filter(
        func.lower(func.trim(StudentProfile.college)).in_(college_match_values(faculty_college))
    ), faculty_college


# =====================================================
# FACULTY PROFILE
# =====================================================

@faculty.route(
    "/api/faculty/profile",
    methods=["GET"]
)
def profile():

    faculty_id = faculty_login()

    if not faculty_id:

        return jsonify({
            "success": False,
            "message": "Faculty login required"
        }), 401

    user = User.query.get(faculty_id)

    profile = FacultyProfile.query.filter_by(
        user_id=faculty_id
    ).first()

    return jsonify({

        "success": True,

        "profile": {

            "id": user.id,

            "name": user.name,

            "email": user.email,

            "role": user.role,

            "college":
                profile.college if profile else "",

            "department":
                profile.department if profile else "",

            "designation":
                profile.designation if profile else "",

            "joined":
                user.created_at.strftime("%d-%m-%Y")

        }

    })


# =====================================================
# DASHBOARD STATISTICS
# =====================================================

@faculty.route(
    "/api/faculty/dashboard",
    methods=["GET"]
)
def dashboard():

    if not faculty_login():

        return jsonify({
            "success": False,
            "message": "Faculty login required"
        }), 401

    student_query, faculty_college = faculty_student_query(faculty_login())
    total_students = student_query.count()
    own_student_ids = [student.id for student in student_query.all()]

    total_faculty = User.query.join(
        FacultyProfile,
        FacultyProfile.user_id == User.id
    ).filter(
        User.role == "faculty",
        func.lower(func.trim(FacultyProfile.college)).in_(college_match_values(faculty_college))
    ).count() if faculty_college else 0

    total_uploads = FacultyUpload.query.filter(
        func.lower(func.trim(FacultyUpload.college)).in_(college_match_values(faculty_college))
    ).count() if faculty_college else 0

    total_notes = Notes.query.filter(Notes.user_id.in_(own_student_ids)).count() if own_student_ids else 0
    total_summaries = Summary.query.filter(Summary.user_id.in_(own_student_ids)).count() if own_student_ids else 0

    performance = Performance.query.filter(
        Performance.student_id.in_(own_student_ids)
    ).all() if own_student_ids else []

    average_progress = 0
    average_score = 0

    if performance:

        average_progress = round(
            sum(
                p.learning_progress
                for p in performance
            ) / len(performance),
            2
        )

        average_score = round(
            sum(
                p.quiz_score
                for p in performance
            ) / len(performance),
            2
        )

    return jsonify({

        "success": True,

        "statistics": {

            "students": total_students,

            "faculty": total_faculty,

            "uploads": total_uploads,

            "notes": total_notes,

            "summaries": total_summaries,

            "average_progress": average_progress,

            "average_score": average_score

        }

    })


# =====================================================
# SYSTEM STATISTICS
# =====================================================

@faculty.route(
    "/api/faculty/statistics",
    methods=["GET"]
)
def statistics():

    if not faculty_login():
        return jsonify({
            "success": False
        }), 401

    student_query, faculty_college = faculty_student_query(faculty_login())
    own_student_ids = [student.id for student in student_query.all()]
    total_students = student_query.count()
    total_faculty = User.query.join(
        FacultyProfile,
        FacultyProfile.user_id == User.id
    ).filter(
        User.role == "faculty",
        func.lower(func.trim(FacultyProfile.college)).in_(college_match_values(faculty_college))
    ).count() if faculty_college else 0
    total_uploads = FacultyUpload.query.filter(
        func.lower(func.trim(FacultyUpload.college)).in_(college_match_values(faculty_college))
    ).count() if faculty_college else 0
    total_notes = Notes.query.filter(Notes.user_id.in_(own_student_ids)).count() if own_student_ids else 0
    total_summaries = Summary.query.filter(Summary.user_id.in_(own_student_ids)).count() if own_student_ids else 0

    return jsonify({

        "success": True,

        "statistics": {

            "users": total_students,

            "students": total_students,

            "faculty": total_faculty,

            "uploads": total_uploads,

            "notes": total_notes,

            "summaries": total_summaries

        }

    })


# =====================================================
# END OF PART 1
# =====================================================
# =====================================================
# STUDENT LIST
# =====================================================

@faculty.route(
    "/api/faculty/students",
    methods=["GET"]
)
def student_list():

    faculty_id = faculty_login()

    if not faculty_id:

        return jsonify({
            "success": False,
            "message": "Faculty login required"
        }), 401

    students_query, faculty_college = faculty_student_query(faculty_id)

    students = students_query.order_by(User.name.asc()).all()

    data = []
    grouped_students = {}
    grouped_colleges = {}

    for user in students:

        profile = user.student_profile or StudentProfile.query.filter_by(
            user_id=user.id
        ).first()

        performance = Performance.query.filter_by(
            student_id=user.id
        ).first()

        item = {
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "mobile": user.mobile or "",
            "college": profile.college if profile else "",
            "department": profile.department if profile else "",
            "year": profile.year if profile else "",
            "degree": profile.degree if profile else "",
            "roll_number": profile.roll_number if profile else "",
            "semester": profile.semester if profile else "",
            "section": profile.section if profile else "",
            "progress": performance.learning_progress if performance else 0,
            "score": performance.quiz_score if performance else 0,
            "joined": user.created_at.strftime("%d-%m-%Y") if user.created_at else ""
        }

        data.append(item)

        dept_name = (profile.department if profile and profile.department else "Uncategorized").strip()
        if dept_name not in grouped_students:
            grouped_students[dept_name] = []
        grouped_students[dept_name].append(item)

        college_name = (profile.college if profile and profile.college else "Uncategorized").strip()
        grouped_colleges.setdefault(college_name, []).append(item)

    return jsonify({
        "success": True,
        "college": faculty_college,
        "students": data,
        "grouped_students": grouped_students,
        "grouped_colleges": grouped_colleges
    })


# =====================================================
# SINGLE STUDENT DETAILS
# =====================================================

@faculty.route(
    "/api/faculty/student/<int:student_id>",
    methods=["GET"]
)
def student_details(student_id):

    faculty_id = faculty_login()

    if not faculty_id:

        return jsonify({
            "success": False,
            "message": "Faculty login required"
        }), 401

    user = faculty_student_query(faculty_id)[0].filter(
        User.id == student_id
    ).first()

    if not user:

        return jsonify({

            "success": False,

            "message": "Student not found"

        }), 404

    profile = StudentProfile.query.filter_by(
        user_id=student_id
    ).first()

    return jsonify({

        "success": True,

        "student": {

            "id": user.id,

            "name": user.name,

            "email": user.email,

            "mobile": user.mobile or "",

            "college":
                profile.college if profile else "",

            "department":
                profile.department if profile else "",

            "year":
                profile.year if profile else "",

            "degree":
                profile.degree if profile else "",

            "roll_number":
                profile.roll_number if profile else "",

            "semester":
                profile.semester if profile else "",

            "section":
                profile.section if profile else "",

            "joined":
                user.created_at.strftime("%d-%m-%Y") if user.created_at else ""

        }

    })


# =====================================================
# DELETE STUDENT (faculty)
# =====================================================


@faculty.route(
    "/api/faculty/student/<int:student_id>",
    methods=["DELETE"]
)
def delete_student(student_id):

    faculty_id = faculty_login()

    if not faculty_id:
        return jsonify({
            "success": False,
            "message": "Faculty login required"
        }), 401

    user = faculty_student_query(faculty_id)[0].filter(
        User.id == student_id
    ).first()

    if not user:
        return jsonify({
            "success": False,
            "message": "Student not found"
        }), 404

    try:
        # Remove uploaded files from disk
        for f in UploadedFile.query.filter_by(user_id=user.id).all():
            try:
                import os
                if f.file_path and os.path.exists(f.file_path):
                    os.remove(f.file_path)
            except Exception:
                pass

        db.session.delete(user)
        db.session.commit()

        return jsonify({
            "success": True,
            "message": "Student deleted"
        })

    except Exception as e:
        db.session.rollback()
        return jsonify({
            "success": False,
            "message": str(e)
        }), 500


# =====================================================
# STUDENT PERFORMANCE
# =====================================================

@faculty.route(
    "/api/faculty/student/<int:student_id>/performance",
    methods=["GET"]
)
def student_performance(student_id):

    if not faculty_login():

        return jsonify({
            "success": False,
            "message": "Faculty login required"
        }), 401

    performance = Performance.query.filter_by(
        student_id=student_id
    ).first()

    if performance is None:

        return jsonify({

            "success": True,

            "performance": {

                "progress": 0,

                "score": 0,

                "tasks": 0

            }

        })

    return jsonify({

        "success": True,

        "performance": {

            "progress":
                performance.learning_progress,

            "score":
                performance.quiz_score,

            "tasks":
                performance.completed_tasks

        }

    })


@faculty.route(
    "/api/faculty/student/<int:student_id>/activity-chart",
    methods=["GET"]
)
def student_activity_chart(student_id):
    if not faculty_login():
        return jsonify({"success": False, "message": "Faculty login required"}), 401

    student = User.query.filter_by(id=student_id, role="student").first()
    if student is None:
        return jsonify({"success": False, "message": "Student not found"}), 404

    performance = Performance.query.filter_by(student_id=student_id).first()
    activities = StudentActivity.query.filter_by(
        student_id=student_id
    ).order_by(StudentActivity.created_at.asc()).limit(100).all()
    quiz_attempts = QuizResult.query.filter_by(
        student_id=student_id
    ).order_by(QuizResult.attempted_at.asc()).limit(100).all()

    return jsonify({
        "success": True,
        "student": {"id": student.id, "name": student.name, "email": student.email},
        "performance": {
            "progress": performance.learning_progress if performance else 0,
            "score": performance.quiz_score if performance else 0,
            "tasks": performance.completed_tasks if performance else 0
        },
        "activity": [record.to_dict() for record in activities],
        "quiz_attempts": [result.to_dict() for result in quiz_attempts]
    })


# =====================================================
# SEARCH STUDENTS
# =====================================================

@faculty.route(
    "/api/faculty/search",
    methods=["GET"]
)
def search_students():

    if not faculty_login():

        return jsonify({
            "success": False,
            "message": "Faculty login required"
        }), 401

    from flask import request

    keyword = request.args.get(
        "q",
        ""
    ).strip()

    students = User.query.filter(
        User.role == "student",
        db.or_(
            User.name.ilike(f"%{keyword}%"),
            User.email.ilike(f"%{keyword}%")
        )
    ).all()

    results = []

    for user in students:

        results.append({

            "id": user.id,

            "name": user.name,

            "email": user.email

        })

    return jsonify({

        "success": True,

        "results": results

    })


# =====================================================
# END OF PART 2
# =====================================================
# =====================================================
# STUDENT UPLOAD HISTORY
# =====================================================

@faculty.route(
    "/api/faculty/student/<int:student_id>/uploads",
    methods=["GET"]
)
def student_uploads(student_id):

    if not faculty_login():
        return jsonify({
            "success": False,
            "message": "Faculty login required"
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

            "type": file.file_type,

            "size": file.file_size,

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
# STUDENT NOTES
# =====================================================

@faculty.route(
    "/api/faculty/student/<int:student_id>/notes",
    methods=["GET"]
)
def student_notes(student_id):

    if not faculty_login():
        return jsonify({
            "success": False,
            "message": "Faculty login required"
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
# STUDENT SUMMARIES
# =====================================================

@faculty.route(
    "/api/faculty/student/<int:student_id>/summaries",
    methods=["GET"]
)
def student_summaries(student_id):

    if not faculty_login():
        return jsonify({
            "success": False,
            "message": "Faculty login required"
        }), 401

    summaries = Summary.query.filter_by(
        user_id=student_id
    ).order_by(
        Summary.created_at.desc()
    ).all()

    data = []

    for summary in summaries:

        data.append({

            "id": summary.id,

            "title": summary.title,

            "language": summary.language,

            "created_at": (
                summary.created_at.strftime("%d-%m-%Y %H:%M")
                if summary.created_at else ""
            )

        })

    return jsonify({

        "success": True,

        "summaries": data

    })


# =====================================================
# RECENT ACTIVITIES
# =====================================================

@faculty.route(
    "/api/faculty/recent",
    methods=["GET"]
)
def recent_activity():

    if not faculty_login():
        return jsonify({
            "success": False,
            "message": "Faculty login required"
        }), 401

    recent_uploads = UploadedFile.query.order_by(
        UploadedFile.uploaded_at.desc()
    ).limit(5).all()

    recent_notes = Notes.query.order_by(
        Notes.created_at.desc()
    ).limit(5).all()

    recent_summaries = Summary.query.order_by(
        Summary.created_at.desc()
    ).limit(5).all()

    return jsonify({

        "success": True,

        "recent": {

            "uploads": [
                {
                    "id": u.id,
                    "filename": u.filename,
                    "time": (
                        u.uploaded_at.strftime("%d-%m-%Y %H:%M")
                        if u.uploaded_at else ""
                    )
                }
                for u in recent_uploads
            ],

            "notes": [
                {
                    "id": n.id,
                    "title": n.title,
                    "time": (
                        n.created_at.strftime("%d-%m-%Y %H:%M")
                        if n.created_at else ""
                    )
                }
                for n in recent_notes
            ],

            "summaries": [
                {
                    "id": s.id,
                    "title": s.title,
                    "time": (
                        s.created_at.strftime("%d-%m-%Y %H:%M")
                        if s.created_at else ""
                    )
                }
                for s in recent_summaries
            ]

        }

    })


# =====================================================
# FACULTY ANALYTICS
# =====================================================

@faculty.route(
    "/api/faculty/analytics",
    methods=["GET"]
)
def analytics():

    if not faculty_login():
        return jsonify({
            "success": False,
            "message": "Faculty login required"
        }), 401

    analytics = {

        "students": User.query.filter_by(role="student").count(),

        "uploads": UploadedFile.query.count(),

        "notes": Notes.query.count(),

        "summaries": Summary.query.count(),

        "average_progress": round(
            db.session.query(
                func.avg(Performance.learning_progress)
            ).scalar() or 0,
            2
        ),

        "average_score": round(
            db.session.query(
                func.avg(Performance.quiz_score)
            ).scalar() or 0,
            2
        )

    }

    return jsonify({

        "success": True,

        "analytics": analytics

    })


# =====================================================
# END OF PART 3
# =====================================================
# =====================================================
# DELETE NOTE
# =====================================================

@faculty.route(
    "/api/faculty/note/<int:note_id>",
    methods=["DELETE"]
)
def delete_note(note_id):

    if not faculty_login():
        return jsonify({
            "success": False,
            "message": "Faculty login required"
        }), 401

    note = Notes.query.get(note_id)

    if note is None:
        return jsonify({
            "success": False,
            "message": "Note not found"
        }), 404

    db.session.delete(note)
    db.session.commit()

    return jsonify({
        "success": True,
        "message": "Note deleted successfully"
    })


# =====================================================
# DELETE SUMMARY
# =====================================================

@faculty.route(
    "/api/faculty/summary/<int:summary_id>",
    methods=["DELETE"]
)
def delete_summary(summary_id):

    if not faculty_login():
        return jsonify({
            "success": False,
            "message": "Faculty login required"
        }), 401

    summary = Summary.query.get(summary_id)

    if summary is None:
        return jsonify({
            "success": False,
            "message": "Summary not found"
        }), 404

    db.session.delete(summary)
    db.session.commit()

    return jsonify({
        "success": True,
        "message": "Summary deleted successfully"
    })


# =====================================================
# DELETE FILE
# =====================================================

@faculty.route(
    "/api/faculty/upload/<int:file_id>",
    methods=["DELETE"]
)
def delete_upload(file_id):

    if not faculty_login():
        return jsonify({
            "success": False,
            "message": "Faculty login required"
        }), 401

    upload = UploadedFile.query.get(file_id)

    if upload is None:
        return jsonify({
            "success": False,
            "message": "File not found"
        }), 404

    try:

        import os

        if upload.file_path and os.path.exists(upload.file_path):
            os.remove(upload.file_path)

    except Exception:
        pass

    db.session.delete(upload)
    db.session.commit()

    return jsonify({
        "success": True,
        "message": "File deleted successfully"
    })


# =====================================================
# EXPORT DASHBOARD REPORT
# =====================================================

@faculty.route(
    "/api/faculty/report",
    methods=["GET"]
)
def report():

    if not faculty_login():
        return jsonify({
            "success": False,
            "message": "Faculty login required"
        }), 401

    report = {

        "students":
            User.query.filter_by(role="student").count(),

        "faculty":
            User.query.filter_by(role="faculty").count(),

        "uploads":
            UploadedFile.query.count(),

        "notes":
            Notes.query.count(),

        "summaries":
            Summary.query.count(),

        "performances":
            Performance.query.count()

    }

    return jsonify({

        "success": True,

        "report": report

    })


# =====================================================
# FACULTY NOTES UPLOAD
# =====================================================

import os as _os
from werkzeug.utils import secure_filename

@faculty.route(
    "/api/faculty/notes/upload",
    methods=["POST"]
)
def upload_notes():

    faculty_id = faculty_login()

    if not faculty_id:
        return jsonify({
            "success": False,
            "message": "Faculty login required"
        }), 401

    if "file" not in request.files:
        return jsonify({
             "success": False,
            "message": "No file uploaded"
        }), 400

    file = request.files["file"]

    if file.filename == "":
        return jsonify({
            "success": False,
            "message": "No file selected"
        }), 400

    # Allowed extensions for notes
    allowed = {
        "pdf", "docx", "pptx", "txt",
        "png", "jpg", "jpeg"
    }

    filename = file.filename
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""

    if ext not in allowed:
        return jsonify({
            "success": False,
            "message": "Unsupported file type"
        }), 400

    safe_name = secure_filename(filename)

    upload_folder = _os.path.join(
        _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))),
        "uploads",
        "faculty_notes"
    )

    _os.makedirs(upload_folder, exist_ok=True)

    # Prevent overwriting same-named files
    final_path = _os.path.join(upload_folder, safe_name)
    counter = 1
    base, dot_ext = _os.path.splitext(safe_name)
    while _os.path.exists(final_path):
        final_path = _os.path.join(
            upload_folder,
            f"{base}_{counter}{dot_ext}"
        )
        counter += 1

    file.save(final_path)

    note = Notes(
        user_id=faculty_id,
        title=base,
        original_text="",
        generated_notes="",
        notes_content="",
        language="English"
    )

    note.title = _os.path.splitext(_os.path.basename(final_path))[0]

    db.session.add(note)
    db.session.commit()

    return jsonify({
        "success": True,
        "message": "Notes uploaded successfully",
        "note": {
            "id": note.id,
            "title": note.title,
            "filename": _os.path.basename(final_path)
        }
    })


@faculty.route(
    "/api/faculty/notes",
    methods=["GET"]
)
def list_faculty_notes():

    faculty_id = faculty_login()

    if not faculty_id:
        return jsonify({
            "success": False,
            "message": "Faculty login required"
        }), 401

    notes = Notes.query.filter_by(
        user_id=faculty_id
    ).order_by(
        Notes.created_at.desc()
    ).all()

    data = []

    for note in notes:

        data.append({
            "id": note.id,
            "title": note.title,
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
# FACULTY MANAGEMENT MODULE
# Attendance • Activity • Web Usage • Credentials
# Syllabus • Material Uploads
# =====================================================

from datetime import date as _date
from database.models import (
    Attendance,
    StudentActivity,
    WebUsage,
    Syllabus,
    FacultyUpload
)

import os as _faculty_os
from werkzeug.utils import secure_filename as _secure_filename


# =====================================================
# ATTENDANCE
# =====================================================

@faculty.route(
    "/api/faculty/attendance/mark",
    methods=["POST"]
)
def mark_attendance():

    faculty_id = faculty_login()

    if not faculty_id:
        return jsonify({
            "success": False,
            "message": "Faculty login required"
        }), 401

    data = request.get_json(silent=True)

    if not data:
        return jsonify({
            "success": False,
            "message": "Invalid request"
        }), 400

    student_id = data.get("student_id")
    status = data.get("status", "present")
    date_str = data.get("date", "").strip()
    note = data.get("note", "")

    if not student_id:
        return jsonify({
            "success": False,
            "message": "Student is required"
        }), 400

    if status not in ["present", "absent", "late", "leave"]:
        status = "present"

    try:
        student = faculty_student_query(faculty_id)[0].filter(
            User.id == int(student_id)
        ).first()
        if not student:
            return jsonify({
                "success": False,
                "message": "Student is not in your college"
            }), 403

        if date_str:
            att_date = _date.fromisoformat(date_str)
        else:
            att_date = _date.today()

        record = Attendance(
            student_id=student_id,
            date=att_date,
            status=status,
            marked_by=faculty_id,
            note=note
        )

        db.session.add(record)
        db.session.commit()

        return jsonify({
            "success": True,
            "message": "Attendance marked",
            "attendance": record.to_dict()
        })

    except Exception as e:
        db.session.rollback()
        return jsonify({
            "success": False,
            "message": str(e)
        }), 500


@faculty.route(
    "/api/faculty/attendance",
    methods=["GET"]
)
def list_attendance():

    faculty_id = faculty_login()

    if not faculty_id:
        return jsonify({
            "success": False,
            "message": "Faculty login required"
        }), 401

    date_str = request.args.get("date", "").strip()
    student_id = request.args.get("student_id", "").strip()

    student_query, _ = faculty_student_query(faculty_id)
    student_ids = [student.id for student in student_query.with_entities(User.id).all()]
    query = Attendance.query.filter(Attendance.student_id.in_(student_ids))

    if date_str:
        try:
            att_date = _date.fromisoformat(date_str)
            query = query.filter_by(date=att_date)
        except Exception:
            pass

    if student_id:
        query = query.filter_by(student_id=int(student_id))

    records = query.order_by(
        Attendance.date.desc()
    ).all()

    return jsonify({
        "success": True,
        "count": len(records),
        "attendance": [r.to_dict() for r in records]
    })


@faculty.route(
    "/api/faculty/attendance/<int:att_id>",
    methods=["DELETE"]
)
def delete_attendance(att_id):

    faculty_id = faculty_login()

    if not faculty_id:
        return jsonify({
            "success": False,
            "message": "Faculty login required"
        }), 401

    record = Attendance.query.get(att_id)

    student = None
    if record:
        student = faculty_student_query(faculty_id)[0].filter(
            User.id == record.student_id
        ).first()

    if not record or not student:
        return jsonify({
            "success": False,
            "message": "Attendance record not found"
        }), 404

    db.session.delete(record)
    db.session.commit()

    return jsonify({
        "success": True,
        "message": "Attendance record deleted"
    })


# =====================================================
# STUDENT ACTIVITY
# =====================================================

@faculty.route(
    "/api/faculty/activity",
    methods=["GET"]
)
def list_student_activity():

    if not faculty_login():
        return jsonify({
            "success": False,
            "message": "Faculty login required"
        }), 401

    student_id = request.args.get("student_id", "").strip()

    query = StudentActivity.query

    if student_id:
        query = query.filter_by(student_id=int(student_id))

    records = query.order_by(
        StudentActivity.created_at.desc()
    ).limit(100).all()

    return jsonify({
        "success": True,
        "count": len(records),
        "activity": [r.to_dict() for r in records]
    })


@faculty.route(
    "/api/faculty/activity",
    methods=["POST"]
)
def log_student_activity():

    if not faculty_login():
        return jsonify({
            "success": False,
            "message": "Faculty login required"
        }), 401

    data = request.get_json(silent=True)

    if not data:
        return jsonify({
            "success": False,
            "message": "Invalid request"
        }), 400

    student_id = data.get("student_id")
    activity_type = data.get("activity_type", "")
    detail = data.get("detail", "")

    if not student_id:
        return jsonify({
            "success": False,
            "message": "Student is required"
        }), 400

    record = StudentActivity(
        student_id=student_id,
        activity_type=activity_type,
        detail=detail
    )

    db.session.add(record)
    db.session.commit()

    return jsonify({
        "success": True,
        "message": "Activity logged",
        "activity": record.to_dict()
    })


# =====================================================
# WEB USAGE
# =====================================================

@faculty.route(
    "/api/faculty/webusage",
    methods=["GET"]
)
def list_web_usage():

    if not faculty_login():
        return jsonify({
            "success": False,
            "message": "Faculty login required"
        }), 401

    student_id = request.args.get("student_id", "").strip()

    query = WebUsage.query

    if student_id:
        query = query.filter_by(student_id=int(student_id))

    records = query.order_by(
        WebUsage.visited_at.desc()
    ).limit(100).all()

    return jsonify({
        "success": True,
        "count": len(records),
        "web_usage": [r.to_dict() for r in records]
    })


@faculty.route(
    "/api/faculty/webusage",
    methods=["POST"]
)
def log_web_usage():

    if not faculty_login():
        return jsonify({
            "success": False,
            "message": "Faculty login required"
        }), 401

    data = request.get_json(silent=True)

    if not data:
        return jsonify({
            "success": False,
            "message": "Invalid request"
        }), 400

    student_id = data.get("student_id")
    url = data.get("url", "")
    title = data.get("title", "")
    duration = int(data.get("duration", 0) or 0)

    if not student_id or not url:
        return jsonify({
            "success": False,
            "message": "Student and URL are required"
        }), 400

    record = WebUsage(
        student_id=student_id,
        url=url,
        title=title,
        duration=duration
    )

    db.session.add(record)
    db.session.commit()

    return jsonify({
        "success": True,
        "message": "Web usage logged",
        "web_usage": record.to_dict()
    })


# =====================================================
# LOGIN CREDENTIALS (read-only view)
# =====================================================

@faculty.route(
    "/api/faculty/credentials",
    methods=["GET"]
)
def student_credentials():

    if not faculty_login():
        return jsonify({
            "success": False,
            "message": "Faculty login required"
        }), 401

    students = User.query.filter_by(
        role="student"
    ).order_by(
        User.name.asc()
    ).all()

    data = []

    for user in students:
        data.append({
            "id": user.id,
            "name": user.name,
            "email": user.email or "",
            "mobile": user.mobile or "",
            "role": user.role,
            "created_at": (
                user.created_at.strftime("%d-%m-%Y")
                if user.created_at else ""
            )
        })

    return jsonify({
        "success": True,
        "count": len(data),
        "credentials": data
    })


# =====================================================
# SYLLABUS
# =====================================================

@faculty.route(
    "/api/faculty/syllabus",
    methods=["GET"]
)
def list_syllabus():

    faculty_id = faculty_login()

    if not faculty_id:
        return jsonify({
            "success": False,
            "message": "Faculty login required"
        }), 401

    records = Syllabus.query.order_by(
        Syllabus.created_at.desc()
    ).all()

    return jsonify({
        "success": True,
        "count": len(records),
        "syllabus": [r.to_dict() for r in records]
    })


@faculty.route(
    "/api/faculty/syllabus",
    methods=["POST"]
)
def add_syllabus():

    faculty_id = faculty_login()

    if not faculty_id:
        return jsonify({
            "success": False,
            "message": "Faculty login required"
        }), 401

    data = request.get_json(silent=True)

    if not data:
        return jsonify({
            "success": False,
            "message": "Invalid request"
        }), 400

    subject = data.get("subject", "").strip()
    unit = data.get("unit", "").strip()
    topic = data.get("topic", "").strip()
    description = data.get("description", "")

    if not subject:
        return jsonify({
            "success": False,
            "message": "Subject is required"
        }), 400

    record = Syllabus(
        faculty_id=faculty_id,
        subject=subject,
        unit=unit,
        topic=topic,
        description=description
    )

    db.session.add(record)
    db.session.commit()

    return jsonify({
        "success": True,
        "message": "Syllabus added",
        "syllabus": record.to_dict()
    })


@faculty.route(
    "/api/faculty/syllabus/<int:item_id>",
    methods=["DELETE"]
)
def delete_syllabus(item_id):

    if not faculty_login():
        return jsonify({
            "success": False,
            "message": "Faculty login required"
        }), 401

    record = Syllabus.query.get(item_id)

    if not record:
        return jsonify({
            "success": False,
            "message": "Syllabus item not found"
        }), 404

    db.session.delete(record)
    db.session.commit()

    return jsonify({
        "success": True,
        "message": "Syllabus item deleted"
    })


# =====================================================
# FACULTY MATERIAL UPLOADS (PDF / DOC / syllabus files)
# =====================================================

@faculty.route(
    "/api/faculty/materials/upload",
    methods=["POST"]
)
def upload_material():

    faculty_id = faculty_login()

    if not faculty_id:
        return jsonify({
            "success": False,
            "message": "Faculty login required"
        }), 401

    if "file" not in request.files:
        return jsonify({
            "success": False,
            "message": "No file uploaded"
        }), 400

    file = request.files["file"]

    faculty_profile = FacultyProfile.query.filter_by(user_id=faculty_id).first()
    faculty_college = (faculty_profile.college or "").strip() if faculty_profile else ""

    if file.filename == "":
        return jsonify({
            "success": False,
            "message": "No file selected"
        }), 400

    allowed = {
        "pdf", "doc", "docx", "ppt", "pptx", "txt", "rtf",
        "xls", "xlsx", "csv", "png", "jpg", "jpeg", "bmp",
        "webp", "tiff", "gif", "mp4", "avi", "mkv", "mov", "webm",
        "py", "exe"
    }

    filename = file.filename
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""

    if ext not in allowed:
        return jsonify({
            "success": False,
            "message": "Unsupported file type"
        }), 400

    safe_name = _secure_filename(filename)
    category = request.form.get("category", "material")

    upload_folder = _faculty_os.path.join(
        _faculty_os.path.dirname(_faculty_os.path.dirname(_faculty_os.path.abspath(__file__))),
        "uploads",
        "faculty_materials"
    )

    _faculty_os.makedirs(upload_folder, exist_ok=True)

    final_path = _faculty_os.path.join(upload_folder, safe_name)
    counter = 1
    base, dot_ext = _faculty_os.path.splitext(safe_name)

    while _faculty_os.path.exists(final_path):
        final_path = _faculty_os.path.join(
            upload_folder,
            f"{base}_{counter}{dot_ext}"
        )
        counter += 1

    file.save(final_path)

    record = FacultyUpload(
        faculty_id=faculty_id,
        college=faculty_college,
        uploader_role="faculty",
        filename=_faculty_os.path.basename(final_path),
        file_path=final_path,
        category=category,
        file_size=_faculty_os.path.getsize(final_path)
    )

    db.session.add(record)
    db.session.commit()

    return jsonify({
        "success": True,
        "message": "Material uploaded",
        "material": record.to_dict()
    })


@faculty.route(
    "/api/faculty/materials",
    methods=["GET"]
)
def list_materials():

    faculty_id = faculty_login()

    if not faculty_id:
        return jsonify({
            "success": False,
            "message": "Faculty login required"
        }), 401

    faculty_profile = FacultyProfile.query.filter_by(user_id=faculty_id).first()
    faculty_college = (faculty_profile.college or "").strip() if faculty_profile else ""
    all_records = FacultyUpload.query.order_by(
        FacultyUpload.created_at.desc()
    ).all()
    records = [record for record in all_records if record.college == faculty_college]

    return jsonify({
        "success": True,
        "count": len(records),
        "materials": [r.to_dict() for r in records]
    })


@faculty.route(
    "/api/faculty/materials/<int:item_id>",
    methods=["DELETE"]
)
def delete_material(item_id):

    if not faculty_login():
        return jsonify({
            "success": False,
            "message": "Faculty login required"
        }), 401

    record = FacultyUpload.query.get(item_id)

    if not record:
        return jsonify({
            "success": False,
            "message": "Material not found"
        }), 404

    try:
        if record.file_path and _faculty_os.path.exists(record.file_path):
            _faculty_os.remove(record.file_path)
    except Exception:
        pass

    db.session.delete(record)
    db.session.commit()

    return jsonify({
        "success": True,
        "message": "Material deleted"
    })


# =====================================================
# FACULTY MANAGEMENT SUMMARY
# =====================================================

@faculty.route(
    "/api/faculty/manage-summary",
    methods=["GET"]
)
def manage_summary():

    faculty_id = faculty_login()

    if not faculty_id:
        return jsonify({
            "success": False,
            "message": "Faculty login required"
        }), 401

    students_query, _ = faculty_student_query(faculty_id)
    student_ids = [student.id for student in students_query.with_entities(User.id).all()]

    return jsonify({
        "success": True,
        "summary": {
            "students": len(student_ids),
            "attendance_records": Attendance.query.filter(Attendance.student_id.in_(student_ids)).count(),
            "activity_records": StudentActivity.query.filter(StudentActivity.student_id.in_(student_ids)).count(),
            "web_usage_records": WebUsage.query.filter(WebUsage.student_id.in_(student_ids)).count(),
            "syllabus_items": Syllabus.query.count(),
            "materials": FacultyUpload.query.count()
        }
    })


# =====================================================
# HEALTH CHECK
# =====================================================

@faculty.route(
    "/api/faculty/health",
    methods=["GET"]
)
def health():

    return jsonify({

        "success": True,

        "service": "Faculty Dashboard",

        "status": "Running"

    })


# =====================================================
# END OF backend/faculty_routes.py
 # =====================================================
