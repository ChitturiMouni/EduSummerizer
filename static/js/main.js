// =====================================================
// EduSummerizer Homepage JavaScript
// static/js/main.js
// =====================================================

document.addEventListener("DOMContentLoaded", function () {

    // =====================================================
    // SMOOTH SCROLL FOR ANCHOR LINKS
    // (Navigating to Home / Features / How It Works / About / Contact)
    // =====================================================

    document.querySelectorAll('.navbar a[href^="#"], a[href^="#"]').forEach(function (anchor) {
        anchor.addEventListener("click", function (e) {
            const targetId = this.getAttribute("href");
            if (targetId === "#") return;

            const target = document.querySelector(targetId);
            if (target) {
                e.preventDefault();
                target.scrollIntoView({ behavior: "smooth" });
            }
        });
    });

    // =====================================================
    // ACTIVE NAV LINK ON SCROLL
    // =====================================================

    const sections = document.querySelectorAll("section[id]");
    const navLinks = document.querySelectorAll(".navbar a");

    function highlightNav() {
        let current = "";
        const scrollPos = window.scrollY + 120;

        sections.forEach(function (sec) {
            const top = sec.offsetTop;
            const height = sec.offsetHeight;
            if (scrollPos >= top && scrollPos < top + height) {
                current = sec.getAttribute("id");
            }
        });

        navLinks.forEach(function (link) {
            link.classList.remove("active");
            if (link.getAttribute("href") === "#" + current) {
                link.classList.add("active");
            }
        });
    }

    window.addEventListener("scroll", highlightNav);
    highlightNav();

    // =====================================================
    // CONTACT FORM SUBMISSION
    // =====================================================

const contactForm = document.getElementById("contactForm");

    if (contactForm) {
        contactForm.addEventListener("submit", async function (e) {
            e.preventDefault();

            const name =
                (document.getElementById("contactName") || {}).value || "";
            const email =
                (document.getElementById("contactEmail") || {}).value || "";
            const subject =
                (document.getElementById("contactSubject") || {}).value || "";
            const message =
                (document.getElementById("contactMessage") || {}).value || "";

            if (!name || !email || !message) {
                showToast("Please fill in all fields.", "error");
                return;
            }

            const submitButton = contactForm.querySelector("button[type='submit']");
            submitButton.disabled = true;

            try {
                const response = await fetch("/api/contact", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ name, email, subject, message })
                });
                const result = await response.json();

                if (!response.ok || !result.success) {
                    throw new Error(result.message || "Message could not be sent.");
                }

                showToast("Thank you " + name + "! Your message was sent. We will reply by email soon.", "success");
                contactForm.reset();
            } catch (error) {
                showToast(error.message, "error");
            } finally {
                submitButton.disabled = false;
            }
        });
    }

    // =====================================================
    // SUPPORT FORM SUBMISSION
    // =====================================================

    const supportForm = document.getElementById("supportForm");

    if (supportForm) {
        supportForm.addEventListener("submit", function (e) {
            e.preventDefault();

            const name =
                (document.getElementById("supportName") || {}).value || "";
            const email =
                (document.getElementById("supportEmail") || {}).value || "";
const topic =
                (document.getElementById("supportCategory") || {}).value || "";
            const message =
                (document.getElementById("supportMessage") || {}).value || "";

            if (!name || !email || !message) {
                showToast("Please fill in all fields.", "error");
                return;
            }

            showToast(
                "Thank you " + name + "! Your support request (" + topic + ") has been submitted. Our team will contact you soon.",
                "success"
            );
            supportForm.reset();
        });
    }

    // =====================================================
    // TOAST / MESSAGE BOX
    // =====================================================

    function showToast(message, type) {
        let box = document.createElement("div");
        box.className = "login-message " + type;
        box.innerText = message;
        document.body.appendChild(box);
        setTimeout(function () {
            box.remove();
        }, 4000);
    }
});
