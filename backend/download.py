# =====================================================
# EduSummerizer Download Utilities
# backend/download.py
# =====================================================

import os

from flask import (
    send_file,
    send_from_directory
)


# =====================================================
# FILE DOWNLOAD HELPERS
# =====================================================

def send_uploaded_file(file_path, download_name=None):
    """
    Send an existing file on disk as a download attachment.

    Args:
        file_path (str): Absolute or relative path to the file.
        download_name (str, optional): Name shown to the user.

    Returns:
        Flask response (attachment).
    """
    if not file_path or not os.path.exists(file_path):
        raise FileNotFoundError("File not found on disk.")

    if download_name is None:
        download_name = os.path.basename(file_path)

    return send_file(
        file_path,
        as_attachment=True,
        download_name=download_name
    )


def send_from_uploads(upload_folder, filename):
    """
    Send a file from a specific upload directory.

    Args:
        upload_folder (str): Directory containing the file.
        filename (str): File name within the directory.

    Returns:
        Flask response (attachment).
    """
    return send_from_directory(
        upload_folder,
        filename,
        as_attachment=True
    )


def ensure_download_name(filename, fallback="download"):
    """
    Return a safe, non-empty download filename.
    """
    if not filename or not filename.strip():
        return fallback

    return filename


# =====================================================
# TEXT/PDF/DOCX EXPORT HELPERS
# =====================================================

def build_txt_bytes(text):
    """
    Build a UTF-8 encoded TXT buffer from a string.

    Args:
        text (str): The text content.

    Returns:
        bytes: UTF-8 encoded content.
    """
    if text is None:
        text = ""

    return text.encode("utf-8")


# =====================================================
# MIME TYPE HELPERS
# =====================================================

def mime_for_extension(filename):
    """
    Return a common MIME type for a filename extension.

    Args:
        filename (str): The filename.

    Returns:
        str: A MIME type string.
    """
    if not filename:
        return "application/octet-stream"

    ext = ""
    if "." in filename:
        ext = filename.rsplit(".", 1)[1].lower()

    mime_map = {
        "pdf": "application/pdf",
        "doc": "application/msword",
        "docx": (
            "application/vnd.openxmlformats-officedocument."
            "wordprocessingml.document"
        ),
        "ppt": "application/vnd.ms-powerpoint",
        "pptx": (
            "application/vnd.openxmlformats-officedocument."
            "presentationml.presentation"
        ),
        "txt": "text/plain",
        "csv": "text/csv",
        "json": "application/json",
        "png": "image/png",
        "jpg": "image/jpeg",
        "jpeg": "image/jpeg",
        "gif": "image/gif",
        "webp": "image/webp",
        "mp4": "video/mp4",
        "mp3": "audio/mpeg"
    }

    return mime_map.get(ext, "application/octet-stream")


# =====================================================
# END OF backend/download.py
# =====================================================
