// =====================================================
// EduSummerizer - Student Settings
// static/js/student_settings.js
// =====================================================

document.addEventListener("DOMContentLoaded", function () {

    loadProfile();

    function setupPasswordToggle(inputId, toggleId, label) {
        const input = document.getElementById(inputId);
        const toggle = document.getElementById(toggleId);

        if (!input || !toggle) return;

        toggle.addEventListener("click", function () {
            const isHidden = input.type === "password";
            input.type = isHidden ? "text" : "password";
            toggle.innerHTML = isHidden
                ? '<i class="fa-solid fa-eye-slash"></i>'
                : '<i class="fa-solid fa-eye"></i>';
            toggle.setAttribute("aria-label", isHidden ? `Hide ${label}` : `Show ${label}`);
            toggle.setAttribute("aria-pressed", String(isHidden));
        });
    }

    setupPasswordToggle("currentPassword", "toggleCurrentPassword", "current password");
    setupPasswordToggle("newPassword", "toggleNewPassword", "new password");

    async function loadProfile() {

        try {

            const response = await fetch("/api/student/profile", { credentials: "include" });

            const data = await response.json();

            if (data.success) {

                const account = data.profile;

                if (document.getElementById("profileName")) {
                    document.getElementById("profileName").value = account.name || "";
                }
                if (document.getElementById("profileEmail")) {
                    document.getElementById("profileEmail").value = account.email || "";
                }
                if (document.getElementById("profileDept")) {
                    document.getElementById("profileDept").value = account.department || "";
                }
                if (document.getElementById("profileDegree")) {
                    document.getElementById("profileDegree").value = account.degree || "";
                }
                if (document.getElementById("profileCollege")) {
                    document.getElementById("profileCollege").value = account.college || "";
                }
                if (document.getElementById("profileRoll")) {
                    document.getElementById("profileRoll").value = account.roll_number || "";
                }

            }

        } catch (error) {
            console.log(error);
        }

    }

    // =====================================================
    // SAVE PROFILE
    // =====================================================

    const saveProfileBtn = document.getElementById("saveProfileBtn");

    if (saveProfileBtn) {

        saveProfileBtn.addEventListener("click", async function () {

            const message = document.getElementById("profileMessage");

            const payload = {
                name: document.getElementById("profileName").value.trim(),
                email: document.getElementById("profileEmail").value.trim(),
                roll_number: document.getElementById("profileRoll").value.trim(),
                department: document.getElementById("profileDept").value.trim(),
                degree: document.getElementById("profileDegree").value.trim(),
                college: document.getElementById("profileCollege").value.trim()
            };

            try {

                const response = await fetch("/api/update-profile", {
                    method: "POST",
                    credentials: "include",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify(payload)
                });

                const data = await response.json();

                if (data.success) {
                    message.style.color = "green";
                    message.innerText = "Profile updated successfully!";
                } else {
                    message.style.color = "red";
                    message.innerText = data.message || "Failed to update profile.";
                }

            } catch (error) {
                message.style.color = "red";
                message.innerText = "Error: " + error.message;
            }

        });

    }

    // =====================================================
    // CHANGE PASSWORD
    // =====================================================

    const changePasswordBtn = document.getElementById("changePasswordBtn");

    if (changePasswordBtn) {

        changePasswordBtn.addEventListener("click", async function () {

            const message = document.getElementById("passwordMessage");

            const payload = {
                current_password: document.getElementById("currentPassword").value,
                new_password: document.getElementById("newPassword").value
            };

            try {

                const response = await fetch("/api/change-password", {
                    method: "POST",
                    credentials: "include",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify(payload)
                });

                const data = await response.json();

                if (data.success) {
                    message.style.color = "green";
                    message.innerText = "Password changed successfully!";
                    document.getElementById("currentPassword").value = "";
                    document.getElementById("newPassword").value = "";
                } else {
                    message.style.color = "red";
                    message.innerText = data.message || "Failed to change password.";
                }

            } catch (error) {
                message.style.color = "red";
                message.innerText = "Error: " + error.message;
            }

        });

    }

});
