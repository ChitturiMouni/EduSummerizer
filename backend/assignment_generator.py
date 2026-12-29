# =====================================================
# EduSummerizer Assignment Generator
# backend/assignment_generator.py
# =====================================================

import os
import json
import tempfile
import requests

import fitz

from bs4 import BeautifulSoup
from dotenv import load_dotenv

from flask import (
    Blueprint,
    request,
    jsonify,
    session
)

from werkzeug.utils import secure_filename

from docx import Document
from pptx import Presentation

from PIL import Image
import pytesseract

from youtube_transcript_api import (
    YouTubeTranscriptApi
)

from backend.local_ai import generate_assignment as local_generate_assignment

from database.models import (
    db,
    UploadedFile
)

# =====================================================
# LOAD ENVIRONMENT
# =====================================================

load_dotenv()

# =====================================================
# BLUEPRINT
# =====================================================

assignment_generator = Blueprint(
    "assignment_generator",
    __name__
)

MAX_INPUT_LENGTH = 20000

SUPPORTED_IMAGES = {
    "jpg",
    "jpeg",
    "png",
    "bmp",
    "webp"
}

# =====================================================
# TEXT UTILITIES
# =====================================================

def clean_text(text):

    if not text:
        return ""

    text = text.replace("\r", " ")
    text = text.replace("\n", " ")
    text = text.replace("\t", " ")

    while "  " in text:
        text = text.replace("  ", " ")

    return text.strip()


def prepare_text(text):

    text = clean_text(text)

    if len(text) > MAX_INPUT_LENGTH:
        text = text[:MAX_INPUT_LENGTH]

    return text


# =====================================================
# IMAGE VALIDATION
# =====================================================

def allowed_image(filename):

    if "." not in filename:
        return False

    extension = filename.rsplit(".", 1)[1].lower()

    return extension in SUPPORTED_IMAGES


# =====================================================
# PDF EXTRACTION
# =====================================================

def extract_pdf(path):

    document = fitz.open(path)

    text = ""

    for page in document:
        text += page.get_text()

    document.close()

    return prepare_text(text)


# =====================================================
# DOCX EXTRACTION
# =====================================================

def extract_docx(path):

    document = Document(path)

    paragraphs = []

    for paragraph in document.paragraphs:
        paragraphs.append(paragraph.text)

    return prepare_text(
        "\n".join(paragraphs)
    )


# =====================================================
# PPT EXTRACTION
# =====================================================

def extract_ppt(path):

    presentation = Presentation(path)

    slides = []

    for slide in presentation.slides:

        for shape in slide.shapes:

            if hasattr(shape, "text"):
                slides.append(shape.text)

    return prepare_text(
        "\n".join(slides)
    )


# =====================================================
# IMAGE OCR
# =====================================================

def extract_image_text(path):

    image = Image.open(path)

    text = pytesseract.image_to_string(image)

    return prepare_text(text)


# =====================================================
# WEBSITE EXTRACTION
# =====================================================

def extract_website(url):

    response = requests.get(
        url,
        timeout=20,
        headers={
            "User-Agent": "Mozilla/5.0"
        }
    )

    response.raise_for_status()

    soup = BeautifulSoup(
        response.text,
        "html.parser"
    )

    for tag in soup([
        "script",
        "style",
        "noscript"
    ]):
        tag.decompose()

    return prepare_text(
        soup.get_text(separator=" ")
    )


# =====================================================
# YOUTUBE HELPERS
# =====================================================

def extract_video_id(url):

    if "youtu.be/" in url:
        return url.split(
            "youtu.be/"
        )[1].split("?")[0]

    if "watch?v=" in url:
        return url.split(
            "watch?v="
        )[1].split("&")[0]

    return None


def extract_youtube_text(url):

    video_id = extract_video_id(url)

    if not video_id:
        raise Exception(
            "Invalid YouTube URL."
        )

    transcript = YouTubeTranscriptApi.get_transcript(
        video_id
    )

    text = " ".join(
        item["text"]
        for item in transcript
    )

    return prepare_text(text)


# =====================================================
# ASSIGNMENT PROMPT
# =====================================================

def build_assignment_prompt(

    text,
    assignment_type="Long Answer",
    word_limit=1000

):

    return f"""
Write a complete academic assignment.

Assignment Type:
{assignment_type}

Word Limit:
Approximately {word_limit} words.

Return ONLY valid JSON.

Format:

{{
  "title":"Assignment Title",
  "introduction":"...",
  "body":[
      {{
          "heading":"Heading",
          "content":"Paragraph"
      }}
  ],
  "conclusion":"...",
  "references":[
      "Reference 1",
      "Reference 2"
  ]
}}

Study Material:

{text}
"""
# =====================================================
# GENERATE ASSIGNMENT USING OPENAI
# =====================================================

def generate_assignment(

    text,

    assignment_type="Long Answer",

    word_limit=1000

):

    text = prepare_text(

        text

    )

    return local_generate_assignment(
        text,
        assignment_type,
        word_limit
    )


# =====================================================
# GENERATE ASSIGNMENT FROM TEXT
# =====================================================

