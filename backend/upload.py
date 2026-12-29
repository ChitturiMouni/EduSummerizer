# =====================================================
# EduSummerizer AI
# backend/upload.py
# Reusable File Upload Utilities
# =====================================================

import os

from werkzeug.utils import secure_filename

from database.models import (
    db,
    UploadedFile
)

# =====================================================
# ALLOWED EXTENSIONS
# =====================================================

ALLOWED_EXTENSIONS = {
    # Documents
    "pdf",
    "doc",
    "docx",
    "ppt",
    "pptx",
    "txt",
    "rtf",
    # Excel
    "xls",
    "xlsx",
    "csv",
    # Images
    "png",
    "jpg",
    "jpeg",
    "bmp",
    "webp",
    "tiff",
    "gif",
    # Video
    "mp4",
    "avi",
    "mkv",
    "mov",
    "webm",
    "py",
    "exe"
}


def allowed_file(filename, extensions=None):
    """
    Check whether a filename has an allowed extension.

    Args:
        filename (str): The uploaded filename.
        extensions (set, optional): Set of allowed extensions.
            Defaults to ALLOWED_EXTENSIONS.

    Returns:
        bool: True if the extension is allowed, False otherwise.
    """
    if extensions is None:
        extensions = ALLOWED_EXTENSIONS

    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in extensions
    )


def get_extension(filename):
    """
    Return the lowercase file extension without the dot.

    Args:
        filename (str): The filename.

    Returns:
        str: Lowercase extension, or "" if none.
    """
    if "." not in filename:
        return ""

    return filename.rsplit(".", 1)[1].lower()


def save_upload(file_storage, upload_folder, filename=None):
    """
    Save an uploaded file to disk with a secure filename.

    Args:
        file_storage: A Werkzeug FileStorage object.
        upload_folder (str): Destination directory.
        filename (str, optional): Override the saved filename.

    Returns:
        tuple: (saved_path, saved_filename)
    """
    if filename is None:
        filename = file_storage.filename or "unnamed"

    safe_name = secure_filename(filename)

    if not safe_name:
        safe_name = "unnamed_file"

    os.makedirs(upload_folder, exist_ok=True)

    # Prevent overwriting same-named files
    final_path = os.path.join(upload_folder, safe_name)
    base, dot_ext = os.path.splitext(safe_name)
    counter = 1

    while os.path.exists(final_path):
        final_path = os.path.join(
            upload_folder,
            f"{base}_{counter}{dot_ext}"
        )
        counter += 1

    file_storage.save(final_path)

    return final_path, os.path.basename(final_path)


def record_upload(
    user_id,
    filename,
    file_path,
    file_type="",
    file_size=0
):
    """
    Create and persist an UploadedFile database record.

    Args:
        user_id (int): The owning user's id.
        filename (str): Saved filename.
        file_path (str): Absolute or relative path on disk.
        file_type (str): MIME type or extension.
        file_size (int): Size in bytes.

    Returns:
        UploadedFile: The persisted record.
    """
    record = UploadedFile(
        user_id=user_id,
        filename=filename,
        file_path=file_path,
        file_type=file_type,
        file_size=file_size
    )

    db.session.add(record)
    db.session.commit()

    return record


def handle_upload(
    file_storage,
    upload_folder,
    user_id=None,
    extensions=None
):
    """
    High-level helper: validate, save, and record an upload.

    Args:
        file_storage: A Werkzeug FileStorage object.
        upload_folder (str): Destination directory.
        user_id (int, optional): Owner user id. If None, only saves to disk.
        extensions (set, optional): Allowed extensions.

    Returns:
        dict: {
            "success": bool,
            "message": str,
            "file": UploadedFile or None,
            "path": str or None,
            "filename": str or None
        }
    """
    if file_storage is None:
        return {
            "success": False,
            "message": "No file uploaded",
            "file": None,
            "path": None,
            "filename": None
        }

    filename = file_storage.filename or ""

    if filename == "":
        return {
            "success": False,
            "message": "No file selected",
            "file": None,
            "path": None,
            "filename": None
        }

    if not allowed_file(filename, extensions):
        return {
            "success": False,
            "message": "Unsupported file type",
            "file": None,
            "path": None,
            "filename": None
        }

    path, safe_name = save_upload(file_storage, upload_folder)

    file_size = 0
    try:
        file_size = os.path.getsize(path)
    except Exception:
        file_size = 0

    record = None
    if user_id is not None:
        record = record_upload(
            user_id=user_id,
            filename=safe_name,
            file_path=path,
            file_type=get_extension(safe_name),
            file_size=file_size
        )

    return {
        "success": True,
        "message": "File uploaded successfully",
        "file": record,
        "path": path,
        "filename": safe_name
    }


# =====================================================
# END OF backend/upload.py
# =====================================================
