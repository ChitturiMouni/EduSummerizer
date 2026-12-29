# =====================================================
# EduSummerizer Main Flask Application
# app.py
# =====================================================

import os
import re
from io import BytesIO

import qrcode
from flask import (
    Flask,
    current_app,
    render_template,
    redirect,
    request,
    session,
    jsonify,
    url_for,
    abort,
    send_file,
    send_from_directory
)

from flask_cors import CORS  # type: ignore[reportMissingModuleSource]
from config import Config

from database.models import (
    db,
    User,
    StudentProfile,
    FacultyProfile
)

from backend.auth import (
    auth,
    ADMIN_EMAIL,
    find_user_by_email,
    record_login_failure,
    record_login_success
)
from backend.student_routes import student
from backend.faculty_routes import faculty
from backend.admin_routes import admin
from routes.api_routes import api
from backend.summarizer import summarizer
from backend.notes_generator import notes_generator
from backend.chatbot import chatbot
from backend.performance import performance
from backend.quiz_generator import quiz_generator
from backend.flashcards import flashcards
from backend.study_pack import study_pack


# =====================================================
# CREATE APPLICATION
# =====================================================

app = Flask(
    __name__,
    template_folder="templates",
    static_folder="static"
)


# =====================================================
# CONFIGURATION
# =====================================================

app.config.from_object(Config)
app.secret_key = app.config["SECRET_KEY"]
app.config["SESSION_COOKIE_SAMESITE"] = app.config.get("SESSION_COOKIE_SAMESITE", "Lax")

if app.config.get("DATABASE_IS_EPHEMERAL"):
    # Serverless deployments can start on the temporary filesystem, but
    # persistent account storage requires EDUSUMMERIZER_DATABASE_URI.
    # Do not prevent the application from serving a health-check or homepage;
    # operators can see the storage state through /health.
    app.logger.warning(
        "EDUSUMMERIZER_DATABASE_URI is not configured; Vercel uses temporary SQLite storage."
    )


# =====================================================
# MAKE CONFIG AVAILABLE TO TEMPLATES
# =====================================================

@app.context_processor
def inject_config():

    return {
        "config": app.config
    }


@app.after_request
def inject_global_ui(response):
    """Attach shared language and assistant assets to rendered HTML pages."""
    if response.mimetype != "text/html":
        return response

    html = response.get_data(as_text=True)
    static_url = lambda path: url_for("static", filename=path)
    assets = ""
    if "static/css/chatbot.css" not in html:
        assets += f'<link rel="stylesheet" href="{static_url("css/chatbot.css")}">'
    if "static/js/language.js" not in html:
        assets += f'<script src="{static_url("js/language.js")}"></script>'
    if "static/js/chatbot.js" not in html:
        assets += f'<script src="{static_url("js/chatbot.js")}"></script>'
    if not assets:
        return response

    if "</head>" in html:
        html = html.replace("</head>", assets + "</head>", 1)
    else:
        html = html.replace("</body>", assets + "</body>", 1)
    response.set_data(html)
    return response


# =====================================================
# EXTENSIONS
# =====================================================

CORS(app)

db.init_app(app)

# =====================================================
# SESSION REFRESH
# =====================================================