@assignment_generator.route(

    "/api/assignment/text",

    methods=["POST"]

)
def assignment_from_text():

    if "user_id" not in session:

        return jsonify({

            "success":False,

            "message":"Please login first."

        }),401


    data = request.get_json()


    if not data:

        return jsonify({

            "success":False,

            "message":"Invalid request."

        }),400


    text = data.get(

        "text",

        ""

    ).strip()


    if text == "":

        return jsonify({

            "success":False,

            "message":"Study material cannot be empty."

        }),400


    assignment_type = data.get(

        "assignment_type",

        "Long Answer"

    )


    word_limit = int(

        data.get(

            "word_limit",

            1000

        )

    )


    try:

        assignment = generate_assignment(

            text,

            assignment_type,

            word_limit

        )


        return jsonify({

            "success":True,

            "assignment":assignment

        })


    except Exception as e:

        return jsonify({

            "success":False,

            "message":str(e)

        }),500


# =====================================================
# GENERATE ASSIGNMENT FROM TOPIC
# =====================================================

@assignment_generator.route(

    "/api/assignment/topic",

    methods=["POST"]

)
def assignment_from_topic():

    if "user_id" not in session:

        return jsonify({

            "success":False,

            "message":"Please login first."

        }),401


    data = request.get_json()


    if not data:

        return jsonify({

            "success":False,

            "message":"Invalid request."

        }),400


    topic = data.get(

        "topic",

        ""

    ).strip()


    if topic == "":

        return jsonify({

            "success":False,

            "message":"Topic is required."

        }),400


    assignment_type = data.get(

        "assignment_type",

        "Long Answer"

    )


    word_limit = int(

        data.get(

            "word_limit",

            1000

        )

    )


    prompt = f"""

Write a complete academic assignment about:

{topic}

"""

    try:

        assignment = generate_assignment(

            prompt,

            assignment_type,

            word_limit

        )


        return jsonify({

            "success":True,

            "assignment":assignment

        })


    except Exception as e:

        return jsonify({

            "success":False,

            "message":str(e)

        }),500


# =====================================================
# ASSIGNMENT MODULE INFORMATION
# =====================================================

@assignment_generator.route(

    "/api/assignment/info",

    methods=["GET"]

)
def assignment_info():

    return jsonify({

        "success":True,

        "module":"Assignment Generator",

        "provider":"Local",

        "model":"local",

        "supported_sources":[

            "Text",

            "Topic",

            "PDF",

            "DOCX",

            "PPT",

            "Website",

            "YouTube",

            "Image OCR"

        ],

        "assignment_types":[

            "Short Answer",

            "Long Answer",

            "Essay",

            "Report",

            "Research Paper"

        ],

        "default_word_limit":1000

    })


# =====================================================
# SAMPLE ASSIGNMENT
# =====================================================

@assignment_generator.route(

    "/api/assignment/sample",

    methods=["POST"]

)
def sample_assignment():

    data = request.get_json() or {}


    topic = data.get(

        "topic",

        "Artificial Intelligence"

    )


    assignment_type = data.get(

        "assignment_type",

        "Essay"

    )


    word_limit = int(

        data.get(

            "word_limit",

            1000

        )

    )


    try:

        assignment = generate_assignment(

            topic,

            assignment_type,

            word_limit

        )


        return jsonify({

            "success":True,

            "assignment":assignment

        })


    except Exception as e:

        return jsonify({

            "success":False,

            "message":str(e)

        }),500
# =====================================================
# GENERATE ASSIGNMENT FROM PDF
# =====================================================

@assignment_generator.route(

    "/api/assignment/pdf",

    methods=["POST"]

)
def assignment_from_pdf():

    if "user_id" not in session:

        return jsonify({

            "success": False,

            "message": "Please login first."

        }), 401


    if "file" not in request.files:

        return jsonify({

            "success": False,

            "message": "PDF file is required."

        }), 400


    file = request.files["file"]


    if file.filename == "":

        return jsonify({

            "success": False,

            "message": "No file selected."

        }), 400


    if not file.filename.lower().endswith(

        ".pdf"

    ):

        return jsonify({

            "success": False,

            "message": "Only PDF files are supported."

        }), 400


    filename = secure_filename(

        file.filename

    )


    assignment_type = request.form.get(

        "assignment_type",

        "Long Answer"

    )


    word_limit = int(

        request.form.get(

            "word_limit",

            1000

        )

    )


    temp = tempfile.NamedTemporaryFile(

        delete=False,

        suffix=".pdf"

    )


    file.save(

        temp.name

    )


    pdf_path = temp.name


    try:

        extracted_text = extract_pdf(

            pdf_path

        )


        if extracted_text.strip() == "":

            return jsonify({

                "success": False,

                "message": "No readable text found."

            }), 400


        assignment = generate_assignment(

            extracted_text,

            assignment_type,

            word_limit

        )


        return jsonify({

            "success": True,

            "source": "PDF",

            "filename": filename,

            "characters": len(

                extracted_text

            ),

            "assignment": assignment

        })


    except Exception as e:

        return jsonify({

            "success": False,

            "message": str(e)

        }), 500


    finally:

        try:

            if os.path.exists(

                pdf_path

            ):

                os.remove(

                    pdf_path

                )

        except:

            pass


# =====================================================
# PDF PREVIEW
# =====================================================

