# =====================================================
# EduSummerizer Authentication Module
# backend/auth.py
# =====================================================
# Roles: admin, faculty, student
# Authentication is email/password based (no mobile / OTP).
# Faculty accounts also accept the fixed faculty password.
# =====================================================

import random
import re
import time
from datetime import datetime

from sqlalchemy import func

import smtplib
import ssl
from email.message import EmailMessage

from flask import (
    Blueprint,
    request,
    jsonify,
    session,
    url_for
)

from config import Config
from database.models import (
    db,
    User,
    StudentProfile,
    FacultyProfile
)
from backend.utils import is_full_official_college_name, normalize_college

auth = Blueprint(
    "auth",
    __name__
)

# =====================================================
# Password-reset OTP storage (email based)
# =====================================================

otp_storage = {}

# =====================================================
# Helper Functions
# =====================================================

def send_mail(recipient, subject, body):
    if not Config.MAIL_USERNAME or not Config.MAIL_PASSWORD:
        raise RuntimeError("SMTP credentials are not configured")

    message = EmailMessage()
    message["From"] = Config.MAIL_USERNAME
    message["To"] = recipient
    message["Subject"] = subject
    message.set_content(body)

    with smtplib.SMTP(
        Config.MAIL_SERVER,
        Config.MAIL_PORT,
        timeout=15,
    ) as smtp:
        if Config.MAIL_USE_TLS:
            smtp.starttls(context=ssl.create_default_context())
        smtp.login(Config.MAIL_USERNAME, Config.MAIL_PASSWORD)
        smtp.send_message(message)


ADMIN_EMAIL = Config.ADMIN_EMAIL
MAX_FAILED_LOGINS = 5
DISPOSABLE_EMAIL_DOMAINS = {
    "10minutemail.com", "10minutemail.net", "emailondeck.com", "fakemail.net",
    "guerrillamail.com", "maildrop.cc", "mailinator.com", "sharklasers.com",
    "tempmail.com", "temp-mail.org", "throwawaymail.com", "yopmail.com"
}


