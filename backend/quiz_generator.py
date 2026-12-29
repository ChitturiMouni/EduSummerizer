# =====================================================
# EduSummerizer Quiz Generator
# backend/quiz_generator.py
# =====================================================

import os
import json
import random
import tempfile

import fitz
import requests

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

from backend.local_ai import generate_quiz as local_generate_quiz, answer_question

from database.models import (

    db,

    UploadedFile,

    Summary,

    Notes

)

# -----------------------------------------------------
# LOAD ENVIRONMENT
# -----------------------------------------------------

load_dotenv()

# -----------------------------------------------------
# BLUEPRINT
# -----------------------------------------------------

quiz_generator = Blueprint(

    "quiz_generator",

    __name__

)

# -----------------------------------------------------
# CONSTANTS
# -----------------------------------------------------

MAX_INPUT_LENGTH = 20000

SUPPORTED_IMAGES = {

    "jpg",

    "jpeg",

    "png",

    "bmp",

    "webp"

}

# -----------------------------------------------------
# CLEAN TEXT
# -----------------------------------------------------

def clean_text(text):

    if not text:

        return ""

    text = text.replace(

        "\r",

        " "

    )

    text = text.replace(

        "\t",

        " "

    )

    text = text.replace(

        "\n",

        " "

    )

    while "  " in text:

        text = text.replace(

            "  ",

            " "

        )

    return text.strip()

# -----------------------------------------------------
# LIMIT INPUT SIZE
# -----------------------------------------------------

def prepare_text(text):

    text = clean_text(

        text

    )

    if len(text) > MAX_INPUT_LENGTH:

        text = text[:MAX_INPUT_LENGTH]

    return text

# -----------------------------------------------------
# IMAGE VALIDATION
# -----------------------------------------------------

def allowed_image(filename):

    if "." not in filename:

        return False

    extension = filename.rsplit(

        ".",

        1

    )[1].lower()

    return extension in SUPPORTED_IMAGES

# -----------------------------------------------------
# PDF EXTRACTION
# -----------------------------------------------------

def extract_pdf(path):

    document = fitz.open(

        path

    )

    text = ""

    for page in document:

        text += page.get_text()

    document.close()

    return prepare_text(

        text

    )

# -----------------------------------------------------
# DOCX EXTRACTION
# -----------------------------------------------------

def extract_docx(path):

    document = Document(

        path

    )

    paragraphs = []

    for paragraph in document.paragraphs:

        paragraphs.append(

            paragraph.text

        )

    return prepare_text(

        "\n".join(

            paragraphs

        )

    )

# -----------------------------------------------------
# PPT / PPTX EXTRACTION
# -----------------------------------------------------

def extract_ppt(path):

    presentation = Presentation(

        path

    )

    slides = []

    for slide in presentation.slides:

        for shape in slide.shapes:

            if hasattr(

                shape,

                "text"

            ):

                slides.append(

                    shape.text

                )

    return prepare_text(

        "\n".join(

            slides

        )

    )

# -----------------------------------------------------
# OCR IMAGE EXTRACTION
# -----------------------------------------------------

def extract_image_text(path):

    image = Image.open(

        path

    )

    text = pytesseract.image_to_string(

        image

    )

    return prepare_text(

        text

    )

# -----------------------------------------------------
# WEBSITE EXTRACTION
# -----------------------------------------------------

def extract_website(url):

    response = requests.get(

        url,

        timeout=20,

        headers={

            "User-Agent":"Mozilla/5.0"

        }

    )

    response.raise_for_status()

    soup = BeautifulSoup(

        response.text,

        "html.parser"

    )

    for tag in soup(

        [

            "script",

            "style",

            "noscript"

        ]

    ):

        tag.decompose()

    return prepare_text(

        soup.get_text(

            separator=" "

        )

    )

# -----------------------------------------------------
# YOUTUBE VIDEO ID
# -----------------------------------------------------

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

# -----------------------------------------------------
# YOUTUBE TRANSCRIPT
# -----------------------------------------------------

def extract_youtube_text(url):

    video_id = extract_video_id(

        url

    )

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

    return prepare_text(

        text

    )

# -----------------------------------------------------
# BUILD QUIZ PROMPT
# -----------------------------------------------------