@assignment_generator.route(

    "/api/assignment/pdf/preview",

    methods=["POST"]

)
def assignment_pdf_preview():

    if "user_id" not in session:

        return jsonify({

            "success": False,

            "message": "Please login first."

        }), 401


    if "file" not in request.files:

        return jsonify({

            "success": False,

            "message": "PDF file is required."

        }), 400


    file = request.files["file"]


    temp = tempfile.NamedTemporaryFile(

        delete=False,

        suffix=".pdf"

    )


    file.save(

        temp.name

    )


    try:

        text = extract_pdf(

            temp.name

        )


        return jsonify({

            "success": True,

            "characters": len(

                text

            ),

            "preview": text[:1000]

        })


    except Exception as e:

        return jsonify({

            "success": False,

            "message": str(e)

        }), 500


    finally:

        try:

            os.remove(

                temp.name

            )

        except:

            pass


# =====================================================
# PDF MODULE INFORMATION
# =====================================================

@assignment_generator.route(

    "/api/assignment/pdf/info",

    methods=["GET"]

)
def assignment_pdf_info():

    return jsonify({

        "success": True,

        "supported_format": ".pdf",

        "maximum_input_characters": MAX_INPUT_LENGTH,

        "default_assignment_type": "Long Answer",

        "default_word_limit": 1000,

        "ai_model": MODEL

    })
# =====================================================
# GENERATE ASSIGNMENT FROM DOCX
# =====================================================

@assignment_generator.route(

    "/api/assignment/docx",

    methods=["POST"]

)
def assignment_from_docx():

    if "user_id" not in session:

        return jsonify({

            "success": False,

            "message": "Please login first."

        }), 401


    if "file" not in request.files:

        return jsonify({

            "success": False,

            "message": "DOCX file is required."

        }), 400


    file = request.files["file"]


    if file.filename == "":

        return jsonify({

            "success": False,

            "message": "No file selected."

        }), 400


    if not file.filename.lower().endswith(

        ".docx"

    ):

        return jsonify({

            "success": False,

            "message": "Only DOCX files are supported."

        }), 400


    filename = secure_filename(

        file.filename

    )


    assignment_type = request.form.get(

        "assignment_type",

        "Long Answer"

    )


    word_limit = int(

        request.form.get(

            "word_limit",

            1000

        )

    )


    temp = tempfile.NamedTemporaryFile(

        delete=False,

        suffix=".docx"

    )


    file.save(

        temp.name

    )


    docx_path = temp.name


    try:

        extracted_text = extract_docx(

            docx_path

        )


        if extracted_text.strip() == "":

            return jsonify({

                "success": False,

                "message": "No readable text found."

            }), 400


        assignment = generate_assignment(

            extracted_text,

            assignment_type,

            word_limit

        )


        return jsonify({

            "success": True,

            "source": "DOCX",

            "filename": filename,

            "characters": len(

                extracted_text

            ),

            "assignment": assignment

        })


    except Exception as e:

        return jsonify({

            "success": False,

            "message": str(e)

        }), 500


    finally:

        try:

            if os.path.exists(

                docx_path

            ):

                os.remove(

                    docx_path

                )

        except:

            pass


# =====================================================
# DOCX PREVIEW
# =====================================================

@assignment_generator.route(

    "/api/assignment/docx/preview",

    methods=["POST"]

)
def assignment_docx_preview():

    if "user_id" not in session:

        return jsonify({

            "success": False,

            "message": "Please login first."

        }), 401


    if "file" not in request.files:

        return jsonify({

            "success": False,

            "message": "DOCX file is required."

        }), 400


    file = request.files["file"]


    temp = tempfile.NamedTemporaryFile(

        delete=False,

        suffix=".docx"

    )


    file.save(

        temp.name

    )


    try:

        text = extract_docx(

            temp.name

        )


        return jsonify({

            "success": True,

            "characters": len(

                text

            ),

            "preview": text[:1000]

        })


    except Exception as e:

        return jsonify({

            "success": False,

            "message": str(e)

        }), 500


    finally:

        try:

            os.remove(

                temp.name

            )

        except:

            pass


# =====================================================
# DOCX MODULE INFORMATION
# =====================================================

@assignment_generator.route(

    "/api/assignment/docx/info",

    methods=["GET"]

)
def assignment_docx_info():

    return jsonify({

        "success": True,

        "supported_format": ".docx",

        "maximum_input_characters": MAX_INPUT_LENGTH,

        "default_assignment_type": "Long Answer",

        "default_word_limit": 1000,

        "ai_model": MODEL

    })
# =====================================================
# GENERATE ASSIGNMENT FROM PPT / PPTX
# =====================================================

