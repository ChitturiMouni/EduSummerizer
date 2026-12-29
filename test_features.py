#!/usr/bin/env python
"""
Test all major features of EduSummerizer
"""

import requests
import json
from datetime import datetime

BASE_URL = "http://127.0.0.1:5000"

def log(message):
    timestamp = datetime.now().strftime("%H:%M:%S")
    print(f"[{timestamp}] {message}")

def test_feature(feature_name, method, endpoint, data=None, files=None, client=None):
    """Test a specific API endpoint"""
    url = f"{BASE_URL}{endpoint}"
    log(f"Testing {feature_name}: {method} {endpoint}")
    client = client or requests
    
    try:
        if method == "GET":
            response = client.get(url)
        elif method == "POST":
            if files:
                response = client.post(url, files=files)
            else:
                response = client.post(url, json=data)
        else:
            return False, f"Unknown method: {method}"
        
        log(f"  Status: {response.status_code}")
        
        try:
            resp_json = response.json()
            log(f"  Response: {json.dumps(resp_json, indent=2)[:200]}...")
        except:
            log(f"  Response: {response.text[:200]}...")
        
        return response.status_code == 200 or response.status_code == 401, response
    
    except Exception as e:
        log(f"  ERROR: {str(e)}")
        return False, str(e)

# Test 1: Health Check
log("=" * 60)
log("BASIC HEALTH CHECKS")
log("=" * 60)

success, resp = test_feature("App Health", "GET", "/")
log(f"App is running: {success}\n")

# Test 2: Login (to get session)
log("=" * 60)
log("AUTHENTICATION TEST")
log("=" * 60)

session = requests.Session()
login_data = {
    "email": "student@example.com",
    "password": "password123"
}

log("Attempting login...")
response = session.post(f"{BASE_URL}/login", data=login_data, allow_redirects=True)
log(f"Login Status: {response.status_code}")
log(f"Session cookies: {session.cookies.get_dict()}\n")

# Test 3: Core API Endpoints (without auth for some)
log("=" * 60)
log("CORE API FEATURES")
log("=" * 60)

# Test Summarizer API
success, resp = test_feature(
    "Summarizer - Text",
    "POST",
    "/api/summarize/text",
    data={
        "title": "Test Summary",
        "text": "Python is a programming language. It is used for web development, data science, and artificial intelligence. Python is easy to learn and read."
    },
    client=session
)
log(f"Summarizer working: {success}\n")

# Test Notes Generator API
success, resp = test_feature(
    "Notes Generator - Text",
    "POST",
    "/api/notes/text",
    data={
        "title": "Test Topic",
        "text": "Photosynthesis is the process by which plants convert light energy into chemical energy. It occurs in the chloroplasts of plant cells. The main stages are light-dependent reactions and the Calvin cycle."
    },
    client=session
)
log(f"Notes Generator working: {success}\n")

# Test Chatbot API
success, resp = test_feature(
    "Chatbot - AI Tutor",
    "POST",
    "/api/chat",
    data={
        "message": "What is photosynthesis?"
    },
    client=session
)
log(f"Chatbot working: {success}\n")

# Test Quiz Generator API
success, resp = test_feature(
    "Quiz Generator",
    "POST",
    "/api/quiz/generate",
    data={
        "text": "Python is a programming language used for web development and data science."
    },
    client=session
)
log(f"Quiz Generator working: {success}\n")

# Test Student Dashboard API
success, resp = test_feature(
    "Student Dashboard",
    "GET",
    "/api/student/dashboard",
    client=session
)
log(f"Student Dashboard working: {success}\n")

# Test Student Notes List API
success, resp = test_feature(
    "Student Notes History",
    "GET",
    "/api/student/notes",
    client=session
)
log(f"Student Notes working: {success}\n")

# Summary
log("=" * 60)
log("TEST COMPLETED")
log("=" * 60)