def build_quiz_prompt(

    text,

    questions=10

):

    return f"""
Create exactly {questions} multiple-choice questions.

Return ONLY valid JSON.

Format:

[
  {{
    "question":"...",

    "options":[
      "A",
      "B",
      "C",
      "D"
    ],

    "answer":"A"

  }}
]

Content:

{text}
"""
# =====================================================
# GENERATE QUIZ USING OPENAI
# =====================================================

def generate_quiz(

    text,

    questions=10

):

    text = prepare_text(

        text

    )

    return local_generate_quiz(
        text,
        questions
    )


# =====================================================
# GENERATE QUIZ FROM TEXT
# =====================================================

@quiz_generator.route(
    "/api/quiz/text",
    methods=["POST"]
)
@quiz_generator.route(
    "/api/quiz/generate",
    methods=["POST"]
)
def quiz_from_text():

    if "user_id" not in session:

        return jsonify({

            "success":False,

            "message":"Please login first."

        }),401


    data = request.get_json()


    if not data:

        return jsonify({

            "success":False,

            "message":"No request data."

        }),400


    text = data.get(

        "text",

        ""

    )


    number = data.get(

        "questions",

        10

    )


    try:

        number = int(

            number

        )

    except:

        number = 10


    if number < 1:

        number = 1


    if number > 30:

        number = 30


    if text.strip() == "":

        return jsonify({

            "success":False,

            "message":"Text cannot be empty."

        }),400


    try:

        quiz = generate_quiz(

            text,

            number

        )

        return jsonify({

            "success":True,

            "questions":len(

                quiz

            ),

            "quiz":quiz

        })

    except Exception as e:

        return jsonify({

            "success":False,

            "message":str(e)

        }),500


# =====================================================
# RANDOM PRACTICE QUIZ
# =====================================================

@quiz_generator.route(

    "/api/quiz/random",

    methods=["POST"]

)
def random_quiz():

    if "user_id" not in session:

        return jsonify({

            "success":False,

            "message":"Please login first."

        }),401


    data = request.get_json()


    topic = data.get(

        "topic",

        "General Knowledge"

    )


    try:

        quiz = generate_quiz(

            f"Generate a study quiz on {topic}.",

            10

        )

        return jsonify({

            "success":True,

            "topic":topic,

            "quiz":quiz

        })

    except Exception as e:

        return jsonify({

            "success":False,

            "message":str(e)

        }),500
# =====================================================
# GENERATE QUIZ FROM PDF
# =====================================================

@quiz_generator.route(

    "/api/quiz/pdf",

    methods=["POST"]

)
def quiz_from_pdf():

    if "user_id" not in session:

        return jsonify({

            "success":False,

            "message":"Please login first."

        }),401


    if "file" not in request.files:

        return jsonify({

            "success":False,

            "message":"PDF file is required."

        }),400


    file = request.files["file"]


    if file.filename == "":

        return jsonify({

            "success":False,

            "message":"No file selected."

        }),400


    if not file.filename.lower().endswith(".pdf"):

        return jsonify({

            "success":False,

            "message":"Only PDF files are supported."

        }),400


    filename = secure_filename(

        file.filename

    )


    question_count = request.form.get(

        "questions",

        10

    )


    try:

        question_count = int(

            question_count

        )

    except:

        question_count = 10


    if question_count < 5:

        question_count = 5

    if question_count > 30:

        question_count = 30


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

                "success":False,

                "message":"No readable text found."

            }),400


        quiz = generate_quiz(

            extracted_text,

            question_count

        )


        return jsonify({

            "success":True,

            "source":"PDF",

            "filename":filename,

            "characters":len(

                extracted_text

            ),

            "questions":len(

                quiz

            ),

            "quiz":quiz

        })


    except Exception as e:

        return jsonify({

            "success":False,

            "message":str(e)

        }),500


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
# PDF QUIZ PREVIEW
# =====================================================

@quiz_generator.route(

    "/api/quiz/pdf/preview",

    methods=["POST"]

)
def preview_pdf_text():

    if "user_id" not in session:

        return jsonify({

            "success":False,

            "message":"Please login first."

        }),401


    if "file" not in request.files:

        return jsonify({

            "success":False,

            "message":"PDF file is required."

        }),400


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

            "success":True,

            "preview":text[:1000],

            "characters":len(text)

        })

    except Exception as e:

        return jsonify({

            "success":False,

            "message":str(e)

        }),500

    finally:

        try:

            os.remove(

                temp.name

            )

        except:

            pass