@assignment_generator.route(

    "/api/assignment/ppt",

    methods=["POST"]

)
def assignment_from_ppt():

    if "user_id" not in session:

        return jsonify({

            "success": False,

            "message": "Please login first."

        }), 401


    if "file" not in request.files:

        return jsonify({

            "success": False,

            "message": "PowerPoint file is required."

        }), 400


    file = request.files["file"]


    if file.filename == "":

        return jsonify({

            "success": False,

            "message": "No file selected."

        }), 400


    extension = file.filename.rsplit(

        ".",

        1

    )[-1].lower()


    if extension not in [

        "ppt",

        "pptx"

    ]:

        return jsonify({

            "success": False,

            "message": "Only PPT/PPTX files are supported."

        }), 400


    filename = secure_filename(

        file.filename

    )


    assignment_type = request.form.get(

        "assignment_type",

        "Long Answer"

    )


    word_limit = int(

        request.form.get(

            "word_limit",

            1000

        )

    )


    temp = tempfile.NamedTemporaryFile(

        delete=False,

        suffix="." + extension

    )


    file.save(

        temp.name

    )


    ppt_path = temp.name


    try:

        extracted_text = extract_ppt(

            ppt_path

        )


        if extracted_text.strip() == "":

            return jsonify({

                "success": False,

                "message": "No readable text found."

            }), 400


        assignment = generate_assignment(

            extracted_text,

            assignment_type,

            word_limit

        )


        return jsonify({

            "success": True,

            "source": "PPT",

            "filename": filename,

            "characters": len(

                extracted_text

            ),

            "assignment": assignment

        })


    except Exception as e:

        return jsonify({

            "success": False,

            "message": str(e)

        }), 500


    finally:

        try:

            if os.path.exists(

                ppt_path

            ):

                os.remove(

                    ppt_path

                )

        except:

            pass


# =====================================================
# PPT PREVIEW
# =====================================================

@assignment_generator.route(

    "/api/assignment/ppt/preview",

    methods=["POST"]

)
def assignment_ppt_preview():

    if "user_id" not in session:

        return jsonify({

            "success": False,

            "message": "Please login first."

        }), 401


    if "file" not in request.files:

        return jsonify({

            "success": False,

            "message": "PowerPoint file is required."

        }), 400


    file = request.files["file"]


    extension = file.filename.rsplit(

        ".",

        1

    )[-1].lower()


    if extension not in [

        "ppt",

        "pptx"

    ]:

        return jsonify({

            "success": False,

            "message": "Only PPT/PPTX files are supported."

        }), 400


    temp = tempfile.NamedTemporaryFile(

        delete=False,

        suffix="." + extension

    )


    file.save(

        temp.name

    )


    try:

        text = extract_ppt(

            temp.name

        )


        return jsonify({

            "success": True,

            "characters": len(

                text

            ),

            "preview": text[:1000]

        })


    except Exception as e:

        return jsonify({

            "success": False,

            "message": str(e)

        }), 500


    finally:

        try:

            if os.path.exists(

                temp.name

            ):

                os.remove(

                    temp.name

                )

        except:

            pass


# =====================================================
# PPT MODULE INFORMATION
# =====================================================

@assignment_generator.route(

    "/api/assignment/ppt/info",

    methods=["GET"]

)
def assignment_ppt_info():

    return jsonify({

        "success": True,

        "supported_formats": [

            ".ppt",

            ".pptx"

        ],

        "maximum_input_characters": MAX_INPUT_LENGTH,

        "default_assignment_type": "Long Answer",

        "default_word_limit": 1000,

        "ai_model": MODEL

    })
# =====================================================
# GENERATE ASSIGNMENT FROM WEBSITE
# =====================================================

@assignment_generator.route(

    "/api/assignment/website",

    methods=["POST"]

)
def assignment_from_website():

    if "user_id" not in session:

        return jsonify({

            "success": False,

            "message": "Please login first."

        }), 401


    data = request.get_json()


    if not data:

        return jsonify({

            "success": False,

            "message": "Invalid request."

        }), 400


    url = data.get(

        "url",

        ""

    ).strip()


    if url == "":

        return jsonify({

            "success": False,

            "message": "Website URL is required."

        }), 400


    assignment_type = data.get(

        "assignment_type",

        "Long Answer"

    )


    word_limit = int(

        data.get(

            "word_limit",

            1000

        )

    )


    try:

        extracted_text = extract_website(

            url

        )


        if extracted_text.strip() == "":

            return jsonify({

                "success": False,

                "message": "No readable content found."

            }), 400


        assignment = generate_assignment(

            extracted_text,

            assignment_type,

            word_limit

        )


        return jsonify({

            "success": True,

            "source": "Website",

            "url": url,

            "characters": len(

                extracted_text

            ),

            "assignment": assignment

        })


    except requests.exceptions.Timeout:

        return jsonify({

            "success": False,

            "message": "Website request timed out."

        }), 408


    except requests.exceptions.RequestException as e:

        return jsonify({

            "success": False,

            "message": str(e)

        }), 500


    except Exception as e:

        return jsonify({

            "success": False,

            "message": str(e)

        }), 500


# =====================================================
# WEBSITE PREVIEW
# =====================================================

@assignment_generator.route(

    "/api/assignment/website/preview",

    methods=["POST"]

)
def assignment_website_preview():

    if "user_id" not in session:

        return jsonify({

            "success": False,

            "message": "Please login first."

        }), 401


    data = request.get_json()


    if not data:

        return jsonify({

            "success": False,

            "message": "Invalid request."

        }), 400


    url = data.get(

        "url",

        ""

    ).strip()


    if url == "":

        return jsonify({

            "success": False,

            "message": "Website URL is required."

        }), 400


    try:

        text = extract_website(

            url

        )


        return jsonify({

            "success": True,

            "characters": len(

                text

            ),

            "preview": text[:1000]

        })


    except Exception as e:

        return jsonify({

            "success": False,

            "message": str(e)

        }), 500


# =====================================================
# WEBSITE CONTENT TEST
# =====================================================

