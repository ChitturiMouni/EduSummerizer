 # =====================================================
# EduSummerizer AI
# database/models.py
# PART 1
# =====================================================

from datetime import datetime

from flask_sqlalchemy import SQLAlchemy

from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)

# =====================================================
# SQLAlchemy
# =====================================================

db = SQLAlchemy()


# =====================================================
# USER MODEL
# =====================================================

class User(db.Model):

    __tablename__ = "users"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    name = db.Column(
        db.String(100),
        nullable=False
    )

    email = db.Column(
        db.String(120),
        unique=True,
        nullable=False,
        index=True
    )

    mobile = db.Column(
        db.String(20)
    )

    google_id = db.Column(
        db.String(100),
        nullable=True,
        index=True
    )

    password_hash = db.Column(
        db.String(255),
        nullable=False
    )

    role = db.Column(
        db.String(20),
        default="student"
    )

    failed_login_attempts = db.Column(
        db.Integer,
        default=0,
        nullable=False
    )

    last_login_at = db.Column(
        db.DateTime,
        nullable=True
    )

    is_blocked = db.Column(
        db.Boolean,
        default=False,
        nullable=False
    )

    allow_reregistration = db.Column(
        db.Boolean,
        default=False,
        nullable=False
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    # -------------------------
    # Relationships
    # -------------------------

    student_profile = db.relationship(
        "StudentProfile",
        backref="user",
        uselist=False,
        cascade="all, delete-orphan"
    )

    faculty_profile = db.relationship(
        "FacultyProfile",
        backref="user",
        uselist=False,
        cascade="all, delete-orphan"
    )

    uploaded_files = db.relationship(
        "UploadedFile",
        backref="user",
        lazy=True,
        cascade="all, delete-orphan"
    )

    summaries = db.relationship(
        "Summary",
        backref="user",
        lazy=True,
        cascade="all, delete-orphan"
    )

    notes = db.relationship(
        "Notes",
        backref="user",
        lazy=True,
        cascade="all, delete-orphan"
    )

    performances = db.relationship(
        "Performance",
        backref="student",
        lazy=True,
        cascade="all, delete-orphan"
    )

    chats = db.relationship(
        "ChatHistory",
        backref="user",
        lazy=True,
        cascade="all, delete-orphan"
    )

    # -------------------------
    # Password
    # -------------------------

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(
            self.password_hash,
            password
        )

    # -------------------------

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "email": self.email,
            "mobile": self.mobile,
            "role": self.role,
            "created_at": self.created_at.isoformat()
        }


# =====================================================
# STUDENT PROFILE
# =====================================================

class StudentProfile(db.Model):

    __tablename__ = "student_profiles"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        unique=True,
        nullable=False
    )

    roll_number = db.Column(
        db.String(30)
    )

    department = db.Column(
        db.String(100)
    )

    year = db.Column(
        db.String(20)
    )

    degree = db.Column(
        db.String(80)
    )

    semester = db.Column(
        db.String(20)
    )

    section = db.Column(
        db.String(20)
    )

    college = db.Column(
        db.String(150)
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    def to_dict(self):
        return {
            "roll_number": self.roll_number,
            "department": self.department,
            "year": self.year,
            "degree": self.degree,
            "semester": self.semester,
            "section": self.section,
            "college": self.college
        }


# =====================================================
# FACULTY PROFILE
# =====================================================

class FacultyProfile(db.Model):

    __tablename__ = "faculty_profiles"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        unique=True,
        nullable=False
    )

    employee_id = db.Column(
        db.String(30)
    )

    department = db.Column(
        db.String(100)
    )

    designation = db.Column(
        db.String(100)
    )

    specialization = db.Column(
        db.String(200)
    )

    college = db.Column(
        db.String(150)
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    def to_dict(self):
        return {
            "employee_id": self.employee_id,
            "department": self.department,
            "designation": self.designation,
            "specialization": self.specialization,
            "college": self.college
        }

# =====================================================
# PART 1 END
# =====================================================
# =====================================================
# UPLOADED FILE MODEL
# =====================================================

class UploadedFile(db.Model):

    __tablename__ = "uploaded_files"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    filename = db.Column(
        db.String(255),
        nullable=False
    )

    file_path = db.Column(
        db.String(500),
        nullable=False
    )

    file_type = db.Column(
        db.String(100)
    )

    file_size = db.Column(
        db.Integer,
        default=0
    )

    uploaded_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "filename": self.filename,
            "file_path": self.file_path,
            "file_type": self.file_type,
            "file_size": self.file_size,
            "uploaded_at": self.uploaded_at.isoformat()
        }


