 // =====================================================
// EduSummerizer Login JavaScript
// static/js/login.js
// =====================================================

document.addEventListener("DOMContentLoaded", function () {
    const STORAGE_KEY = "edu_remembered_email";
    const LEGACY_KEYS = [
        "remembered_email",
        "remember_email",
        "last_login_email",
        "user_email",
        "email"
    ];

    function clearLegacyLoginEmails() {
        LEGACY_KEYS.forEach(function (key) {
            try {
                localStorage.removeItem(key);
                sessionStorage.removeItem(key);
            } catch (error) {
                // Ignore storage-access errors on locked or restricted browsers.
            }
        });
    }

    function clearStoredLoginEmails() {
        try {
            localStorage.removeItem(STORAGE_KEY);
            sessionStorage.removeItem(STORAGE_KEY);
        } catch (error) {
            // Ignore storage-access errors on locked or restricted browsers.
        }
        clearLegacyLoginEmails();
    }

    const emailField = document.getElementById("email");
    const passwordField = document.getElementById("password");
    const rememberCheckbox = document.querySelector('input[name="remember"]');
    const form = document.getElementById("emailLogin");

    if (form) {
        form.setAttribute("autocomplete", "off");
    }

    function clearFormLoginFields() {
        if (emailField) {
            emailField.value = "";
            emailField.setAttribute("autocomplete", "off");
            emailField.setAttribute("autocapitalize", "none");
            emailField.setAttribute("spellcheck", "false");
        }
        if (passwordField) {
            passwordField.value = "";
            passwordField.setAttribute("autocomplete", "new-password");
        }
    }

    clearLegacyLoginEmails();

    if (emailField) {
        const rememberedEmail = (() => {
            try {
                return localStorage.getItem(STORAGE_KEY) || "";
            } catch (error) {
                return "";
            }
        })();

        if (rememberCheckbox) {
            rememberCheckbox.checked = Boolean(rememberedEmail);
        }

        if (rememberedEmail && rememberCheckbox && rememberCheckbox.checked) {
            emailField.value = rememberedEmail;
            emailField.setAttribute("autocomplete", "email");
        } else {
            clearFormLoginFields();
        }

        emailField.setAttribute("autocapitalize", "none");
        emailField.setAttribute("spellcheck", "false");
    }

    if (rememberCheckbox) {
        rememberCheckbox.addEventListener("change", function () {
            if (!this.checked) {
                clearStoredLoginEmails();
                clearFormLoginFields();
            } else if (emailField) {
                const saved = (() => {
                    try {
                        return localStorage.getItem(STORAGE_KEY) || "";
                    } catch (error) {
                        return "";
                    }
                })();
                emailField.value = saved;
            }
        });
    }

// =====================================================
    // ROLE SELECTION
    // =====================================================

const roles = document.querySelectorAll(".role");
    let selectedRole = "student";

    // Keep the hidden role input in sync for the non-JS form fallback
    const roleInput = document.getElementById("role");

    roles.forEach(function (role) {
        role.addEventListener("click", function () {
            roles.forEach(function (btn) {
                btn.classList.remove("active");
            });
            this.classList.add("active");
            selectedRole = this.innerText.trim().toLowerCase();
            if (roleInput) roleInput.value = selectedRole;
        });
    });

    if (roleInput) {
        roleInput.value = selectedRole;
    }

// =====================================================
    // LOGIN FORM REFERENCE
    // =====================================================

    const emailLogin = document.getElementById("emailLogin");

    // =====================================================
    // PASSWORD SHOW / HIDE
    // =====================================================

    const password = document.getElementById("password");
    const togglePassword = document.getElementById("togglePassword");

if (togglePassword && password) {
        function togglePasswordVisibility() {
            if (password.type === "password") {
                password.type = "text";
                togglePassword.innerHTML = '<i class="fa-solid fa-eye-slash"></i>';
            } else {
                password.type = "password";
                togglePassword.innerHTML = '<i class="fa-solid fa-eye"></i>';
            }
        }

        // Desktop / mouse click (also works on touch via click)
        togglePassword.addEventListener("click", togglePasswordVisibility);
        // Ensure clicking directly on the icon <i> also registers
        var passwordIcon = togglePassword.querySelector("i");
        if (passwordIcon) {
            passwordIcon.addEventListener("click", togglePasswordVisibility);
        }
        togglePassword.addEventListener("keydown", function (e) {
            if (e.key === "Enter" || e.key === " ") {
                e.preventDefault();
                togglePasswordVisibility();
            }
        });
    }

    // =====================================================
    // EMAIL LOGIN
    // =====================================================

    if (emailLogin) {
        emailLogin.addEventListener("submit", async function (e) {
            e.preventDefault();

            let email = document.getElementById("email").value.trim();
            let pass = document.getElementById("password").value;
            let remember = document.querySelector('input[name="remember"]');

            if (remember && remember.checked) {
                try {
                    localStorage.setItem(STORAGE_KEY, email.toLowerCase());
                } catch (error) {
                    // Ignore storage failures.
                }
            } else {
                clearStoredLoginEmails();
            }

            try {
                let response = await fetch("/api/login", {
                    method: "POST",
                    credentials: "include",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        email: email,
                        password: pass,
                        role: selectedRole
                    })
                });

                let result = await response.json();

                if (result.success) {
                    showMessage("Login successful", "success");
                    setTimeout(function () {
                        window.location.href = result.redirect;
                    }, 1000);
                } else {
                    if (response.status === 404 && (result.message || "").toLowerCase().includes("user not found")) {
                        clearStoredLoginEmails();
                        clearFormLoginFields();
                    }
                    showMessage(result.message, "error");
                }
            } catch (error) {
                showMessage("Server connection failed", "error");
            }
        });
    }

// =====================================================
    // MESSAGE BOX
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