@assignment_generator.route(

    "/api/assignment/website/test",

    methods=["POST"]

)
def assignment_website_test():

    data = request.get_json()


    if not data:

        return jsonify({

            "success": False,

            "message": "Invalid request."

        }), 400


    url = data.get(

        "url",

        ""

    ).strip()


    if url == "":

        return jsonify({

            "success": False,

            "message": "Website URL is required."

        }), 400


    try:

        text = extract_website(

            url

        )


        return jsonify({

            "success": True,

            "characters": len(

                text

            ),

            "words": len(

                text.split()

            ),

            "sample": text[:500]

        })


    except Exception as e:

        return jsonify({

            "success": False,

            "message": str(e)

        }), 500


# =====================================================
# WEBSITE MODULE INFORMATION
# =====================================================

@assignment_generator.route(

    "/api/assignment/website/info",

    methods=["GET"]

)
def assignment_website_info():

    return jsonify({

        "success": True,

        "supported_source": "Website URL",

        "default_assignment_type": "Long Answer",

        "default_word_limit": 1000,

        "maximum_input_characters": MAX_INPUT_LENGTH,

        "ai_model": MODEL

    })
# =====================================================
# GENERATE ASSIGNMENT FROM YOUTUBE
# =====================================================

@assignment_generator.route(

    "/api/assignment/youtube",

    methods=["POST"]

)
def assignment_from_youtube():

    if "user_id" not in session:

        return jsonify({

            "success": False,

            "message": "Please login first."

        }), 401


    data = request.get_json()


    if not data:

        return jsonify({

            "success": False,

            "message": "Invalid request."

        }), 400


    url = data.get(

        "url",

        ""

    ).strip()


    if url == "":

        return jsonify({

            "success": False,

            "message": "YouTube URL is required."

        }), 400


    assignment_type = data.get(

        "assignment_type",

        "Long Answer"

    )


    word_limit = int(

        data.get(

            "word_limit",

            1000

        )

    )


    try:

        transcript = extract_youtube_text(

            url

        )


        if transcript.strip() == "":

            return jsonify({

                "success": False,

                "message": "Transcript not available."

            }), 400


        assignment = generate_assignment(

            transcript,

            assignment_type,

            word_limit

        )


        return jsonify({

            "success": True,

            "source": "YouTube",

            "video_id": extract_video_id(

                url

            ),

            "characters": len(

                transcript

            ),

            "assignment": assignment

        })


    except Exception as e:

        return jsonify({

            "success": False,

            "message": str(e)

        }), 500


# =====================================================
# YOUTUBE PREVIEW
# =====================================================

@assignment_generator.route(

    "/api/assignment/youtube/preview",

    methods=["POST"]

)
def assignment_youtube_preview():

    if "user_id" not in session:

        return jsonify({

            "success": False,

            "message": "Please login first."

        }), 401


    data = request.get_json()


    if not data:

        return jsonify({

            "success": False,

            "message": "Invalid request."

        }), 400


    url = data.get(

        "url",

        ""

    ).strip()


    if url == "":

        return jsonify({

            "success": False,

            "message": "YouTube URL is required."

        }), 400


    try:

        transcript = extract_youtube_text(

            url

        )


        return jsonify({

            "success": True,

            "video_id": extract_video_id(

                url

            ),

            "characters": len(

                transcript

            ),

            "preview": transcript[:1000]

        })


    except Exception as e:

        return jsonify({

            "success": False,

            "message": str(e)

        }), 500


# =====================================================
# AVAILABLE TRANSCRIPT LANGUAGES
# =====================================================

@assignment_generator.route(

    "/api/assignment/youtube/languages",

    methods=["POST"]

)
def assignment_youtube_languages():

    data = request.get_json()


    if not data:

        return jsonify({

            "success": False,

            "message": "Invalid request."

        }), 400


    url = data.get(

        "url",

        ""

    ).strip()


    video_id = extract_video_id(

        url

    )


    if not video_id:

        return jsonify({

            "success": False,

            "message": "Invalid YouTube URL."

        }), 400


    try:

        transcript_list = YouTubeTranscriptApi.list_transcripts(

            video_id

        )


        languages = []


        for transcript in transcript_list:

            languages.append({

                "language": transcript.language,

                "code": transcript.language_code,

                "generated": transcript.is_generated

            })


        return jsonify({

            "success": True,

            "languages": languages

        })


    except Exception as e:

        return jsonify({

            "success": False,

            "message": str(e)

        }), 500


# =====================================================
# YOUTUBE MODULE INFORMATION
# =====================================================

@assignment_generator.route(

    "/api/assignment/youtube/info",

    methods=["GET"]

)
def assignment_youtube_info():

    return jsonify({

        "success": True,

        "supported_source": "YouTube",

        "default_assignment_type": "Long Answer",

        "default_word_limit": 1000,

        "maximum_input_characters": MAX_INPUT_LENGTH,

        "ai_model": MODEL

    })
# =====================================================
# GENERATE ASSIGNMENT FROM IMAGE (OCR)
# =====================================================