@app.before_request
def refresh_session():
    public_api_paths = {
        "/api/index",
        "/health",
        "/api/health",
        "/api/auth/health",
        "/api/login",
        "/api/logout",
        "/api/register",
        "/api/check-email",
        "/api/google-login",
        "/api/forgot-password",
        "/api/languages",
        "/api/translate-ui",
        "/api/model/info",
        "/api/chat/health",
        "/api/chat",
        "/api/quiz/health",
        "/api/flashcards/health",
    }
    current_path = request.path.rstrip("/")

    if current_path == "/student/ai-tutor":
        abort(404)

    if request.path.startswith("/api/") and current_path not in public_api_paths:
        if "user_id" not in session:
            return jsonify({"success": False, "message": "Login required"}), 401

    if "user_id" in session:
        session.permanent = True
        session.modified = True

        user = User.query.get(session["user_id"])
        if user is None:
            # A stale session must not be used to expose account data. Faculty
            # list/detail routes still safely return an empty or unauthorized
            # scope because they re-check the faculty profile.
            if current_path.startswith("/api/faculty"):
                return None
            session.clear()
            return None

        session["role"] = user.role
        if not session.get("user_name") or session.get("user_name") != user.name:
            session["user_name"] = user.name
        session.modified = True

    protected_paths = ["/admin", "/student", "/faculty"]

    # Dashboard routes are role-locked. Logged users must stay in their own area
    # and a wrong-role user is redirected to the correct dashboard instead of
    # mixing roles or landing on the login screen.
    if current_path.startswith("/admin"):
        if "user_id" not in session or session.get("role") != "admin":
            return redirect(url_for("login"))

        if session.get("admin_verified") is not True:
            session.clear()
            return redirect(url_for("login"))

        admin_user = User.query.get(session["user_id"])
        if not admin_user or admin_user.email.lower() != ADMIN_EMAIL.lower():
            session.clear()
            return redirect(url_for("login"))

    if current_path.startswith("/student"):
        if "user_id" not in session:
            return redirect(url_for("login"))
        if session.get("role") != "student":
            role = session.get("role")
            if role == "faculty":
                return redirect(url_for("faculty_dashboard"))
            if role == "admin":
                return redirect(url_for("admin_dashboard"))
            return redirect(url_for("login"))

    if current_path.startswith("/faculty"):
        if "user_id" not in session:
            return redirect(url_for("login"))
        if session.get("role") != "faculty":
            role = session.get("role")
            if role == "student":
                return redirect(url_for("student_dashboard"))
            if role == "admin":
                return redirect(url_for("admin_dashboard"))
            return redirect(url_for("login"))


# =====================================================
# CREATE UPLOAD DIRECTORY
# =====================================================

if not os.path.exists(Config.UPLOAD_FOLDER):

    os.makedirs(Config.UPLOAD_FOLDER)


# =====================================================
# DATABASE INITIALIZATION
# =====================================================

