# =====================================================
# EduSummerizer Flashcards Generator
# backend/flashcards.py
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

from backend.local_ai import generate_flashcards as local_generate_flashcards

from database.models import (

    db,
    UploadedFile,
    Summary,
    Notes

)

# =====================================================
# LOAD ENVIRONMENT
# =====================================================

load_dotenv()

# =====================================================
# BLUEPRINT
# =====================================================

flashcards = Blueprint(

    "flashcards",

    __name__

)

# =====================================================
# CONFIGURATION
# =====================================================

MAX_INPUT_LENGTH = 20000

SUPPORTED_IMAGES = {

    "jpg",

    "jpeg",

    "png",

    "bmp",

    "webp"

}

# =====================================================
# TEXT CLEANER
# =====================================================

def clean_text(text):

    if not text:

        return ""

    text = text.replace(

        "\r",

        " "

    )

    text = text.replace(

        "\n",

        " "

    )

    text = text.replace(

        "\t",

        " "

    )

    while "  " in text:

        text = text.replace(

            "  ",

            " "

        )

    return text.strip()

# =====================================================
# LIMIT INPUT
# =====================================================

def prepare_text(text):

    text = clean_text(

        text

    )

    if len(text) > MAX_INPUT_LENGTH:

        text = text[:MAX_INPUT_LENGTH]

    return text

# =====================================================
# IMAGE VALIDATION
# =====================================================

def allowed_image(filename):

    if "." not in filename:

        return False

    extension = filename.rsplit(

        ".",

        1

    )[1].lower()

    return extension in SUPPORTED_IMAGES

# =====================================================
# PDF EXTRACTION
# =====================================================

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

# =====================================================
# DOCX EXTRACTION
# =====================================================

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

# =====================================================
# PPT EXTRACTION
# =====================================================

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

# =====================================================
# IMAGE OCR
# =====================================================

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

# =====================================================
# WEBSITE EXTRACTION
# =====================================================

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

# =====================================================
# YOUTUBE VIDEO ID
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

# =====================================================
# YOUTUBE TRANSCRIPT
# =====================================================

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

# =====================================================
# FLASHCARD PROMPT
# =====================================================

def build_flashcard_prompt(

    text,

    count=20

):

    return f"""
Generate exactly {count} study flashcards.

Return ONLY valid JSON.

Format:

[
  {{
    "front":"Question or Term",

    "back":"Answer or Explanation"

  }}
]

Content:

{text}
"""
# =====================================================
# GENERATE FLASHCARDS USING OPENAI
# =====================================================

def generate_flashcards(

    text,

    count=20

):

    text = prepare_text(

        text

    )

    return local_generate_flashcards(
        text,
        count
    )


# =====================================================
# GENERATE FLASHCARDS FROM TEXT
# =====================================================

@flashcards.route(

    "/api/flashcards/text",

    methods=["POST"]

)
def flashcards_from_text():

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

            "message":"Text cannot be empty."

        }),400


    count = data.get(

        "count",

        20

    )


    try:

        count = int(

            count

        )

    except:

        count = 20


    count = max(

        5,

        min(

            count,

            50

        )

    )


    try:

        cards = generate_flashcards(

            text,

            count

        )


        return jsonify({

            "success":True,

            "flashcards":cards,

            "count":len(

                cards

            )

        })


    except Exception as e:

        return jsonify({

            "success":False,

            "message":str(e)

        }),500


# =====================================================
# GENERATE RANDOM STUDY FLASHCARDS
# =====================================================

@flashcards.route(

    "/api/flashcards/random",

    methods=["POST"]

)
def random_flashcards():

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


    count = data.get(

        "count",

        20

    )


    try:

        count = int(

            count

        )

    except:

        count = 20


    count = max(

        5,

        min(

            count,

            50

        )

    )


    try:

        cards = generate_flashcards(

            f"Generate study flashcards about {topic}.",

            count

        )


        return jsonify({

            "success":True,

            "topic":topic,

            "count":len(

                cards

            ),

            "flashcards":cards

        })


    except Exception as e:

        return jsonify({

            "success":False,

            "message":str(e)

        }),500


# =====================================================
# FLASHCARD MODULE INFO
# =====================================================