@assignment_generator.route(

    "/api/assignment/image",

    methods=["POST"]

)
def assignment_from_image():

    if "user_id" not in session:

        return jsonify({

            "success": False,

            "message": "Please login first."

        }), 401


    if "file" not in request.files:

        return jsonify({

            "success": False,

            "message": "Image file is required."

        }), 400


    file = request.files["file"]


    if file.filename == "":

        return jsonify({

            "success": False,

            "message": "No image selected."

        }), 400


    if not allowed_image(file.filename):

        return jsonify({

            "success": False,

            "message": "Unsupported image format."

        }), 400


    filename = secure_filename(

        file.filename

    )


    assignment_type = request.form.get(

        "assignment_type",

        "Long Answer"

    )


    word_limit = int(

        request.form.get(

            "word_limit",

            1000

        )

    )


    extension = filename.rsplit(

        ".",

        1

    )[1].lower()


    temp = tempfile.NamedTemporaryFile(

        delete=False,

        suffix="." + extension

    )


    file.save(

        temp.name

    )


    image_path = temp.name


    try:

        extracted_text = extract_image_text(

            image_path

        )


        if extracted_text.strip() == "":

            return jsonify({

                "success": False,

                "message": "No readable text found."

            }), 400


        assignment = generate_assignment(

            extracted_text,

            assignment_type,

            word_limit

        )


        return jsonify({

            "success": True,

            "source": "Image OCR",

            "filename": filename,

            "characters": len(

                extracted_text

            ),

            "assignment": assignment

        })


    except Exception as e:

        return jsonify({

            "success": False,

            "message": str(e)

        }), 500


    finally:

        try:

            if os.path.exists(image_path):

                os.remove(image_path)

        except:

            pass


# =====================================================
# IMAGE PREVIEW
# =====================================================

@assignment_generator.route(

    "/api/assignment/image/preview",

    methods=["POST"]

)
def assignment_image_preview():

    if "user_id" not in session:

        return jsonify({

            "success": False,

            "message": "Please login first."

        }), 401


    if "file" not in request.files:

        return jsonify({

            "success": False,

            "message": "Image file is required."

        }), 400


    file = request.files["file"]


    if file.filename == "":

        return jsonify({

            "success": False,

            "message": "No image selected."

        }), 400


    if not allowed_image(file.filename):

        return jsonify({

            "success": False,

            "message": "Unsupported image format."

        }), 400


    extension = file.filename.rsplit(

        ".",

        1

    )[1].lower()


    temp = tempfile.NamedTemporaryFile(

        delete=False,

        suffix="." + extension

    )


    file.save(

        temp.name

    )


    try:

        text = extract_image_text(

            temp.name

        )


        return jsonify({

            "success": True,

            "characters": len(text),

            "preview": text[:1000]

        })


    except Exception as e:

        return jsonify({

            "success": False,

            "message": str(e)

        }), 500


    finally:

        try:

            os.remove(temp.name)

        except:

            pass


# =====================================================
# IMAGE OCR TEST
# =====================================================

@assignment_generator.route(

    "/api/assignment/image/test",

    methods=["POST"]

)
def assignment_image_test():

    if "file" not in request.files:

        return jsonify({

            "success": False,

            "message": "Image file is required."

        }), 400


    file = request.files["file"]


    if file.filename == "":

        return jsonify({

            "success": False,

            "message": "No image selected."

        }), 400


    if not allowed_image(file.filename):

        return jsonify({

            "success": False,

            "message": "Unsupported image format."

        }), 400


    extension = file.filename.rsplit(

        ".",

        1

    )[1].lower()


    temp = tempfile.NamedTemporaryFile(

        delete=False,

        suffix="." + extension

    )


    file.save(

        temp.name

    )


    try:

        text = extract_image_text(

            temp.name

        )


        return jsonify({

            "success": True,

            "characters": len(text),

            "words": len(text.split()),

            "sample": text[:500]

        })


    except Exception as e:

        return jsonify({

            "success": False,

            "message": str(e)

        }), 500


    finally:

        try:

            os.remove(temp.name)

        except:

            pass


# =====================================================
# IMAGE MODULE INFORMATION
# =====================================================

@assignment_generator.route(

    "/api/assignment/image/info",

    methods=["GET"]

)
def assignment_image_info():

    return jsonify({

        "success": True,

        "supported_formats": [

            "jpg",

            "jpeg",

            "png",

            "bmp",

            "webp"

        ],

        "ocr_engine": "Tesseract OCR",

        "default_assignment_type": "Long Answer",

        "default_word_limit": 1000,

        "maximum_input_characters": MAX_INPUT_LENGTH,

        "ai_model": MODEL

    })
# =====================================================
# SAVE ASSIGNMENT
# =====================================================

@assignment_generator.route(

    "/api/assignment/save",

    methods=["POST"]

)
def save_assignment():

    if "user_id" not in session:

        return jsonify({

            "success":False,

            "message":"Please login first."

        }),401


    data = request.get_json()


    if not data:

        return jsonify({

            "success":False,

            "message":"Invalid request."

        }),400


    history = session.get(

        "assignment_history",

        []

    )


    assignment = {

        "title":data.get(

            "title",

            "Untitled Assignment"

        ),

        "type":data.get(

            "assignment_type",

            "Long Answer"

        ),

        "word_limit":data.get(

            "word_limit",

            1000

        ),

        "source":data.get(

            "source",

            "Text"

        ),

        "created_at":data.get(

            "created_at",

            ""

        )

    }


    history.append(

        assignment

    )


    session["assignment_history"] = history

    session.modified = True


    return jsonify({

        "success":True,

        "message":"Assignment saved.",

        "history_count":len(

            history

        )

    })