# =====================================================
# GENERATE QUIZ FROM DOCX
# =====================================================

@quiz_generator.route(

    "/api/quiz/docx",

    methods=["POST"]

)
def quiz_from_docx():

    if "user_id" not in session:

        return jsonify({

            "success":False,

            "message":"Please login first."

        }),401


    if "file" not in request.files:

        return jsonify({

            "success":False,

            "message":"DOCX file is required."

        }),400


    file = request.files["file"]


    if file.filename == "":

        return jsonify({

            "success":False,

            "message":"No file selected."

        }),400


    if not file.filename.lower().endswith(".docx"):

        return jsonify({

            "success":False,

            "message":"Only DOCX files are supported."

        }),400


    filename = secure_filename(

        file.filename

    )


    question_count = request.form.get(

        "questions",

        10

    )


    try:

        question_count = int(

            question_count

        )

    except:

        question_count = 10


    question_count = max(

        5,

        min(

            question_count,

            30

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

                "success":False,

                "message":"No readable text found."

            }),400


        quiz = generate_quiz(

            extracted_text,

            question_count

        )


        return jsonify({

            "success":True,

            "source":"DOCX",

            "filename":filename,

            "characters":len(

                extracted_text

            ),

            "questions":len(

                quiz

            ),

            "quiz":quiz

        })


    except Exception as e:

        return jsonify({

            "success":False,

            "message":str(e)

        }),500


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

@quiz_generator.route(

    "/api/quiz/docx/preview",

    methods=["POST"]

)
def preview_docx():

    if "user_id" not in session:

        return jsonify({

            "success":False,

            "message":"Please login first."

        }),401


    if "file" not in request.files:

        return jsonify({

            "success":False,

            "message":"DOCX file is required."

        }),400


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

            "success":True,

            "preview":text[:1000],

            "characters":len(

                text

            )

        })


    except Exception as e:

        return jsonify({

            "success":False,

            "message":str(e)

        }),500


    finally:

        try:

            os.remove(

                temp.name

            )

        except:

            pass
# =====================================================
# GENERATE QUIZ FROM PPT / PPTX
# =====================================================

@quiz_generator.route(

    "/api/quiz/ppt",

    methods=["POST"]

)
def quiz_from_ppt():

    if "user_id" not in session:

        return jsonify({

            "success":False,

            "message":"Please login first."

        }),401


    if "file" not in request.files:

        return jsonify({

            "success":False,

            "message":"PPT/PPTX file is required."

        }),400


    file = request.files["file"]


    if file.filename == "":

        return jsonify({

            "success":False,

            "message":"No file selected."

        }),400


    extension = file.filename.rsplit(

        ".",

        1

    )[-1].lower()


    if extension not in [

        "ppt",

        "pptx"

    ]:

        return jsonify({

            "success":False,

            "message":"Only PPT and PPTX files are supported."

        }),400


    filename = secure_filename(

        file.filename

    )


    question_count = request.form.get(

        "questions",

        10

    )


    try:

        question_count = int(

            question_count

        )

    except:

        question_count = 10


    question_count = max(

        5,

        min(

            question_count,

            30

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

                "success":False,

                "message":"No readable text found."

            }),400


        quiz = generate_quiz(

            extracted_text,

            question_count

        )


        return jsonify({

            "success":True,

            "source":"PPT",

            "filename":filename,

            "characters":len(

                extracted_text

            ),

            "questions":len(

                quiz

            ),

            "quiz":quiz

        })


    except Exception as e:

        return jsonify({

            "success":False,

            "message":str(e)

        }),500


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

@quiz_generator.route(

    "/api/quiz/ppt/preview",

    methods=["POST"]

)
def preview_ppt():

    if "user_id" not in session:

        return jsonify({

            "success":False,

            "message":"Please login first."

        }),401


    if "file" not in request.files:

        return jsonify({

            "success":False,

            "message":"PPT/PPTX file is required."

        }),400


    file = request.files["file"]


    extension = file.filename.rsplit(

        ".",

        1

    )[-1].lower()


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

            "success":True,

            "preview":text[:1000],

            "characters":len(

                text

            )

        })


    except Exception as e:

        return jsonify({

            "success":False,

            "message":str(e)

        }),500


    finally:

        try:

            os.remove(

                temp.name

            )

        except:

            pass


