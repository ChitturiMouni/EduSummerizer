# =====================================================
# EduSummerizer Roadmap Generator
# backend/roadmap_generator.py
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

from backend.local_ai import generate_roadmap as local_generate_roadmap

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

roadmap_generator = Blueprint(

    "roadmap_generator",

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
# ROADMAP PROMPT
# =====================================================

def build_roadmap_prompt(

    text,

    duration="30 Days"

):

    return f"""
Create a detailed study roadmap.

Return ONLY valid JSON.

Format:

{{
    "title":"Roadmap Title",

    "duration":"{duration}",

    "overview":"Short overview",

    "milestones":[

        {{

            "week":"Week 1",

            "goal":"Goal",

            "topics":[

                "Topic 1",

                "Topic 2"

            ],

            "tasks":[

                "Task 1",

                "Task 2"

            ]

        }}

    ]

}}

Study Material:

{text}
"""
# =====================================================
# GENERATE ROADMAP USING OPENAI
# =====================================================

def generate_roadmap(

    text,

    duration="30 Days"

):

    text = prepare_text(

        text

    )

    return local_generate_roadmap(
        text,
        duration
    )


# =====================================================
# GENERATE ROADMAP FROM TEXT
# =====================================================

@roadmap_generator.route(

    "/api/roadmap/text",

    methods=["POST"]

)
def roadmap_from_text():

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


    duration = data.get(

        "duration",

        "30 Days"

    )


    try:

        roadmap = generate_roadmap(

            text,

            duration

        )


        return jsonify({

            "success":True,

            "roadmap":roadmap

        })


    except Exception as e:

        return jsonify({

            "success":False,

            "message":str(e)

        }),500


# =====================================================
# GENERATE ROADMAP FROM TOPIC
# =====================================================

@roadmap_generator.route(

    "/api/roadmap/topic",

    methods=["POST"]

)
def roadmap_from_topic():

    if "user_id" not in session:

        return jsonify({

            "success":False,

            "message":"Please login first."

        }),401


    data = request.get_json()


    topic = data.get(

        "topic",

        ""

    ).strip()


    if topic == "":

        return jsonify({

            "success":False,

            "message":"Topic is required."

        }),400


    duration = data.get(

        "duration",

        "30 Days"

    )


    prompt = f"""

Create a complete learning roadmap for:

{topic}

"""

    try:

        roadmap = generate_roadmap(

            prompt,

            duration

        )


        return jsonify({

            "success":True,

            "roadmap":roadmap

        })


    except Exception as e:

        return jsonify({

            "success":False,

            "message":str(e)

        }),500


# =====================================================
# ROADMAP MODULE INFORMATION
# =====================================================

@roadmap_generator.route(

    "/api/roadmap/info",

    methods=["GET"]

)
def roadmap_info():

    return jsonify({

        "success":True,

        "module":"Roadmap Generator",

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

        "supported_durations":[

            "7 Days",

            "14 Days",

            "30 Days",

            "60 Days",

            "90 Days"

        ]

    })


# =====================================================
# RANDOM ROADMAP
# =====================================================

@roadmap_generator.route(

    "/api/roadmap/sample",

    methods=["POST"]

)
def sample_roadmap():

    data = request.get_json()


    topic = data.get(

        "topic",

        "Python Programming"

    )


    duration = data.get(

        "duration",

        "30 Days"

    )


    try:

        roadmap = generate_roadmap(

            topic,

            duration

        )


        return jsonify({

            "success":True,

            "roadmap":roadmap

        })


    except Exception as e:

        return jsonify({

            "success":False,

            "message":str(e)

        }),500
# =====================================================
# GENERATE ROADMAP FROM PDF
# =====================================================

@roadmap_generator.route(

    "/api/roadmap/pdf",

    methods=["POST"]

)
def roadmap_from_pdf():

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


    if not file.filename.lower().endswith(

        ".pdf"

    ):

        return jsonify({

            "success":False,

            "message":"Only PDF files are supported."

        }),400


    filename = secure_filename(

        file.filename

    )


    duration = request.form.get(

        "duration",

        "30 Days"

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

                "success":False,

                "message":"No readable text found."

            }),400


        roadmap = generate_roadmap(

            extracted_text,

            duration

        )


        return jsonify({

            "success":True,

            "source":"PDF",

            "filename":filename,

            "characters":len(

                extracted_text

            ),

            "roadmap":roadmap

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
# PDF PREVIEW
# =====================================================

@roadmap_generator.route(

    "/api/roadmap/pdf/preview",

    methods=["POST"]

)
def roadmap_pdf_preview():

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

            "characters":len(

                text

            ),

            "preview":text[:1000]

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
# PDF MODULE INFORMATION
# =====================================================

@roadmap_generator.route(

    "/api/roadmap/pdf/info",

    methods=["GET"]

)
def roadmap_pdf_info():

    return jsonify({

        "success":True,

        "supported_format":".pdf",

        "maximum_input_characters":MAX_INPUT_LENGTH,

        "default_duration":"30 Days",

        "ai_model":MODEL

    })
# =====================================================
# GENERATE ROADMAP FROM DOCX
# =====================================================

@roadmap_generator.route(

    "/api/roadmap/docx",

    methods=["POST"]

)
def roadmap_from_docx():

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


    if not file.filename.lower().endswith(

        ".docx"

    ):

        return jsonify({

            "success":False,

            "message":"Only DOCX files are supported."

        }),400


    filename = secure_filename(

        file.filename

    )


    duration = request.form.get(

        "duration",

        "30 Days"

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


        roadmap = generate_roadmap(

            extracted_text,

            duration

        )


        return jsonify({

            "success":True,

            "source":"DOCX",

            "filename":filename,

            "characters":len(

                extracted_text

            ),

            "roadmap":roadmap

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

@roadmap_generator.route(

    "/api/roadmap/docx/preview",

    methods=["POST"]

)
def roadmap_docx_preview():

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

            "characters":len(

                text

            ),

            "preview":text[:1000]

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
# DOCX MODULE INFORMATION
# =====================================================

@roadmap_generator.route(

    "/api/roadmap/docx/info",

    methods=["GET"]

)
def roadmap_docx_info():

    return jsonify({

        "success":True,

        "supported_format":".docx",

        "maximum_input_characters":MAX_INPUT_LENGTH,

        "default_duration":"30 Days",

        "ai_model":MODEL

    })
# =====================================================
# GENERATE ROADMAP FROM PPT / PPTX
# =====================================================

@roadmap_generator.route(

    "/api/roadmap/ppt",

    methods=["POST"]

)
def roadmap_from_ppt():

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


    duration = request.form.get(

        "duration",

        "30 Days"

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


        roadmap = generate_roadmap(

            extracted_text,

            duration

        )


        return jsonify({

            "success": True,

            "source": "PPT",

            "filename": filename,

            "characters": len(

                extracted_text

            ),

            "roadmap": roadmap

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

@roadmap_generator.route(

    "/api/roadmap/ppt/preview",

    methods=["POST"]

)
def roadmap_ppt_preview():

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

@roadmap_generator.route(

    "/api/roadmap/ppt/info",

    methods=["GET"]

)
def roadmap_ppt_info():

    return jsonify({

        "success": True,

        "supported_formats": [

            ".ppt",

            ".pptx"

        ],

        "maximum_input_characters": MAX_INPUT_LENGTH,

        "default_duration": "30 Days",

        "ai_model": MODEL

    })
# =====================================================
# GENERATE ROADMAP FROM WEBSITE
# =====================================================

@roadmap_generator.route(

    "/api/roadmap/website",

    methods=["POST"]

)
def roadmap_from_website():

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


    duration = data.get(

        "duration",

        "30 Days"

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


        roadmap = generate_roadmap(

            extracted_text,

            duration

        )


        return jsonify({

            "success":True,

            "source":"Website",

            "url":url,

            "characters":len(

                extracted_text

            ),

            "roadmap":roadmap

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

@roadmap_generator.route(

    "/api/roadmap/website/preview",

    methods=["POST"]

)
def roadmap_website_preview():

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

            "characters":len(

                text

            ),

            "preview":text[:1000]

        })


    except Exception as e:

        return jsonify({

            "success":False,

            "message":str(e)

        }),500


# =====================================================
# TEST WEBSITE EXTRACTION
# =====================================================

@roadmap_generator.route(

    "/api/roadmap/website/test",

    methods=["POST"]

)
def roadmap_website_test():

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
# WEBSITE MODULE INFORMATION
# =====================================================

@roadmap_generator.route(

    "/api/roadmap/website/info",

    methods=["GET"]

)
def roadmap_website_info():

    return jsonify({

        "success":True,

        "supported_source":"Website URL",

        "default_duration":"30 Days",

        "maximum_input_characters":MAX_INPUT_LENGTH,

        "ai_model":MODEL

    })
# =====================================================
# GENERATE ROADMAP FROM WEBSITE
# =====================================================

@roadmap_generator.route(

    "/api/roadmap/website",

    methods=["POST"]

)
def roadmap_from_website():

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


    duration = data.get(

        "duration",

        "30 Days"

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


        roadmap = generate_roadmap(

            extracted_text,

            duration

        )


        return jsonify({

            "success":True,

            "source":"Website",

            "url":url,

            "characters":len(

                extracted_text

            ),

            "roadmap":roadmap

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

@roadmap_generator.route(

    "/api/roadmap/website/preview",

    methods=["POST"]

)
def roadmap_website_preview():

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

            "characters":len(

                text

            ),

            "preview":text[:1000]

        })


    except Exception as e:

        return jsonify({

            "success":False,

            "message":str(e)

        }),500


# =====================================================
# TEST WEBSITE EXTRACTION
# =====================================================

@roadmap_generator.route(

    "/api/roadmap/website/test",

    methods=["POST"]

)
def roadmap_website_test():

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
# WEBSITE MODULE INFORMATION
# =====================================================

@roadmap_generator.route(

    "/api/roadmap/website/info",

    methods=["GET"]

)
def roadmap_website_info():

    return jsonify({

        "success":True,

        "supported_source":"Website URL",

        "default_duration":"30 Days",

        "maximum_input_characters":MAX_INPUT_LENGTH,

        "ai_model":MODEL

    })
# =====================================================
# GENERATE ROADMAP FROM YOUTUBE
# =====================================================

@roadmap_generator.route(

    "/api/roadmap/youtube",

    methods=["POST"]

)
def roadmap_from_youtube():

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


    duration = data.get(

        "duration",

        "30 Days"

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


        roadmap = generate_roadmap(

            transcript,

            duration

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

            "roadmap":roadmap

        })


    except Exception as e:

        return jsonify({

            "success":False,

            "message":str(e)

        }),500


# =====================================================
# YOUTUBE PREVIEW
# =====================================================

@roadmap_generator.route(

    "/api/roadmap/youtube/preview",

    methods=["POST"]

)
def roadmap_youtube_preview():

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

            "characters":len(

                transcript

            ),

            "preview":transcript[:1000]

        })


    except Exception as e:

        return jsonify({

            "success":False,

            "message":str(e)

        }),500


# =====================================================
# AVAILABLE TRANSCRIPT LANGUAGES
# =====================================================

@roadmap_generator.route(

    "/api/roadmap/youtube/languages",

    methods=["POST"]

)
def roadmap_youtube_languages():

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

@roadmap_generator.route(

    "/api/roadmap/youtube/info",

    methods=["GET"]

)
def roadmap_youtube_info():

    return jsonify({

        "success":True,

        "supported_source":"YouTube",

        "default_duration":"30 Days",

        "maximum_input_characters":MAX_INPUT_LENGTH,

        "ai_model":MODEL

    })
# =====================================================
# GENERATE ROADMAP FROM IMAGE (OCR)
# =====================================================

@roadmap_generator.route(

    "/api/roadmap/image",

    methods=["POST"]

)
def roadmap_from_image():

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


    duration = request.form.get(

        "duration",

        "30 Days"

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


        roadmap = generate_roadmap(

            extracted_text,

            duration

        )


        return jsonify({

            "success":True,

            "source":"Image OCR",

            "filename":filename,

            "characters":len(

                extracted_text

            ),

            "roadmap":roadmap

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
# IMAGE PREVIEW
# =====================================================

@roadmap_generator.route(

    "/api/roadmap/image/preview",

    methods=["POST"]

)
def roadmap_image_preview():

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

            "characters":len(

                text

            ),

            "preview":text[:1000]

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
# IMAGE OCR TEST
# =====================================================

@roadmap_generator.route(

    "/api/roadmap/image/test",

    methods=["POST"]

)
def roadmap_image_test():

    if "file" not in request.files:

        return jsonify({

            "success":False,

            "message":"Image file is required."

        }),400


    file = request.files["file"]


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
# IMAGE MODULE INFORMATION
# =====================================================

@roadmap_generator.route(

    "/api/roadmap/image/info",

    methods=["GET"]

)
def roadmap_image_info():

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

        "default_duration":"30 Days",

        "maximum_input_characters":MAX_INPUT_LENGTH,

        "ai_model":MODEL

    })
# =====================================================
# START ROADMAP STUDY SESSION
# =====================================================

@roadmap_generator.route(

    "/api/roadmap/study",

    methods=["POST"]

)
def start_roadmap_study():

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


    roadmap = data.get(

        "roadmap",

        {}

    )


    milestones = roadmap.get(

        "milestones",

        []

    )


    session["roadmap_progress"] = {

        "total": len(

            milestones

        ),

        "completed": [],

        "started": True

    }

    session.modified = True


    return jsonify({

        "success": True,

        "message": "Roadmap study session started.",

        "total_milestones": len(

            milestones

        )

    })


# =====================================================
# MARK MILESTONE COMPLETED
# =====================================================

@roadmap_generator.route(

    "/api/roadmap/progress/complete",

    methods=["POST"]

)
def complete_milestone():

    if "user_id" not in session:

        return jsonify({

            "success": False,

            "message": "Please login first."

        }), 401


    data = request.get_json()


    milestone = data.get(

        "milestone"

    )


    if milestone is None:

        return jsonify({

            "success": False,

            "message": "Milestone is required."

        }), 400


    progress = session.get(

        "roadmap_progress",

        {

            "total": 0,

            "completed": []

        }

    )


    completed = progress.get(

        "completed",

        []

    )


    if milestone not in completed:

        completed.append(

            milestone

        )


    progress["completed"] = completed

    session["roadmap_progress"] = progress

    session.modified = True


    return jsonify({

        "success": True,

        "completed": len(

            completed

        )

    })


# =====================================================
# CURRENT STUDY STATUS
# =====================================================

@roadmap_generator.route(

    "/api/roadmap/status",

    methods=["GET"]

)
def roadmap_status():

    progress = session.get(

        "roadmap_progress",

        {

            "total": 0,

            "completed": [],

            "started": False

        }

    )


    total = progress.get(

        "total",

        0

    )


    completed = len(

        progress.get(

            "completed",

            []

        )

    )


    percentage = round(

        (completed / total) * 100,

        2

    ) if total else 0


    return jsonify({

        "success": True,

        "started": progress.get(

            "started",

            False

        ),

        "total_milestones": total,

        "completed_milestones": completed,

        "completion_percentage": percentage

    })


# =====================================================
# RESET ROADMAP PROGRESS
# =====================================================

@roadmap_generator.route(

    "/api/roadmap/progress/reset",

    methods=["POST"]

)
def reset_roadmap_progress():

    session["roadmap_progress"] = {

        "total": 0,

        "completed": [],

        "started": False

    }

    session.modified = True


    return jsonify({

        "success": True,

        "message": "Roadmap progress reset."

    })


# =====================================================
# ROADMAP DASHBOARD
# =====================================================

@roadmap_generator.route(

    "/api/roadmap/dashboard",

    methods=["GET"]

)
def roadmap_dashboard():

    progress = session.get(

        "roadmap_progress",

        {

            "total": 0,

            "completed": [],

            "started": False

        }

    )


    total = progress.get(

        "total",

        0

    )


    completed = len(

        progress.get(

            "completed",

            []

        )

    )


    percentage = round(

        (completed / total) * 100,

        2

    ) if total else 0


    return jsonify({

        "success": True,

        "started": progress.get(

            "started",

            False

        ),

        "total": total,

        "completed": completed,

        "remaining": max(

            total - completed,

            0

        ),

        "completion_percentage": percentage

    })
# =====================================================
# ROADMAP HISTORY
# =====================================================

@roadmap_generator.route(

    "/api/roadmap/history",

    methods=["GET"]

)
def roadmap_history():

    if "user_id" not in session:

        return jsonify({

            "success": False,

            "message": "Please login first."

        }), 401


    history = session.get(

        "roadmap_history",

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
# SAVE ROADMAP SESSION
# =====================================================

@roadmap_generator.route(

    "/api/roadmap/save",

    methods=["POST"]

)
def save_roadmap_session():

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

        "roadmap_history",

        []

    )


    record = {

        "title": data.get(

            "title",

            "Untitled Roadmap"

        ),

        "duration": data.get(

            "duration",

            "30 Days"

        ),

        "source": data.get(

            "source",

            "Text"

        ),

        "milestones": data.get(

            "milestones",

            0

        ),

        "completed": data.get(

            "completed",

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


    session["roadmap_history"] = history

    session.modified = True


    return jsonify({

        "success": True,

        "message": "Roadmap session saved.",

        "history_count": len(

            history

        )

    })


# =====================================================
# ROADMAP STATISTICS
# =====================================================

@roadmap_generator.route(

    "/api/roadmap/statistics",

    methods=["GET"]

)
def roadmap_statistics():

    history = session.get(

        "roadmap_history",

        []

    )


    if len(history) == 0:

        return jsonify({

            "success": True,

            "total_sessions": 0,

            "total_milestones": 0,

            "total_completed": 0,

            "average_completion": 0

        })


    total_milestones = sum(

        item.get(

            "milestones",

            0

        )

        for item in history

    )


    total_completed = sum(

        item.get(

            "completed",

            0

        )

        for item in history

    )


    average_completion = round(

        (

            total_completed /

            total_milestones

        ) * 100,

        2

    ) if total_milestones else 0


    return jsonify({

        "success": True,

        "total_sessions": len(

            history

        ),

        "total_milestones": total_milestones,

        "total_completed": total_completed,

        "average_completion": average_completion

    })


# =====================================================
# CLEAR ROADMAP HISTORY
# =====================================================

@roadmap_generator.route(

    "/api/roadmap/history",

    methods=["DELETE"]

)
def clear_roadmap_history():

    if "user_id" not in session:

        return jsonify({

            "success": False,

            "message": "Please login first."

        }), 401


    session["roadmap_history"] = []

    session.modified = True


    return jsonify({

        "success": True,

        "message": "Roadmap history cleared."

    })


# =====================================================
# ROADMAP OVERALL DASHBOARD
# =====================================================

@roadmap_generator.route(

    "/api/roadmap/dashboard/summary",

    methods=["GET"]

)
def roadmap_dashboard_summary():

    history = session.get(

        "roadmap_history",

        []

    )


    latest = (

        history[-1]

        if history

        else None

    )


    progress = session.get(

        "roadmap_progress",

        {

            "total": 0,

            "completed": [],

            "started": False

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
# EXPORT ROADMAP AS TXT
# =====================================================

@roadmap_generator.route(

    "/api/roadmap/export/txt",

    methods=["POST"]

)
def export_roadmap_txt():

    data = request.get_json()


    if not data:

        return jsonify({

            "success": False,

            "message": "Roadmap data required."

        }), 400


    roadmap = data.get(

        "roadmap",

        {}

    )


    output = io.StringIO()


    output.write(

        f"Title: {roadmap.get('title','Roadmap')}\n"

    )

    output.write(

        f"Duration: {roadmap.get('duration','')}\n\n"

    )

    output.write(

        f"Overview:\n{roadmap.get('overview','')}\n\n"

    )


    milestones = roadmap.get(

        "milestones",

        []

    )


    for index, milestone in enumerate(

        milestones,

        start=1

    ):

        output.write(

            f"Milestone {index}\n"

        )

        output.write(

            f"Week: {milestone.get('week','')}\n"

        )

        output.write(

            f"Goal: {milestone.get('goal','')}\n\n"

        )


        output.write(

            "Topics:\n"

        )

        for topic in milestone.get(

            "topics",

            []

        ):

            output.write(

                f" - {topic}\n"

            )


        output.write(

            "\nTasks:\n"

        )

        for task in milestone.get(

            "tasks",

            []

        ):

            output.write(

                f" - {task}\n"

            )


        output.write(

            "\n"

            + "=" * 60 +

            "\n\n"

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

        download_name="roadmap.txt",

        mimetype="text/plain"

    )


# =====================================================
# EXPORT ROADMAP AS DOCX
# =====================================================

@roadmap_generator.route(

    "/api/roadmap/export/docx",

    methods=["POST"]

)
def export_roadmap_docx():

    data = request.get_json()


    if not data:

        return jsonify({

            "success": False,

            "message": "Roadmap data required."

        }), 400


    roadmap = data.get(

        "roadmap",

        {}

    )


    document = Document()


    document.add_heading(

        roadmap.get(

            "title",

            "Study Roadmap"

        ),

        level=1

    )


    document.add_paragraph(

        f"Duration: {roadmap.get('duration','')}"

    )


    document.add_paragraph(

        roadmap.get(

            "overview",

            ""

        )

    )


    for milestone in roadmap.get(

        "milestones",

        []

    ):

        document.add_heading(

            milestone.get(

                "week",

                "Milestone"

            ),

            level=2

        )

        document.add_paragraph(

            f"Goal: {milestone.get('goal','')}"

        )


        document.add_heading(

            "Topics",

            level=3

        )

        for topic in milestone.get(

            "topics",

            []

        ):

            document.add_paragraph(

                topic,

                style="List Bullet"

            )


        document.add_heading(

            "Tasks",

            level=3

        )

        for task in milestone.get(

            "tasks",

            []

        ):

            document.add_paragraph(

                task,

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

        download_name="roadmap.docx",

        mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document"

    )


# =====================================================
# EXPORT ROADMAP AS PDF
# =====================================================

@roadmap_generator.route(

    "/api/roadmap/export/pdf",

    methods=["POST"]

)
def export_roadmap_pdf():

    data = request.get_json()


    if not data:

        return jsonify({

            "success": False,

            "message": "Roadmap data required."

        }), 400


    roadmap = data.get(

        "roadmap",

        {}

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

            f"<b>{roadmap.get('title','Study Roadmap')}</b>",

            styles["Heading1"]

        )

    )

    story.append(

        Paragraph(

            f"Duration: {roadmap.get('duration','')}",

            styles["BodyText"]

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

            roadmap.get(

                "overview",

                ""

            ),

            styles["BodyText"]

        )

    )

    story.append(

        Spacer(

            1,

            12

        )

    )


    for milestone in roadmap.get(

        "milestones",

        []

    ):

        story.append(

            Paragraph(

                f"<b>{milestone.get('week','')}</b>",

                styles["Heading2"]

            )

        )

        story.append(

            Paragraph(

                f"Goal: {milestone.get('goal','')}",

                styles["BodyText"]

            )

        )


        story.append(

            Paragraph(

                "<b>Topics</b>",

                styles["Heading3"]

            )

        )

        for topic in milestone.get(

            "topics",

            []

        ):

            story.append(

                Paragraph(

                    f"• {topic}",

                    styles["BodyText"]

                )

            )


        story.append(

            Paragraph(

                "<b>Tasks</b>",

                styles["Heading3"]

            )

        )

        for task in milestone.get(

            "tasks",

            []

        ):

            story.append(

                Paragraph(

                    f"• {task}",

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

        download_name="roadmap.pdf",

        mimetype="application/pdf"

    )
# =====================================================
# HEALTH CHECK
# =====================================================

@roadmap_generator.route(

    "/api/roadmap/health",

    methods=["GET"]

)
def roadmap_health():

    return jsonify({

        "success": True,

        "service": "EduSummerizer Roadmap Generator",

        "status": "Running",

        "model": MODEL,

        "version": "1.0.0"

    })


# =====================================================
# MODULE INFORMATION
# =====================================================

@roadmap_generator.route(

    "/api/roadmap/module",

    methods=["GET"]

)
def roadmap_module():

    return jsonify({

        "success": True,

        "module": "Roadmap Generator",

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

        ],

        "default_duration": "30 Days"

    })


# =====================================================
# ERROR HANDLERS
# =====================================================

@roadmap_generator.errorhandler(400)
def roadmap_bad_request(error):

    return jsonify({

        "success": False,

        "message": "Bad Request"

    }), 400


@roadmap_generator.errorhandler(401)
def roadmap_unauthorized(error):

    return jsonify({

        "success": False,

        "message": "Unauthorized"

    }), 401


@roadmap_generator.errorhandler(403)
def roadmap_forbidden(error):

    return jsonify({

        "success": False,

        "message": "Forbidden"

    }), 403


@roadmap_generator.errorhandler(404)
def roadmap_not_found(error):

    return jsonify({

        "success": False,

        "message": "Resource Not Found"

    }), 404


@roadmap_generator.errorhandler(405)
def roadmap_method_not_allowed(error):

    return jsonify({

        "success": False,

        "message": "Method Not Allowed"

    }), 405


@roadmap_generator.errorhandler(413)
def roadmap_payload_too_large(error):

    return jsonify({

        "success": False,

        "message": "Payload Too Large"

    }), 413


@roadmap_generator.errorhandler(429)
def roadmap_too_many_requests(error):

    return jsonify({

        "success": False,

        "message": "Too Many Requests"

    }), 429


@roadmap_generator.errorhandler(500)
def roadmap_internal_server_error(error):

    db.session.rollback()

    return jsonify({

        "success": False,

        "message": "Internal Server Error"

    }), 500


# =====================================================
# BEFORE REQUEST
# =====================================================

@roadmap_generator.before_request
def roadmap_before_request():

    pass


# =====================================================
# AFTER REQUEST
# =====================================================

@roadmap_generator.after_request
def roadmap_after_request(response):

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

        roadmap_generator

    )


# =====================================================
# END OF backend/roadmap_generator.py
# =====================================================