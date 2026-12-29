#!/usr/bin/env python
"""
Test all major features of EduSummerizer with proper session management
"""

import requests
import json
from datetime import datetime

BASE_URL = "http://127.0.0.1:5000"

def log(message):
    timestamp = datetime.now().strftime("%H:%M:%S")
    print(f"[{timestamp}] {message}")

# Create session
session = requests.Session()

# Test 1: Health Check
log("=" * 70)
log("STEP 1: BASIC HEALTH CHECK")
log("=" * 70)

try:
    response = requests.get(f"{BASE_URL}/")
    log(f"App Status: {response.status_code} - OK")
except Exception as e:
    log(f"App Status: ERROR - {str(e)}")
    exit(1)

# Test 2: Check for test user
log("\n" + "=" * 70)
log("STEP 2: CHECK DATABASE & CREATE TEST USER IF NEEDED")
log("=" * 70)

# Try to query database
try:
    from database.models import db, User
    from app import app
    
    with app.app_context():
        # Check if test user exists
        test_user = User.query.filter_by(email="student@example.com").first()
        if not test_user:
            log("Test user not found. Creating test user...")
            # Create a test user
            new_user = User(
                name="Test Student",
                email="student@example.com",
                password_hash="pbkdf2:sha256$260000$...",  # hash of 'password123'
                role="student"
            )
            new_user.set_password("password123")
            db.session.add(new_user)
            db.session.commit()
            log(f"Test user created with ID: {new_user.id}")
        else:
            log(f"Test user found: {test_user.name} (ID: {test_user.id})")
except Exception as e:
    log(f"Database check failed: {str(e)}")

# Test 3: Login properly
log("\n" + "=" * 70)
log("STEP 3: AUTHENTICATE & CREATE SESSION")
log("=" * 70)

login_response = session.post(
    f"{BASE_URL}/login",
    data={
        "email": "student@example.com",
        "password": "password123"
    },
    allow_redirects=True
)

log(f"Login Status: {login_response.status_code}")
log(f"Cookies: {session.cookies.get_dict()}")

# Verify we're logged in
dashboard_response = session.get(f"{BASE_URL}/api/student/dashboard")
log(f"Verified logged in: {dashboard_response.status_code == 200}")

if dashboard_response.status_code == 200:
    data = dashboard_response.json()
    log(f"Dashboard response: {json.dumps(data, indent=2)[:300]}...")

# Test 4: Summarizer
log("\n" + "=" * 70)
log("STEP 4: TEST SUMMARIZER")
log("=" * 70)

summarizer_data = {
    "title": "Python Basics",
    "text": "Python is a high-level, interpreted programming language. It was created by Guido van Rossum and first released in 1991. Python emphasizes code readability and simplicity. It supports multiple programming paradigms including procedural, object-oriented, and functional programming. Python is widely used for web development, data analysis, artificial intelligence, scientific computing, and automation. The Python Package Index contains thousands of third-party modules.",
    "language": "en"
}

summarizer_response = session.post(
    f"{BASE_URL}/api/summarize/text",
    json=summarizer_data
)

log(f"Summarizer Status: {summarizer_response.status_code}")
if summarizer_response.status_code == 200:
    data = summarizer_response.json()
    log(f"Success: {data.get('success')}")
    log(f"Summary: {data.get('summary', '')[:200]}...")
else:
    log(f"Error: {summarizer_response.json()}")

# Test 5: Notes Generator
log("\n" + "=" * 70)
log("STEP 5: TEST NOTES GENERATOR")
log("=" * 70)

notes_data = {
    "title": "Biology - Photosynthesis",
    "text": "Photosynthesis is the biochemical pathway by which plants, algae, and some bacteria convert light energy into chemical energy stored in glucose. It occurs primarily in the leaves of plants. The process has two main stages: light-dependent reactions occurring in the thylakoids, where light energy is converted to ATP and NADPH; and the Calvin cycle occurring in the stroma, where CO2 is fixed into glucose using the energy from ATP and NADPH.",
    "language": "en"
}

notes_response = session.post(
    f"{BASE_URL}/api/notes/text",
    json=notes_data
)

log(f"Notes Generator Status: {notes_response.status_code}")
if notes_response.status_code == 200:
    data = notes_response.json()
    log(f"Success: {data.get('success')}")
    log(f"Notes: {data.get('generated_notes', '')[:200]}...")
else:
    log(f"Error: {notes_response.json()}")

# Test 6: Chatbot
log("\n" + "=" * 70)
log("STEP 6: TEST CHATBOT / AI TUTOR")
log("=" * 70)

chat_data = {
    "message": "What is photosynthesis and why is it important?"
}

chat_response = session.post(
    f"{BASE_URL}/api/chat",
    json=chat_data
)

log(f"Chatbot Status: {chat_response.status_code}")
if chat_response.status_code == 200:
    data = chat_response.json()
    log(f"Success: {data.get('success')}")
    log(f"Answer: {data.get('answer', '')[:300]}...")
else:
    log(f"Error: {chat_response.json()}")

# Test 7: Quiz Generator
log("\n" + "=" * 70)
log("STEP 7: TEST QUIZ GENERATOR")
log("=" * 70)

quiz_data = {
    "title": "Python Quiz",
    "text": "Python is a programming language created in 1991. It is used for web development, data science, and automation. Python code is known for being readable and simple to understand."
}

quiz_response = session.post(
    f"{BASE_URL}/api/quiz/text",
    json=quiz_data
)

log(f"Quiz Generator Status: {quiz_response.status_code}")
if quiz_response.status_code == 200:
    data = quiz_response.json()
    log(f"Success: {data.get('success')}")
    log(f"Quiz: {json.dumps(data.get('questions', [])[:2], indent=2)[:300]}...")
else:
    log(f"Error: {quiz_response.json()}")

# Test 8: Student Features
log("\n" + "=" * 70)
log("STEP 8: TEST STUDENT FEATURES")
log("=" * 70)

# Get student notes
notes_list = session.get(f"{BASE_URL}/api/student/notes")
log(f"Student Notes List Status: {notes_list.status_code}")
if notes_list.status_code == 200:
    data = notes_list.json()
    log(f"Notes count: {len(data.get('notes', []))}")

# Get student summaries
summaries_list = session.get(f"{BASE_URL}/api/student/summaries")
log(f"Student Summaries List Status: {summaries_list.status_code}")
if summaries_list.status_code == 200:
    data = summaries_list.json()
    log(f"Summaries count: {len(data.get('summaries', []))}")

# Final Summary
log("\n" + "=" * 70)
log("TEST COMPLETED - SUMMARY")
log("=" * 70)
log("Check results above for any failures (status != 200)")