# =====================================================
# PPT INFORMATION
# =====================================================

@quiz_generator.route(

    "/api/quiz/ppt/info",

    methods=["GET"]

)
def ppt_quiz_info():

    return jsonify({

        "success":True,

        "supported_formats":[

            ".ppt",

            ".pptx"

        ],

        "minimum_questions":5,

        "maximum_questions":30,

        "ai_model":MODEL

    })
# =====================================================
# GENERATE QUIZ FROM WEBSITE
# =====================================================

@quiz_generator.route(

    "/api/quiz/website",

    methods=["POST"]

)
def quiz_from_website():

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


    question_count = data.get(

        "questions",

        10

    )


    try:

        question_count = int(

            question_count

        )

    except:

        question_count = 10


    question_count = max(

        5,

        min(

            question_count,

            30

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


        quiz = generate_quiz(

            extracted_text,

            question_count

        )


        return jsonify({

            "success": True,

            "source": "Website",

            "url": url,

            "characters": len(

                extracted_text

            ),

            "questions": len(

                quiz

            ),

            "quiz": quiz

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

@quiz_generator.route(

    "/api/quiz/website/preview",

    methods=["POST"]

)
def preview_website():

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

            "preview": text[:1000],

            "characters": len(

                text

            )

        })


    except Exception as e:

        return jsonify({

            "success": False,

            "message": str(e)

        }), 500


# =====================================================
# WEBSITE INFORMATION
# =====================================================

@quiz_generator.route(

    "/api/quiz/website/info",

    methods=["GET"]

)
def website_quiz_info():

    return jsonify({

        "success": True,

        "supported_source": "Website URL",

        "minimum_questions": 5,

        "maximum_questions": 30,

        "maximum_input_characters": MAX_INPUT_LENGTH,

        "ai_model": MODEL

    })
# =====================================================
# GENERATE QUIZ FROM YOUTUBE
# =====================================================

@quiz_generator.route(

    "/api/quiz/youtube",

    methods=["POST"]

)
def quiz_from_youtube():

    if "user_id" not in session:

        return jsonify({

            "success": False,

            "message": "Please login first."

        }),401


    data = request.get_json()


    if not data:

        return jsonify({

            "success": False,

            "message": "Invalid request."

        }),400


    url = data.get(

        "url",

        ""

    ).strip()


    if url == "":

        return jsonify({

            "success": False,

            "message": "YouTube URL is required."

        }),400


    question_count = data.get(

        "questions",

        10

    )


    try:

        question_count = int(

            question_count

        )

    except:

        question_count = 10


    question_count = max(

        5,

        min(

            question_count,

            30

        )

    )


    try:

        transcript = extract_youtube_text(

            url

        )


        if transcript.strip() == "":

            return jsonify({

                "success": False,

                "message": "Transcript unavailable."

            }),400


        quiz = generate_quiz(

            transcript,

            question_count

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

            "questions": len(

                quiz

            ),

            "quiz": quiz

        })


    except Exception as e:

        return jsonify({

            "success": False,

            "message": str(e)

        }),500


# =====================================================
# YOUTUBE PREVIEW
# =====================================================

@quiz_generator.route(

    "/api/quiz/youtube/preview",

    methods=["POST"]

)
def preview_youtube():

    if "user_id" not in session:

        return jsonify({

            "success": False,

            "message": "Please login first."

        }),401


    data = request.get_json()


    if not data:

        return jsonify({

            "success": False,

            "message": "Invalid request."

        }),400


    url = data.get(

        "url",

        ""

    ).strip()


    if url == "":

        return jsonify({

            "success": False,

            "message": "YouTube URL is required."

        }),400


    try:

        transcript = extract_youtube_text(

            url

        )


        return jsonify({

            "success": True,

            "video_id": extract_video_id(

                url

            ),

            "preview": transcript[:1000],

            "characters": len(

                transcript

            )

        })


    except Exception as e:

        return jsonify({

            "success": False,

            "message": str(e)

        }),500


# =====================================================
# AVAILABLE TRANSCRIPT LANGUAGES
# =====================================================

@quiz_generator.route(

    "/api/quiz/youtube/languages",

    methods=["POST"]

)
def youtube_languages():

    data = request.get_json()


    if not data:

        return jsonify({

            "success": False,

            "message": "Invalid request."

        }),400


    url = data.get(

        "url",

        ""

    )


    video_id = extract_video_id(

        url

    )


    if not video_id:

        return jsonify({

            "success": False,

            "message": "Invalid YouTube URL."

        }),400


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

        }),500