@flashcards.route(

    "/api/flashcards/info",

    methods=["GET"]

)
def flashcards_info():

    return jsonify({

        "success":True,

        "module":"Flashcards Generator",

        "provider":"Local",

        "model":"local",

        "minimum_cards":5,

        "maximum_cards":50

    })
# =====================================================
# GENERATE FLASHCARDS FROM PDF
# =====================================================

@flashcards.route(

    "/api/flashcards/pdf",

    methods=["POST"]

)
def flashcards_from_pdf():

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


    if not file.filename.lower().endswith(".pdf"):

        return jsonify({

            "success": False,

            "message": "Only PDF files are supported."

        }), 400


    filename = secure_filename(

        file.filename

    )


    count = request.form.get(

        "count",

        20

    )


    try:

        count = int(

            count

        )

    except:

        count = 20


    count = max(

        5,

        min(

            count,

            50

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


        cards = generate_flashcards(

            extracted_text,

            count

        )


        return jsonify({

            "success": True,

            "source": "PDF",

            "filename": filename,

            "characters": len(

                extracted_text

            ),

            "count": len(

                cards

            ),

            "flashcards": cards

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

@flashcards.route(

    "/api/flashcards/pdf/preview",

    methods=["POST"]

)
def preview_pdf_flashcards():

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


    finally:

        try:

            os.remove(

                temp.name

            )

        except:

            pass


# =====================================================
# PDF INFORMATION
# =====================================================

@flashcards.route(

    "/api/flashcards/pdf/info",

    methods=["GET"]

)
def pdf_flashcards_info():

    return jsonify({

        "success": True,

        "supported_format": ".pdf",

        "minimum_cards": 5,

        "maximum_cards": 50,

        "maximum_input_characters": MAX_INPUT_LENGTH,

        "ai_model": MODEL

    })
# =====================================================
# GENERATE FLASHCARDS FROM DOCX
# =====================================================

@flashcards.route(

    "/api/flashcards/docx",

    methods=["POST"]

)
def flashcards_from_docx():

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


    count = request.form.get(

        "count",

        20

    )


    try:

        count = int(

            count

        )

    except:

        count = 20


    count = max(

        5,

        min(

            count,

            50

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


        cards = generate_flashcards(

            extracted_text,

            count

        )


        return jsonify({

            "success":True,

            "source":"DOCX",

            "filename":filename,

            "characters":len(

                extracted_text

            ),

            "count":len(

                cards

            ),

            "flashcards":cards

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

@flashcards.route(

    "/api/flashcards/docx/preview",

    methods=["POST"]

)
def preview_docx_flashcards():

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
# DOCX INFORMATION
# =====================================================

@flashcards.route(

    "/api/flashcards/docx/info",

    methods=["GET"]

)
def docx_flashcards_info():

    return jsonify({

        "success":True,

        "supported_format":".docx",

        "minimum_cards":5,

        "maximum_cards":50,

        "maximum_input_characters":MAX_INPUT_LENGTH,

        "ai_model":MODEL

    })
# =====================================================
# GENERATE FLASHCARDS FROM PPT / PPTX
# =====================================================

@flashcards.route(

    "/api/flashcards/ppt",

    methods=["POST"]

)
def flashcards_from_ppt():

    if "user_id" not in session:

        return jsonify({

            "success":False,

            "message":"Please login first."

        }),401


    if "file" not in request.files:

        return jsonify({

            "success":False,

            "message":"PowerPoint file is required."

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

            "message":"Only PPT/PPTX files are supported."

        }),400


    filename = secure_filename(

        file.filename

    )


    count = request.form.get(

        "count",

        20

    )


    try:

        count = int(

            count

        )

    except:

        count = 20


    count = max(

        5,

        min(

            count,

            50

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


        cards = generate_flashcards(

            extracted_text,

            count

        )


        return jsonify({

            "success":True,

            "source":"PPT",

            "filename":filename,

            "characters":len(

                extracted_text

            ),

            "count":len(

                cards

            ),

            "flashcards":cards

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

@flashcards.route(

    "/api/flashcards/ppt/preview",

    methods=["POST"]

)
def preview_ppt_flashcards():

    if "user_id" not in session:

        return jsonify({

            "success":False,

            "message":"Please login first."

        }),401


    if "file" not in request.files:

        return jsonify({

            "success":False,

            "message":"PowerPoint file is required."

        }),400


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

            "success":False,

            "message":"Only PPT/PPTX files are supported."

        }),400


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

            if os.path.exists(

                temp.name

            ):

                os.remove(

                    temp.name

                )

        except:

            pass


# =====================================================
# PPT INFORMATION
# =====================================================

@flashcards.route(

    "/api/flashcards/ppt/info",

    methods=["GET"]

)
def ppt_flashcards_info():

    return jsonify({

        "success":True,

        "supported_formats":[

            ".ppt",

            ".pptx"

        ],

        "minimum_cards":5,

        "maximum_cards":50,

        "maximum_input_characters":MAX_INPUT_LENGTH,

        "ai_model":MODEL

    })
# =====================================================
# GENERATE FLASHCARDS FROM WEBSITE
# =====================================================

@flashcards.route(

    "/api/flashcards/website",

    methods=["POST"]

)
def flashcards_from_website():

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


    url = data.get(

        "url",

        ""

    ).strip()


    if url == "":

        return jsonify({

            "success":False,

            "message":"Website URL is required."

        }),400


    count = data.get(

        "count",

        20

    )


    try:

        count = int(

            count

        )

    except:

        count = 20


    count = max(

        5,

        min(

            count,

            50

        )

    )


    try:

        extracted_text = extract_website(

            url

        )


        if extracted_text.strip() == "":

            return jsonify({

                "success":False,

                "message":"No readable content found."

            }),400


        cards = generate_flashcards(

            extracted_text,

            count

        )


        return jsonify({

            "success":True,

            "source":"Website",

            "url":url,

            "characters":len(

                extracted_text

            ),

            "count":len(

                cards

            ),

            "flashcards":cards

        })


    except requests.exceptions.Timeout:

        return jsonify({

            "success":False,

            "message":"Website request timed out."

        }),408


    except requests.exceptions.RequestException as e:

        return jsonify({

            "success":False,

            "message":str(e)

        }),500


    except Exception as e:

        return jsonify({

            "success":False,

            "message":str(e)

        }),500


# =====================================================
# WEBSITE PREVIEW
# =====================================================

@flashcards.route(

    "/api/flashcards/website/preview",

    methods=["POST"]

)
def preview_website_flashcards():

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


    url = data.get(

        "url",

        ""

    ).strip()


    if url == "":

        return jsonify({

            "success":False,

            "message":"Website URL is required."

        }),400


    try:

        text = extract_website(

            url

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


# =====================================================
# WEBSITE METADATA
# =====================================================

@flashcards.route(

    "/api/flashcards/website/info",

    methods=["GET"]

)
def website_flashcards_info():

    return jsonify({

        "success":True,

        "supported_source":"Website URL",

        "minimum_cards":5,

        "maximum_cards":50,

        "maximum_input_characters":MAX_INPUT_LENGTH,

        "ai_model":MODEL

    })


# =====================================================
# TEST WEBSITE EXTRACTION
# =====================================================

@flashcards.route(

    "/api/flashcards/website/test",

    methods=["POST"]

)
def test_website_extraction():

    data = request.get_json()


    if not data:

        return jsonify({

            "success":False,

            "message":"Invalid request."

        }),400


    url = data.get(

        "url",

        ""

    ).strip()


    if url == "":

        return jsonify({

            "success":False,

            "message":"Website URL required."

        }),400


    try:

        text = extract_website(

            url

        )


        return jsonify({

            "success":True,

            "characters":len(

                text

            ),

            "words":len(

                text.split()

            ),

            "sample":text[:500]

        })


    except Exception as e:

        return jsonify({

            "success":False,

            "message":str(e)

        }),500
# =====================================================
# GENERATE FLASHCARDS FROM YOUTUBE
# =====================================================

@flashcards.route(

    "/api/flashcards/youtube",

    methods=["POST"]

)
def flashcards_from_youtube():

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


    url = data.get(

        "url",

        ""

    ).strip()


    if url == "":

        return jsonify({

            "success":False,

            "message":"YouTube URL is required."

        }),400


    count = data.get(

        "count",

        20

    )


    try:

        count = int(

            count

        )

    except:

        count = 20


    count = max(

        5,

        min(

            count,

            50

        )

    )


    try:

        transcript = extract_youtube_text(

            url

        )


        if transcript.strip() == "":

            return jsonify({

                "success":False,

                "message":"Transcript not available."

            }),400


        cards = generate_flashcards(

            transcript,

            count

        )


        return jsonify({

            "success":True,

            "source":"YouTube",

            "video_id":extract_video_id(

                url

            ),

            "characters":len(

                transcript

            ),

            "count":len(

                cards

            ),

            "flashcards":cards

        })


    except Exception as e:

        return jsonify({

            "success":False,

            "message":str(e)

        }),500


# =====================================================
# YOUTUBE PREVIEW
# =====================================================

@flashcards.route(

    "/api/flashcards/youtube/preview",

    methods=["POST"]

)
def preview_youtube_flashcards():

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


    url = data.get(

        "url",

        ""

    ).strip()


    if url == "":

        return jsonify({

            "success":False,

            "message":"YouTube URL is required."

        }),400


    try:

        transcript = extract_youtube_text(

            url

        )


        return jsonify({

            "success":True,

            "video_id":extract_video_id(

                url

            ),

            "preview":transcript[:1000],

            "characters":len(

                transcript

            )

        })


    except Exception as e:

        return jsonify({

            "success":False,

            "message":str(e)

        }),500


# =====================================================
# AVAILABLE TRANSCRIPT LANGUAGES
# =====================================================

@flashcards.route(

    "/api/flashcards/youtube/languages",

    methods=["POST"]

)
def youtube_languages():

    data = request.get_json()


    if not data:

        return jsonify({

            "success":False,

            "message":"Invalid request."

        }),400


    url = data.get(

        "url",

        ""

    ).strip()


    video_id = extract_video_id(

        url

    )


    if not video_id:

        return jsonify({

            "success":False,

            "message":"Invalid YouTube URL."

        }),400


    try:

        transcript_list = YouTubeTranscriptApi.list_transcripts(

            video_id

        )


        languages = []


        for transcript in transcript_list:

            languages.append({

                "language":transcript.language,

                "code":transcript.language_code,

                "generated":transcript.is_generated

            })


        return jsonify({

            "success":True,

            "languages":languages

        })


    except Exception as e:

        return jsonify({

            "success":False,

            "message":str(e)

        }),500


# =====================================================
# YOUTUBE MODULE INFORMATION
# =====================================================

@flashcards.route(

    "/api/flashcards/youtube/info",

    methods=["GET"]

)
def youtube_flashcards_info():

    return jsonify({

        "success":True,

        "supported_source":"YouTube",

        "minimum_cards":5,

        "maximum_cards":50,

        "maximum_input_characters":MAX_INPUT_LENGTH,

        "ai_model":MODEL

    })
# =====================================================
# GENERATE FLASHCARDS FROM IMAGE (OCR)
# =====================================================

@flashcards.route(

    "/api/flashcards/image",

    methods=["POST"]

)
def flashcards_from_image():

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


    if not allowed_image(

        file.filename

    ):

        return jsonify({

            "success": False,

            "message": "Unsupported image format."

        }), 400


    filename = secure_filename(

        file.filename

    )


    count = request.form.get(

        "count",

        20

    )


    try:

        count = int(

            count

        )

    except:

        count = 20


    count = max(

        5,

        min(

            count,

            50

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


        cards = generate_flashcards(

            extracted_text,

            count

        )


        return jsonify({

            "success": True,

            "source": "Image OCR",

            "filename": filename,

            "characters": len(

                extracted_text

            ),

            "count": len(

                cards

            ),

            "flashcards": cards

        })


    except Exception as e:

        return jsonify({

            "success": False,

            "message": str(e)

        }), 500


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

@flashcards.route(

    "/api/flashcards/image/preview",

    methods=["POST"]

)
def preview_image_flashcards():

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


    if not allowed_image(

        file.filename

    ):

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
# IMAGE INFORMATION
# =====================================================

@flashcards.route(

    "/api/flashcards/image/info",

    methods=["GET"]

)
def image_flashcards_info():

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

        "minimum_cards": 5,

        "maximum_cards": 50,

        "maximum_input_characters": MAX_INPUT_LENGTH,

        "ai_model": MODEL

    })


# =====================================================
# TEST OCR EXTRACTION
# =====================================================

@flashcards.route(

    "/api/flashcards/image/test",

    methods=["POST"]

)
def test_image_ocr():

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


    finally:

        try:

            os.remove(

                temp.name

            )

        except:

            pass
# =====================================================
# FLASHCARD STUDY SESSION
# =====================================================

@flashcards.route(

    "/api/flashcards/study",

    methods=["POST"]

)
def study_flashcards():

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


    cards = data.get(

        "flashcards",

        []

    )


    if not cards:

        return jsonify({

            "success": False,

            "message": "No flashcards provided."

        }), 400


    session["study_flashcards"] = cards

    session["study_progress"] = {

        "total": len(cards),

        "learned": 0,

        "difficult": 0

    }

    session.modified = True


    return jsonify({

        "success": True,

        "message": "Study session started.",

        "total_cards": len(cards),

        "flashcards": cards

    })


# =====================================================
# SHUFFLE FLASHCARDS
# =====================================================

@flashcards.route(

    "/api/flashcards/shuffle",

    methods=["POST"]

)
def shuffle_flashcards():

    import random


    data = request.get_json()


    cards = data.get(

        "flashcards",

        []

    )


    if not cards:

        return jsonify({

            "success": False,

            "message": "No flashcards provided."

        }), 400


    shuffled = cards.copy()

    random.shuffle(

        shuffled

    )


    return jsonify({

        "success": True,

        "flashcards": shuffled

    })


# =====================================================
# MARK FLASHCARD AS DIFFICULT
# =====================================================

@flashcards.route(

    "/api/flashcards/difficult",

    methods=["POST"]

)
def mark_difficult():

    data = request.get_json()


    card = data.get(

        "card"

    )


    difficult = session.get(

        "difficult_cards",

        []

    )


    difficult.append(

        card

    )


    session["difficult_cards"] = difficult


    progress = session.get(

        "study_progress",

        {}

    )


    progress["difficult"] = len(

        difficult

    )


    session["study_progress"] = progress

    session.modified = True


    return jsonify({

        "success": True,

        "message": "Card marked as difficult."

    })


# =====================================================
# MARK FLASHCARD AS LEARNED
# =====================================================

@flashcards.route(

    "/api/flashcards/learned",

    methods=["POST"]

)
def mark_learned():

    data = request.get_json()


    card = data.get(

        "card"

    )


    learned = session.get(

        "learned_cards",

        []

    )


    learned.append(

        card

    )


    session["learned_cards"] = learned


    progress = session.get(

        "study_progress",

        {}

    )


    progress["learned"] = len(

        learned

    )


    session["study_progress"] = progress

    session.modified = True


    return jsonify({

        "success": True,

        "message": "Card marked as learned."

    })


# =====================================================
# STUDY PROGRESS
# =====================================================

@flashcards.route(

    "/api/flashcards/progress",

    methods=["GET"]

)
def flashcard_progress():

    progress = session.get(

        "study_progress",

        {

            "total": 0,

            "learned": 0,

            "difficult": 0

        }

    )


    total = progress.get(

        "total",

        0

    )


    learned = progress.get(

        "learned",

        0

    )


    difficult = progress.get(

        "difficult",

        0

    )


    percentage = round(

        (learned / total) * 100,

        2

    ) if total else 0


    return jsonify({

        "success": True,

        "total_cards": total,

        "learned_cards": learned,

        "difficult_cards": difficult,

        "progress": percentage

    })
# =====================================================
# FLASHCARD HISTORY
# =====================================================

@flashcards.route(

    "/api/flashcards/history",

    methods=["GET"]

)
def flashcard_history():

    if "user_id" not in session:

        return jsonify({

            "success": False,

            "message": "Please login first."

        }), 401


    history = session.get(

        "flashcard_history",

        []

    )


    return jsonify({

        "success": True,

        "count": len(

            history

        ),

        "history": history

    })


# =====================================================
# SAVE FLASHCARD SESSION
# =====================================================

@flashcards.route(

    "/api/flashcards/save",

    methods=["POST"]

)
def save_flashcard_session():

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


    history = session.get(

        "flashcard_history",

        []

    )


    record = {

        "title": data.get(

            "title",

            "Untitled Flashcards"

        ),

        "source": data.get(

            "source",

            "Text"

        ),

        "cards": data.get(

            "cards",

            0

        ),

        "learned": data.get(

            "learned",

            0

        ),

        "difficult": data.get(

            "difficult",

            0

        ),

        "created_at": data.get(

            "created_at",

            ""

        )

    }


    history.append(

        record

    )


    session["flashcard_history"] = history

    session.modified = True


    return jsonify({

        "success": True,

        "message": "Flashcard session saved.",

        "history_count": len(

            history

        )

    })


# =====================================================
# FLASHCARD STATISTICS
# =====================================================

@flashcards.route(

    "/api/flashcards/statistics",

    methods=["GET"]

)
def flashcard_statistics():

    history = session.get(

        "flashcard_history",

        []

    )


    if len(history) == 0:

        return jsonify({

            "success": True,

            "total_sessions": 0,

            "total_cards": 0,

            "total_learned": 0,

            "total_difficult": 0

        })


    total_cards = sum(

        item.get(

            "cards",

            0

        )

        for item in history

    )


    total_learned = sum(

        item.get(

            "learned",

            0

        )

        for item in history

    )


    total_difficult = sum(

        item.get(

            "difficult",

            0

        )

        for item in history

    )


    return jsonify({

        "success": True,

        "total_sessions": len(

            history

        ),

        "total_cards": total_cards,

        "total_learned": total_learned,

        "total_difficult": total_difficult,

        "average_cards": round(

            total_cards /

            len(history),

            2

        )

    })


# =====================================================
# CLEAR FLASHCARD HISTORY
# =====================================================

@flashcards.route(

    "/api/flashcards/history",

    methods=["DELETE"]

)
def clear_flashcard_history():

    if "user_id" not in session:

        return jsonify({

            "success": False,

            "message": "Please login first."

        }), 401


    session["flashcard_history"] = []

    session.modified = True


    return jsonify({

        "success": True,

        "message": "Flashcard history cleared."

    })


# =====================================================
# FLASHCARD DASHBOARD
# =====================================================

@flashcards.route(

    "/api/flashcards/dashboard",

    methods=["GET"]

)
def flashcard_dashboard():

    history = session.get(

        "flashcard_history",

        []

    )


    latest = (

        history[-1]

        if history

        else None

    )


    progress = session.get(

        "study_progress",

        {

            "total": 0,

            "learned": 0,

            "difficult": 0

        }

    )


    return jsonify({

        "success": True,

        "total_sessions": len(

            history

        ),

        "latest_session": latest,

        "current_progress": progress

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
# EXPORT FLASHCARDS AS TXT
# =====================================================

@flashcards.route(

    "/api/flashcards/export/txt",

    methods=["POST"]

)
def export_flashcards_txt():

    data = request.get_json()


    if not data:

        return jsonify({

            "success":False,

            "message":"Flashcard data required."

        }),400


    cards = data.get(

        "flashcards",

        []

    )


    output = io.StringIO()


    output.write(

        "EduSummerizer Flashcards\n\n"

    )


    for index, card in enumerate(

        cards,

        start=1

    ):

        output.write(

            f"Flashcard {index}\n"

        )

        output.write(

            f"Front : {card.get('front','')}\n"

        )

        output.write(

            f"Back  : {card.get('back','')}\n"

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

        download_name="flashcards.txt",

        mimetype="text/plain"

    )


# =====================================================
# EXPORT FLASHCARDS AS DOCX
# =====================================================

@flashcards.route(

    "/api/flashcards/export/docx",

    methods=["POST"]

)
def export_flashcards_docx():

    data = request.get_json()


    if not data:

        return jsonify({

            "success":False,

            "message":"Flashcard data required."

        }),400


    cards = data.get(

        "flashcards",

        []

    )


    document = Document()

    document.add_heading(

        "EduSummerizer Flashcards",

        level=1

    )


    for index, card in enumerate(

        cards,

        start=1

    ):

        document.add_heading(

            f"Flashcard {index}",

            level=2

        )

        document.add_paragraph(

            f"Front: {card.get('front','')}"

        )

        document.add_paragraph(

            f"Back: {card.get('back','')}"

        )


    output = io.BytesIO()

    document.save(

        output

    )

    output.seek(0)


    return send_file(

        output,

        as_attachment=True,

        download_name="flashcards.docx",

        mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document"

    )


# =====================================================
# EXPORT FLASHCARDS AS PDF
# =====================================================

@flashcards.route(

    "/api/flashcards/export/pdf",

    methods=["POST"]

)
def export_flashcards_pdf():

    data = request.get_json()


    if not data:

        return jsonify({

            "success":False,

            "message":"Flashcard data required."

        }),400


    cards = data.get(

        "flashcards",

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

            "<b>EduSummerizer Flashcards</b>",

            styles["Heading1"]

        )

    )

    story.append(

        Spacer(

            1,

            12

        )

    )


    for index, card in enumerate(

        cards,

        start=1

    ):

        story.append(

            Paragraph(

                f"<b>Flashcard {index}</b>",

                styles["Heading2"]

            )

        )

        story.append(

            Paragraph(

                f"<b>Front:</b> {card.get('front','')}",

                styles["BodyText"]

            )

        )

        story.append(

            Paragraph(

                f"<b>Back:</b> {card.get('back','')}",

                styles["BodyText"]

            )

        )

        story.append(

            Spacer(

                1,

                10

            )

        )


    document.build(

        story

    )

    output.seek(0)


    return send_file(

        output,

        as_attachment=True,

        download_name="flashcards.pdf",

        mimetype="application/pdf"

    )
# =====================================================
# HEALTH CHECK
# =====================================================

@flashcards.route(

    "/api/flashcards/health",

    methods=["GET"]

)
def flashcards_health():

    return jsonify({

        "success":True,

        "service":"EduSummerizer Flashcards",

        "status":"Running",

        "model":MODEL,

        "version":"1.0.0"

    })


# =====================================================
# MODULE INFORMATION
# =====================================================

@flashcards.route(

    "/api/flashcards/info",

    methods=["GET"]

)
def flashcards_module_info():

    return jsonify({

        "success":True,

        "module":"Flashcards Generator",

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

        "minimum_cards":5,

        "maximum_cards":50

    })


# =====================================================
# ERROR HANDLERS
# =====================================================

@flashcards.errorhandler(400)
def bad_request(error):

    return jsonify({

        "success":False,

        "message":"Bad Request"

    }),400


@flashcards.errorhandler(401)
def unauthorized(error):

    return jsonify({

        "success":False,

        "message":"Unauthorized"

    }),401


@flashcards.errorhandler(403)
def forbidden(error):

    return jsonify({

        "success":False,

        "message":"Forbidden"

    }),403


@flashcards.errorhandler(404)
def not_found(error):

    return jsonify({

        "success":False,

        "message":"Resource Not Found"

    }),404


@flashcards.errorhandler(405)
def method_not_allowed(error):

    return jsonify({

        "success":False,

        "message":"Method Not Allowed"

    }),405


@flashcards.errorhandler(413)
def payload_too_large(error):

    return jsonify({

        "success":False,

        "message":"Payload Too Large"

    }),413


@flashcards.errorhandler(429)
def too_many_requests(error):

    return jsonify({

        "success":False,

        "message":"Too Many Requests"

    }),429


@flashcards.errorhandler(500)
def internal_server_error(error):

    db.session.rollback()

    return jsonify({

        "success":False,

        "message":"Internal Server Error"

    }),500


# =====================================================
# BEFORE REQUEST
# =====================================================

@flashcards.before_request
def before_request():

    pass


# =====================================================
# AFTER REQUEST
# =====================================================

@flashcards.after_request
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

        flashcards

    )


# =====================================================
# END OF backend/flashcards.py
# =====================================================