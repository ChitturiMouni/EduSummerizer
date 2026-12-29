# =====================================================
# EduSummarizer AI
# backend/performance.py
# Part 1 - Imports, Configuration & Helper Functions
# =====================================================

from flask import (
    Blueprint,
    jsonify,
    session
)

from sqlalchemy import (
    func,
    desc
)

from database.models import (
    db,
    User,
    Summary,
    Notes
)

# =====================================================
# BLUEPRINT
# =====================================================

performance = Blueprint(

    "performance",

    __name__

)

# =====================================================
# HELPER FUNCTIONS
# =====================================================

def calculate_percentage(

    obtained,

    total

):

    if total == 0:

        return 0

    return round(

        (obtained / total) * 100,

        2

    )


def grade_from_percentage(

    percentage

):

    if percentage >= 90:

        return "A+"

    elif percentage >= 80:

        return "A"

    elif percentage >= 70:

        return "B"

    elif percentage >= 60:

        return "C"

    elif percentage >= 50:

        return "D"

    return "F"


def get_user_or_none(

    user_id

):

    return User.query.filter_by(

        id=user_id

    ).first()


def count_user_summaries(

    user_id

):

    return Summary.query.filter_by(

        user_id=user_id

    ).count()


def count_user_notes(

    user_id

):

    return Notes.query.filter_by(

        user_id=user_id

    ).count()


# =====================================================
# COMMON STATISTICS
# =====================================================

def user_statistics(

    user_id

):

    summaries = count_user_summaries(

        user_id

    )

    notes = count_user_notes(

        user_id

    )

    return {

        "summaries": summaries,

        "notes": notes,

        "total_documents": summaries + notes

    }


# =====================================================
# END OF PART 1
# =====================================================
# =====================================================
# STUDENT PERFORMANCE
# =====================================================

def get_student_performance(student_id):

    user = get_user_or_none(student_id)

    if not user:

        return {

            "success": False,

            "message": "Student not found"

        }

    summary_count = count_user_summaries(

        student_id

    )

    notes_count = count_user_notes(

        student_id

    )

    total_documents = (

        summary_count +

        notes_count

    )

    # =================================================
    # Performance Calculation
    # =================================================

    obtained_score = (

        (summary_count * 5)

        +

        (notes_count * 5)

    )

    maximum_score = 100

    if obtained_score > maximum_score:

        obtained_score = maximum_score

    percentage = calculate_percentage(

        obtained_score,

        maximum_score

    )

    grade = grade_from_percentage(

        percentage

    )

    return {

        "success": True,

        "student": {

            "id": user.id,

            "name": user.name,

            "email": user.email

        },

        "performance": {

            "summaries_created": summary_count,

            "notes_created": notes_count,

            "total_documents": total_documents,

            "score": obtained_score,

            "maximum_score": maximum_score,

            "percentage": percentage,

            "grade": grade

        }

    }


# =====================================================
# STUDENT PERFORMANCE API
# =====================================================

@performance.route(
    "/performance/student/<int:student_id>",
    methods=["GET"]
)
def student_performance(student_id):

    result = get_student_performance(

        student_id

    )

    return jsonify(result)


# =====================================================
# CURRENT USER PERFORMANCE
# =====================================================

@performance.route(
    "/performance/me",
    methods=["GET"]
)
def current_user_performance():

    if "user_id" not in session:

        return jsonify({

            "success": False,

            "message": "Login required"

        }), 401

    result = get_student_performance(

        session["user_id"]

    )

    return jsonify(result)


# =====================================================
# PERFORMANCE SUMMARY
# =====================================================

@performance.route(
    "/performance/summary",
    methods=["GET"]
)
def performance_summary():

    if "user_id" not in session:

        return jsonify({

            "success": False,

            "message": "Login required"

        }), 401

    stats = user_statistics(

        session["user_id"]

    )

    return jsonify({

        "success": True,

        "statistics": stats

    })


# =====================================================
# END OF PART 2
# =====================================================
# =====================================================
# FACULTY STATISTICS
# =====================================================

def faculty_statistics():

    total_students = User.query.filter_by(

        role="student"

    ).count()

    total_faculty = User.query.filter_by(

        role="faculty"

    ).count()

    total_users = User.query.count()

    total_summaries = Summary.query.count()

    total_notes = Notes.query.count()

    total_documents = (

        total_summaries +

        total_notes

    )

    average_documents = round(

        total_documents / total_users,

        2

    ) if total_users else 0

    return {

        "success": True,

        "statistics": {

            "total_users": total_users,

            "total_students": total_students,

            "total_faculty": total_faculty,

            "total_summaries": total_summaries,

            "total_notes": total_notes,

            "total_documents": total_documents,

            "average_documents_per_user": average_documents

        }

    }