with app.app_context():

    db.create_all()

    # -------------------------------------------------
    # Lightweight migration: add google_id column if missing
    # (db.create_all does not alter existing tables)
    # -------------------------------------------------

    from sqlalchemy import inspect as sa_inspect, text

    inspector = sa_inspect(db.engine)
    columns = [c["name"] for c in inspector.get_columns("users")]

    if "google_id" not in columns:
        db.session.execute(
            text("ALTER TABLE users ADD COLUMN google_id VARCHAR(100)")
        )
        db.session.commit()

    # -------------------------------------------------
    # General migration helper: add a column if missing
    # -------------------------------------------------
    def add_col_if_missing(table, col, col_def):
        existing = [c["name"] for c in sa_inspect(db.engine).get_columns(table)]
        if col not in existing:
            db.session.execute(
                text(f"ALTER TABLE {table} ADD COLUMN {col} {col_def}")
            )
            db.session.commit()
            print(f"[migrate] added {table}.{col}")

    add_col_if_missing("faculty_uploads", "college", "VARCHAR(150)")
    add_col_if_missing("faculty_uploads", "uploader_role", "VARCHAR(20) DEFAULT 'faculty'")

    # -------------------------------------------------
    # Migration 1: rename users.password -> password_hash
    # (Old schema used `password`; the model uses `password_hash`)
    # -------------------------------------------------
    user_cols = [c["name"] for c in sa_inspect(db.engine).get_columns("users")]

    if "password" in user_cols and "password_hash" not in user_cols:
        db.session.execute(
            text("ALTER TABLE users RENAME COLUMN password TO password_hash")
        )
        db.session.commit()
        print("[migrate] renamed users.password -> users.password_hash")

    # -------------------------------------------------
    # Migration 1b: drop leftover UNIQUE index on users.mobile
    # (old schema made mobile unique; the model allows shared/empty mobile)
    # -------------------------------------------------
    user_indexes = sa_inspect(db.engine).get_indexes("users")
    for idx in user_indexes:
        cols = idx.get("column_names", [])
        if cols == ["mobile"]:
            quoted_index = db.engine.dialect.identifier_preparer.quote(idx["name"])
            if db.engine.dialect.name == "mysql":
                db.session.execute(text(f"DROP INDEX {quoted_index} ON users"))
            else:
                db.session.execute(text(f"DROP INDEX {quoted_index}"))
            db.session.commit()
            print(f"[migrate] dropped unique index {idx['name']} on users.mobile")

    # -------------------------------------------------
    # Migration 2: reconcile student_profiles columns
    # -------------------------------------------------
    add_col_if_missing("student_profiles", "semester", "VARCHAR(20)")
    add_col_if_missing("student_profiles", "section", "VARCHAR(20)")
    add_col_if_missing("student_profiles", "college", "VARCHAR(150)")
    add_col_if_missing("student_profiles", "degree", "VARCHAR(80)")
    add_col_if_missing("student_profiles", "created_at", "DATETIME")

    # -------------------------------------------------
    # Migration 3: reconcile faculty_profiles columns
    # -------------------------------------------------
    add_col_if_missing("faculty_profiles", "designation", "VARCHAR(100)")
    add_col_if_missing("faculty_profiles", "specialization", "VARCHAR(200)")
    add_col_if_missing("faculty_profiles", "college", "VARCHAR(150)")
    add_col_if_missing("faculty_profiles", "created_at", "DATETIME")

    add_col_if_missing("users", "failed_login_attempts", "INTEGER DEFAULT 0")
    add_col_if_missing("users", "last_login_at", "DATETIME")
    add_col_if_missing("users", "is_blocked", "BOOLEAN DEFAULT 0")
    add_col_if_missing("users", "allow_reregistration", "BOOLEAN DEFAULT 0")

    # -------------------------------------------------
    # Migration 4: reconcile uploaded_files columns
    # (older schema used `uploaded_time` and had no `file_size`)
    # -------------------------------------------------
    add_col_if_missing("uploaded_files", "file_size", "INTEGER DEFAULT 0")
    uploaded_cols = [c["name"] for c in sa_inspect(db.engine).get_columns("uploaded_files")]
    if "uploaded_at" not in uploaded_cols and "uploaded_time" in uploaded_cols:
        db.session.execute(text("ALTER TABLE uploaded_files RENAME COLUMN uploaded_time TO uploaded_at"))
        db.session.commit()
        print("[migrate] renamed uploaded_files.uploaded_time -> uploaded_at")
    add_col_if_missing("uploaded_files", "uploaded_at", "DATETIME")

    # -------------------------------------------------
    # Migration 5: reconcile performance columns
    # (older schema used `last_updated` and had no `total_tasks`)
    # -------------------------------------------------
    add_col_if_missing("performance", "total_tasks", "INTEGER DEFAULT 0")
    add_col_if_missing("performance", "created_at", "DATETIME")
    perf_cols = [c["name"] for c in sa_inspect(db.engine).get_columns("performance")]
    if "updated_at" not in perf_cols and "last_updated" in perf_cols:
        db.session.execute(text("ALTER TABLE performance RENAME COLUMN last_updated TO updated_at"))
        db.session.commit()
        print("[migrate] renamed performance.last_updated -> updated_at")
    add_col_if_missing("performance", "updated_at", "DATETIME")

    # -------------------------------------------------
    # Migration 6: reconcile notes columns
    # (older schema stored content in `notes_content` only)
    # -------------------------------------------------
    add_col_if_missing("notes", "title", "VARCHAR(255) DEFAULT 'Untitled Notes'")
    add_col_if_missing("notes", "original_text", "TEXT")
    add_col_if_missing("notes", "generated_notes", "TEXT")
    add_col_if_missing("notes", "topic", "VARCHAR(255) DEFAULT ''")
    add_col_if_missing("notes", "prompt", "TEXT")
    add_col_if_missing("notes", "language", "VARCHAR(50) DEFAULT 'English'")
    add_col_if_missing("notes", "updated_at", "DATETIME")
    # copy legacy notes_content into the new NOT NULL columns if empty
    try:
        db.session.execute(
            text("UPDATE notes SET title = COALESCE(NULLIF(title,''), 'Untitled Notes'), "
                 "original_text = COALESCE(NULLIF(original_text,''), notes_content), "
                 "generated_notes = COALESCE(NULLIF(generated_notes,''), notes_content)")
        )
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        print(f"[migrate] notes backfill skipped: {e}")

    # -------------------------------------------------
    # Seed the default Admin account if it does not exist.
    # Seed a small set of demo student/faculty users so the admin
    # dashboard shows actual records when the database is otherwise empty.
    # Credentials are configured in config.py (backend only).
    # -------------------------------------------------
    admin_email = Config.ADMIN_EMAIL.lower()
    admin_password = (Config.ADMIN_PASSWORD or "").strip()
    admin_user = User.query.filter_by(email=admin_email).first()
    if admin_user is None:
        fallback_password = admin_password or "ChangeMe@123!"
        try:
            admin_user = User()
            admin_user.name = Config.ADMIN_NAME
            admin_user.email = admin_email
            admin_user.role = "admin"
            admin_user.set_password(fallback_password)
            db.session.add(admin_user)
            db.session.commit()
            print(f"[migrate] created default admin account: {admin_email}")
        except Exception as e:
            db.session.rollback()
            print(f"[migrate] could not create admin account: {e}")
    elif admin_user.name != Config.ADMIN_NAME:
        admin_user.name = Config.ADMIN_NAME
        db.session.commit()

    demo_students = [
        ("Aarav Kumar", "aarav.student@edusummerizer.com", "student"),
        ("Meera Reddy", "meera.student@edusummerizer.com", "student"),
        ("Karthik Nair", "karthik.student@edusummerizer.com", "student"),
    ]
    demo_faculty = [
        ("Dr. Ananya Sharma", "ananya.faculty@edusummerizer.com", "faculty"),
        ("Prof. Vivek Das", "vivek.faculty@edusummerizer.com", "faculty"),
    ]

    for name, email, role in demo_students + demo_faculty:
        existing = User.query.filter_by(email=email.lower()).first()
        if existing:
            continue
        try:
            user = User()
            user.name = name
            user.email = email.lower()
            user.role = role
            user.set_password("Password@123")
            db.session.add(user)
            db.session.flush()

            if role == "student":
                profile = StudentProfile()
                profile.user_id = user.id
                profile.department = "Computer Science"
                profile.year = "2nd Year"
                profile.semester = "Semester 3"
                db.session.add(profile)
            else:
                profile = FacultyProfile()
                profile.user_id = user.id
                profile.department = "Computer Science"
                profile.designation = "Professor"
                profile.specialization = "AI & Data Science"
                db.session.add(profile)

            db.session.commit()
            print(f"[migrate] created demo {role} account: {email.lower()}")
        except Exception as e:
            db.session.rollback()
            print(f"[migrate] could not create demo {role} account: {e}")