# =====================================================
# YOUTUBE QUIZ INFO
# =====================================================

@quiz_generator.route(

    "/api/quiz/youtube/info",

    methods=["GET"]

)
def youtube_quiz_info():

    return jsonify({

        "success": True,

        "supported_source": "YouTube",

        "minimum_questions": 5,

        "maximum_questions": 30,

        "ai_model": MODEL

    })
# =====================================================
# GENERATE QUIZ FROM IMAGE (OCR)
# =====================================================

@quiz_generator.route(

    "/api/quiz/image",

    methods=["POST"]

)
def quiz_from_image():

    if "user_id" not in session:

        return jsonify({

            "success":False,

            "message":"Please login first."

        }),401


    if "file" not in request.files:

        return jsonify({

            "success":False,

            "message":"Image file is required."

        }),400


    file = request.files["file"]


    if file.filename == "":

        return jsonify({

            "success":False,

            "message":"No image selected."

        }),400


    if not allowed_image(

        file.filename

    ):

        return jsonify({

            "success":False,

            "message":"Unsupported image format."

        }),400


    filename = secure_filename(

        file.filename

    )


    question_count = request.form.get(

        "questions",

        10

    )


    try:

        question_count = int(

            question_count

        )

    except:

        question_count = 10


    question_count = max(

        5,

        min(

            question_count,

            30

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

                "success":False,

                "message":"No readable text found."

            }),400


        quiz = generate_quiz(

            extracted_text,

            question_count

        )


        return jsonify({

            "success":True,

            "source":"Image OCR",

            "filename":filename,

            "characters":len(

                extracted_text

            ),

            "questions":len(

                quiz

            ),

            "quiz":quiz

        })


    except Exception as e:

        return jsonify({

            "success":False,

            "message":str(e)

        }),500


    finally:

        try:

            if os.path.exists(

                image_path

            ):

                os.remove(

                    image_path

                )

        except:

            pass


# =====================================================
# IMAGE OCR PREVIEW
# =====================================================

@quiz_generator.route(

    "/api/quiz/image/preview",

    methods=["POST"]

)
def preview_image():

    if "user_id" not in session:

        return jsonify({

            "success":False,

            "message":"Please login first."

        }),401


    if "file" not in request.files:

        return jsonify({

            "success":False,

            "message":"Image file is required."

        }),400


    file = request.files["file"]


    if file.filename == "":

        return jsonify({

            "success":False,

            "message":"No image selected."

        }),400


    if not allowed_image(

        file.filename

    ):

        return jsonify({

            "success":False,

            "message":"Unsupported image format."

        }),400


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

            "success":True,

            "preview":text[:1000],

            "characters":len(

                text

            )

        })


    except Exception as e:

        return jsonify({

            "success":False,

            "message":str(e)

        }),500


    finally:

        try:

            os.remove(

                temp.name

            )

        except:

            pass


# =====================================================
# IMAGE QUIZ INFORMATION
# =====================================================

@quiz_generator.route(

    "/api/quiz/image/info",

    methods=["GET"]

)
def image_quiz_info():

    return jsonify({

        "success":True,

        "supported_formats":[

            "jpg",

            "jpeg",

            "png",

            "bmp",

            "webp"

        ],

        "ocr_engine":"Tesseract OCR",

        "minimum_questions":5,

        "maximum_questions":30,

        "maximum_input_characters":MAX_INPUT_LENGTH,

        "ai_model":MODEL

    })
# =====================================================
# SUBMIT QUIZ
# =====================================================