# =====================================================
# SUMMARY MODEL
# =====================================================

class Summary(db.Model):

    __tablename__ = "summaries"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    title = db.Column(
        db.String(255),
        nullable=False,
        default="Untitled Summary"
    )

    original_text = db.Column(
        db.Text,
        nullable=False
    )

    summarized_text = db.Column(
        db.Text,
        nullable=False
    )

    language = db.Column(
        db.String(50),
        default="English"
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "title": self.title,
            "original_text": self.original_text,
            "summarized_text": self.summarized_text,
            "language": self.language,
            "created_at": self.created_at.isoformat()
        }


# =====================================================
# NOTES MODEL
# =====================================================

class Notes(db.Model):

    __tablename__ = "notes"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    title = db.Column(
        db.String(255),
        default="Untitled Notes"
    )

    topic = db.Column(
        db.String(255),
        default=""
    )

    prompt = db.Column(
        db.Text,
        default=""
    )

    original_text = db.Column(
        db.Text,
        nullable=False
    )

    generated_notes = db.Column(
        db.Text,
        nullable=False
    )

    notes_content = db.Column(
        db.Text,
        nullable=False
    )

    language = db.Column(
        db.String(50),
        default="English"
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    updated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "title": self.title,
            "topic": self.topic,
            "prompt": self.prompt,
            "original_text": self.original_text,
            "generated_notes": self.generated_notes,
            "notes_content": self.notes_content,
            "language": self.language,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat()
        }


# =====================================================
# PART 2 END
# =====================================================
# =====================================================
# PERFORMANCE MODEL
# =====================================================

