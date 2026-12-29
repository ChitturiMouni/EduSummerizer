document.addEventListener("DOMContentLoaded", function () {
    const form = document.getElementById("syllabusExplanationForm");
    const topicInput = document.getElementById("syllabusTopic");
    const language = document.getElementById("explanationLanguage");
    const headerLanguage = document.getElementById("language");
    const output = document.getElementById("explanationOutput");
    const status = document.getElementById("explanationStatus");

    if (headerLanguage) {
        headerLanguage.addEventListener("change", function () {
            language.value = headerLanguage.value;
        });
    }
    language.addEventListener("change", function () {
        if (headerLanguage && headerLanguage.value !== language.value) {
            headerLanguage.value = language.value;
            headerLanguage.dispatchEvent(new Event("change"));
        }
    });

    function appendText(parent, text, className) {
        const paragraph = document.createElement("p");
        paragraph.textContent = text;
        if (className) paragraph.className = className;
        parent.appendChild(paragraph);
    }

    function renderExplanation(text) {
        output.replaceChildren();
        const value = String(text || "").trim();
        if (!value || value === "Your structured explanation will appear here.") {
            appendText(output, "Your structured explanation will appear here.", "empty-explanation");
            return;
        }

        const lines = value.replace(/\r/g, "").split("\n");
        let list = null;
        let codeLines = null;
        let codeLanguage = "";

        function closeList() { list = null; }
        function closeCode() {
            if (!codeLines) return;
            const block = document.createElement("pre");
            block.textContent = codeLines.join("\n");
            output.appendChild(block);
            codeLines = null;
            codeLanguage = "";
        }

        lines.forEach(function (line) {
            const trimmed = line.trim();
            if (trimmed.startsWith("```") && !codeLines) {
                closeList();
                codeLanguage = trimmed.slice(3).trim().toLowerCase();
                codeLines = codeLanguage === "mermaid" ? [] : [];
                return;
            }
            if (codeLines) {
                if (trimmed === "```") {
                    if (codeLanguage === "mermaid") {
                        const diagram = document.createElement("div");
                        diagram.className = "mermaid";
                        diagram.textContent = codeLines.join("\n");
                        output.appendChild(diagram);
                    } else {
                        closeCode();
                    }
                    codeLines = null;
                    codeLanguage = "";
                } else {
                    codeLines.push(line);
                }
                return;
            }
            if (!trimmed) {
                closeList();
                return;
            }

            const heading = trimmed.match(/^(#{1,3})\s+(.+)$/);
            const label = trimmed.match(/^([^:]{2,50}):$/i);
            const bullet = trimmed.match(/^[-*]\s+(.+)$/);
            const numbered = trimmed.match(/^\d+[.)]\s+(.+)$/);
            if (heading) {
                closeList();
                const element = document.createElement(heading[1].length === 1 ? "h2" : "h3");
                element.textContent = heading[2];
                output.appendChild(element);
            } else if (label) {
                closeList();
                const element = document.createElement("p");
                element.className = /example/i.test(label[1]) ? "study-label example-card" : /formula|rule/i.test(label[1]) ? "study-label formula-card" : "study-label";
                element.textContent = label[1];
                output.appendChild(element);
            } else if (bullet || numbered) {
                const ordered = Boolean(numbered);
                if (!list || list.tagName !== (ordered ? "OL" : "UL")) {
                    closeList();
                    list = document.createElement(ordered ? "ol" : "ul");
                    output.appendChild(list);
                }
                const item = document.createElement("li");
                item.textContent = (bullet || numbered)[1];
                list.appendChild(item);
            } else {
                closeList();
                appendText(output, trimmed);
            }
        });
        closeCode();
        if (window.mermaid && output.querySelector(".mermaid")) {
            window.mermaid.initialize({ startOnLoad: false, securityLevel: "strict", theme: "neutral" });
            window.mermaid.run({ nodes: output.querySelectorAll(".mermaid") });
        }
    }

    function setExplanation(text) {
        renderExplanation(text || "No explanation was generated.");
    }

    document.getElementById("copyExplanation").addEventListener("click", async function () {
        const text = output.innerText.trim();
        if (!text || text === "Your structured explanation will appear here.") return;
        try {
            await navigator.clipboard.writeText(text);
            this.innerHTML = '<i class="fa-solid fa-check"></i> Copied';
            setTimeout(() => {
                this.innerHTML = '<i class="fa-regular fa-copy"></i> Copy';
            }, 1500);
        } catch (error) {
            status.textContent = "Could not copy the explanation.";
        }
    });

    document.getElementById("downloadExplanation").addEventListener("click", function () {
        const text = output.innerText.trim();
        if (!text || text === "Your structured explanation will appear here.") {
            status.textContent = "Generate an explanation before downloading.";
            return;
        }
        const format = document.getElementById("explanationDownloadFormat").value;
        fetch("/api/syllabus/explanation/export", {
            method: "POST",
            credentials: "include",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ explanation: text, format: format, language: language.value || headerLanguage?.value || "en" })
        }).then(async function (response) {
            if (!response.ok) throw new Error("Could not download explanation.");
            const blob = await response.blob();
            const link = document.createElement("a");
            link.href = URL.createObjectURL(blob);
            link.download = "syllabus-explanation." + format;
            link.click();
            URL.revokeObjectURL(link.href);
        }).catch(function (error) {
            status.textContent = error.message;
        });
    });

    document.getElementById("clearExplanation").addEventListener("click", function () {
        setExplanation("Your structured explanation will appear here.");
        status.textContent = "";
        document.getElementById("fileExplanationStatus").textContent = "";
    });

    document.getElementById("uploadExplanationFile").addEventListener("click", async function () {
        const file = document.getElementById("explanationFile").files[0];
        const fileStatus = document.getElementById("fileExplanationStatus");
        if (!file) {
            fileStatus.textContent = "Choose a PDF, DOC, DOCX, or image first.";
            return;
        }

        const formData = new FormData();
        formData.append("file", file);
        formData.append("language", language.value || headerLanguage?.value || "en");
        fileStatus.textContent = "Extracting material and generating explanation...";
        this.disabled = true;
        try {
            const response = await fetch("/api/syllabus/explain-file", {
                method: "POST",
                credentials: "include",
                body: formData
            });
            const data = await response.json();
            if (!response.ok || !data.success) throw new Error(data.message || "Unable to explain the uploaded file.");
            const payload = data.data || data;
            setExplanation(payload.explanation);
            fileStatus.textContent = "Explanation ready and saved to My Notes.";
        } catch (error) {
            fileStatus.textContent = error.message;
        } finally {
            this.disabled = false;
        }
    });

    form.addEventListener("submit", async function (event) {
        event.preventDefault();
        const topic = topicInput.value.trim();
        if (!topic) {
            status.textContent = "Enter a syllabus topic.";
            return;
        }

        renderExplanation("Generating the complete explanation...");
        status.textContent = "";

        try {
            const requestBody = { topic: topic, language: language.value || headerLanguage?.value || "en" };
            let response = await fetch("/api/syllabus/explain", {
                method: "POST",
                credentials: "include",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(requestBody)
            });
            let data = await response.json();
            if (response.status === 404) {
                response = await fetch("/api/explain", {
                    method: "POST",
                    credentials: "include",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify(requestBody)
                });
                data = await response.json();
            }
            if (!response.ok || !data.success) {
                throw new Error(data.message || "Unable to generate the explanation.");
            }
            setExplanation(data.explanation || data.notes);
            status.textContent = "Explanation ready and saved to My Notes.";
        } catch (error) {
            output.replaceChildren();
            status.textContent = error.message;
        }
    });
});