# =====================================================
# BLUEPRINT REGISTRATION
# =====================================================

app.register_blueprint(auth)

app.register_blueprint(student)

app.register_blueprint(faculty)

app.register_blueprint(admin)

app.register_blueprint(summarizer)

app.register_blueprint(notes_generator)

app.register_blueprint(chatbot)

app.register_blueprint(quiz_generator)

app.register_blueprint(flashcards)

app.register_blueprint(study_pack)

app.register_blueprint(performance)

app.register_blueprint(
    api,
    url_prefix="/api"
)


# =====================================================
# WEB PAGES
# =====================================================


@app.route("/")
def home():

    return render_template(
        "home.html",
        install_url=public_app_url("/install")
    )


def public_app_url(path="/"):
    configured_url = current_app.config.get("PUBLIC_BASE_URL", "").strip().rstrip("/")
    base_url = configured_url or request.url_root.rstrip("/")
    return base_url + path


@app.route("/app-qr.png")
def app_qr_code():
    image = qrcode.make(public_app_url("/install"))
    image_buffer = BytesIO()
    image.save(image_buffer, format="PNG")
    image_buffer.seek(0)

    return send_file(
        image_buffer,
        mimetype="image/png",
        as_attachment=request.args.get("download") == "1",
        download_name="edusummerizer-qr.png",
        max_age=0
    )


@app.route("/install")
def install_page():
    return render_template(
        "install.html",
        app_url=public_app_url("/")
    )


