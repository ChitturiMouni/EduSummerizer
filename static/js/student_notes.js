// =====================================================
// EduSummerizer - Student My Notes
// static/js/student_notes.js
// =====================================================

document.addEventListener("DOMContentLoaded", function () {

    loadNotes();

    async function loadNotes() {

        const list = document.getElementById("notesList");

        try {

            const response = await fetch("/api/student/notes", { credentials: "include" });

            const data = await response.json();

            if (!data.success) {
                list.innerHTML = "<p>" + (data.message || "Failed to load notes.") + "</p>";
                return;
            }

            if (data.notes.length === 0) {
                list.innerHTML = "<p>No notes yet. Generate notes from the Dashboard.</p>";
                return;
            }

            list.innerHTML = "";

            data.notes.forEach(function (item) {

                const box = document.createElement("div");
                box.className = "dashboard-box";
                box.style.marginBottom = "15px";

                const actions = document.createElement("div");
                actions.style.display = "flex";
                actions.style.gap = "10px";
                actions.style.flexWrap = "wrap";
                actions.style.marginTop = "12px";

                const txtLink = document.createElement("a");
                txtLink.href = "/api/notes/export/txt/" + item.id;
                txtLink.target = "_blank";
                txtLink.className = "primary-btn";
                txtLink.style.display = "inline-block";
                txtLink.textContent = "Download TXT";

                const docxLink = document.createElement("a");
                docxLink.href = "/api/notes/export/docx/" + item.id;
                docxLink.target = "_blank";
                docxLink.className = "primary-btn";
                docxLink.style.display = "inline-block";
                docxLink.textContent = "Download DOCX";

                actions.appendChild(txtLink);
                actions.appendChild(docxLink);

                const title = document.createElement("h3");
                title.textContent = item.title || "Untitled notes";
                const language = document.createElement("p");
                language.textContent = "Language: " + (item.language || "English");
                const created = document.createElement("p");
                created.textContent = "Created: " + (item.created_at || "");
                const notes = document.createElement("pre");
                notes.textContent = item.notes || "";
                box.append(title, language, created, notes);

                box.appendChild(actions);
                list.appendChild(box);

            });

        } catch (error) {
            list.innerHTML = "<p>Error: " + error.message + "</p>";
        }

    }

});