# =====================================================
# ASSIGNMENT HISTORY
# =====================================================

@assignment_generator.route(

    "/api/assignment/history",

    methods=["GET"]

)
def assignment_history():

    if "user_id" not in session:

        return jsonify({

            "success":False,

            "message":"Please login first."

        }),401


    history = session.get(

        "assignment_history",

        []

    )


    return jsonify({

        "success":True,

        "count":len(

            history

        ),

        "history":history

    })


# =====================================================
# ASSIGNMENT STATISTICS
# =====================================================

@assignment_generator.route(

    "/api/assignment/statistics",

    methods=["GET"]

)
def assignment_statistics():

    history = session.get(

        "assignment_history",

        []

    )


    if len(history) == 0:

        return jsonify({

            "success":True,

            "total_assignments":0,

            "average_word_limit":0

        })


    total_words = sum(

        item.get(

            "word_limit",

            0

        )

        for item in history

    )


    average_words = round(

        total_words /

        len(history),

        2

    )


    return jsonify({

        "success":True,

        "total_assignments":len(

            history

        ),

        "average_word_limit":average_words

    })


# =====================================================
# CLEAR HISTORY
# =====================================================

@assignment_generator.route(

    "/api/assignment/history",

    methods=["DELETE"]

)
def clear_assignment_history():

    if "user_id" not in session:

        return jsonify({

            "success":False,

            "message":"Please login first."

        }),401


    session["assignment_history"] = []

    session.modified = True


    return jsonify({

        "success":True,

        "message":"Assignment history cleared."

    })


# =====================================================
# DASHBOARD SUMMARY
# =====================================================

@assignment_generator.route(

    "/api/assignment/dashboard",

    methods=["GET"]

)
def assignment_dashboard():

    history = session.get(

        "assignment_history",

        []

    )


    latest = (

        history[-1]

        if history

        else None

    )


    return jsonify({

        "success":True,

        "total_assignments":len(

            history

        ),

        "latest_assignment":latest

    })
# =====================================================
# IMPORTS FOR EXPORT
# =====================================================

import io

from flask import send_file

from docx import Document

from reportlab.platypus import (

    SimpleDocTemplate,
    Paragraph,
    Spacer

)

from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.pagesizes import letter


# =====================================================
# EXPORT ASSIGNMENT AS TXT
# =====================================================

@assignment_generator.route(

    "/api/assignment/export/txt",

    methods=["POST"]

)
def export_assignment_txt():

    data = request.get_json()


    if not data:

        return jsonify({

            "success": False,

            "message": "Assignment data required."

        }), 400


    assignment = data.get(

        "assignment",

        {}

    )


    output = io.StringIO()


    output.write(

        f"Title: {assignment.get('title','Assignment')}\n\n"

    )


    output.write(

        "Introduction\n"

    )

    output.write(

        assignment.get(

            "introduction",

            ""

        )

    )

    output.write(

        "\n\n"

    )


    for section in assignment.get(

        "body",

        []

    ):

        output.write(

            f"{section.get('heading','')}\n"

        )

        output.write(

            f"{section.get('content','')}\n\n"

        )


    output.write(

        "Conclusion\n"

    )

    output.write(

        assignment.get(

            "conclusion",

            ""

        )

    )

    output.write(

        "\n\nReferences\n"

    )


    for reference in assignment.get(

        "references",

        []

    ):

        output.write(

            f"- {reference}\n"

        )


    memory = io.BytesIO(

        output.getvalue().encode(

            "utf-8"

        )

    )

    memory.seek(0)


    return send_file(

        memory,

        as_attachment=True,

        download_name="assignment.txt",

        mimetype="text/plain"

    )


# =====================================================
# EXPORT ASSIGNMENT AS DOCX
# =====================================================

@assignment_generator.route(

    "/api/assignment/export/docx",

    methods=["POST"]

)
def export_assignment_docx():

    data = request.get_json()


    if not data:

        return jsonify({

            "success": False,

            "message": "Assignment data required."

        }), 400


    assignment = data.get(

        "assignment",

        {}

    )


    document = Document()


    document.add_heading(

        assignment.get(

            "title",

            "Assignment"

        ),

        level=1

    )


    document.add_heading(

        "Introduction",

        level=2

    )

    document.add_paragraph(

        assignment.get(

            "introduction",

            ""

        )

    )


    for section in assignment.get(

        "body",

        []

    ):

        document.add_heading(

            section.get(

                "heading",

                "Heading"

            ),

            level=2

        )

        document.add_paragraph(

            section.get(

                "content",

                ""

            )

        )


    document.add_heading(

        "Conclusion",

        level=2

    )

    document.add_paragraph(

        assignment.get(

            "conclusion",

            ""

        )

    )


    document.add_heading(

        "References",

        level=2

    )

    for reference in assignment.get(

        "references",

        []

    ):

        document.add_paragraph(

            reference,

            style="List Bullet"

        )


    output = io.BytesIO()

    document.save(

        output

    )

    output.seek(0)


    return send_file(

        output,

        as_attachment=True,

        download_name="assignment.docx",

        mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document"

    )


# =====================================================
# EXPORT ASSIGNMENT AS PDF
# =====================================================

