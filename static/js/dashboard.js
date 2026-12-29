// =====================================================
// EduSummerizer Student Dashboard JavaScript
// static/js/dashboard.js
// =====================================================

document.addEventListener("DOMContentLoaded", function () {

    document.querySelectorAll(".stats-card--link").forEach(function (card) {
        card.addEventListener("click", function (event) {
            if (event.target.closest("a")) return;
            const link = card.querySelector("a.card-link-text");
            if (link) link.click();
        });
    });

    // =====================================================
    // LOAD DASHBOARD (student stats)
    // =====================================================

    loadDashboard();

    // =====================================================
    // FETCH STUDENT DASHBOARD / STATISTICS
    // =====================================================

    async function loadDashboard() {

        try {

            let response = await fetch("/api/student/dashboard", { credentials: "include" });

            let data = await response.json();

            if (data.success) {

                let stats = data.statistics;

                document.getElementById("fileCount").innerText = stats.files || 0;
                const quizAverage = document.getElementById("quizAverage");
                const latestQuizScore = document.getElementById("latestQuizScore");
                if (quizAverage) quizAverage.innerText = (stats.quiz_average || 0) + "%";
                if (latestQuizScore) latestQuizScore.innerText = stats.latest_quiz_score || 0;
            }

        } catch (error) {
            console.log(error);
        }

    }

    async function loadAttendanceAndProgress() {
        try {
            const response = await fetch("/api/student/performance", { credentials: "include" });
            const data = await response.json();
            if (!data.success) return;

            const performance = data.performance || {};
            const present = Number(performance.attendance_present || 0);
            const total = Number(performance.attendance_total || 0);
            const absent = Math.max(total - present, 0);
            const progress = Number(performance.overall_score || performance.progress || 0);

            document.getElementById("attendancePresent").textContent = present;
            document.getElementById("attendanceAbsent").textContent = absent;
            document.getElementById("attendanceRate").textContent = (performance.attendance_rate || 0) + "%";
            document.getElementById("quizActivityProgress").textContent = progress + "%";
            const quizAverage = document.getElementById("quizAverage");
            const latestQuizScore = document.getElementById("latestQuizScore");
            if (quizAverage) quizAverage.textContent = (performance.quiz_average || 0) + "%";
            if (latestQuizScore) latestQuizScore.textContent = performance.latest_quiz_score || 0;
        } catch (error) {
            console.log(error);
        }
    }

    loadAttendanceAndProgress();

    // =====================================================
    // DYNAMIC USERNAME (from session/profile API)
    // =====================================================

    async function loadProfile() {

        try {

            let response = await fetch("/api/student/profile", { credentials: "include" });

            let data = await response.json();

            if (data.success) {

                let profile = data.profile || {};
                let name = profile.name || "Student";
                let email = profile.email || "";
                let college = profile.college || "Not provided";
                let department = profile.department || "Not provided";
                let mobile = profile.mobile || "Not provided";
                let year = profile.year || "Not provided";

                let heading = document.querySelector(".topbar h2");
                if (heading) {
                    heading.innerHTML = "Welcome, " + name + "! 👋";
                }

                const profileName = document.getElementById("studentProfileName");
                const profileEmail = document.getElementById("studentProfileEmail");
                const profileCollege = document.getElementById("studentProfileCollege");
                const profileDepartment = document.getElementById("studentProfileDepartment");
                const profileMobile = document.getElementById("studentProfileMobile");
                const profileYear = document.getElementById("studentProfileYear");

                if (profileName) profileName.textContent = name;
                if (profileEmail) profileEmail.textContent = email;
                if (profileCollege) profileCollege.textContent = college;
                if (profileDepartment) profileDepartment.textContent = department;
                if (profileMobile) profileMobile.textContent = mobile;
                if (profileYear) profileYear.textContent = year;
            }

        } catch (error) {
            console.log(error);
        }

    }

    loadProfile();

    async function loadSharedMaterials() {
        try {
            const response = await fetch("/api/student/materials", { credentials: "include" });
            const data = await response.json();
            const college = document.getElementById("sharedMaterialsCollege");
            const body = document.getElementById("sharedMaterialsBody");
            if (!college || !body || !data.success) return;
            college.textContent = data.college ? `Showing materials shared with ${data.college}.` : "No college is set on your profile.";
            body.replaceChildren();
            (data.materials || []).forEach(material => {
                const row = document.createElement("tr");
                const filename = document.createElement("td");
                filename.textContent = material.filename || "Unnamed material";
                const category = document.createElement("td");
                category.textContent = material.category || "Material";
                const uploader = document.createElement("td");
                uploader.textContent = material.uploader_role || "Faculty";
                const date = document.createElement("td");
                date.textContent = material.created_at || "-";
                const actions = document.createElement("td");
                actions.className = "material-actions";

                const openLink = document.createElement("a");
                openLink.href = material.view_url;
                openLink.target = "_blank";
                openLink.rel = "noopener";
                openLink.className = "material-action-btn material-open-btn";
                openLink.title = "Open material in a new tab";
                openLink.textContent = "Open";

                const downloadLink = document.createElement("a");
                downloadLink.href = material.download_url;
                downloadLink.className = "material-action-btn material-download-btn";
                downloadLink.title = "Download material";
                downloadLink.textContent = "Download";
                downloadLink.setAttribute("download", "");

                actions.append(openLink, downloadLink);
                row.append(filename, category, uploader, date, actions);
                body.appendChild(row);
            });
            if (!data.materials || !data.materials.length) {
                body.innerHTML = '<tr><td colspan="5">No materials have been shared yet.</td></tr>';
            }
        } catch (error) {
            console.log(error);
        }
    }

    loadSharedMaterials();

    async function loadLanguageOptions() {
        const languageSelect = document.getElementById("language");
        if (!languageSelect) return;
        if (window.EduLanguage) return;

        try {
            const response = await fetch("/api/languages", { credentials: "include" });
            const data = await response.json();

            if (data.success && data.languages) {
                const currentValue = languageSelect.value || "English";
                languageSelect.innerHTML = "";

                const languages = Array.isArray(data.languages)
                    ? data.languages
                    : Object.entries(data.languages).map(([code, name]) => ({ code, name }));
                languages.forEach(({ code, name }) => {
                    const option = document.createElement("option");
                    option.value = code;
                    option.textContent = name;
                    if (name === currentValue || code === currentValue || (code === "en" && currentValue === "")) {
                        option.selected = true;
                    }
                    languageSelect.appendChild(option);
                });
            }
        } catch (error) {
            console.log("Unable to load language options:", error);
        }
    }

    loadLanguageOptions();

    const dashboardNotesForm = document.getElementById("dashboardNotesForm");
    const dashboardStudyPackBtn = document.getElementById("dashboardStudyPackBtn");
    const dashboardNotesStatus = document.getElementById("dashboardNotesStatus");
    const dashboardNotesResult = document.getElementById("dashboardNotesResult");

    async function submitDashboardNotes(mode) {
        const title = document.getElementById("dashboardNotesTitle").value.trim() || "Study Notes";
        const text = document.getElementById("dashboardNotesText").value.trim();
        const file = document.getElementById("dashboardNotesFile").files[0];
        const marks = document.getElementById("dashboardNotesMarks").value;
        dashboardNotesStatus.textContent = mode === "pack" ? "Building your study pack..." : "Generating your notes...";
        dashboardNotesResult.hidden = true;

        try {
            let response;
            if (file) {
                if (mode === "pack") throw new Error("Study Pack currently accepts pasted syllabus text. Use Generate Notes for files.");
                const formData = new FormData();
                formData.append("file", file);
                formData.append("marks", marks);
                response = await fetch("/api/notes/file", { method: "POST", credentials: "include", body: formData });
            } else {
                if (!text) throw new Error("Paste text or choose a course file first.");
                const endpoint = mode === "pack" ? "/api/study-pack/generate" : "/api/notes/text";
                response = await fetch(endpoint, {
                    method: "POST",
                    credentials: "include",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ title: title, text: text, marks: marks, questions: 8 })
                });
            }
            const data = await response.json();
            if (!response.ok || !data.success) throw new Error(data.message || "Could not generate notes.");
            dashboardNotesResult.textContent = data.notes || data.generated_notes || "Your study material is ready.";
            dashboardNotesResult.hidden = false;
            dashboardNotesStatus.textContent = mode === "pack" ? "Study pack saved. Quiz and performance tracking are ready." : "Notes saved to My Notes.";
            loadDashboard();
        } catch (error) {
            dashboardNotesStatus.textContent = error.message;
        }
    }

    if (dashboardNotesForm) dashboardNotesForm.addEventListener("submit", function (event) { event.preventDefault(); submitDashboardNotes("notes"); });
    if (dashboardStudyPackBtn) dashboardStudyPackBtn.addEventListener("click", function () { submitDashboardNotes("pack"); });

    const youtubeSummaryForm = document.getElementById("youtubeSummaryForm");

    if (youtubeSummaryForm) {
        youtubeSummaryForm.addEventListener("submit", async function (event) {
            event.preventDefault();

            const status = document.getElementById("youtubeSummaryStatus");
            const result = document.getElementById("youtubeSummaryResult");
            const url = document.getElementById("youtubeUrl").value.trim();
            status.textContent = "Reading the video transcript...";
            result.hidden = true;

            try {
                const response = await fetch("/api/summarize/youtube", {
                    method: "POST",
                    credentials: "include",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ url: url })
                });
                const data = await response.json();
                if (!response.ok || !data.success) {
                    throw new Error(data.message || "Could not summarize this video.");
                }
                result.textContent = data.summary;
                result.hidden = false;
                status.textContent = "Video summary saved to My Summaries.";
            } catch (error) {
                status.textContent = error.message;
            }
        });
    }

    // =====================================================
    // TEXT SUMMARIZER
    // =====================================================

    const languageMap = {
        "English": "en",
        "Telugu": "te",
        "Hindi": "hi",
        "Tamil": "ta",
        "Kannada": "kn",
        "Malayalam": "ml",
        "Marathi": "mr"
    };

    const textSummarizeBtn = document.getElementById("textSummarizeBtn");

    if (textSummarizeBtn) {

        textSummarizeBtn.addEventListener("click", async function () {

            const text = document.getElementById("textInput").value.trim();

            const result = document.getElementById("summaryResult");

            if (!text) {
                result.innerText = "Please enter some text to summarize.";
                return;
            }

            const languageSelect = document.getElementById("language");
            const selectedLanguage = languageSelect ? languageSelect.value : "English";
            const payloadLanguage = languageMap[selectedLanguage] || selectedLanguage || "en";

            result.innerText = "Generating summary...";

            try {

                const response = await fetch("/api/summarize/text", {
                    method: "POST",
                    credentials: "include",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ text: text, title: "Quick Summary", language: payloadLanguage })
                });

                const data = await response.json();

                if (data.success) {

                    result.innerText = data.summary;

                    // Save summary id for download
                    window.currentSummaryId = data.summary_id;

                } else {
                    result.innerText = data.message || "Failed to generate summary.";
                }

            } catch (error) {
                result.innerText = "Error: " + error.message;
            }

        });

    }

    // =====================================================
    // FILE UPLOAD SUMMARIZER
    // =====================================================

    const uploadBtn = document.getElementById("uploadBtn");

    if (uploadBtn) {

        uploadBtn.addEventListener("click", async function () {

            const fileInput = document.getElementById("fileUpload");

            const file = fileInput.files[0];

            const result = document.getElementById("summaryResult");

            if (!file) {
                result.innerText = "Please choose a file to upload.";
                return;
            }

            result.innerText = "Uploading and summarizing...";

            const formData = new FormData();
            formData.append("file", file);

            const languageSelect = document.getElementById("language");
            const selectedLanguage = languageSelect ? languageSelect.value : "English";
            const payloadLanguage = languageMap[selectedLanguage] || selectedLanguage || "en";
            formData.append("language", payloadLanguage);

            let endpoint = "/api/summarize/text";

            const ext = file.name.split(".").pop().toLowerCase();

            if (ext === "pdf") endpoint = "/api/summarize/pdf";
            else if (ext === "docx") endpoint = "/api/summarize/docx";
            else if (ext === "pptx") endpoint = "/api/summarize/pptx";
            else if (ext === "txt") endpoint = "/api/summarize/txt";
            else if (["png", "jpg", "jpeg", "bmp", "tiff", "webp"].includes(ext)) endpoint = "/api/summarize/image";
            else {
                result.innerText = "Unsupported file type.";
                return;
            }

            try {

                const response = await fetch(endpoint, {
                    method: "POST",
                    credentials: "include",
                    body: formData
                });

                const data = await response.json();

                if (data.success) {
                    result.innerText = data.summary;
                    window.currentSummaryId = data.summary_id;
                } else {
                    result.innerText = data.message || "Failed to summarize file.";
                }

            } catch (error) {
                result.innerText = "Error: " + error.message;
            }

        });

    }

    // =====================================================
    // GENERATE SMART NOTES
    // =====================================================

    const notesBtn = document.getElementById("notesBtn");

    if (notesBtn) {

        notesBtn.addEventListener("click", async function () {

            const prompt = document.getElementById("prompt").value.trim();
            const languageSelect = document.getElementById("language");
            const selectedLanguage = languageSelect ? languageSelect.value : "en";
            const payloadLanguage = languageMap[selectedLanguage] || selectedLanguage || "en";
            const result = document.getElementById("notesResult");

            if (!prompt) {
                result.innerHTML = "<p>Please enter a topic.</p>";
                return;
            }

            result.innerHTML = "<p>Generating notes...</p>";

            try {

                const response = await fetch("/api/notes/text", {
                    method: "POST",
                    credentials: "include",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ text: prompt, title: prompt, language: payloadLanguage })
                });

                const data = await response.json();

                if (data.success) {
                    result.innerHTML = "<pre>" + (data.notes || data.data?.notes || "") + "</pre>";
                    window.setTimeout(function () { window.location.assign("/student/notes"); }, 500);
                } else {
                    result.innerHTML = "<p>" + (data.message || "Failed to generate notes.") + "</p>";
                }

            } catch (error) {
                result.innerHTML = "<p>Error: " + error.message + "</p>";
            }

        });

    }

    // =====================================================
    // CHATBOT (Edu AI Tutor)
    // =====================================================

    const sendChat = document.getElementById("sendChat");

    if (sendChat) {

        sendChat.addEventListener("click", sendMessage);

    }

    const chatInput = document.getElementById("chatInput");

    if (chatInput) {

        chatInput.addEventListener("keydown", function (event) {

            if (event.key === "Enter") {
                sendMessage();
            }

        });

    }

    async function sendMessage() {

        const input = document.getElementById("chatInput");

        const message = input.value.trim();

        if (!message) return;

        const box = document.getElementById("chatMessages");

        box.innerHTML += "<p><strong>You:</strong> " + message + "</p>";

        input.value = "";

        try {

            const response = await fetch("/api/chat", {
                method: "POST",
                credentials: "include",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ message: message })
            });

            const data = await response.json();

            if (data.success) {
                box.innerHTML += "<p><strong>AI:</strong> " + data.answer + "</p>";
            } else {
                box.innerHTML += "<p><strong>AI:</strong> " + (data.message || "Something went wrong.") + "</p>";
            }

            box.scrollTop = box.scrollHeight;

        } catch (error) {

            box.innerHTML += "<p><strong>AI:</strong> Error: " + error.message + "</p>";

        }

    }

    // =====================================================
    // DOWNLOAD SUMMARY
    // =====================================================

    const downloadBtn = document.getElementById("downloadBtn");

    if (downloadBtn) {

        downloadBtn.addEventListener("click", function () {

            if (!window.currentSummaryId) {
                alert("No summary to download yet.");
                return;
            }

            const format = document.getElementById("downloadFormat")?.value || "txt";
            const supportedFormats = ["txt", "pdf", "docx", "json"];

            if (!supportedFormats.includes(format)) {
                alert("Unsupported download format.");
                return;
            }

            window.open("/api/export/" + format + "/" + window.currentSummaryId, "_blank");

        });

    }

    const quizBtn = document.getElementById("quizBtn");

    if (quizBtn) {

        quizBtn.addEventListener("click", async function () {

            const text = document.getElementById("textInput")?.value.trim();
            const result = document.getElementById("quizResult");

            if (!text) {
                if (result) {
                    result.innerText = "Please enter text to generate a quiz.";
                }
                return;
            }

            if (result) {
                result.innerText = "Generating quiz...";
            }

            try {

                const response = await fetch("/api/quiz/text", {
                    method: "POST",
                    credentials: "include",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ text: text })
                });

                const data = await response.json();

                if (data.success && data.quiz) {
                    const quizText = data.quiz.map((item, idx) => {
                        return `${idx + 1}. ${item.question}\nAnswer: ${item.answer}`;
                    }).join("\n\n");

                    if (result) {
                        result.innerText = quizText;
                    }
                } else {
                    if (result) {
                        result.innerText = data.message || "Failed to generate quiz.";
                    }
                }

            } catch (error) {
                if (result) {
                    result.innerText = "Error: " + error.message;
                }
            }

        });

    }

});