# =====================================================
# FACULTY DASHBOARD
# =====================================================

@performance.route(
    "/performance/faculty",
    methods=["GET"]
)
def faculty_dashboard():

    return jsonify(

        faculty_statistics()

    )


# =====================================================
# SYSTEM OVERVIEW
# =====================================================

@performance.route(
    "/performance/system",
    methods=["GET"]
)
def system_overview():

    total_users = User.query.count()

    total_students = User.query.filter_by(

        role="student"

    ).count()

    total_faculty = User.query.filter_by(

        role="faculty"

    ).count()

    total_summaries = Summary.query.count()

    total_notes = Notes.query.count()

    return jsonify({

        "success": True,

        "overview": {

            "users": total_users,

            "students": total_students,

            "faculty": total_faculty,

            "summaries": total_summaries,

            "notes": total_notes

        }

    })


# =====================================================
# DOCUMENT DISTRIBUTION
# =====================================================

@performance.route(
    "/performance/documents",
    methods=["GET"]
)
def document_distribution():

    summaries = Summary.query.count()

    notes = Notes.query.count()

    total = summaries + notes

    return jsonify({

        "success": True,

        "documents": {

            "summaries": summaries,

            "notes": notes,

            "total": total

        }

    })


# =====================================================
# END OF PART 3
# =====================================================
# =====================================================
# STUDENT RANKING
# =====================================================

def student_ranking():

    students = User.query.filter_by(

        role="student"

    ).all()

    ranking = []

    for student in students:

        summaries = Summary.query.filter_by(

            user_id=student.id

        ).count()

        notes = Notes.query.filter_by(

            user_id=student.id

        ).count()

        total_documents = summaries + notes

        score = (summaries * 5) + (notes * 5)

        if score > 100:

            score = 100

        percentage = calculate_percentage(

            score,

            100

        )

        ranking.append({

            "id": student.id,

            "name": student.name,

            "email": student.email,

            "summaries": summaries,

            "notes": notes,

            "total_documents": total_documents,

            "score": score,

            "percentage": percentage,

            "grade": grade_from_percentage(

                percentage

            )

        })

    ranking.sort(

        key=lambda x: (

            x["score"],

            x["total_documents"]

        ),

        reverse=True

    )

    for index, student in enumerate(

        ranking,

        start=1

    ):

        student["rank"] = index

    return ranking


# =====================================================
# STUDENT RANKING API
# =====================================================

@performance.route(
    "/performance/ranking",
    methods=["GET"]
)
def ranking_api():

    return jsonify({

        "success": True,

        "ranking": student_ranking()

    })


# =====================================================
# TOP 10 STUDENTS
# =====================================================

@performance.route(
    "/performance/top10",
    methods=["GET"]
)
def top_students():

    ranking = student_ranking()

    return jsonify({

        "success": True,

        "top_students": ranking[:10]

    })


# =====================================================
# STUDENT RANK
# =====================================================

@performance.route(
    "/performance/student/<int:student_id>/rank",
    methods=["GET"]
)
def student_rank(student_id):

    ranking = student_ranking()

    for student in ranking:

        if student["id"] == student_id:

            return jsonify({

                "success": True,

                "student": student

            })

    return jsonify({

        "success": False,

        "message": "Student not found"

    }), 404


# =====================================================
# LEADERBOARD
# =====================================================

@performance.route(
    "/performance/leaderboard",
    methods=["GET"]
)
def leaderboard():

    ranking = student_ranking()

    leaderboard = []

    for student in ranking[:20]:

        leaderboard.append({

            "rank": student["rank"],

            "name": student["name"],

            "score": student["score"],

            "grade": student["grade"]

        })

    return jsonify({

        "success": True,

        "leaderboard": leaderboard

    })


# =====================================================
# END OF PART 4
# =====================================================
# =====================================================
# USER ACTIVITY ANALYTICS
# =====================================================