@quiz_generator.route(

    "/api/quiz/submit",

    methods=["POST"]

)
def submit_quiz():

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


    quiz = data.get(

        "quiz",

        []

    )


    answers = data.get(

        "answers",

        {}

    )


    if not quiz:

        return jsonify({

            "success":False,

            "message":"Quiz data is missing."

        }),400


    total_questions = len(

        quiz

    )


    score = 0

    results = []


    for index, question in enumerate(

        quiz,

        start=1

    ):

        correct = str(

            question.get(

                "answer",

                ""

            )

        ).strip()


        user_answer = str(

            answers.get(

                str(index),

                ""

            )

        ).strip()


        is_correct = (

            user_answer.lower()

            ==

            correct.lower()

        )


        if is_correct:

            score += 1


        results.append({

            "question_number":index,

            "question":question.get(

                "question",

                ""

            ),

            "selected":user_answer,

            "correct_answer":correct,

            "correct":is_correct

        })


    percentage = round(

        (

            score /

            total_questions

        ) * 100,

        2

    ) if total_questions else 0


    status = (

        "PASS"

        if percentage >= 50

        else "FAIL"

    )


    return jsonify({

        "success":True,

        "score":score,

        "total":total_questions,

        "percentage":percentage,

        "status":status,

        "results":results

    })


# =====================================================
# QUIZ RESULT SUMMARY
# =====================================================

@quiz_generator.route(

    "/api/quiz/result-summary",

    methods=["POST"]

)
def quiz_result_summary():

    data = request.get_json()


    if not data:

        return jsonify({

            "success":False,

            "message":"Invalid request."

        }),400


    quiz = data.get(

        "quiz",

        []

    )


    answers = data.get(

        "answers",

        {}

    )


    total = len(

        quiz

    )

    correct = 0


    for i, question in enumerate(

        quiz,

        start=1

    ):

        if str(

            answers.get(

                str(i),

                ""

            )

        ).strip().lower() == str(

            question.get(

                "answer",

                ""

            )

        ).strip().lower():

            correct += 1


    wrong = total - correct


    percentage = round(

        (

            correct /

            total

        ) * 100,

        2

    ) if total else 0


    return jsonify({

        "success":True,

        "total_questions":total,

        "correct_answers":correct,

        "wrong_answers":wrong,

        "percentage":percentage,

        "status":"PASS"

        if percentage >= 50

        else "FAIL"

    })


# =====================================================
# QUIZ SCORE ONLY
# =====================================================

@quiz_generator.route(

    "/api/quiz/score",

    methods=["POST"]

)
def quiz_score():

    data = request.get_json()


    quiz = data.get(

        "quiz",

        []

    )


    answers = data.get(

        "answers",

        {}

    )


    score = 0


    for i, question in enumerate(

        quiz,

        start=1

    ):

        if str(

            answers.get(

                str(i),

                ""

            )

        ).strip().lower() == str(

            question.get(

                "answer",

                ""

            )

        ).strip().lower():

            score += 1


    return jsonify({

        "success":True,

        "score":score,

        "total":len(quiz)

    })
# =====================================================
# QUIZ SESSION HISTORY
# =====================================================

@quiz_generator.route(

    "/api/quiz/history",

    methods=["GET"]

)
def quiz_history():

    if "quiz_history" not in session:

        session["quiz_history"] = []


    return jsonify({

        "success":True,

        "count":len(

            session["quiz_history"]

        ),

        "history":session["quiz_history"]

    })


# =====================================================
# SAVE QUIZ RESULT
# =====================================================

@quiz_generator.route(

    "/api/quiz/save",

    methods=["POST"]

)
def save_quiz_result():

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


    record = {

        "title":data.get(

            "title",

            "Practice Quiz"

        ),

        "score":data.get(

            "score",

            0

        ),

        "total":data.get(

            "total",

            0

        ),

        "percentage":data.get(

            "percentage",

            0

        ),

        "status":data.get(

            "status",

            "PASS"

        )

    }


    history = session.get(

        "quiz_history",

        []

    )

    history.append(

        record

    )

    session["quiz_history"] = history

    session.modified = True


    return jsonify({

        "success":True,

        "message":"Quiz result saved.",

        "history_count":len(history)

    })


# =====================================================
# QUIZ STATISTICS
# =====================================================

