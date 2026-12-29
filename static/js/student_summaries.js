// =====================================================
// EduSummerizer - Student My Summaries
// static/js/student_summaries.js
// =====================================================

document.addEventListener("DOMContentLoaded", function () {

    loadSummaries();

    async function loadSummaries() {

        const list = document.getElementById("summaryList");

        try {

            const response = await fetch("/api/student/summaries", { credentials: "include" });

            const data = await response.json();

            if (!data.success) {
                list.innerHTML = "<p>" + (data.message || "Failed to load summaries.") + "</p>";
                return;
            }

            if (data.summaries.length === 0) {
                list.innerHTML = "<p>No summaries yet. Create one from the Dashboard.</p>";
                return;
            }

            list.innerHTML = "";

            data.summaries.forEach(function (item) {

                const box = document.createElement("div");
                box.className = "dashboard-box";
                box.style.marginBottom = "15px";

                const title = document.createElement("h3");
                title.textContent = item.title || "Untitled summary";
                const language = document.createElement("p");
                language.textContent = "Language: " + (item.language || "English");
                const created = document.createElement("p");
                created.textContent = "Created: " + (item.created_at || "");
                const summary = document.createElement("pre");
                summary.textContent = item.summary || "";
                box.append(title, language, created, summary);

                list.appendChild(box);

            });

        } catch (error) {
            list.innerHTML = "<p>Error: " + error.message + "</p>";
        }

    }

});
