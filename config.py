# =====================================================
# EduSummerizer Configuration
# config.py
# =====================================================

import os
from datetime import timedelta

from dotenv import load_dotenv

# Load the environment file beside this module so the app always uses the
# workspace configuration, even when launched from another directory.
PROJECT_ENV_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
# Deployment environment variables must win over a local .env file. This is
# especially important on Vercel where DATABASE_URI and credentials are set
# in the platform configuration.
load_dotenv(PROJECT_ENV_FILE, override=False)


class Config:

    # ===============================
    # Flask Settings
    # ===============================

    SECRET_KEY = os.getenv(
        "SECRET_KEY",
        "edusummerizer-dev-secret-key-change-me"
    )

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.getenv(
        "SESSION_COOKIE_SECURE",
        "1" if os.getenv("VERCEL") == "1" else "0",
    ).strip().lower() in ("1", "true", "yes", "on")
    SESSION_REFRESH_EACH_REQUEST = True
    PERMANENT_SESSION_LIFETIME = timedelta(days=30)
    PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "").strip()

    # ===============================
    # Database
    # ===============================

    BASE_DIR = os.path.abspath(
        os.path.dirname(__file__)
    )

    IS_VERCEL = os.getenv("VERCEL") == "1"
    RUNTIME_DATA_DIR = "/tmp" if IS_VERCEL else BASE_DIR
    CONFIGURED_DATABASE_URI = (
        os.getenv("EDUSUMMERIZER_DATABASE_URI", "").strip()
        or os.getenv("MYSQL_DATABASE_URI", "").strip()
        or os.getenv("MYSQL_DATABASE_URL", "").strip()
        or os.getenv("MYSQL_URL", "").strip()
        or os.getenv("DATABASE_URL", "").strip()
        or os.getenv("POSTGRES_URL", "").strip()
        or os.getenv("POSTGRES_PRISMA_URL", "").strip()
        or os.getenv("NEON_DATABASE_URL", "").strip()
    )
    if CONFIGURED_DATABASE_URI.startswith("mysql://"):
        CONFIGURED_DATABASE_URI = CONFIGURED_DATABASE_URI.replace(
            "mysql://", "mysql+pymysql://", 1
        )
    elif CONFIGURED_DATABASE_URI.startswith("postgres://"):
        CONFIGURED_DATABASE_URI = CONFIGURED_DATABASE_URI.replace(
            "postgres://", "postgresql+psycopg://", 1
        )
    elif CONFIGURED_DATABASE_URI.startswith("postgresql://"):
        CONFIGURED_DATABASE_URI = CONFIGURED_DATABASE_URI.replace(
            "postgresql://", "postgresql+psycopg://", 1
        )
    DEFAULT_DATABASE_PATH = (
        "/tmp/edusummerizer.db"
        if IS_VERCEL
        else os.path.join(BASE_DIR, "database", "edusummerizer.db")
    )
    SQLALCHEMY_DATABASE_URI = CONFIGURED_DATABASE_URI or (
        "sqlite:///" + DEFAULT_DATABASE_PATH
    )
    DATABASE_IS_EPHEMERAL = IS_VERCEL and not CONFIGURED_DATABASE_URI

    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # ===============================
    # Upload Settings
    # ===============================

    DEFAULT_UPLOAD_FOLDER = (
        "/tmp/uploads"
        if IS_VERCEL
        else os.path.join(BASE_DIR, "uploads")
    )
    UPLOAD_FOLDER = (
        os.getenv("EDUSUMMERIZER_UPLOAD_FOLDER", "").strip()
        or DEFAULT_UPLOAD_FOLDER
    )

    MAX_CONTENT_LENGTH = 100 * 1024 * 1024

    ALLOWED_EXTENSIONS = {
        # Documents
        "pdf",
        "docx",
        "ppt",
        "pptx",
        "txt",
        # Excel
        "xls",
        "xlsx",
        # Images
        "png",
        "jpg",
        "jpeg",
        # Video
        "mp4",
        "avi",
        "mkv"
    }