@app.route("/service-worker.js")
def service_worker():
    response = send_from_directory(
        app.static_folder,
        "service-worker.js",
        mimetype="application/javascript"
    )
    response.headers["Service-Worker-Allowed"] = "/"
    response.headers["Cache-Control"] = "no-cache"
    return response


@app.route("/home")
def home_redirect():

    # /home is not a separate page; redirect to the single home page
    return redirect("/")


@app.route("/features")
def features_page():

    return render_template(
        "features.html"
    )


@app.route("/about")
def about_page():

    return render_template(
        "about.html"
    )


@app.route("/support")
def support_page():

    return render_template(
        "support.html"
    )


@app.route("/summary")
def summary_page():

    return render_template(
        "summary.html"
    )


@app.route("/settings")
def settings_page():

    return render_template(
        "settings.html"
    )


@app.route("/notes")
def notes_page():

    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("role") != "student":
        if session.get("role") == "faculty":
            return redirect(url_for("faculty_dashboard"))
        if session.get("role") == "admin":
            return redirect(url_for("admin_dashboard"))
        return redirect(url_for("login"))

    return render_template(
        "notes.html"
    )


@app.route("/login", methods=["GET", "POST"])
def login():

    # Redirect already-authenticated users back to their dashboard.
    if "user_id" in session:
        role = session.get("role")
        if role == "faculty":
            return redirect(url_for("faculty_dashboard"))
        if role == "admin":
            return redirect(url_for("admin_dashboard"))
        return redirect(url_for("student_dashboard"))

    # -------------------------------------------------
    # Non-JS fallback for the email login form.
    # The normal flow uses fetch() to /api/login.
    # If JavaScript is disabled, this handles the
    # native form POST so the Login button still works.
    # -------------------------------------------------
    if request.method == "POST":

        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        role = (request.form.get("role") or "").strip().lower()

        if email == "" or password == "":
            return render_template(
                "login.html",
                error="Email and Password are required"
            )

        user = find_user_by_email(email)

        if user is None:
            return render_template(
                "login.html",
                error="User not found. Please register first."
            )

        if email.lower() == ADMIN_EMAIL.lower():
            admin_user = find_user_by_email(ADMIN_EMAIL)
            if admin_user is None:
                return render_template("login.html", error="Admin user not found. Please contact the system administrator."), 404
            if request.form.get("password") != Config.ADMIN_PASSWORD:
                return render_template("login.html", error="Invalid password"), 401
            session.permanent = True
            session["user_id"] = admin_user.id
            session["role"] = "admin"
            session["user_name"] = admin_user.name
            session["admin_verified"] = True
            session.modified = True
            return redirect(url_for("admin_dashboard"))

        if role and role not in ["student", "faculty", "admin"]:
            role = "student"

        if role and role != user.role and user.role != "admin":
            return render_template(
                "login.html",
                error=f"This account is registered as {user.role.title()}. Please select {user.role.title()} and try again."
            )

        if role == "admin" and email != ADMIN_EMAIL:
            return render_template("login.html", error="This account is not authorized for Admin access."), 403

        if user.is_blocked:
            if user.role == "faculty":
                return render_template("login.html", error="Faculty access is blocked. Admin approval is required."), 403
            return render_template("login.html", error="This account is temporarily blocked after too many failed login attempts."), 403

        # Faculty and admin legacy password checks use environment configuration.
        auth_ok = user.check_password(password)
        if user.role == "faculty" and not auth_ok:
            from config import Config as _Config
            faculty_password = (_Config.FACULTY_LOGIN_PASSWORD or "").strip()
            auth_ok = bool(faculty_password) and password == faculty_password
        if user.role == "admin" and not auth_ok:
            from config import Config as _Config
            admin_password = (_Config.ADMIN_PASSWORD or "").strip()
            auth_ok = bool(admin_password) and password == admin_password

        if not auth_ok:
            blocked = record_login_failure(user)
            if blocked:
                if user.role == "faculty":
                    error = "Faculty account blocked after too many failed attempts. Admin approval is required."
                else:
                    error = "This account is temporarily blocked after too many failed login attempts."
            else:
                error = "Invalid password"
            return render_template(
                "login.html",
                error=error
            ), 403 if blocked else 401

        record_login_success(user)
        session.clear()
        session.permanent = True
        session["user_id"] = user.id
        session["role"] = user.role
        session["user_name"] = user.name
        session["admin_verified"] = user.role == "admin"
        session.modified = True

        if user.role == "admin":
            return redirect(url_for("admin_dashboard"))
        if user.role == "faculty":
            return redirect(url_for("faculty_dashboard"))
        return redirect(url_for("student_dashboard"))

    return render_template(
        "login.html"
    )


