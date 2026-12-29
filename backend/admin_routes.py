# =====================================================
# EduSummerizer Admin Routes
# backend/admin_routes.py
# =====================================================

from flask import (
    Blueprint,
    jsonify,
    session,
    request,
    current_app
)

from sqlalchemy import func
from werkzeug.utils import secure_filename
import os

from backend.auth import ADMIN_EMAIL
from backend.utils import college_match_values, normalize_college

from database.models import (
    db,
    User,
    StudentProfile,
    FacultyProfile,
    UploadedFile,
    Summary,
    Notes,
    Performance,
    Quiz,
    QuizQuestion,
    QuizResult,
    Attendance,
    StudentActivity,
    WebUsage,
    Syllabus,
    FacultyUpload,
    ChatHistory
)

admin = Blueprint(
    "admin",
    __name__
)


# =====================================================
# LOGIN CHECK
# =====================================================

def admin_login():
    user_id = session.get("user_id")
    role = session.get("role")
    if not user_id or role != "admin":
        return None
    user = User.query.get(user_id)
    if user is None or user.email.lower() != ADMIN_EMAIL.lower():
        return None
    return user_id


@admin.route("/api/admin/login-monitoring", methods=["GET"])
def login_monitoring():
    if not admin_login():
        return jsonify({"success": False, "message": "Admin login required"}), 401

    def public_account(user):
        return {
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "role": user.role,
            "status": "blocked" if user.is_blocked else "active",
            "failed_attempts": user.failed_login_attempts or 0,
            "last_login_at": user.last_login_at.isoformat() if user.last_login_at else ""
        }

    students = User.query.filter_by(role="student").order_by(User.email.asc()).all()
    faculty_list = User.query.filter_by(role="faculty").order_by(User.email.asc()).all()
    return jsonify({
        "success": True,
        "students": [public_account(user) for user in students],
        "faculty": [public_account(user) for user in faculty_list],
        "blocked_students": [public_account(user) for user in students if user.is_blocked],
        "blocked_faculty": [public_account(user) for user in faculty_list if user.is_blocked]
    })


@admin.route("/api/admin/faculty/<int:faculty_id>/unblock", methods=["POST"])
def unblock_faculty(faculty_id):
    if not admin_login():
        return jsonify({"success": False, "message": "Admin login required"}), 401

    user = User.query.filter_by(id=faculty_id, role="faculty").first()
    if user is None:
        return jsonify({"success": False, "message": "Faculty account not found"}), 404

    user.is_blocked = False
    user.failed_login_attempts = 0
    user.allow_reregistration = True
    db.session.commit()
    return jsonify({"success": True, "message": "Faculty account approved and unblocked"})


@admin.route("/api/admin/faculty/<int:faculty_id>/block", methods=["POST"])
def block_faculty(faculty_id):
    if not admin_login():
        return jsonify({"success": False, "message": "Admin login required"}), 401

    user = User.query.filter_by(id=faculty_id, role="faculty").first()
    if user is None:
        return jsonify({"success": False, "message": "Faculty account not found"}), 404

    user.is_blocked = True
    db.session.commit()
    return jsonify({"success": True, "message": "Faculty account blocked"})


@admin.route("/api/admin/student/<int:student_id>/unblock", methods=["POST"])
def unblock_student(student_id):
    if not admin_login():
        return jsonify({"success": False, "message": "Admin login required"}), 401

    user = User.query.filter_by(id=student_id, role="student").first()
    if user is None:
        return jsonify({"success": False, "message": "Student account not found"}), 404

    user.is_blocked = False
    user.failed_login_attempts = 0
    user.allow_reregistration = True
    db.session.commit()
    return jsonify({"success": True, "message": "Student account approved and unblocked"})


@admin.route("/api/admin/student/<int:student_id>/block", methods=["POST"])
def block_student(student_id):
    if not admin_login():
        return jsonify({"success": False, "message": "Admin login required"}), 401

    user = User.query.filter_by(id=student_id, role="student").first()
    if user is None:
        return jsonify({"success": False, "message": "Student account not found"}), 404

    user.is_blocked = True
    db.session.commit()
    return jsonify({"success": True, "message": "Student account blocked"})


# =====================================================
# ADMIN PROFILE
# =====================================================

@admin.route("/api/admin/profile", methods=["GET"])
def profile():
    if not admin_login():
        return jsonify({"success": False, "message": "Admin login required"}), 401

    user = User.query.get(session["user_id"])
    if not user:
        return jsonify({"success": False, "message": "Admin not found"}), 404

    return jsonify({
        "success": True,
        "profile": {
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "role": user.role,
            "joined": user.created_at.strftime("%d-%m-%Y") if user.created_at else ""
        }
    })