class Performance(db.Model):

    __tablename__ = "performance"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    student_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    learning_progress = db.Column(
        db.Float,
        default=0.0
    )

    quiz_score = db.Column(
        db.Float,
        default=0.0
    )

    completed_tasks = db.Column(
        db.Integer,
        default=0
    )

    total_tasks = db.Column(
        db.Integer,
        default=0
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    updated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    def to_dict(self):
        return {
            "id": self.id,
            "student_id": self.student_id,
            "learning_progress": self.learning_progress,
            "quiz_score": self.quiz_score,
            "completed_tasks": self.completed_tasks,
            "total_tasks": self.total_tasks,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat()
        }


# =====================================================
# CHAT HISTORY MODEL
# =====================================================

class ChatHistory(db.Model):

    __tablename__ = "chat_history"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    message = db.Column(
        db.Text,
        nullable=False
    )

    response = db.Column(
        db.Text,
        nullable=False
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "message": self.message,
            "response": self.response,
            "created_at": self.created_at.isoformat()
        }


# =====================================================
# QUIZ MODEL
# =====================================================

class Quiz(db.Model):

    __tablename__ = "quizzes"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    title = db.Column(
        db.String(255),
        nullable=False
    )

    description = db.Column(
        db.Text
    )

    created_by = db.Column(
        db.Integer,
        db.ForeignKey("users.id")
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    questions = db.relationship(
        "QuizQuestion",
        backref="quiz",
        lazy=True,
        cascade="all, delete-orphan"
    )

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "created_by": self.created_by,
            "created_at": self.created_at.isoformat()
        }


# =====================================================
# QUIZ QUESTION MODEL
# =====================================================

class QuizQuestion(db.Model):

    __tablename__ = "quiz_questions"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    quiz_id = db.Column(
        db.Integer,
        db.ForeignKey("quizzes.id"),
        nullable=False
    )

    question = db.Column(
        db.Text,
        nullable=False
    )

    option_a = db.Column(
        db.String(255)
    )

    option_b = db.Column(
        db.String(255)
    )

    option_c = db.Column(
        db.String(255)
    )

    option_d = db.Column(
        db.String(255)
    )

    correct_answer = db.Column(
        db.String(5)
    )

    def to_dict(self):
        return {
            "id": self.id,
            "quiz_id": self.quiz_id,
            "question": self.question,
            "option_a": self.option_a,
            "option_b": self.option_b,
            "option_c": self.option_c,
            "option_d": self.option_d,
            "correct_answer": self.correct_answer
        }


# =====================================================
# QUIZ RESULT MODEL
# =====================================================

class QuizResult(db.Model):

    __tablename__ = "quiz_results"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    quiz_id = db.Column(
        db.Integer,
        db.ForeignKey("quizzes.id"),
        nullable=False
    )

    student_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    score = db.Column(
        db.Float,
        default=0
    )

    total_questions = db.Column(
        db.Integer,
        default=0
    )

    attempted_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    def to_dict(self):
        return {
            "id": self.id,
            "quiz_id": self.quiz_id,
            "student_id": self.student_id,
            "score": self.score,
            "total_questions": self.total_questions,
            "attempted_at": self.attempted_at.isoformat()
        }


# =====================================================
# PART 3 END
# =====================================================
# =====================================================
# ATTENDANCE MODEL
# =====================================================

class Attendance(db.Model):

    __tablename__ = "attendance"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    student_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    date = db.Column(
        db.Date,
        nullable=False,
        default=datetime.utcnow
    )

    status = db.Column(
        db.String(20),
        default="present"
    )

    marked_by = db.Column(
        db.Integer,
        db.ForeignKey("users.id")
    )

    note = db.Column(
        db.String(255)
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    def to_dict(self):
        return {
            "id": self.id,
            "student_id": self.student_id,
            "date": self.date.isoformat() if self.date else "",
            "status": self.status,
            "marked_by": self.marked_by,
            "note": self.note,
            "created_at": self.created_at.isoformat() if self.created_at else ""
        }


# =====================================================
# STUDENT ACTIVITY MODEL
# =====================================================

class StudentActivity(db.Model):

    __tablename__ = "student_activity"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    student_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    activity_type = db.Column(
        db.String(100)
    )

    detail = db.Column(
        db.Text
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    def to_dict(self):
        return {
            "id": self.id,
            "student_id": self.student_id,
            "activity_type": self.activity_type,
            "detail": self.detail,
            "created_at": self.created_at.isoformat() if self.created_at else ""
        }


# =====================================================
# WEB USAGE MODEL
# =====================================================

class WebUsage(db.Model):

    __tablename__ = "web_usage"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    student_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    url = db.Column(
        db.String(500)
    )

    title = db.Column(
        db.String(255)
    )

    duration = db.Column(
        db.Integer,
        default=0
    )

    visited_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    def to_dict(self):
        return {
            "id": self.id,
            "student_id": self.student_id,
            "url": self.url,
            "title": self.title,
            "duration": self.duration,
            "visited_at": self.visited_at.isoformat() if self.visited_at else ""
        }


# =====================================================
# SYLLABUS MODEL
# =====================================================

class Syllabus(db.Model):

    __tablename__ = "syllabus"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    faculty_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    subject = db.Column(
        db.String(150),
        nullable=False
    )

    unit = db.Column(
        db.String(100)
    )

    topic = db.Column(
        db.String(255)
    )

    description = db.Column(
        db.Text
    )

    file_path = db.Column(
        db.String(500)
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    def to_dict(self):
        return {
            "id": self.id,
            "faculty_id": self.faculty_id,
            "subject": self.subject,
            "unit": self.unit,
            "topic": self.topic,
            "description": self.description,
            "file_path": self.file_path,
            "created_at": self.created_at.isoformat() if self.created_at else ""
        }


# =====================================================
# FACULTY UPLOAD MODEL (PDF/DOC materials)
# =====================================================

class FacultyUpload(db.Model):

    __tablename__ = "faculty_uploads"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    faculty_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    college = db.Column(
        db.String(150)
    )

    uploader_role = db.Column(
        db.String(20),
        default="faculty"
    )

    filename = db.Column(
        db.String(255),
        nullable=False
    )

    file_path = db.Column(
        db.String(500),
        nullable=False
    )

    category = db.Column(
        db.String(100)
    )

    file_size = db.Column(
        db.Integer,
        default=0
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    def to_dict(self):
        return {
            "id": self.id,
            "faculty_id": self.faculty_id,
            "college": self.college or "",
            "uploader_role": self.uploader_role or "faculty",
            "filename": self.filename,
            "file_path": self.file_path,
            "category": self.category,
            "file_size": self.file_size,
            "created_at": self.created_at.isoformat() if self.created_at else ""
        }


# =====================================================
# PART 4 END (Faculty Management Models)
# =====================================================