@app.route("/register", methods=["GET", "POST"])
def register():

    # -------------------------------------------------
    # Non-JS fallback for the email register form.
    # The normal flow uses fetch() to /api/register.
    # -------------------------------------------------
    if request.method == "POST":

        name = (request.form.get("name") or "").strip()
        college_input = (request.form.get("college") or "").strip()
        from backend.utils import is_full_official_college_name, normalize_college
        college = normalize_college(college_input)
        department = (request.form.get("department") or "").strip()
        mobile = (request.form.get("mobile") or "").strip()
        email = (request.form.get("email") or "").strip().lower()
        roll_number = (request.form.get("roll_number") or "").strip()
        year = (request.form.get("year") or "").strip()
        password = request.form.get("password") or ""
        confirm_password = request.form.get("confirm_password") or ""
        role = (request.form.get("role") or "student").strip().lower()

        if role not in ["student", "faculty"]:
            role = "student"

        error = None

        if not name:
            error = "Name is required"
        elif not college:
            error = "College is required"
        elif not is_full_official_college_name(college_input):
            error = "Enter the full official college name (do not use abbreviations)."
        elif not mobile:
            error = "Mobile number is required"
        elif not email:
            error = "Email is required"
        elif not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            error = "Enter a valid email address"
        elif role == "student" and not department:
            error = "Department is required"
        elif role == "student" and not year:
            error = "Year is required"
        elif not password:
            error = "Password is required"
        elif password != confirm_password:
            error = "Passwords do not match"
        elif role == "faculty" and password != (Config.FACULTY_LOGIN_PASSWORD or "").strip():
            error = "Faculty registration requires the configured faculty password."
        else:
            from backend.auth import is_valid_password
            valid_password, password_message = is_valid_password(password)
            if not valid_password:
                error = password_message
            elif User.query.filter_by(email=email).first():
                error = "Email already registered"
            elif not re.fullmatch(r"[0-9]{10,15}", mobile.replace("+", "")):
                error = "Enter a valid mobile number"
            else:
                try:
                    user = User()
                    user.name = name
                    user.email = email
                    user.mobile = mobile
                    user.role = role
                    user.set_password(password)

                    db.session.add(user)
                    db.session.flush()

                    if role == "student":
                        from database.models import StudentProfile
                        profile = StudentProfile()
                        profile.user_id = user.id
                        profile.college = college
                        profile.department = department
                        profile.year = year
                        profile.roll_number = roll_number
                    else:
                        from database.models import FacultyProfile
                        profile = FacultyProfile()
                        profile.user_id = user.id
                        profile.college = college

                    db.session.add(profile)
                    db.session.commit()

                    return redirect(url_for("login"))

                except Exception as e:
                    db.session.rollback()
                    error = str(e)

        return render_template(
            "register.html",
            error=error
        )

    return render_template(
        "register.html"
    )


@app.route("/admin")
def admin_home():

    if "user_id" not in session or session.get("role") != "admin":
        return redirect(url_for("login"))

    if session.get("admin_verified") is not True:
        session.clear()
        return redirect(url_for("login"))

    admin_user = User.query.get(session.get("user_id"))
    if not admin_user or admin_user.email.lower() != ADMIN_EMAIL.lower():
        session.clear()
        return redirect(url_for("login"))

    return redirect("/admin/dashboard")


@app.route("/admin/dashboard")
def admin_dashboard():

    if "user_id" not in session or session.get("role") != "admin":
        return redirect("/login")

    if session.get("admin_verified") is not True:
        session.clear()
        return redirect("/login")

    admin_user = User.query.get(session.get("user_id"))
    if not admin_user or admin_user.email.lower() != ADMIN_EMAIL.lower():
        session.clear()
        return redirect("/login")

    return render_template(
        "admin/dashboard.html"
    )