@assignment_generator.route(

    "/api/assignment/export/pdf",

    methods=["POST"]

)
def export_assignment_pdf():

    data = request.get_json()


    if not data:

        return jsonify({

            "success": False,

            "message": "Assignment data required."

        }), 400


    assignment = data.get(

        "assignment",

        {}

    )


    output = io.BytesIO()

    pdf = SimpleDocTemplate(

        output,

        pagesize=letter

    )

    styles = getSampleStyleSheet()

    story = []


    story.append(

        Paragraph(

            f"<b>{assignment.get('title','Assignment')}</b>",

            styles["Heading1"]

        )

    )

    story.append(

        Spacer(

            1,

            12

        )

    )


    story.append(

        Paragraph(

            "<b>Introduction</b>",

            styles["Heading2"]

        )

    )

    story.append(

        Paragraph(

            assignment.get(

                "introduction",

                ""

            ),

            styles["BodyText"]

        )

    )

    story.append(

        Spacer(

            1,

            10

        )

    )


    for section in assignment.get(

        "body",

        []

    ):

        story.append(

            Paragraph(

                f"<b>{section.get('heading','')}</b>",

                styles["Heading2"]

            )

        )

        story.append(

            Paragraph(

                section.get(

                    "content",

                    ""

                ),

                styles["BodyText"]

            )

        )

        story.append(

            Spacer(

                1,

                10

            )

        )


    story.append(

        Paragraph(

            "<b>Conclusion</b>",

            styles["Heading2"]

        )

    )

    story.append(

        Paragraph(

            assignment.get(

                "conclusion",

                ""

            ),

            styles["BodyText"]

        )

    )

    story.append(

        Spacer(

            1,

            10

        )

    )


    story.append(

        Paragraph(

            "<b>References</b>",

            styles["Heading2"]

        )

    )

    for reference in assignment.get(

        "references",

        []

    ):

        story.append(

            Paragraph(

                f"• {reference}",

                styles["BodyText"]

            )

        )


    pdf.build(

        story

    )

    output.seek(0)


    return send_file(

        output,

        as_attachment=True,

        download_name="assignment.pdf",

        mimetype="application/pdf"

    )
# =====================================================
# HEALTH CHECK
# =====================================================

@assignment_generator.route(

    "/api/assignment/health",

    methods=["GET"]

)
def assignment_health():

    return jsonify({

        "success": True,

        "service": "EduSummerizer Assignment Generator",

        "status": "Running",

        "model": MODEL,

        "version": "1.0.0"

    })


# =====================================================
# MODULE INFORMATION
# =====================================================

@assignment_generator.route(

    "/api/assignment/module",

    methods=["GET"]

)
def assignment_module():

    return jsonify({

        "success": True,

        "module": "Assignment Generator",

        "provider": "OpenAI",

        "model": MODEL,

        "supported_sources": [

            "Text",

            "Topic",

            "PDF",

            "DOCX",

            "PPT",

            "Website",

            "YouTube",

            "Image OCR"

        ],

        "supported_exports": [

            "TXT",

            "DOCX",

            "PDF"

        ]

    })


# =====================================================
# ERROR HANDLERS
# =====================================================

@assignment_generator.errorhandler(400)
def assignment_bad_request(error):

    return jsonify({

        "success": False,

        "message": "Bad Request"

    }), 400


@assignment_generator.errorhandler(401)
def assignment_unauthorized(error):

    return jsonify({

        "success": False,

        "message": "Unauthorized"

    }), 401


@assignment_generator.errorhandler(403)
def assignment_forbidden(error):

    return jsonify({

        "success": False,

        "message": "Forbidden"

    }), 403


@assignment_generator.errorhandler(404)
def assignment_not_found(error):

    return jsonify({

        "success": False,

        "message": "Resource Not Found"

    }), 404


@assignment_generator.errorhandler(405)
def assignment_method_not_allowed(error):

    return jsonify({

        "success": False,

        "message": "Method Not Allowed"

    }), 405


@assignment_generator.errorhandler(413)
def assignment_payload_too_large(error):

    return jsonify({

        "success": False,

        "message": "Payload Too Large"

    }), 413


@assignment_generator.errorhandler(429)
def assignment_too_many_requests(error):

    return jsonify({

        "success": False,

        "message": "Too Many Requests"

    }), 429


@assignment_generator.errorhandler(500)
def assignment_internal_server_error(error):

    db.session.rollback()

    return jsonify({

        "success": False,

        "message": "Internal Server Error"

    }), 500


# =====================================================
# BEFORE REQUEST
# =====================================================

@assignment_generator.before_request
def assignment_before_request():

    pass


# =====================================================
# AFTER REQUEST
# =====================================================

@assignment_generator.after_request
def assignment_after_request(response):

    response.headers["Cache-Control"] = "no-store"

    response.headers["Pragma"] = "no-cache"

    response.headers["Expires"] = "0"

    response.headers["X-Content-Type-Options"] = "nosniff"

    response.headers["X-Frame-Options"] = "DENY"

    response.headers["Referrer-Policy"] = "no-referrer"

    return response


# =====================================================
# BLUEPRINT REGISTRATION
# =====================================================

def init_app(app):

    app.register_blueprint(

        assignment_generator

    )


# =====================================================
# END OF backend/assignment_generator.py
# =====================================================