def is_valid_registration_email(email):
    if not re.fullmatch(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+", email):
        return False, "Enter a valid email address"
    domain = email.rsplit("@", 1)[1].casefold()
    if domain in DISPOSABLE_EMAIL_DOMAINS:
        return False, "Disposable or temporary email addresses are not allowed"
    return True, ""


def is_valid_registration_mobile(mobile):
    if not re.fullmatch(r"(?:\+91)?[6-9][0-9]{9}", mobile):
        return False
    digits = mobile.removeprefix("+91")
    return len(set(digits)) > 1


def find_user_by_email(email):
    """Find an account regardless of email casing or stored whitespace."""
    normalized_email = str(email or "").strip().lower()
    return User.query.filter(func.lower(func.trim(User.email)) == normalized_email).first()


def normalize_mobile(mobile):
    """Normalize Indian mobile numbers for duplicate checks."""
    digits = re.sub(r"\D", "", str(mobile or ""))
    if len(digits) == 12 and digits.startswith("91"):
        return digits[2:]
    return digits


def find_user_by_mobile(mobile):
    normalized_mobile = normalize_mobile(mobile)
    if not normalized_mobile:
        return None
    users = User.query.filter(User.mobile.isnot(None)).all()
    return next(
        (user for user in users if normalize_mobile(user.mobile) == normalized_mobile),
        None,
    )


def find_student_by_roll_number(roll_number, exclude_user_id=None):
    normalized_roll = str(roll_number or "").strip().lower()
    if not normalized_roll:
        return None
    query = StudentProfile.query.filter(
        func.lower(func.trim(StudentProfile.roll_number)) == normalized_roll
    )
    if exclude_user_id is not None:
        query = query.filter(StudentProfile.user_id != exclude_user_id)
    return query.first()


def record_login_failure(user):
    user.failed_login_attempts = (user.failed_login_attempts or 0) + 1
    if user.failed_login_attempts >= MAX_FAILED_LOGINS:
        user.is_blocked = True
    db.session.commit()
    return user.is_blocked


def record_login_success(user):
    user.failed_login_attempts = 0
    user.last_login_at = datetime.utcnow()
    db.session.commit()


def is_valid_password(password):
    """Return (is_valid, message)."""
    if not isinstance(password, str):
        return False, "Password must be a string."

    if len(password) < 8:
        return False, "Password must be at least 8 characters long."

    if not re.search(r"[A-Z]", password):
        return False, "Password must contain at least one uppercase letter."

    if not re.search(r"[a-z]", password):
        return False, "Password must contain at least one lowercase letter."

    if not re.search(r"\d", password):
        return False, "Password must contain at least one digit."

    if not re.search(r"[^A-Za-z0-9]", password):
        return False, "Password must contain at least one special character."

    return True, "Password is valid."


def normalize_department(value):
    if value is None:
        return ""
    text = str(value).strip()
    if not text:
        return ""

    normalized = re.sub(r"\s+", " ", text).strip()
    aliases = {
        "aids": "Artificial Intelligence & Data Science",
        "aid": "Artificial Intelligence & Data Science",
        "ai & ds": "Artificial Intelligence & Data Science",
        "ai and ds": "Artificial Intelligence & Data Science",
        "artificial intelligence and data science": "Artificial Intelligence & Data Science",
        "artificial intelligence & data science": "Artificial Intelligence & Data Science",
        "data science": "Data Science",
        "machine learning": "Machine Learning",
        "cse": "Computer Science Engineering",
        "computer science engineering": "Computer Science Engineering",
        "computer science": "Computer Science",
        "ece": "Electronics & Communication Engineering",
        "electronics and communication engineering": "Electronics & Communication Engineering",
        "mech": "Mechanical Engineering",
        "mechanical engineering": "Mechanical Engineering"
    }

    key = normalized.lower()
    return aliases.get(key, normalized)


def normalize_degree(value):
    if value is None:
        return ""
    text = str(value).strip()
    if not text:
        return ""

    normalized = re.sub(r"\s+", " ", text).strip()
    aliases = {
        "inter": "Intermediate",
        "12th": "Intermediate",
        "12": "Intermediate",
        "btech": "B.Tech",
        "b tech": "B.Tech",
        "be": "B.E",
        "b.e": "B.E",
        "bcom": "B.Com",
        "b com": "B.Com",
        "bsc": "B.Sc",
        "b sc": "B.Sc",
        "mtech": "M.Tech",
        "m tech": "M.Tech",
        "mba": "MBA",
        "bca": "BCA",
        "mca": "MCA"
    }

    key = normalized.lower()
    return aliases.get(key, normalized)


def normalize_year(value):
    if value is None:
        return ""

    text = re.sub(r"\s+", " ", str(value).strip())
    if not text:
        return ""

    if re.fullmatch(r"\d+", text):
        return text

    match = re.fullmatch(r"(?i)(\d+)\s*(st|nd|rd|th)?\s*(year)?", text)
    if match:
        num = match.group(1)
        suffix = (match.group(2) or "").lower()
        if match.group(3):
            return f"{num}{suffix} Year" if suffix else f"{num} Year"
        return f"{num}{suffix}" if suffix else num

    match = re.search(r"(?i)(\d+)\s*(st|nd|rd|th)?\s*(year)?", text)
    if match:
        num = match.group(1)
        suffix = (match.group(2) or "").lower()
        if match.group(3):
            return f"{num}{suffix} Year" if suffix else f"{num} Year"
        return f"{num}{suffix}" if suffix else num

    number_match = re.search(r"\d+", text)
    if number_match:
        return number_match.group(0)

    return text


# =====================================================
# REGISTER USER
# =====================================================

@auth.route("/api/register", methods=["POST"])
def register():

    data = request.get_json()

    if not data:
        return jsonify({
            "success": False,
            "message": "Invalid request"
        }), 400

    name = data.get("name", "").strip()
    college_input = data.get("college", "")
    college = normalize_college(college_input)
    mobile = data.get("mobile", "").strip()
    email = data.get("email", "").strip().lower()
    password = data.get("password", "")
    confirm_password = data.get("confirm_password", password)
    requested_role = data.get("role", "student").strip().lower()

    if email.lower() == ADMIN_EMAIL.lower():
        return jsonify({
            "success": False,
            "message": "Admin account is reserved and cannot be registered. Use the admin login flow."
        }), 400

    if requested_role == "admin":
        return jsonify({
            "success": False,
            "message": "Registration is allowed only for student or faculty accounts. Use the admin login flow for admin access."
        }), 400

    from config import Config as _Config

    if password == (_Config.ADMIN_PASSWORD or "").strip():
        return jsonify({
            "success": False,
            "message": "The admin account cannot be registered. Use the admin login."
        }), 400

    if requested_role not in ("student", "faculty"):
        return jsonify({
            "success": False,
            "message": "Registration is allowed only for student or faculty accounts."
        }), 400

    faculty_password = (_Config.FACULTY_LOGIN_PASSWORD or "").strip()
    if requested_role == "faculty" and (
        not faculty_password or password != faculty_password
    ):
        return jsonify({
            "success": False,
            "message": "Faculty registration requires the configured faculty password."
        }), 400
    role = requested_role

    if not name:
        return jsonify({
            "success": False,
            "message": "Name is required"
        }), 400

    if not college:
        return jsonify({
            "success": False,
            "message": "College is required"
        }), 400

    if not is_full_official_college_name(college_input):
        return jsonify({
            "success": False,
            "message": "Enter the full official college name (do not use abbreviations)."
        }), 400

    if not mobile:
        return jsonify({
            "success": False,
            "message": "Mobile number is required"
        }), 400

    if not email:
        return jsonify({
            "success": False,
            "message": "Email is required"
        }), 400

    valid_email, email_message = is_valid_registration_email(email)
    if not valid_email:
        return jsonify({
            "success": False,
            "message": email_message
        }), 400

    if not password:
        return jsonify({
            "success": False,
            "message": "Password is required"
        }), 400

    if password != confirm_password:
        return jsonify({
            "success": False,
            "message": "Passwords do not match"
        }), 400

    valid_password, password_message = is_valid_password(password)
    if not valid_password:
        return jsonify({
            "success": False,
            "message": password_message
        }), 400

    if not is_valid_registration_mobile(mobile):
        return jsonify({
            "success": False,
            "message": "Enter a valid mobile number"
        }), 400

    existing = find_user_by_email(email)

    if existing:
        return jsonify({
            "success": False,
            "message": "This email is already registered. Please log in instead."
        }), 409

    existing_mobile = find_user_by_mobile(mobile)
    if existing_mobile:
        return jsonify({
            "success": False,
            "message": "This mobile number is already registered. Please use another number."
        }), 409

    department = ""
    year = ""
    degree = ""
    roll_number = ""
    if role == "student":
        department = normalize_department(data.get("department", ""))
        year = normalize_year(data.get("year", ""))
        degree = normalize_degree(data.get("degree", ""))
        roll_number = str(data.get("roll_number", "") or "").strip()
        if find_student_by_roll_number(roll_number):
            return jsonify({
                "success": False,
                "message": "This roll number is already registered. Please check it and try again."
            }), 409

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
            if not department:
                raise ValueError("Department is required")
            if not year:
                raise ValueError("Year is required")

            profile = StudentProfile()
            profile.user_id = user.id
            profile.college = college
            profile.department = department
            profile.year = year
            profile.degree = degree
            profile.roll_number = roll_number

        else:
            profile = FacultyProfile()
            profile.user_id = user.id
            profile.college = college

        db.session.add(profile)

        db.session.commit()

        return jsonify({
            "success": True,
            "message": "Registration successful. Please log in.",
            "user": {
                "id": user.id,
                "name": user.name,
                "email": user.email,
                "role": user.role,
                "college": college,
                "mobile": mobile
            }
        })

    except Exception as e:

        db.session.rollback()

        message = str(e)
        if "UNIQUE" in message.upper() or "DUPLICATE" in message.upper():
            message = "This account already exists. Please log in instead."
            return jsonify({
                "success": False,
                "message": message
            }), 409

        return jsonify({
            "success": False,
            "message": str(e)
        }), 500


# =====================================================
# CHECK EMAIL EXISTS
# =====================================================

@auth.route("/api/check-email", methods=["POST"])
def check_email():

    data = request.get_json()

    if not data:
        return jsonify({
            "success": False,
            "message": "Invalid request"
        }), 400

    email = data.get("email", "").strip().lower()

    if email == "":
        return jsonify({
            "success": False,
            "message": "Email required"
        }), 400

    exists = User.query.filter_by(
        email=email
    ).first()

    return jsonify({
        "success": True,
        "exists": exists is not None
    })


# =====================================================
# LOGIN
# =====================================================

@auth.route("/api/login", methods=["POST"])
def login():

    data = request.get_json()

    if not data:
        return jsonify({
            "success": False,
            "message": "Invalid request"
        }), 400

    email = data.get("email", "").strip().lower()
    password = data.get("password", "")
    role = data.get("role", "").strip().lower()

    if email == "" or password == "":
        return jsonify({
            "success": False,
            "message": "Email and Password are required"
        }), 400

    email = email.lower()
    admin_user = User.query.filter_by(email=ADMIN_EMAIL.lower()).first()

    if email == ADMIN_EMAIL.lower():
        if admin_user is None:
            return jsonify({
                "success": False,
                "message": "Admin user not found. Please contact the system administrator."
            }), 404

        if admin_user.is_blocked:
            return jsonify({
                "success": False,
                "message": "Admin account is blocked after too many failed login attempts."
            }), 403

        from config import Config as _Config
        admin_password = (_Config.ADMIN_PASSWORD or "").strip()
        if password != admin_password:
            blocked = record_login_failure(admin_user)
            return jsonify({
                "success": False,
                "message": "Admin account blocked after too many failed attempts." if blocked else "Invalid password",
                "blocked": blocked
            }), 403 if blocked else 401

        record_login_success(admin_user)
        session.permanent = True
        session["user_id"] = admin_user.id
        session["role"] = "admin"
        session["user_name"] = admin_user.name
        session["admin_verified"] = True
        session.modified = True

        return jsonify({
            "success": True,
            "message": "Login successful",
            "user": {
                "id": admin_user.id,
                "name": admin_user.name,
                "email": admin_user.email,
                "role": "admin"
            },
            "redirect": url_for("admin_dashboard")
        })

    user = find_user_by_email(email)

    if user is None:
        return jsonify({
            "success": False,
            "message": "User not found. Please register first."
        }), 404

    if role == "admin" and email != ADMIN_EMAIL.lower():
        return jsonify({
            "success": False,
            "message": "This account is not authorized for Admin access."
        }), 403

    if user.is_blocked:
        blocked_message = (
            "Faculty access is blocked. Admin approval is required."
            if user.role == "faculty" else
            "This account is temporarily blocked after too many failed login attempts."
        )
        return jsonify({
            "success": False,
            "message": blocked_message,
            "blocked": True
        }), 403

    if user.role == "student":
        profile = StudentProfile.query.filter_by(user_id=user.id).first()
        if not profile or not (profile.college or "").strip():
            return jsonify({
                "success": False,
                "message": "College details are required before login. Please update your profile.",
                "blocked": False
            }), 403

    if role and role not in ["student", "faculty", "admin"]:
        role = "student"

    if role and role != user.role and user.role != "admin":
        return jsonify({
            "success": False,
            "message": f"This account is registered as {user.role.title()}. Please select {user.role.title()} and try again."
        }), 404

    from config import Config as _Config

    auth_ok = user.check_password(password)

    if user.role == "admin" and not auth_ok:
        auth_ok = password == _Config.ADMIN_PASSWORD

    if user.role == "faculty" and not auth_ok:
        faculty_password = (_Config.FACULTY_LOGIN_PASSWORD or "").strip()
        auth_ok = bool(faculty_password) and password == faculty_password

    if not auth_ok:
        blocked = record_login_failure(user)
        if blocked:
            message = (
                "Faculty account blocked after too many failed attempts. Admin approval is required."
                if user.role == "faculty" else
                "This account is temporarily blocked after too many failed login attempts."
            )
        else:
            message = "Invalid password"
        return jsonify({
            "success": False,
            "message": message,
            "blocked": blocked
        }), 403 if blocked else 401

    if user.role == "faculty":
        faculty_profile = FacultyProfile.query.filter_by(user_id=user.id).first()
        if faculty_profile is None:
            faculty_profile = FacultyProfile()
            faculty_profile.user_id = user.id
            db.session.add(faculty_profile)
            db.session.commit()

    record_login_success(user)
    session.clear()
    session.permanent = True
    session["user_id"] = user.id
    session["role"] = user.role
    session["user_name"] = user.name
    session["admin_verified"] = user.role == "admin"
    session.modified = True

    redirect_url = url_for("student_dashboard")
    if user.role == "admin":
        redirect_url = url_for("admin_dashboard")
    elif user.role == "faculty":
        redirect_url = url_for("faculty_dashboard")

    return jsonify({
        "success": True,
        "message": "Login successful",
        "user": {
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "role": user.role
        },
        "redirect": redirect_url
    })


# =====================================================
# LOGOUT
# =====================================================

@auth.route("/api/logout", methods=["GET", "POST"])
def logout():

    session.clear()

    response = jsonify({
        "success": True,
        "message": "Logout successful"
    })
    return response


# =====================================================
# CURRENT USER
# =====================================================

@auth.route("/api/user", methods=["GET"])
def current_user():

    user_id = session.get("user_id")

    if not user_id:
        return jsonify({
            "logged_in": False
        })

    user = User.query.get(user_id)

    if user is None:
        session.clear()

        return jsonify({
            "logged_in": False
        })

    return jsonify({
        "logged_in": True,
        "user": {
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "role": user.role
        }
    })


# =====================================================
# CHANGE PASSWORD
# =====================================================

@auth.route("/api/change-password", methods=["POST"])
def change_password():

    if "user_id" not in session:
        return jsonify({
            "success": False,
            "message": "Login required"
        }), 401

    data = request.get_json()

    current_password = data.get("current_password", "")
    new_password = data.get("new_password", "")

    if current_password == "" or new_password == "":
        return jsonify({
            "success": False,
            "message": "Both passwords are required"
        }), 400

    valid_password, password_message = is_valid_password(new_password)
    if not valid_password:
        return jsonify({
            "success": False,
            "message": password_message
        }), 400

    user = User.query.get(session["user_id"])

    if user is None:
        session.clear()
        return jsonify({
            "success": False,
            "message": "User not found"
        }), 404

    if not user.check_password(current_password):
        return jsonify({
            "success": False,
            "message": "Current password is incorrect"
        }), 400

    user.set_password(new_password)

    db.session.commit()

    return jsonify({
        "success": True,
        "message": "Password changed successfully"
    })


# =====================================================
# UPDATE PROFILE (Student & Faculty)
# Lets the logged-in user edit their own details.
# =====================================================

@auth.route("/api/update-profile", methods=["POST"])
def update_profile():

    if "user_id" not in session:
        return jsonify({
            "success": False,
            "message": "Login required"
        }), 401

    data = request.get_json(silent=True)

    if not data:
        return jsonify({
            "success": False,
            "message": "Invalid request"
        }), 400

    user = User.query.get(session["user_id"])

    if not user:
        session.clear()
        return jsonify({
            "success": False,
            "message": "User not found"
        }), 404

    # ---------------- Core user fields ----------------
    name = (data.get("name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    mobile = (data.get("mobile") or "").strip()

    if name:
        user.name = name

    if mobile:
        if not re.fullmatch(r"[0-9]{10,15}", mobile.replace("+", "")):
            return jsonify({
                "success": False,
                "message": "Enter a valid mobile number"
            }), 400
        existing_mobile = find_user_by_mobile(mobile)
        if existing_mobile and existing_mobile.id != user.id:
            return jsonify({
                "success": False,
                "message": "Mobile number already in use by another account"
            }), 400
        user.mobile = mobile

    if email:
        # Prevent duplicate email (excluding self)
        existing = find_user_by_email(email)
        if existing and existing.id == user.id:
            existing = None
        if existing:
            return jsonify({
                "success": False,
                "message": "Email already in use by another account"
            }), 400
        user.email = email

    # ---------------- Role-specific profile fields ----------------
    try:
        if user.role == "student":
            profile = StudentProfile.query.filter_by(
                user_id=user.id
            ).first()
            if profile is None:
                profile = StudentProfile()
                profile.user_id = user.id
                db.session.add(profile)

            if "roll_number" in data:
                roll_number = (data.get("roll_number") or "").strip()
                existing_roll = find_student_by_roll_number(roll_number, exclude_user_id=user.id)
                if existing_roll:
                    return jsonify({
                        "success": False,
                        "message": "Roll number already in use by another student"
                    }), 400
                profile.roll_number = roll_number
            if "department" in data:
                profile.department = normalize_department(data.get("department") or "")
            if "degree" in data:
                profile.degree = normalize_degree(data.get("degree") or "")
            if "year" in data:
                profile.year = normalize_year(data.get("year") or "")
            if "semester" in data:
                profile.semester = (data.get("semester") or "").strip()
            if "section" in data:
                profile.section = (data.get("section") or "").strip()
            if "college" in data:
                college_input = str(data.get("college") or "").strip()
                if not is_full_official_college_name(college_input):
                    return jsonify({
                        "success": False,
                        "message": "Enter the full official college name (do not use abbreviations)."
                    }), 400
                profile.college = normalize_college(college_input)

        elif user.role == "faculty":
            profile = FacultyProfile.query.filter_by(
                user_id=user.id
            ).first()
            if profile is None:
                profile = FacultyProfile()
                profile.user_id = user.id
                db.session.add(profile)

            if "employee_id" in data:
                profile.employee_id = (data.get("employee_id") or "").strip()
            if "department" in data:
                profile.department = (data.get("department") or "").strip()
            if "designation" in data:
                profile.designation = (data.get("designation") or "").strip()
            if "specialization" in data:
                profile.specialization = (data.get("specialization") or "").strip()
            if "college" in data:
                college_input = str(data.get("college") or "").strip()
                if not is_full_official_college_name(college_input):
                    return jsonify({
                        "success": False,
                        "message": "Enter the full official college name (do not use abbreviations)."
                    }), 400
                profile.college = normalize_college(college_input)

        db.session.commit()

        session["user_name"] = user.name

        return jsonify({
            "success": True,
            "message": "Profile updated successfully",
            "user": {
                "id": user.id,
                "name": user.name,
                "email": user.email,
                "role": user.role
            }
        })

    except Exception as e:
        db.session.rollback()
        return jsonify({
            "success": False,
            "message": str(e)
        }), 500


# =====================================================
# SESSION STATUS
# =====================================================

@auth.route("/api/session", methods=["GET"])
def session_status():

    return jsonify({
        "success": True,
        "logged_in": "user_id" in session,
        "role": session.get("role"),
        "user_id": session.get("user_id")
    })


# =====================================================
# GOOGLE LOGIN
# =====================================================

@auth.route("/api/google-login", methods=["POST"])
def google_login():

    data = request.get_json()

    if not data:
        return jsonify({
            "success": False,
            "message": "Invalid request"
        }), 400

    google_id = data.get("google_id", "").strip()
    email = data.get("email", "").strip().lower()
    name = data.get("name", "").strip()
    role = data.get("role", "student").strip().lower()

    if role not in ["student", "faculty"]:
        role = "student"

    if not google_id or not email:
        return jsonify({
            "success": False,
            "message": "Google credentials are required"
        }), 400

    user = User.query.filter_by(
        google_id=google_id
    ).first()

    if user is None:
        user = User.query.filter_by(
            email=email
        ).first()

    if user is None:

        try:

            user = User()
            user.name = name or email.split("@")[0]
            user.email = email
            user.google_id = google_id
            user.role = role

            user.set_password("google-" + google_id)

            db.session.add(user)
            db.session.flush()

            if role == "student":

                profile = StudentProfile()
                profile.user_id = user.id

            else:

                profile = FacultyProfile()
                profile.user_id = user.id

            db.session.add(profile)

            db.session.commit()

        except Exception as e:

            db.session.rollback()

            return jsonify({
                "success": False,
                "message": str(e)
            }), 500

    else:

        if not user.google_id:
            user.google_id = google_id
            db.session.commit()

    session["user_id"] = user.id
    session["role"] = user.role
    session["user_name"] = user.name

    return jsonify({
        "success": True,
        "message": "Login successful",
        "redirect": (
            "/admin/dashboard"
            if user.role == "admin"
            else "/faculty/dashboard"
            if user.role == "faculty"
            else "/student/dashboard"
        )
    })


# =====================================================
# FORGOT PASSWORD
# =====================================================

@auth.route("/api/forgot-password", methods=["POST"])
def forgot_password():

    data = request.get_json()

    if not data:
        return jsonify({
            "success": False,
            "message": "Invalid request"
        }), 400

    email = data.get("email", "").strip().lower()

    if email == "":
        return jsonify({
            "success": False,
            "message": "Email is required"
        }), 400

    user = find_user_by_email(email)

    if not user:
        return jsonify({
            "success": False,
            "message": "User not found. Please register first."
        }), 404

    otp = str(random.randint(100000, 999999))

    otp_storage[email] = {
        "otp": otp,
        "time": time.time()
    }

    # -------------------------------------------------
    # Email delivery
    # -------------------------------------------------

    from config import Config as _Config

    debug_otp = _Config.MAIL_DEBUG_OTP

    if not _Config.MAIL_USERNAME or not _Config.MAIL_PASSWORD:
        if debug_otp:
            return jsonify({
                "success": True,
                "message": "OTP generated (email not configured)",
                "debug_otp": otp,
                "email_not_configured": True
            })

        return jsonify({
            "success": False,
            "message": "Password reset email is not configured. Set MAIL_USERNAME and MAIL_PASSWORD.",
            "email_not_configured": True
        }), 503

    try:

        send_mail(
            recipient=email,
            subject="EduSummerizer Password Reset",
            body=f"""
EduSummerizer Password Reset

Your OTP is:

{otp}

This OTP is valid for 5 minutes.

Do not share this OTP with anyone.
"""
        )

        response = {
            "success": True,
            "message": "Password reset OTP sent successfully"
        }

        # In debug mode, also return the OTP so the flow can be
        # completed even if the email inbox is not checked.
        if debug_otp:
            response["debug_otp"] = otp

        return jsonify(response)

    except Exception as e:

        print("[forgot-password] SMTP error:", e)

        return jsonify({
            "success": False,
            "message": "Unable to send the password reset email. Check the SMTP settings and try again.",
            "email_not_configured": False
        }), 502


# =====================================================
# RESET PASSWORD
# =====================================================

@auth.route("/api/reset-password", methods=["POST"])
def reset_password():

    data = request.get_json()

    if not data:
        return jsonify({
            "success": False,
            "message": "Invalid request"
        }), 400

    email = (data.get("email") or "").strip().lower()
    otp = str(data.get("otp") or "").strip()
    password = data.get("password") or ""

    if email == "" or otp == "" or password == "":
        return jsonify({
            "success": False,
            "message": "Email, OTP and Password are required"
        }), 400

    valid_password, password_message = is_valid_password(password)
    if not valid_password:
        return jsonify({
            "success": False,
            "message": password_message
        }), 400

    saved = otp_storage.get(email)

    if not saved:
        return jsonify({
            "success": False,
            "message": "OTP not found. Please request a new OTP."
        }), 400

    if time.time() - saved["time"] > 300:

        del otp_storage[email]

        return jsonify({
            "success": False,
            "message": "OTP expired. Please request a new OTP."
        }), 400

    if saved["otp"] != otp:

        return jsonify({
            "success": False,
            "message": "Invalid OTP"
        }), 400

    user = User.query.filter_by(email=email).first()

    if not user:

        del otp_storage[email]

        return jsonify({
            "success": False,
            "message": "User not found"
        }), 404

    user.set_password(password)

    db.session.commit()

    # OTP is single-use: delete it after a successful reset.
    del otp_storage[email]

    return jsonify({
        "success": True,
        "message": "Password reset successful"
    })


# =====================================================
# DELETE ACCOUNT
# =====================================================

@auth.route("/api/delete-account", methods=["DELETE"])
def delete_account():

    if "user_id" not in session:

        return jsonify({
            "success": False,
            "message": "Login required"
        }), 401

    user = User.query.get(session["user_id"])

    if not user:

        session.clear()

        return jsonify({
            "success": False,
            "message": "User not found"
        }), 404

    try:

        db.session.delete(user)
        db.session.commit()

        session.clear()

        return jsonify({
            "success": True,
            "message": "Account deleted successfully"
        })

    except Exception as e:

        db.session.rollback()

        return jsonify({
            "success": False,
            "message": str(e)
        }), 500


# =====================================================
# AUTH HEALTH CHECK
# =====================================================

@auth.route("/api/auth/health", methods=["GET"])
def auth_health():

    return jsonify({
        "success": True,
        "service": "Authentication",
        "status": "Running"
    })


# =====================================================
# END OF backend/auth.py
# =====================================================