@app.route("/student/dashboard")
def student_dashboard():

    if "user_id" not in session:
        return redirect(url_for("login"))

    # Role-based access: only students may view the student dashboard
    role = session.get("role")
    if role != "student":
        return redirect(url_for("login"))

    student_user = User.query.get(session.get("user_id"))
    profile = None
    if student_user:
        from database.models import StudentProfile
        profile = StudentProfile.query.filter_by(user_id=student_user.id).first()

    return render_template(
        "student_dashboard.html",
        student=student_user,
        profile=profile
    )


@app.route("/student/profile")
def student_profile_page():

    if "user_id" not in session:
        return redirect(url_for("login"))

    role = session.get("role")
    if role != "student":
        return redirect(url_for("login"))

    student_user = User.query.get(session.get("user_id"))
    profile = None
    if student_user:
        from database.models import StudentProfile
        profile = StudentProfile.query.filter_by(user_id=student_user.id).first()

    return render_template(
        "student_profile.html",
        student=student_user,
        profile=profile
    )


# -------------------------------------------------
# STUDENT DASHBOARD SUB-PAGES
# -------------------------------------------------


def _student_access():
    """Redirect non-logged-in or non-student users to login."""
    if "user_id" not in session:
        return True
    role = session.get("role")
    if role != "student":
        return True
    return False


@app.route("/student/summaries")
def student_summaries_page():

    if _student_access():
        return redirect(url_for("login"))

    return render_template(
        "student_summaries.html"
    )


@app.route("/student/notes")
def student_notes_page():

    if _student_access():
        return redirect(url_for("login"))

    return render_template(
        "student_notes.html"
    )


@app.route("/student/summarizer")
def student_summarizer_page():

    if _student_access():
        return redirect(url_for("login"))

    return render_template(
        "summary.html"
    )


@app.route("/student/syllabus-explanation")
def student_syllabus_explanation_page():

    if _student_access():
        return redirect(url_for("login"))

    return render_template(
        "student_syllabus_explanation.html"
    )


@app.route("/student/quiz")
def student_quiz_page():

    if _student_access():
        return redirect(url_for("login"))

    return render_template(
        "student_quiz.html"
    )


@app.route("/student/settings")
def student_settings_page():

    if _student_access():
        return redirect(url_for("login"))

    return render_template(
        "student_settings.html"
    )


@app.route("/student/uploads")
def student_uploads_page():

    if _student_access():
        return redirect(url_for("login"))

    return render_template(
        "upload.html"
    )


@app.route("/faculty/dashboard")
def faculty_dashboard():

    if "user_id" not in session:
        return redirect(url_for("login"))

    # Role-based access: only faculty may view the faculty dashboard
    role = session.get("role")
    if role != "faculty":
        return redirect(url_for("login"))

    return render_template(
        "faculty_dashboard.html"
    )


@app.route("/logout", methods=["GET", "POST"])
def logout():

    session.clear()

    response = redirect(url_for("login"))
    return response


# =====================================================
# HEALTH CHECK
# =====================================================

@app.route("/health")
def health():
    return jsonify({
        "status": "success",
        "message": "EduSummerizer server running",
        "persistent_storage": not app.config.get("DATABASE_IS_EPHEMERAL", False),
        "email_configured": bool(
            app.config.get("MAIL_USERNAME") and app.config.get("MAIL_PASSWORD")
        ),
        "admin_login_configured": bool(app.config.get("ADMIN_PASSWORD")),
        "runtime": "vercel" if os.getenv("VERCEL") == "1" else "local",
    })


# =====================================================
# ERROR HANDLING
# =====================================================

@app.errorhandler(404)
def not_found(error):

    return jsonify({
        "error": "Page not found"
    }), 404


@app.errorhandler(500)
def internal_error(error):

    return jsonify({
        "error": "Internal server error"
    }), 500


# =====================================================
# START SERVER
# =====================================================

if __name__ == "__main__":

    app.run(
        host="0.0.0.0",
        port=5000,
        debug=True
    )