# ===============================
    # AI Configuration
    # ===============================

    OPENAI_API_KEY = os.getenv(
        "OPENAI_API_KEY",
        ""
    )

    GROQ_API_KEY = os.getenv(
        "GROQ_API_KEY",
        ""
    )

    BLACKBOX_API_KEY = os.getenv(
        "BLACKBOX_API_KEY",
        ""
    )

    # Provider endpoint for the OpenAI-compatible client.
    # Defaults to Groq. For Blackbox, use:
    # OPENAI_BASE_URL=https://enterprise.blackbox.ai/v1
    # BLACKBOX_API_KEY=<your Blackbox API key>
    # For official OpenAI set OPENAI_BASE_URL=https://api.openai.com/v1
    # and use an `sk-` key in .env.
    OPENAI_BASE_URL = os.getenv(
        "OPENAI_BASE_URL",
        "https://api.groq.com/openai/v1"
    )

    AI_MODEL = os.getenv(
        "AI_MODEL",
        "blackboxai/nvidia/nemotron-3-ultra"
        if "blackbox.ai" in OPENAI_BASE_URL
        else "qwen/qwen3.8-27b"
        if "groq.com" in OPENAI_BASE_URL
        else "gpt-4o-mini"
    )

    # ===============================
    # Language Support
    # ===============================

    SUPPORTED_LANGUAGES = [
        "English",
        "Telugu",
        "Hindi",
        "Tamil",
        "Kannada",
        "Malayalam",
        "Marathi",
    ]

# ===============================
    # Email Settings
    # These are configurable via .env so any SMTP provider can be used
    # (Gmail, Outlook, Yahoo, Zoho, custom SMTP, etc.).
    #
    # Gmail example:
    #   MAIL_SERVER=smtp.gmail.com
    #   MAIL_PORT=587
    #   MAIL_USE_TLS=true
    #   MAIL_USERNAME=you@gmail.com
    #   MAIL_PASSWORD=<16-char App Password>
    #
    # Outlook example:
    #   MAIL_SERVER=smtp.office365.com
    #   MAIL_PORT=587
    #   MAIL_USE_TLS=true
    #   MAIL_USERNAME=you@outlook.com
    #   MAIL_PASSWORD=<password>
    # ===============================

    MAIL_SERVER = os.getenv(
        "MAIL_SERVER",
        "smtp.gmail.com"
    )

    MAIL_PORT = int(
        os.getenv(
            "MAIL_PORT",
            "587"
        )
    )

    MAIL_USE_TLS = os.getenv(
        "MAIL_USE_TLS",
        "true"
    ).strip().lower() in ("true", "1", "yes", "on")

    MAIL_USERNAME = os.getenv(
        "MAIL_USERNAME",
        ""
    )

    MAIL_PASSWORD = os.getenv(
        "MAIL_PASSWORD",
        ""
    )

    CONTACT_RECIPIENT = os.getenv(
        "CONTACT_RECIPIENT",
        "edusummarizer.ai@gmail.com"
    )

    # ===============================
    # Debug / Testing Mode
    # When enabled, the forgot-password endpoint returns the generated OTP
    # in the API response so the full reset flow can be tested end-to-end
    # even when live SMTP delivery fails (e.g. invalid app password).
    # Set to "true"/"1" in .env to enable.
    # ===============================

    MAIL_DEBUG_OTP = os.getenv(
        "MAIL_DEBUG_OTP",
        "false"
    ).strip().lower() in ("true", "1", "yes", "on")

    # ===============================
    # Login Credentials Configuration
    # (kept in the backend, never in frontend HTML/JS)
    # ===============================

    # Every Faculty account also accepts a configured password.
    FACULTY_LOGIN_PASSWORD = os.getenv(
        "FACULTY_LOGIN_PASSWORD",
        "EduSummerizer@0987654321"
    )

    # Admin account credentials (email is the login identifier).
    ADMIN_EMAIL = os.getenv(
        "ADMIN_EMAIL",
        "admin@example.com"
    )

    ADMIN_NAME = os.getenv(
        "ADMIN_NAME",
        "Administrator"
    )

    ADMIN_PASSWORD = os.getenv(
        "ADMIN_PASSWORD",
        ""
    )

    # ===============================
    # Google OAuth / Sign-In
    # ===============================

    GOOGLE_CLIENT_ID = os.getenv(
        "GOOGLE_CLIENT_ID",
        ""
    )

    # ===============================
    # Session Settings
    # ===============================

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_REFRESH_EACH_REQUEST = True
    PERMANENT_SESSION_LIFETIME = timedelta(seconds=86400)