# =====================================================
# DASHBOARD OVERVIEW
# =====================================================

@admin.route("/api/admin/dashboard", methods=["GET"])
def dashboard():
    if not admin_login():
        return jsonify({"success": False, "message": "Admin login required"}), 401

    total_students = User.query.filter_by(role="student").count()
    total_faculty = User.query.filter_by(role="faculty").count()
    total_quizzes = Quiz.query.count()
    total_summaries = Summary.query.count()
    total_uploads = UploadedFile.query.count()
    total_notes = Notes.query.count()

    performances = Performance.query.all()
    avg_progress = 0
    avg_score = 0
    if performances:
        avg_progress = round(sum(p.learning_progress for p in performances) / len(performances), 2)
        avg_score = round(sum(p.quiz_score for p in performances) / len(performances), 2)

    active_users = User.query.filter_by(role="student").count()

    return jsonify({
        "success": True,
        "statistics": {
            "students": total_students,
            "faculty": total_faculty,
            "summaries": total_summaries,
            "quizzes": total_quizzes,
            "uploads": total_uploads,
            "notes": total_notes,
            "active_users": active_users,
            "average_progress": avg_progress,
            "average_score": avg_score
        }
    })


# =====================================================
# ALL USERS / STUDENTS
# =====================================================

@admin.route("/api/admin/students", methods=["GET"])
def students():
    if not admin_login():
        return jsonify({"success": False, "message": "Admin login required"}), 401

    students = User.query.filter_by(role="student").order_by(User.name.asc()).all()
    college_filter = normalize_college(request.args.get("college", "").strip())
    college_values = set(college_match_values(college_filter)) if college_filter else None
    data = []
    for user in students:
        profile = StudentProfile.query.filter_by(user_id=user.id).first()
        if college_values:
            profile_college = normalize_college(profile.college if profile else "")
            if set(college_match_values(profile_college)).isdisjoint(college_values):
                continue
        performance = Performance.query.filter_by(student_id=user.id).first()
        data.append({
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
            "status": "blocked" if user.is_blocked else "active",
            "joined": user.created_at.strftime("%d-%m-%Y") if user.created_at else ""
        })

    return jsonify({"success": True, "students": data})


# =====================================================
# ALL FACULTY
# =====================================================

@admin.route("/api/admin/faculty", methods=["GET"])
def faculty():
    if not admin_login():
        return jsonify({"success": False, "message": "Admin login required"}), 401

    faculty_list = User.query.filter_by(role="faculty").order_by(User.name.asc()).all()
    college_filter = normalize_college(request.args.get("college", "").strip())
    college_values = set(college_match_values(college_filter)) if college_filter else None
    data = []
    for user in faculty_list:
        profile = FacultyProfile.query.filter_by(user_id=user.id).first()
        if college_values:
            profile_college = normalize_college(profile.college if profile else "")
            if set(college_match_values(profile_college)).isdisjoint(college_values):
                continue
        data.append({
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "mobile": user.mobile or "",
            "college": profile.college if profile else "",
            "employee_id": profile.employee_id if profile else "",
            "department": profile.department if profile else "",
            "designation": profile.designation if profile else "",
            "specialization": profile.specialization if profile else "",
            "status": "blocked" if user.is_blocked else "active",
            "joined": user.created_at.strftime("%d-%m-%Y") if user.created_at else ""
        })

    return jsonify({"success": True, "faculty": data})


# =====================================================
# LEARNING MATERIALS
# =====================================================

@admin.route("/api/admin/materials", methods=["GET"])
def materials():
    if not admin_login():
        return jsonify({"success": False, "message": "Admin login required"}), 401

    uploads = UploadedFile.query.order_by(UploadedFile.uploaded_at.desc()).all()
    faculty_uploads = FacultyUpload.query.order_by(FacultyUpload.created_at.desc()).all()

    material_list = []
    for f in uploads:
        material_list.append({
            "id": f.id,
            "filename": f.filename,
            "type": f.file_type or "upload",
            "size": f.file_size,
            "source": "student",
            "created_at": f.uploaded_at.strftime("%d-%m-%Y %H:%M") if f.uploaded_at else ""
        })
    for m in faculty_uploads:
        material_list.append({
            "id": m.id,
            "filename": m.filename,
            "type": m.category or "material",
            "size": m.file_size,
            "source": "faculty",
            "college": m.college or "",
            "created_at": m.created_at.strftime("%d-%m-%Y %H:%M") if m.created_at else ""
        })

    return jsonify({"success": True, "materials": material_list})