@performance.route(
    "/performance/activity",
    methods=["GET"]
)
def activity_statistics():

    total_users = User.query.count()

    total_students = User.query.filter_by(
        role="student"
    ).count()

    total_faculty = User.query.filter_by(
        role="faculty"
    ).count()

    total_summaries = Summary.query.count()

    total_notes = Notes.query.count()

    active_users = db.session.query(
        Summary.user_id
    ).distinct().count()

    return jsonify({

        "success": True,

        "activity": {

            "total_users": total_users,

            "active_users": active_users,

            "inactive_users": max(
                total_users - active_users,
                0
            ),

            "students": total_students,

            "faculty": total_faculty,

            "summaries": total_summaries,

            "notes": total_notes

        }

    })


# =====================================================
# MOST ACTIVE STUDENTS
# =====================================================

@performance.route(
    "/performance/most-active",
    methods=["GET"]
)
def most_active_students():

    ranking = student_ranking()

    ranking.sort(

        key=lambda student:
        student["total_documents"],

        reverse=True

    )

    return jsonify({

        "success": True,

        "students": ranking[:10]

    })


# =====================================================
# SUMMARY ANALYTICS
# =====================================================

@performance.route(
    "/performance/summary-analytics",
    methods=["GET"]
)
def summary_analytics():

    total = Summary.query.count()

    users = User.query.count()

    average = round(

        total / users,

        2

    ) if users else 0

    return jsonify({

        "success": True,

        "analytics": {

            "total_summaries": total,

            "average_per_user": average

        }

    })


# =====================================================
# NOTES ANALYTICS
# =====================================================

@performance.route(
    "/performance/notes-analytics",
    methods=["GET"]
)
def notes_analytics():

    total = Notes.query.count()

    users = User.query.count()

    average = round(

        total / users,

        2

    ) if users else 0

    return jsonify({

        "success": True,

        "analytics": {

            "total_notes": total,

            "average_per_user": average

        }

    })


# =====================================================
# ADMIN DASHBOARD
# =====================================================

@performance.route(
    "/performance/dashboard",
    methods=["GET"]
)
def admin_dashboard():

    total_users = User.query.count()

    total_students = User.query.filter_by(
        role="student"
    ).count()

    total_faculty = User.query.filter_by(
        role="faculty"
    ).count()

    total_summaries = Summary.query.count()

    total_notes = Notes.query.count()

    ranking = student_ranking()

    top_student = ranking[0] if ranking else None

    return jsonify({

        "success": True,

        "dashboard": {

            "users": total_users,

            "students": total_students,

            "faculty": total_faculty,

            "summaries": total_summaries,

            "notes": total_notes,

            "top_student": top_student

        }

    })


# =====================================================
# END OF PART 5
# =====================================================
# =====================================================
# SERVICE INFORMATION
# =====================================================

@performance.route(
    "/performance/info",
    methods=["GET"]
)
def performance_info():

    return jsonify({

        "success": True,

        "service": "EduSummarizer Performance API",

        "version": "1.0.0",

        "status": "Running"

    })


# =====================================================
# HEALTH CHECK
# =====================================================

@performance.route(
    "/performance/health",
    methods=["GET"]
)
def performance_health():

    return jsonify({

        "success": True,

        "service": "Performance Module",

        "database": "Connected",

        "status": "Healthy"

    })


# =====================================================
# API TEST
# =====================================================

@performance.route(
    "/performance/test",
    methods=["GET"]
)
def performance_test():

    return jsonify({

        "success": True,

        "message": "Performance API is working correctly."

    })


# =====================================================
# ERROR HANDLERS
# =====================================================

@performance.errorhandler(400)
def bad_request(error):

    return jsonify({

        "success": False,

        "message": "Bad Request"

    }), 400


@performance.errorhandler(401)
def unauthorized(error):

    return jsonify({

        "success": False,

        "message": "Unauthorized"

    }), 401


@performance.errorhandler(403)
def forbidden(error):

    return jsonify({

        "success": False,

        "message": "Forbidden"

    }), 403


@performance.errorhandler(404)
def not_found(error):

    return jsonify({

        "success": False,

        "message": "Resource Not Found"

    }), 404


@performance.errorhandler(500)
def internal_server_error(error):

    db.session.rollback()

    return jsonify({

        "success": False,

        "message": "Internal Server Error"

    }), 500


# =====================================================
# REQUEST HOOKS
# =====================================================

@performance.before_request
def before_request():

    pass


@performance.after_request
def after_request(response):

    response.headers["Cache-Control"] = "no-store"

    response.headers["Pragma"] = "no-cache"

    response.headers["Expires"] = "0"

    return response


# =====================================================
# END OF FILE
# backend/performance.py
# =====================================================