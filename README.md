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

The app listens on port 5000. The home page includes a QR code that opens EduSummerizer in a device browser, plus a button to download the QR image.

To scan the QR from another device while running locally, open the app on your computer using its LAN address (for example, `http://192.168.1.25:5000`), allow port 5000 through the computer firewall, and connect the other device to the same Wi-Fi. A QR code containing `127.0.0.1` or `localhost` only works on the computer running the app.

The home page QR and install link open `/install`, where compatible browsers can install the EduSummerizer PWA. Android and desktop browsers show an install action when supported. On iPhone or iPad, open the link in Safari and use **Share → Add to Home Screen**. This installs the website as a PWA; it is not an APK or an App Store download. PWA installation requires HTTPS in production.

For a deployed site, set `PUBLIC_BASE_URL` to the URL users can access (for example, `https://edu-summerizer-seven.vercel.app`). The QR encodes that host plus `/install`. If `PUBLIC_BASE_URL` is empty, the app uses the host of the current request.

On Vercel, configure `MYSQL_DATABASE_URI` or `EDUSUMMERIZER_DATABASE_URI` with a persistent MySQL connection URL, such as `mysql://user:password@host:3306/database`. MySQL URLs are normalized to the bundled PyMySQL driver. `DATABASE_URL` is also supported as a generic platform variable. When no persistent database URL is configured, the app can serve pages but uses temporary `/tmp` SQLite storage; registrations and account changes can be lost between function instances. Verify `/health` reports `"persistent_storage": true` before accepting production registrations. Existing SQLite data must be migrated to MySQL before switching production traffic. Vercel's function filesystem is temporary; set `EDUSUMMERIZER_UPLOAD_FOLDER` only to a writable persistent storage mount for uploaded files.

For production login and password-reset email, configure `SECRET_KEY`, `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `FACULTY_LOGIN_PASSWORD`, `MAIL_USERNAME`, and `MAIL_PASSWORD` in the Vercel Production environment. Set `MAIL_SERVER`, `MAIL_PORT`, and `MAIL_USE_TLS` to match the SMTP provider. `/health` reports whether persistent storage, admin credentials, and SMTP credentials are configured without returning their values. Never commit production credentials to GitHub.

## Environment Variables

The application expects the following variables in a local `.env` file:

- `SECRET_KEY`
- `PUBLIC_BASE_URL` (optional; set to the URL users can access)
- `EDUSUMMERIZER_DATABASE_URI` or `MYSQL_DATABASE_URI` (optional locally; set a persistent MySQL URL on Vercel)
- `EDUSUMMERIZER_UPLOAD_FOLDER` (optional upload storage path)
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