@admin.route("/api/admin/colleges", methods=["GET"])
def colleges():
    if not admin_login():
        return jsonify({"success": False, "message": "Admin login required"}), 401

    values = set()
    for profile in StudentProfile.query.with_entities(StudentProfile.college).all():
        if profile[0] and profile[0].strip():
            values.add(normalize_college(profile[0]))
    for profile in FacultyProfile.query.with_entities(FacultyProfile.college).all():
        if profile[0] and profile[0].strip():
            values.add(normalize_college(profile[0]))
    return jsonify({"success": True, "colleges": sorted(values, key=str.casefold)})


@admin.route("/api/admin/materials/upload", methods=["POST"])
def upload_material():
    admin_id = admin_login()
    if not admin_id:
        return jsonify({"success": False, "message": "Admin login required"}), 401
    file = request.files.get("file")
    college = (request.form.get("college") or "").strip()
    if file is None or not file.filename:
        return jsonify({"success": False, "message": "No file uploaded"}), 400
    if not college:
        return jsonify({"success": False, "message": "College is required"}), 400

    safe_name = secure_filename(file.filename)
    if not safe_name:
        return jsonify({"success": False, "message": "Invalid filename"}), 400
    extension = safe_name.rsplit(".", 1)[-1].lower() if "." in safe_name else ""
    allowed = {"pdf", "doc", "docx", "ppt", "pptx", "txt", "rtf", "xls", "xlsx", "csv", "png", "jpg", "jpeg", "bmp", "webp", "tiff", "gif", "mp4", "avi", "mkv", "mov", "webm"}
    if extension not in allowed:
        return jsonify({"success": False, "message": "Unsupported file type"}), 400

    folder = os.path.join(current_app.root_path, "uploads", "admin_materials")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, safe_name)
    base, dot_ext = os.path.splitext(safe_name)
    counter = 1
    while os.path.exists(path):
        path = os.path.join(folder, f"{base}_{counter}{dot_ext}")
        counter += 1
    file.save(path)
    record = FacultyUpload(
        faculty_id=admin_id,
        college=college,
        uploader_role="admin",
        filename=os.path.basename(path),
        file_path=path,
        category=request.form.get("category", "admin material"),
        file_size=os.path.getsize(path)
    )
    db.session.add(record)
    db.session.commit()
    return jsonify({"success": True, "message": "Material uploaded", "material": record.to_dict()})


# =====================================================
# ALL SUMMARIES
# =====================================================

@admin.route("/api/admin/summaries", methods=["GET"])
def summaries():
    if not admin_login():
        return jsonify({"success": False, "message": "Admin login required"}), 401

    all_summaries = Summary.query.order_by(Summary.created_at.desc()).all()
    data = []
    for s in all_summaries:
        owner = User.query.get(s.user_id)
        data.append({
            "id": s.id,
            "title": s.title,
            "owner": owner.name if owner else "Unknown",
            "language": s.language,
            "created_at": s.created_at.strftime("%d-%m-%Y %H:%M") if s.created_at else ""
        })

    return jsonify({"success": True, "summaries": data})


# =====================================================
# QUIZZES
# =====================================================

@admin.route("/api/admin/quizzes", methods=["GET"])
def quizzes():
    if not admin_login():
        return jsonify({"success": False, "message": "Admin login required"}), 401

    quizzes = Quiz.query.order_by(Quiz.created_at.desc()).all()
    data = []
    for q in quizzes:
        data.append({
            "id": q.id,
            "title": q.title,
            "description": q.description or "",
            "questions": len(q.questions),
            "created_at": q.created_at.strftime("%d-%m-%Y %H:%M") if q.created_at else ""
        })

    return jsonify({"success": True, "quizzes": data})


# =====================================================
# PERFORMANCE / REPORTS
# =====================================================

@admin.route("/api/admin/performance", methods=["GET"])
def performance():
    if not admin_login():
        return jsonify({"success": False, "message": "Admin login required"}), 401

    students = User.query.filter_by(role="student").all()
    data = []
    for user in students:
        perf = Performance.query.filter_by(student_id=user.id).first()
        data.append({
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "progress": perf.learning_progress if perf else 0,
            "score": perf.quiz_score if perf else 0,
            "completed_tasks": perf.completed_tasks if perf else 0,
            "total_tasks": perf.total_tasks if perf else 0
        })

    return jsonify({"success": True, "performance": data})


# =====================================================
# SYSTEM ACTIVITY
# =====================================================

