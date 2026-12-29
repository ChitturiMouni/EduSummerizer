import uuid
import unittest
import os

os.environ.setdefault("EDUSUMMERIZER_DATABASE_URI", "sqlite:///test_profile_registration.db")
from app import app
from config import Config
from database.models import User, StudentProfile, FacultyProfile, db


class ProfileRegistrationTest(unittest.TestCase):
    def setUp(self):
        self.app = app
        self.app.config.update(TESTING=True, SQLALCHEMY_DATABASE_URI="sqlite://")
        self.client = self.app.test_client()
        with self.app.app_context():
            db.session.remove()
            db.drop_all()
            db.create_all()

    def test_student_registration_stores_profile_details(self):
        email = f"student_{uuid.uuid4().hex[:8]}@example.com"
        payload = {
            "name": "Aisha Nair",
            "college": "National Institute of Technology Tiruchirappalli",
            "department": "Computer Science",
            "mobile": "9876543210",
            "email": email,
            "roll_number": "CS-2024-17",
            "year": "2nd Year",
            "password": "ValidPass@123",
            "role": "student"
        }

        response = self.client.post('/api/register', json=payload)
        self.assertEqual(response.status_code, 200, response.get_data(as_text=True))
        data = response.get_json()
        self.assertTrue(data["success"])

        with self.app.app_context():
            user = User.query.filter_by(email=email).first()
            self.assertIsNotNone(user)
            self.assertEqual(user.mobile, "9876543210")
            self.assertEqual(user.role, "student")
            profile = StudentProfile.query.filter_by(user_id=user.id).first()
            self.assertIsNotNone(profile)
            self.assertEqual(profile.college, "National Institute of Technology Tiruchirappalli")
            self.assertEqual(profile.department, "Computer Science")
            self.assertEqual(profile.year, "2nd Year")
            self.assertEqual(profile.roll_number, "CS-2024-17")

    def test_student_profile_endpoint_returns_registration_details(self):
        email = f"profile_{uuid.uuid4().hex[:8]}@example.com"
        payload = {
            "name": "Profile Student",
            "college": "Vellore Institute of Technology",
            "department": "Computer Science",
            "mobile": "9876543210",
            "email": email,
            "roll_number": "CSE-42",
            "year": "3rd Year",
            "degree": "B.Tech",
            "password": "ValidPass@123",
            "role": "student",
        }
        self.assertEqual(self.client.post("/api/register", json=payload).status_code, 200)
        self.assertEqual(
            self.client.post(
                "/api/login",
                json={"email": email, "password": payload["password"], "role": "student"},
            ).status_code,
            200,
        )

        response = self.client.get("/api/student/profile")
        self.assertEqual(response.status_code, 200)
        profile = response.get_json()["profile"]
        self.assertEqual(profile["name"], "Profile Student")
        self.assertEqual(profile["email"], email)
        self.assertEqual(profile["mobile"], "9876543210")
        self.assertEqual(profile["roll_number"], "CSE-42")
        self.assertEqual(profile["degree"], "B.Tech")

    def test_registration_rejects_duplicate_email_mobile_and_roll_number(self):
        first = {
            "name": "First Student",
            "college": "Vellore Institute of Technology",
            "department": "Computer Science",
            "mobile": "9876543210",
            "email": "first@example.com",
            "roll_number": "CSE-42",
            "year": "3rd Year",
            "password": "ValidPass@123",
            "role": "student",
        }
        self.assertEqual(self.client.post("/api/register", json=first).status_code, 200)

        for field, value, expected in [
            ("email", "first@example.com", "email"),
            ("mobile", "+919876543210", "mobile"),
            ("roll_number", "cse-42", "roll number"),
        ]:
            duplicate = dict(first)
            duplicate["email"] = f"duplicate_{field}@example.com"
            duplicate["mobile"] = "9876543211"
            duplicate["roll_number"] = f"CSE-{field}"
            duplicate[field] = value
            response = self.client.post("/api/register", json=duplicate)
            self.assertEqual(response.status_code, 409)
            self.assertIn(expected, response.get_json()["message"].lower())

        with self.app.app_context():
            user = User.query.filter_by(email="first@example.com").one()
            self.assertFalse(user.is_blocked)

    def test_registered_student_and_faculty_profiles_are_visible_to_owner_and_admin(self):
        student_email = f"student_{uuid.uuid4().hex[:8]}@example.com"
        faculty_email = f"faculty_{uuid.uuid4().hex[:8]}@example.com"
        password = "ValidPass@123"
        student_payload = {
            "name": "Registered Student",
            "college": "Indian Institute of Technology Delhi",
            "department": "Computer Science",
            "mobile": "9876543210",
            "email": student_email,
            "roll_number": "CS-101",
            "year": "2nd Year",
            "password": password,
            "role": "student"
        }
        faculty_payload = {
            "name": "Registered Faculty",
            "college": "Indian Institute of Technology Delhi",
            "mobile": "9876543211",
            "email": faculty_email,
            "password": Config.FACULTY_LOGIN_PASSWORD,
            "role": "faculty"
        }

        self.assertEqual(self.client.post("/api/register", json=student_payload).status_code, 200)
        self.assertEqual(self.client.post("/api/register", json=faculty_payload).status_code, 200)

        student_login = self.client.post("/api/login", json={
            "email": student_email, "password": password, "role": "student"
        })
        self.assertEqual(student_login.status_code, 200)
        student_profile = self.client.get("/api/student/profile")
        self.assertEqual(student_profile.status_code, 200)
        self.assertEqual(student_profile.get_json()["profile"]["email"], student_email)

        faculty_client = self.app.test_client()
        faculty_login = faculty_client.post("/api/login", json={
            "email": faculty_email, "password": Config.FACULTY_LOGIN_PASSWORD, "role": "faculty"
        })
        self.assertEqual(faculty_login.status_code, 200)
        faculty_profile = faculty_client.get("/api/faculty/profile")
        self.assertEqual(faculty_profile.status_code, 200)

        self.assertEqual(faculty_profile.get_json()["profile"]["email"], faculty_email)
        self.assertEqual(faculty_profile.get_json()["profile"]["college"], "Indian Institute of Technology Delhi")

        with self.app.app_context():
            admin = User(
                name="Test Admin",
                email=Config.ADMIN_EMAIL.lower(),
                role="admin",
                mobile="9876543212",
            )
            admin.set_password(password)
            db.session.add(admin)
            db.session.commit()
            admin_id = admin.id

        admin_client = self.app.test_client()
        with admin_client.session_transaction() as session:
            session["user_id"] = admin_id
            session["role"] = "admin"
            session["admin_verified"] = True

        admin_students = admin_client.get("/api/admin/students").get_json()["students"]
        admin_faculty = admin_client.get("/api/admin/faculty").get_json()["faculty"]
        registered_student = next(item for item in admin_students if item["email"] == student_email)
        registered_faculty = next(item for item in admin_faculty if item["email"] == faculty_email)
        self.assertEqual(registered_student["college"], "Indian Institute of Technology Delhi")
        self.assertEqual(registered_student["mobile"], "9876543210")
        self.assertIn("roll_number", registered_student)
        self.assertEqual(registered_faculty["college"], "Indian Institute of Technology Delhi")
        self.assertEqual(registered_faculty["mobile"], "9876543211")

    def test_registration_rejects_college_abbreviations_and_full_name_matches(self):
        student_email = f"kiet_student_{uuid.uuid4().hex[:8]}@example.com"
        faculty_email = f"kiet_faculty_{uuid.uuid4().hex[:8]}@example.com"
        password = "ValidPass@123"
        student_payload = {
            "name": "KIET Student", "college": "Kakinada Institute of Engineering and Technology", "department": "Computer Science",
            "mobile": "9876543210", "email": student_email, "year": "2nd Year",
            "password": password, "role": "student"
        }
        faculty_payload = {
            "name": "KIET Faculty",
            "college": "Kakinada Institute of Engineering and Technology",
            "mobile": "9876543211", "email": faculty_email, "password": Config.FACULTY_LOGIN_PASSWORD, "role": "faculty"
        }

        abbreviated_payload = dict(student_payload, college="KIET")
        abbreviated = self.client.post("/api/register", json=abbreviated_payload)
        self.assertEqual(abbreviated.status_code, 400)
        self.assertIn("full official", abbreviated.get_json()["message"].lower())

        for placeholder in ("Sample College", "Test College", "College Name"):
            invalid = self.client.post(
                "/api/register",
                json=dict(student_payload, college=placeholder, email=f"{placeholder.split()[0].lower()}_{student_email}"),
            )
            self.assertEqual(invalid.status_code, 400)
            self.assertIn("full official", invalid.get_json()["message"].lower())

        abbreviated_faculty = self.client.post(
            "/api/register",
            json=dict(faculty_payload, college="KIET", email=f"short_{faculty_email}"),
        )
        self.assertEqual(abbreviated_faculty.status_code, 400)
        self.assertIn("full official", abbreviated_faculty.get_json()["message"].lower())

        self.assertEqual(self.client.post("/api/register", json=student_payload).status_code, 200)
        self.assertEqual(self.client.post("/api/register", json=faculty_payload).status_code, 200)
        faculty_client = self.app.test_client()
        self.assertEqual(
            faculty_client.post("/api/login", json={"email": faculty_email, "password": Config.FACULTY_LOGIN_PASSWORD, "role": "faculty"}).status_code,
            200
        )
        response = faculty_client.get("/api/faculty/students")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(any(item["email"] == student_email for item in response.get_json()["students"]))

    def test_registration_accepts_full_official_college_name_in_all_caps(self):
        official_name = "KAKINADA INSTITUTION OF ENGINEERING AND TECHNOLOGY"
        student = {
            "name": "College Name Student",
            "college": official_name,
            "department": "Computer Science",
            "mobile": "9876543214",
            "email": f"uppercase_student_{uuid.uuid4().hex[:8]}@example.com",
            "year": "2nd Year",
            "password": "ValidPass@123",
            "role": "student",
        }
        faculty = {
            "name": "College Name Faculty",
            "college": official_name,
            "mobile": "9876543215",
            "email": f"uppercase_faculty_{uuid.uuid4().hex[:8]}@example.com",
            "password": Config.FACULTY_LOGIN_PASSWORD,
            "role": "faculty",
        }

        student_response = self.client.post("/api/register", json=student)
        faculty_response = self.client.post("/api/register", json=faculty)
        self.assertEqual(student_response.status_code, 200, student_response.get_data(as_text=True))
        self.assertEqual(faculty_response.status_code, 200, faculty_response.get_data(as_text=True))

        with self.app.app_context():
            student_profile = StudentProfile.query.filter_by(
                user_id=student_response.get_json()["user"]["id"]
            ).one()
            faculty_profile = FacultyProfile.query.filter_by(
                user_id=faculty_response.get_json()["user"]["id"]
            ).one()
            expected = "Kakinada Institute of Engineering and Technology"
            self.assertEqual(student_profile.college, expected)
            self.assertEqual(faculty_profile.college, expected)

    def test_registered_user_can_log_in_after_logout(self):
        email = f"student_{uuid.uuid4().hex[:8]}@example.com"
        payload = {
            "name": "Aisha Nair",
            "college": "National Institute of Technology Tiruchirappalli",
            "department": "Computer Science",
            "mobile": "9876543210",
            "email": email,
            "roll_number": "CS-2024-17",
            "year": "2nd Year",
            "password": "ValidPass@123",
            "role": "student"
        }

        registration = self.client.post('/api/register', json=payload)
        self.assertEqual(registration.status_code, 200)
        with self.client.session_transaction() as session:
            self.assertNotIn("user_id", session)

        logout = self.client.post('/api/logout')
        self.assertEqual(logout.status_code, 200)

        login = self.client.post('/api/login', json={
            "email": email,
            "password": payload["password"],
            "role": "student"
        })
        self.assertEqual(login.status_code, 200, login.get_data(as_text=True))
        self.assertTrue(login.get_json()["success"])

    def test_registration_rejects_disposable_email_and_fake_mobile(self):
        base_payload = {
            "name": "Invalid Contact",
            "college": "National Institute of Technology Tiruchirappalli",
            "department": "Computer Science",
            "mobile": "9876543210",
            "email": "valid@example.com",
            "year": "2nd Year",
            "password": "ValidPass@123",
            "role": "student"
        }

        disposable = dict(base_payload, email="student@mailinator.com")
        fake_mobile = dict(base_payload, email="student2@example.com", mobile="89854560995654")

        self.assertEqual(self.client.post("/api/register", json=disposable).status_code, 400)
        self.assertIn("temporary", self.client.post("/api/register", json=disposable).get_json()["message"])
        self.assertEqual(self.client.post("/api/register", json=fake_mobile).status_code, 400)

    def test_prompt_navigation_logout_and_login_again_preserves_account(self):
        email = f"student_{uuid.uuid4().hex[:8]}@example.com"
        payload = {
            "name": "Aisha Nair",
            "college": "National Institute of Technology Tiruchirappalli",
            "department": "Computer Science",
            "mobile": "9876543210",
            "email": email,
            "roll_number": "CS-2024-17",
            "year": "2nd Year",
            "password": "ValidPass@123",
            "role": "student"
        }

        self.assertEqual(self.client.post("/api/register", json=payload).status_code, 200)
        login = self.client.post("/api/login", json={
            "email": email,
            "password": payload["password"],
            "role": "student"
        })
        self.assertEqual(login.status_code, 200)

        prompt = self.client.post("/api/notes/text", json={
            "text": "Python uses variables to store values.",
            "marks": 5,
            "language": "en"
        })
        self.assertEqual(prompt.status_code, 200, prompt.get_data(as_text=True))
        self.assertEqual(self.client.get("/student/dashboard").status_code, 200)

        self.assertEqual(self.client.get("/logout").status_code, 302)
        relogin = self.client.post("/api/login", json={
            "email": email,
            "password": payload["password"],
            "role": "student"
        })
        self.assertEqual(relogin.status_code, 200, relogin.get_data(as_text=True))
        self.assertEqual(self.client.get("/student/dashboard").status_code, 200)

    def test_login_finds_account_when_email_case_differs(self):
        email = f"student_{uuid.uuid4().hex[:8]}@example.com"
        user = User(
            name="Aisha Nair",
            email=email.upper(),
            role="student",
            mobile="9876543210",
        )
        user.set_password("ValidPass@123")
        with self.app.app_context():
            db.session.add(user)
            db.session.flush()
            db.session.add(StudentProfile(
                user_id=user.id,
                college="NIT Tiruchirappalli",
                department="Computer Science",
                year="2nd Year",
            ))
            db.session.commit()

        response = self.client.post('/api/login', json={
            "email": email.lower(),
            "password": "ValidPass@123",
            "role": "student",
        })
        self.assertEqual(response.status_code, 200, response.get_data(as_text=True))

    def test_student_registration_normalizes_department_and_degree(self):
        email = f"student_{uuid.uuid4().hex[:8]}@example.com"
        payload = {
            "name": "Nisha Rao",
            "college": "Vellore Institute of Technology",
            "department": "AIDS",
            "mobile": "9876543211",
            "email": email,
            "roll_number": "AI-208",
            "year": "2",
            "degree": "B.Tech",
            "password": "ValidPass@123",
            "role": "student"
        }

        response = self.client.post('/api/register', json=payload)
        self.assertEqual(response.status_code, 200, response.get_data(as_text=True))
        data = response.get_json()
        self.assertTrue(data["success"])

        with self.app.app_context():
            user = User.query.filter_by(email=email).first()
            self.assertIsNotNone(user)
            profile = StudentProfile.query.filter_by(user_id=user.id).first()
            self.assertIsNotNone(profile)
            self.assertEqual(profile.department, "Artificial Intelligence & Data Science")
            self.assertEqual(profile.degree, "B.Tech")
            self.assertEqual(profile.year, "2")

    def test_faculty_student_details_include_student_profile_fields(self):
        student_email = f"student_{uuid.uuid4().hex[:8]}@example.com"
        student_id = None
        student = User(
            name="Rohit Kumar",
            email=student_email,
            role="student",
            mobile="9123456780",
            password_hash="dummy"
        )
        student.set_password("ValidPass@123")
        with self.app.app_context():
            db.session.add(student)
            db.session.flush()
            student_id = int(student.id)
            profile = StudentProfile(
                user_id=student_id,
                college="Indian Institute of Technology Delhi",
                department="Mechanical Engineering",
                year="3rd Year",
                degree="B.Tech",
                roll_number="ME-2023-44",
                semester="5",
                section="A",
            )
            db.session.add(profile)
            faculty = User(name="Dr. Sharma", email=f"faculty_{uuid.uuid4().hex[:8]}@example.com", role="faculty", mobile="9988776655")
            faculty.set_password("ValidPass@123")
            db.session.add(faculty)
            db.session.flush()
            db.session.add(FacultyProfile(
                user_id=faculty.id,
                college="Indian Institute of Technology Delhi",
            ))
            db.session.commit()

        with self.app.app_context():
            faculty_email = User.query.filter_by(role='faculty').first().email

        with self.app.test_client() as client:
            resp = client.post('/api/login', json={
                'email': faculty_email,
                'password': 'ValidPass@123',
                'role': 'faculty'
            })
            self.assertEqual(resp.status_code, 200)
            details = client.get(f'/api/faculty/student/{student_id}')
            payload = details.get_json()
            self.assertTrue(payload["success"])
            self.assertEqual(payload["student"]["college"], "Indian Institute of Technology Delhi")
            self.assertEqual(payload["student"]["department"], "Mechanical Engineering")
            self.assertEqual(payload["student"]["mobile"], "9123456780")
            self.assertEqual(payload["student"]["roll_number"], "ME-2023-44")
            self.assertEqual(payload["student"]["year"], "3rd Year")
            self.assertEqual(payload["student"]["degree"], "B.Tech")
            self.assertEqual(payload["student"]["semester"], "5")
            self.assertEqual(payload["student"]["section"], "A")

    def test_faculty_without_college_profile_sees_no_students(self):
        client = self.app.test_client()
        with client.session_transaction() as session:
            session["user_id"] = 1000000
            session["role"] = "faculty"

        response = client.get("/api/faculty/students")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["students"], [])

    def test_faculty_sees_only_its_college_students_grouped_by_department(self):
        with self.app.app_context():
            faculty = User(
                name="Dr. Mehta",
                email=f"faculty_{uuid.uuid4().hex[:8]}@example.com",
                role="faculty",
                mobile="9988776600"
            )
            faculty.set_password("ValidPass@123")
            db.session.add(faculty)
            db.session.flush()
            FacultyProfile.query.filter_by(user_id=faculty.id).delete()
            faculty_profile = FacultyProfile(user_id=faculty.id, college="Indian Institute of Technology Delhi")
            db.session.add(faculty_profile)

            same_college_cse = User(name="Aman", email=f"student_{uuid.uuid4().hex[:8]}@example.com", role="student", mobile="9000000001")
            same_college_cse.set_password("ValidPass@123")
            db.session.add(same_college_cse)
            db.session.flush()
            db.session.add(StudentProfile(user_id=same_college_cse.id, college="Indian Institute of Technology Delhi", department="Computer Science", year="2nd Year", roll_number="CS-101"))

            same_college_ece = User(name="Bharat", email=f"student_{uuid.uuid4().hex[:8]}@example.com", role="student", mobile="9000000002")
            same_college_ece.set_password("ValidPass@123")
            db.session.add(same_college_ece)
            db.session.flush()
            db.session.add(StudentProfile(user_id=same_college_ece.id, college="Indian Institute of Technology Delhi", department="Electronics", year="3rd Year", roll_number="EC-202"))

            other_college = User(name="Chitra", email=f"student_{uuid.uuid4().hex[:8]}@example.com", role="student", mobile="9000000003")
            other_college.set_password("ValidPass@123")
            db.session.add(other_college)
            db.session.flush()
            db.session.add(StudentProfile(user_id=other_college.id, college="NIT Trichy", department="Computer Science", year="1st Year", roll_number="NT-001"))
            db.session.commit()

            faculty_email = faculty.email

        with self.app.test_client() as client:
            login = client.post('/api/login', json={
                'email': faculty_email,
                'password': 'ValidPass@123',
                'role': 'faculty'
            })
            self.assertEqual(login.status_code, 200, login.get_data(as_text=True))

            resp = client.get('/api/faculty/students')
            payload = resp.get_json()
            self.assertEqual(resp.status_code, 200, resp.get_data(as_text=True))
            self.assertTrue(payload['success'])
            self.assertEqual(len(payload['students']), 2)
            self.assertEqual(set(student['college'] for student in payload['students']), {'Indian Institute of Technology Delhi'})
            grouped = payload.get('grouped_students', {})
            self.assertIn('Computer Science', grouped)
            self.assertIn('Electronics', grouped)
            self.assertNotIn('NIT Trichy', [student['college'] for student in payload['students']])

    def test_student_login_requires_valid_college_profile(self):
        email = f"student_{uuid.uuid4().hex[:8]}@example.com"
        with self.app.app_context():
            user = User(
                name="Riya Sen",
                email=email,
                role="student",
                mobile="9876543211"
            )
            user.set_password("ValidPass@123")
            db.session.add(user)
            db.session.flush()
            db.session.add(StudentProfile(
                user_id=user.id,
                college="",
                department="Computer Science",
                year="2nd Year",
                roll_number="CS-2024-17"
            ))
            db.session.commit()

        with self.app.test_client() as client:
            response = client.post('/api/login', json={
                'email': email,
                'password': 'ValidPass@123',
                'role': 'student'
            })
            self.assertEqual(response.status_code, 403)
            payload = response.get_json()
            self.assertIn("college", payload["message"].lower())

    def test_registered_student_is_blocked_after_five_failed_logins(self):
        email = f"student_{uuid.uuid4().hex[:8]}@example.com"
        with self.app.app_context():
            user = User(
                name="Riya Sen",
                email=email,
                role="student",
                mobile="9876543211"
            )
            user.set_password("ValidPass@123")
            db.session.add(user)
            db.session.flush()
            db.session.add(StudentProfile(
                user_id=user.id,
                college="NIT Tiruchirappalli",
                department="Computer Science",
                year="2nd Year",
                roll_number="CS-2024-17"
            ))
            db.session.commit()

        with self.app.test_client() as client:
            for _ in range(4):
                response = client.post('/api/login', json={
                    'email': email,
                    'password': 'WrongPass@123',
                    'role': 'student'
                })
                self.assertEqual(response.status_code, 401)

            blocked = client.post('/api/login', json={
                'email': email,
                'password': 'WrongPass@123',
                'role': 'student'
            })
            self.assertEqual(blocked.status_code, 403)
            payload = blocked.get_json()
            self.assertTrue(payload["blocked"])
            self.assertIn("blocked", payload["message"].lower())

            with self.app.app_context():
                user = User.query.filter_by(email=email).first()
                self.assertTrue(user.is_blocked)
                self.assertGreaterEqual(user.failed_login_attempts, 5)


if __name__ == '__main__':
    unittest.main()