@quiz_generator.route(

    "/api/quiz/statistics",

    methods=["GET"]

)
def quiz_statistics():

    history = session.get(

        "quiz_history",

        []

    )


    total = len(

        history

    )


    if total == 0:

        return jsonify({

            "success":True,

            "total_quizzes":0,

            "average_percentage":0,

            "highest_percentage":0,

            "lowest_percentage":0

        })


    percentages = [

        item.get(

            "percentage",

            0

        )

        for item in history

    ]


    return jsonify({

        "success":True,

        "total_quizzes":total,

        "average_percentage":round(

            sum(percentages)/total,

            2

        ),

        "highest_percentage":max(

            percentages

        ),

        "lowest_percentage":min(

            percentages

        )

    })


# =====================================================
# DELETE QUIZ HISTORY
# =====================================================

@quiz_generator.route(

    "/api/quiz/history",

    methods=["DELETE"]

)
def delete_quiz_history():

    session["quiz_history"] = []

    session.modified = True


    return jsonify({

        "success":True,

        "message":"Quiz history cleared."

    })


# =====================================================
# DASHBOARD SUMMARY
# =====================================================

@quiz_generator.route(

    "/api/quiz/dashboard",

    methods=["GET"]

)
def quiz_dashboard():

    history = session.get(

        "quiz_history",

        []

    )


    total = len(

        history

    )


    latest = (

        history[-1]

        if total

        else None

    )


    return jsonify({

        "success":True,

        "total_quizzes":total,

        "latest_result":latest

    })
# =====================================================
# IMPORTS FOR EXPORT
# =====================================================

import io

from flask import send_file

from docx import Document

from reportlab.platypus import (

    SimpleDocTemplate,

    Paragraph

)

from reportlab.lib.styles import getSampleStyleSheet

from reportlab.lib.pagesizes import letter


# =====================================================
# EXPORT QUIZ AS TXT
# =====================================================

@quiz_generator.route(

    "/api/quiz/export/txt",

    methods=["POST"]

)
def export_quiz_txt():

    data = request.get_json()


    if not data:

        return jsonify({

            "success":False,

            "message":"Quiz data required."

        }),400


    quiz = data.get(

        "quiz",

        []

    )


    output = io.StringIO()


    output.write(

        "EduSummerizer Quiz\n\n"

    )


    for index, question in enumerate(

        quiz,

        start=1

    ):

        output.write(

            f"{index}. {question.get('question','')}\n"

        )


        options = question.get(

            "options",

            []

        )


        for i, option in enumerate(options):

            letter_option = chr(

                65 + i

            )

            output.write(

                f"   {letter_option}. {option}\n"

            )


        output.write(

            f"\nAnswer: {question.get('answer','')}\n"

        )

        output.write(

            "-" * 60 + "\n\n"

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

        download_name="quiz.txt",

        mimetype="text/plain"

    )


# =====================================================
# EXPORT QUIZ AS DOCX
# =====================================================

@quiz_generator.route(

    "/api/quiz/export/docx",

    methods=["POST"]

)
def export_quiz_docx():

    data = request.get_json()


    if not data:

        return jsonify({

            "success":False,

            "message":"Quiz data required."

        }),400


    quiz = data.get(

        "quiz",

        []

    )


    document = Document()

    document.add_heading(

        "EduSummerizer Quiz",

        level=1

    )


    for index, question in enumerate(

        quiz,

        start=1

    ):

        document.add_heading(

            f"Question {index}",

            level=2

        )

        document.add_paragraph(

            question.get(

                "question",

                ""

            )

        )


        options = question.get(

            "options",

            []

        )


        for i, option in enumerate(options):

            document.add_paragraph(

                f"{chr(65+i)}. {option}"

            )


        document.add_paragraph(

            f"Answer: {question.get('answer','')}"

        )


    output = io.BytesIO()

    document.save(

        output

    )

    output.seek(0)


    return send_file(

        output,

        as_attachment=True,

        download_name="quiz.docx",

        mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document"

    )


# =====================================================
# EXPORT QUIZ AS PDF
# =====================================================