@admin.route("/api/admin/activity", methods=["GET"])
def activity():
    if not admin_login():
        return jsonify({"success": False, "message": "Admin login required"}), 401

    activity_records = StudentActivity.query.order_by(
        StudentActivity.created_at.desc()
    ).limit(100).all()

    data = []
    for a in activity_records:
        user = User.query.get(a.student_id)
        data.append({
            "id": a.id,
            "student": user.name if user else "Unknown",
            "activity_type": a.activity_type or "",
            "detail": a.detail or "",
            "created_at": a.created_at.strftime("%d-%m-%Y %H:%M") if a.created_at else ""
        })

    return jsonify({"success": True, "activity": data})


# =====================================================
# REPORTS (aggregated)
# =====================================================

@admin.route("/api/admin/reports", methods=["GET"])
def reports():
    if not admin_login():
        return jsonify({"success": False, "message": "Admin login required"}), 401

    report = {
        "students": User.query.filter_by(role="student").count(),
        "faculty": User.query.filter_by(role="faculty").count(),
        "uploads": UploadedFile.query.count(),
        "notes": Notes.query.count(),
        "summaries": Summary.query.count(),
        "quizzes": Quiz.query.count(),
        "quiz_results": QuizResult.query.count(),
        "attendance": Attendance.query.count(),
        "activity": StudentActivity.query.count(),
        "web_usage": WebUsage.query.count(),
        "syllabus": Syllabus.query.count(),
        "materials": FacultyUpload.query.count()
    }

    return jsonify({"success": True, "report": report})


# =====================================================
# DELETE USER (admin management)
# =====================================================

@admin.route("/api/admin/user/<int:user_id>", methods=["DELETE"])
def delete_user(user_id):
    if not admin_login():
        return jsonify({"success": False, "message": "Admin login required"}), 401

    user = User.query.get(user_id)
    if not user:
        return jsonify({"success": False, "message": "User not found"}), 404

    if user.role == "admin":
        return jsonify({"success": False, "message": "Cannot delete an admin account"}), 400

    try:
        # -------------------------------------------------
        # Delete all role-related / student-related records
        # so reports and statistics always reflect current data.
        # -------------------------------------------------
        Performance.query.filter_by(student_id=user_id).delete()
        StudentProfile.query.filter_by(user_id=user_id).delete()
        FacultyProfile.query.filter_by(user_id=user_id).delete()
        UploadedFile.query.filter_by(user_id=user_id).delete()
        Summary.query.filter_by(user_id=user_id).delete()
        Notes.query.filter_by(user_id=user_id).delete()
        QuizResult.query.filter_by(student_id=user_id).delete()
        Attendance.query.filter(
            db.or_(
                Attendance.student_id == user_id,
                Attendance.marked_by == user_id
            )
        ).delete()
        StudentActivity.query.filter_by(student_id=user_id).delete()
        WebUsage.query.filter_by(student_id=user_id).delete()
        ChatHistory.query.filter_by(user_id=user_id).delete()
        Syllabus.query.filter_by(faculty_id=user_id).delete()
        FacultyUpload.query.filter_by(faculty_id=user_id).delete()

        # -------------------------------------------------
        # For faculty users, also remove quizzes they created
        # (and their questions + results) to avoid orphan data.
        # -------------------------------------------------
        if user.role == "faculty":
            created_quiz_ids = [
                q.id for q in Quiz.query.filter_by(created_by=user_id).all()
            ]
            if created_quiz_ids:
                QuizResult.query.filter(
                    QuizResult.quiz_id.in_(created_quiz_ids)
                ).delete(synchronize_session=False)
                QuizQuestion.query.filter(
                    QuizQuestion.quiz_id.in_(created_quiz_ids)
                ).delete(synchronize_session=False)
                Quiz.query.filter(
                    Quiz.id.in_(created_quiz_ids)
                ).delete(synchronize_session=False)

        if user.role == "student":
            created_quiz_ids = [
                q.id for q in Quiz.query.filter_by(created_by=user_id).all()
            ]
            if created_quiz_ids:
                QuizResult.query.filter(
                    QuizResult.quiz_id.in_(created_quiz_ids)
                ).delete(synchronize_session=False)
                QuizQuestion.query.filter(
                    QuizQuestion.quiz_id.in_(created_quiz_ids)
                ).delete(synchronize_session=False)
                Quiz.query.filter(
                    Quiz.id.in_(created_quiz_ids)
                ).delete(synchronize_session=False)

        db.session.delete(user)
        db.session.commit()
        return jsonify({
            "success": True,
            "message": f"{user.role.title()} account and all related data deleted successfully",
            "deleted_user_id": user_id,
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({"success": False, "message": str(e)}), 500


# =====================================================
# HEALTH CHECK
# =====================================================

@admin.route("/api/admin/health", methods=["GET"])
def health():
    return jsonify({"success": True, "service": "Admin Dashboard", "status": "Running"})


# =====================================================
# END OF backend/admin_routes.py
# =====================================================
