# EduSummerizer

EduSummerizer is a Flask-based academic assistant for students and faculty. It supports summary generation, notes, quizzes, flashcards, syllabus explanation, performance tracking, chatbot assistance, and upload-based workflows.

## Features

- AI-powered text summarization and explanation
- Notes generation from text and uploaded files
- Quiz and flashcard generation
- Roadmap generation for study planning
- Syllabus file analysis and explanations
- Student and faculty dashboards
- User authentication and role-based access
- Upload and download handling for course materials

## Tech Stack

- Python 3.11+
- Flask
- Flask-SQLAlchemy
- SQLite
- OpenAI-compatible AI client
- OCR support via Tesseract
- Document processing for PDF, DOCX, PPTX, and image files

## Project Structure

```text
EduSummerizer Web/
├── app.py
├── config.py
├── .env.example
├── .gitignore
├── README.md
├── requirements.txt
├── backend/
│   ├── ai_client.py
│   ├── auth.py
│   ├── chatbot.py
│   ├── flashcards.py
│   ├── faculty_routes.py
│   ├── local_ai.py
│   ├── notes_generator.py
│   ├── performance.py
│   ├── quiz_generator.py
│   ├── roadmap_generator.py
│   ├── student_routes.py
│   ├── summarizer.py
│   ├── translate.py
│   └── upload.py
├── database/
│   ├── models.py
│   └── schema.sql
├── routes/
│   └── api_routes.py
├── static/
├── templates/
├── tessdata/
├── tests/
├── uploads/
├── downloads/
└── verify_all_features.py
```

## Setup

1. Create a virtual environment:

```bash
python -m venv venv
source venv/bin/activate   # Linux/macOS
venv\Scripts\activate      # Windows
```

2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Copy the sample environment file and configure secrets:

```bash
copy .env.example .env
```

Then update the values in `.env` for your own credentials.

4. Run the app:

```bash
python app.py
```

The app will run on http://127.0.0.1:5000 by default.

## Environment Variables

The application expects the following variables in a local `.env` file:

- `SECRET_KEY`
- `ADMIN_EMAIL`
- `ADMIN_NAME`
- `ADMIN_PASSWORD`
- `FACULTY_LOGIN_PASSWORD`
- `OPENAI_API_KEY`
- `GROQ_API_KEY`
- `BLACKBOX_API_KEY`
- `OPENAI_BASE_URL`
- `AI_MODEL`
- `MAIL_SERVER`
- `MAIL_PORT`
- `MAIL_USERNAME`
- `MAIL_PASSWORD`
- `CONTACT_RECIPIENT`
- `GOOGLE_CLIENT_ID`
- `GOOGLE_SEARCH_API_KEY` (optional, enables attributed Google image references in notes)
- `GOOGLE_SEARCH_ENGINE_ID` (optional, used with `GOOGLE_SEARCH_API_KEY`)
- `TESSERACT_CMD` (optional for OCR)

## Notes

- Do not commit `.env` files.
- Keep `venv/`, caches, and uploaded/generated files out of version control.
- Use the environment file for backend credentials, not hardcoded values in source files.
- Notes support 1-50 marks per topic, up to 10,000 requested topics, multiple uploads, structured exam-ready output, language translation, and optional Google image references. Image references require a Google Programmable Search Engine configured for image search.

## License

This project is intended for educational and portfolio use.
