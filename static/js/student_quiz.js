document.addEventListener("DOMContentLoaded", function () {
    loadProfile();
    loadSummaries();

    const summarySelect = document.getElementById("summarySelect");
    if (summarySelect) {
        summarySelect.addEventListener("change", updateSummaryPreview);
    }

    const generateQuizBtn = document.getElementById("generateQuizBtn");
    if (generateQuizBtn) {
        generateQuizBtn.addEventListener("click", generateQuiz);
    }
});

async function loadProfile() {
    try {
        const response = await fetch("/api/student/profile", { credentials: "include" });
        const data = await response.json();
        if (data.success) {
            const name = data.profile.name;
            const heading = document.querySelector(".topbar h2");
            if (heading) {
                heading.textContent = "Quiz Practice";
            }
        }
    } catch (error) {
        console.error(error);
    }
}

async function loadSummaries() {
    try {
        const response = await fetch("/api/student/summaries", { credentials: "include" });
        const data = await response.json();
        const summarySelect = document.getElementById("summarySelect");
        const summaryPreview = document.getElementById("summaryPreview");

        if (!summarySelect) {
            return;
        }

        summarySelect.innerHTML = "";

        if (data.success && Array.isArray(data.summaries) && data.summaries.length) {
            data.summaries.forEach((summary, index) => {
                const option = document.createElement("option");
                option.value = summary.id;
                option.textContent = `${summary.title || 'Summary ' + (index + 1)} — ${summary.created_at}`;
                option.dataset.summary = summary.summary || summary.summarized_text || "";
                summarySelect.appendChild(option);
            });
            updateSummaryPreview();
        } else {
            summarySelect.innerHTML = '<option value="">No summaries available</option>';
            if (summaryPreview) {
                summaryPreview.innerHTML = '<p>Create a summary first and return here to generate a quiz.</p>';
            }
        }
    } catch (error) {
        console.error(error);
    }
}

function updateSummaryPreview() {
    const summarySelect = document.getElementById("summarySelect");
    const summaryPreview = document.getElementById("summaryPreview");
    if (!summarySelect || !summaryPreview) return;

    const selectedOption = summarySelect.options[summarySelect.selectedIndex];
    const summaryText = selectedOption ? selectedOption.dataset.summary : "";

    if (!summaryText) {
        summaryPreview.innerHTML = '<p>Select a summary to preview the topic before generating a quiz.</p>';
        return;
    }

    summaryPreview.innerHTML = `
        <h3>Summary preview</h3>
        <pre class="summary-output">${escapeHtml(summaryText)}</pre>
    `;
}

async function generateQuiz() {
    const summarySelect = document.getElementById("summarySelect");
    const quizCount = document.getElementById("quizCount");
    const quizResult = document.getElementById("quizResult");

    if (!summarySelect || !quizCount || !quizResult) return;

    const selectedOption = summarySelect.options[summarySelect.selectedIndex];
    const summaryText = selectedOption ? selectedOption.dataset.summary : "";
    const questions = parseInt(quizCount.value, 10) || 10;
    const title = "Study Quiz";

    if (!summaryText) {
        quizResult.innerHTML = '<p class="error">Please select a saved summary first.</p>';
        return;
    }

    quizResult.innerHTML = '<p>Generating quiz from your summary…</p>';

    try {
        const response = await fetch("/api/quiz/text", {
            method: "POST",
            credentials: "include",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ text: summaryText, questions, title })
        });
        const data = await response.json();

        if (!data.success) {
            quizResult.innerHTML = `<p class="error">${escapeHtml(data.message || 'Unable to generate quiz')}</p>`;
            return;
        }

        renderQuiz(data.quiz, title);
    } catch (error) {
        console.error(error);
        quizResult.innerHTML = `<p class="error">Error generating quiz. Please try again.</p>`;
    }
}

function renderQuiz(quiz, title) {
    const quizResult = document.getElementById("quizResult");
    if (!quizResult) return;

    if (!Array.isArray(quiz) || !quiz.length) {
        quizResult.innerHTML = '<p class="error">No questions generated. Try a different summary.</p>';
        return;
    }

    quizResult.innerHTML = `
        <div class="result-box">
            <h3>${escapeHtml(title)}</h3>
            ${quiz.map((item, index) => `
                <div class="module-panel quiz-question" style="margin-bottom: 14px; padding: 16px;">
                    <strong>${index + 1}. ${escapeHtml(item.question || 'Question')}</strong>
                    <div class="quiz-options">
                        ${Array.isArray(item.options) ? item.options.map((opt, optionIndex) => `
                            <button type="button" class="quiz-option" data-option="${String.fromCharCode(65 + optionIndex)}">
                                <strong>${String.fromCharCode(65 + optionIndex)}.</strong>
                                <span>${escapeHtml(opt)}</span>
                            </button>`).join('') : '<p>No options available</p>'}
                    </div>
                    <button type="button" class="show-answer-btn" data-answer="${escapeHtml(item.answer || '')}" style="margin-top:10px;">Show answer</button>
                    <p class="quiz-answer" hidden style="margin-top:10px; color:#2563eb; font-size:14px;"></p>
                </div>`).join('')}
        </div>
    `;

    quizResult.querySelectorAll(".show-answer-btn").forEach(function (button) {
        button.addEventListener("click", function () {
            const answer = button.parentElement.querySelector(".quiz-answer");
            const answerKey = button.dataset.answer || "";
            const options = button.parentElement.querySelectorAll(".quiz-option");
            const answerIndex = answerKey.length === 1
                ? answerKey.toUpperCase().charCodeAt(0) - 65
                : -1;
            const answerText = answerIndex >= 0 && options[answerIndex]
                ? options[answerIndex].textContent.trim()
                : answerKey || "Not available";
            answer.textContent = `Answer: ${answerText}`;
            answer.hidden = false;
            button.textContent = "Hide answer";
            button.setAttribute("aria-expanded", "true");

            button.onclick = function () {
                const isHidden = answer.hidden;
                answer.hidden = !isHidden;
                button.textContent = isHidden ? "Hide answer" : "Show answer";
                button.setAttribute("aria-expanded", String(isHidden));
            };
        });
    });

    quizResult.querySelectorAll(".quiz-question").forEach(function (question) {
        question.querySelectorAll(".quiz-option").forEach(function (option) {
            option.addEventListener("click", function () {
                question.querySelectorAll(".quiz-option").forEach(function (item) {
                    item.classList.remove("selected");
                });
                option.classList.add("selected");
            });
        });
    });
}

function escapeHtml(text) {
    if (typeof text !== "string") return "";
    return text.replace(/[&<>"']/g, function (char) {
        return ({
            '&': '&amp;',
            '<': '&lt;',
            '>': '&gt;',
            '"': '&quot;',
            "'": '&#39;'
        })[char];
    });
}