@quiz_generator.route(

    "/api/quiz/export/pdf",

    methods=["POST"]

)
def export_quiz_pdf():

    data = request.get_json()


    if not data:

        return jsonify({

            "success":False,

            "message":"Quiz data required."

        }),400


    quiz = data.get(

        "quiz",

        []

    )


    output = io.BytesIO()

    document = SimpleDocTemplate(

        output,

        pagesize=letter

    )

    styles = getSampleStyleSheet()

    story = []


    story.append(

        Paragraph(

            "<b>EduSummerizer Quiz</b>",

            styles["Heading1"]

        )

    )


    for index, question in enumerate(

        quiz,

        start=1

    ):

        story.append(

            Paragraph(

                f"<b>Question {index}</b>",

                styles["Heading2"]

            )

        )

        story.append(

            Paragraph(

                question.get(

                    "question",

                    ""

                ),

                styles["BodyText"]

            )

        )


        options = question.get(

            "options",

            []

        )


        for i, option in enumerate(options):

            story.append(

                Paragraph(

                    f"{chr(65+i)}. {option}",

                    styles["BodyText"]

                )

            )


        story.append(

            Paragraph(

                f"<b>Answer:</b> {question.get('answer','')}",

                styles["BodyText"]

            )

        )


    document.build(

        story

    )

    output.seek(0)


    return send_file(

        output,

        as_attachment=True,

        download_name="quiz.pdf",

        mimetype="application/pdf"

    )
# =====================================================
# QUIZ GENERATOR HEALTH CHECK
# =====================================================

@quiz_generator.route(

    "/api/quiz/health",

    methods=["GET"]

)
def quiz_health():

    return jsonify({

        "success":True,

        "service":"EduSummerizer Quiz Generator",

        "status":"Running",

        "model":MODEL,

        "version":"1.0.0"

    })


# =====================================================
# QUIZ MODULE INFORMATION
# =====================================================

@quiz_generator.route(

    "/api/quiz/info",

    methods=["GET"]

)
def quiz_information():

    return jsonify({

        "success":True,

        "module":"Quiz Generator",

        "provider":"Local",

        "model":"local",

        "supported_sources":[

            "Text",

            "PDF",

            "DOCX",

            "PPT",

            "Website",

            "YouTube",

            "Image OCR"

        ],

        "export_formats":[

            "TXT",

            "DOCX",

            "PDF"

        ],

        "minimum_questions":5,

        "maximum_questions":30

    })


# =====================================================
# ERROR HANDLERS
# =====================================================

@quiz_generator.errorhandler(400)
def bad_request(error):

    return jsonify({

        "success":False,

        "message":"Bad Request"

    }),400


@quiz_generator.errorhandler(401)
def unauthorized(error):

    return jsonify({

        "success":False,

        "message":"Unauthorized"

    }),401


@quiz_generator.errorhandler(403)
def forbidden(error):

    return jsonify({

        "success":False,

        "message":"Forbidden"

    }),403


@quiz_generator.errorhandler(404)
def not_found(error):

    return jsonify({

        "success":False,

        "message":"Resource Not Found"

    }),404


@quiz_generator.errorhandler(405)
def method_not_allowed(error):

    return jsonify({

        "success":False,

        "message":"Method Not Allowed"

    }),405


@quiz_generator.errorhandler(413)
def payload_too_large(error):

    return jsonify({

        "success":False,

        "message":"Payload Too Large"

    }),413


@quiz_generator.errorhandler(429)
def too_many_requests(error):

    return jsonify({

        "success":False,

        "message":"Too Many Requests"

    }),429


@quiz_generator.errorhandler(500)
def internal_server_error(error):

    db.session.rollback()

    return jsonify({

        "success":False,

        "message":"Internal Server Error"

    }),500


# =====================================================
# BEFORE REQUEST
# =====================================================

@quiz_generator.before_request
def before_request():

    pass


# =====================================================
# AFTER REQUEST
# =====================================================

@quiz_generator.after_request
def after_request(response):

    response.headers["Cache-Control"] = "no-store"

    response.headers["Pragma"] = "no-cache"

    response.headers["Expires"] = "0"

    response.headers["X-Content-Type-Options"] = "nosniff"

    response.headers["X-Frame-Options"] = "DENY"

    response.headers["Referrer-Policy"] = "no-referrer"

    return response


# =====================================================
# REGISTER BLUEPRINT
# =====================================================

def init_app(app):

    app.register_blueprint(

        quiz_generator

    )


# =====================================================
# END OF backend/quiz_generator.py
# =====================================================