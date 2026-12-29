// =====================================================
// EduSummerizer Registration JavaScript
// static/js/register.js
// =====================================================

document.addEventListener("DOMContentLoaded", function () {

    function isValidPassword(password) {
        if (password.length < 8) return false;
        if (!/[A-Z]/.test(password)) return false;
        if (!/[a-z]/.test(password)) return false;
        if (!/\d/.test(password)) return false;
        if (!/[^A-Za-z0-9]/.test(password)) return false;
        return true;
    }

    function isFullOfficialCollegeName(value) {
        const cleaned = value.trim().replace(/\s+/g, " ");
        const words = cleaned.split(" ").filter(Boolean);
        if (words.length < 2 || cleaned.length > 150) return false;

        const normalized = cleaned.toLowerCase().replace(/\./g, "");
        if (["college name", "my college", "sample college", "test college", "your college"].includes(normalized)) {
            return false;
        }

        if (cleaned === cleaned.toUpperCase()) {
            return words.filter(word => word.replace(/[^A-Z]/g, "").length >= 4).length >= 3;
        }

        return !words.some(word => /^[A-Z]{2,}[.)]*$/.test(word));
    }

// =====================================================
    // ROLE SELECTION
    // =====================================================

    const roleButtons = document.querySelectorAll(".role");
    let selectedRole = "student";
    const departmentField = document.getElementById("departmentField");
    const rollNumberField = document.getElementById("rollNumberField");
    const yearField = document.getElementById("yearField");
    const degreeField = document.getElementById("degreeField");

    function updateRoleFields() {
        const isStudent = selectedRole === "student";
        if (departmentField) departmentField.style.display = isStudent ? "flex" : "none";
        if (rollNumberField) rollNumberField.style.display = isStudent ? "flex" : "none";
        if (yearField) yearField.style.display = isStudent ? "flex" : "none";
        if (degreeField) degreeField.style.display = isStudent ? "flex" : "none";
        const departmentInput = document.getElementById("department");
        const yearInput = document.getElementById("year");
        const degreeInput = document.getElementById("degree");
        if (departmentInput) departmentInput.required = isStudent;
        if (yearInput) yearInput.required = isStudent;
        if (degreeInput) degreeInput.required = false;
    }

    roleButtons.forEach(function (button) {
        button.addEventListener("click", function () {
            roleButtons.forEach(function (btn) {
                btn.classList.remove("active");
            });
            this.classList.add("active");
            selectedRole = this.innerText.toLowerCase();
            updateRoleFields();
        });
    });

    updateRoleFields();

// =====================================================
    // EMAIL REGISTER FORM REFERENCE
    // =====================================================

    const emailRegister = document.getElementById("emailRegister");

    // =====================================================
    // PASSWORD SHOW/HIDE (Email form)
    // =====================================================

    const emailPassword = document.getElementById("emailPassword");
    function setupPasswordToggle(inputId, toggleId) {
        const input = document.getElementById(inputId);
        const toggle = document.getElementById(toggleId);

        if (!input || !toggle) return;

        toggle.addEventListener("click", function () {
            const isHidden = input.type === "password";
            input.type = isHidden ? "text" : "password";
            toggle.innerHTML = isHidden
                ? '<i class="fa-solid fa-eye-slash"></i>'
                : '<i class="fa-solid fa-eye"></i>';
            toggle.setAttribute("aria-label", isHidden ? "Hide password" : "Show password");
            toggle.setAttribute("aria-pressed", String(isHidden));
        });
    }

    setupPasswordToggle("emailPassword", "toggleEmailPassword");
    setupPasswordToggle("emailConfirmPassword", "toggleEmailConfirmPassword");

    // =====================================================
    // EMAIL REGISTER FORM
    // =====================================================

    if (emailRegister) {
        emailRegister.addEventListener("submit", async function (e) {
            e.preventDefault();

            const name = document.getElementById("emailName").value.trim();
            const college = document.getElementById("college").value.trim();
            const department = document.getElementById("department").value.trim();
            const mobile = document.getElementById("mobile").value.trim();
            const email = document.getElementById("email").value.trim();
            const rollNumber = document.getElementById("rollNumber").value.trim();
            const year = document.getElementById("year").value.trim();
            const degree = document.getElementById("degree").value.trim();
            const pass = emailPassword.value;
            const confirm = document.getElementById("emailConfirmPassword").value;

            const requiresStudentFields = selectedRole === "student";

            if (!name || !college || !mobile || !email || !pass || !confirm) {
                showMessage("Please fill in all required fields.", "error");
                return;
            }

            if (!isFullOfficialCollegeName(college)) {
                showMessage("Enter the full official college name (do not use abbreviations).", "error");
                return;
            }

            if (requiresStudentFields && (!department || !year)) {
                showMessage("Please fill in the student details required for this role.", "error");
                return;
            }

            const mobileDigits = mobile.replace(/^\+91/, "");
            if (!/^(?:\+91)?[6-9]\d{9}$/.test(mobile) || new Set(mobileDigits).size === 1) {
                showMessage("Please enter a valid mobile number.", "error");
                return;
            }

            const emailDomain = email.split("@")[1]?.toLowerCase();
            const disposableDomains = ["10minutemail.com", "10minutemail.net", "emailondeck.com", "fakemail.net", "guerrillamail.com", "maildrop.cc", "mailinator.com", "sharklasers.com", "tempmail.com", "temp-mail.org", "throwawaymail.com", "yopmail.com"];
            if (!/^[A-Z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?(?:\.[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?)+$/i.test(email) || disposableDomains.includes(emailDomain)) {
                showMessage("Please use a valid, non-temporary email address.", "error");
                return;
            }

            if (pass !== confirm) {
                showMessage("Passwords do not match", "error");
                return;
            }

            if (!isValidPassword(pass)) {
                showMessage("Password must be at least 8 characters, include uppercase, lowercase, number, and special character.", "error");
                return;
            }

            try {
                let response = await fetch("/api/register", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        name: name,
                        college: college,
                        department: department,
                        mobile: mobile,
                        email: email,
                        roll_number: rollNumber,
                        year: year,
                        degree: degree,
                        password: pass,
                        confirm_password: confirm,
                        role: selectedRole
                    })
                });

                let result = await response.json();

                if (result.success) {
                    showMessage("Registration successful", "success");
                    setTimeout(function () {
                        window.location.href = "/login";
                    }, 1500);
                } else {
                    showMessage(result.message, "error");
                }
            } catch (error) {
                showMessage("Server connection failed", "error");
            }
        });
    }

// =====================================================
    // MESSAGE SYSTEM
    // =====================================================

    function showMessage(message, type) {
        let box = document.createElement("div");
        box.className = "login-message " + type;
        box.innerText = message;
        document.body.appendChild(box);
        setTimeout(function () {
            box.remove();
        }, 4000);
    }
});
