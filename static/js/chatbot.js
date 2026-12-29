(function () {
	const languageKey = "edu_language";
	const sensitiveQuestion = /password|passcode|otp|one[- ]time|token|secret|private|personal detail|authentication|credential|login detail/i;
	const assistant = document.createElement("div");
	assistant.className = "edu-assistant";
	assistant.innerHTML = `
		<button class="edu-assistant-toggle" type="button" aria-label="Open AI Assistant" title="AI Assistant"><i class="fa-solid fa-robot"></i></button>
		<section class="edu-assistant-panel" aria-label="AI Assistant">
			<header class="edu-assistant-header"><strong data-i18n="AI Assistant">AI Assistant</strong><button class="edu-assistant-close" type="button" aria-label="Close">&times;</button></header>
			<div class="edu-assistant-messages" aria-live="polite"></div>
			<div class="edu-assistant-history"></div>
			<div class="edu-assistant-tools"><button class="edu-assistant-history-toggle" type="button"><i class="fa-solid fa-clock-rotate-left"></i> <span data-i18n="Chat History">Chat History</span></button><button class="edu-assistant-new" type="button"><i class="fa-solid fa-plus"></i> <span data-i18n="New Chat">New Chat</span></button><button class="edu-assistant-clear" type="button" aria-label="Delete history"><i class="fa-solid fa-trash"></i></button></div>
			<form class="edu-assistant-compose"><textarea rows="2" maxlength="1200" placeholder="How can I help you?" aria-label="Message"></textarea><button type="submit" aria-label="Send"><i class="fa-solid fa-paper-plane"></i></button></form>
		</section>`;
	document.addEventListener("DOMContentLoaded", function () {
		document.body.appendChild(assistant);
		document.querySelectorAll(".assistant-nav-link").forEach(link => link.addEventListener("click", event => {
			event.preventDefault();
			assistant.classList.add("is-open");
			assistant.querySelector("textarea").focus();
		}));
		if (window.EduLanguage) window.EduLanguage.translatePage(localStorage.getItem(languageKey) || "en");
		const toggle = assistant.querySelector(".edu-assistant-toggle");
		const panel = assistant.querySelector(".edu-assistant-panel");
		const messages = assistant.querySelector(".edu-assistant-messages");
		const history = assistant.querySelector(".edu-assistant-history");
		const input = assistant.querySelector("textarea");
		let selectedLanguage = window.EduLanguage ? window.EduLanguage.get() : (localStorage.getItem(languageKey) || "en");
		let pendingNavigation = null;
		appendMessage("AI Assistant", "How can I help you?");
		toggle.addEventListener("click", () => { assistant.classList.toggle("is-open"); if (assistant.classList.contains("is-open")) input.focus(); });
		assistant.querySelector(".edu-assistant-close").addEventListener("click", () => assistant.classList.remove("is-open"));
		assistant.querySelector(".edu-assistant-new").addEventListener("click", () => { messages.replaceChildren(); appendMessage("AI Assistant", "How can I help you?"); input.value = ""; });
		assistant.querySelector(".edu-assistant-history-toggle").addEventListener("click", () => history.classList.toggle("is-visible"));
		assistant.querySelector(".edu-assistant-clear").addEventListener("click", async () => {
			try {
				const response = await fetch("/api/chat/clear", { method: "DELETE", credentials: "include" });
				const data = await response.json();
				if (!response.ok || !data.success) throw new Error(data.message || "Unable to clear chat history.");
				history.replaceChildren();
			} catch (error) {
				appendMessage("AI Assistant", "I could not clear chat history. Please try again.");
			}
		});
		window.addEventListener("edu-language-changed", event => { selectedLanguage = event.detail; if (window.EduLanguage) window.EduLanguage.translatePage(event.detail); });
		assistant.querySelector("form").addEventListener("submit", async event => {
			event.preventDefault();
			const question = input.value.trim();
			if (!question) return;
			appendMessage("You", question); input.value = "";
			const confirmation = question.toLowerCase().replace(/[^a-z ]/g, "").trim();
			if (pendingNavigation && /^(ok|okay|yes|y|open|open it|sure|go ahead|please)$/.test(confirmation)) {
				const destination = pendingNavigation;
				pendingNavigation = null;
				appendMessage("AI Assistant", "Opening the page now.");
				window.location.assign(destination);
				return;
			}
			if (pendingNavigation && /^(no|nope|n|cancel|not now|dont|do not)$/.test(confirmation)) {
				pendingNavigation = null;
				appendMessage("AI Assistant", "Okay, I will stay on this page.");
				return;
			}
			const thinking = appendMessage("AI Assistant", "Thinking...");
			try {
				const response = await fetch("/api/chat", { method: "POST", credentials: "include", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ message: question, language: selectedLanguage }) });
				const data = await response.json();
				thinking.remove();
				if (!response.ok || !data.success) appendMessage("AI Assistant", data.message || "I could not answer that question.");
				else {
					appendMessage("AI Assistant", data.answer || data.roadmap);
					if (data.history_saved === false) appendMessage("AI Assistant", "Your answer was not saved to chat history. Please try again later.");
					const normalizedQuestion = question.toLowerCase();
					if (normalizedQuestion.includes("syllabus") && /open|go|where|find|page|how/.test(normalizedQuestion)) {
						pendingNavigation = "/student/syllabus-explanation";
						appendMessage("AI Assistant", "Would you like me to open Syllabus Explanation?");
					}
					loadHistory();
				}
			} catch (error) { thinking.remove(); appendMessage("AI Assistant", "The assistant is temporarily unavailable."); }
		});
		loadHistory();

		let dragging = false;
		let moved = false;
		let offsetX = 0;
		let offsetY = 0;
		toggle.addEventListener("pointerdown", event => { dragging = true; moved = false; const rect = assistant.getBoundingClientRect(); offsetX = event.clientX - rect.left; offsetY = event.clientY - rect.top; toggle.setPointerCapture(event.pointerId); });
		toggle.addEventListener("pointermove", event => { if (!dragging) return; moved = true; assistant.style.left = `${Math.max(8, Math.min(window.innerWidth - 70, event.clientX - offsetX))}px`; assistant.style.top = `${Math.max(8, Math.min(window.innerHeight - 70, event.clientY - offsetY))}px`; assistant.style.right = "auto"; assistant.style.bottom = "auto"; });
		toggle.addEventListener("pointerup", () => { dragging = false; if (moved) toggle.dataset.dragged = "true"; });
		toggle.addEventListener("click", event => { if (toggle.dataset.dragged === "true") { event.stopImmediatePropagation(); toggle.dataset.dragged = "false"; } });

		function appendMessage(sender, text) { const item = document.createElement("p"); item.className = "edu-assistant-message"; const label = document.createElement("strong"); label.textContent = sender; item.append(label, document.createTextNode(text)); messages.appendChild(item); messages.scrollTop = messages.scrollHeight; return item; }
		async function loadHistory() {
			try {
				const response = await fetch("/api/chat/history", { credentials: "include" });
				if (response.status === 401) return;
				const data = await response.json();
				if (!response.ok || !data.success) throw new Error(data.message || "Unable to load chat history.");
				history.replaceChildren();
				data.history.slice(0, 12).forEach(chat => {
					const row = document.createElement("div");
					row.className = "edu-assistant-history-item";
					const open = document.createElement("button");
					open.type = "button";
					open.textContent = chat.question;
					open.onclick = () => {
						messages.replaceChildren();
						appendMessage("You", chat.question);
						appendMessage("AI Assistant", chat.answer);
					};
					const remove = document.createElement("button");
					remove.type = "button";
					remove.setAttribute("aria-label", "Delete chat");
					remove.innerHTML = '<i class="fa-solid fa-trash"></i>';
					remove.onclick = async () => {
						try {
							const deleteResponse = await fetch(`/api/chat/${chat.id}`, { method: "DELETE", credentials: "include" });
							const deleteData = await deleteResponse.json();
							if (!deleteResponse.ok || !deleteData.success) throw new Error(deleteData.message || "Unable to delete chat.");
							row.remove();
						} catch (error) {
							appendMessage("AI Assistant", "I could not delete that chat. Please try again.");
						}
					};
					row.append(open, remove);
					history.appendChild(row);
				});
			} catch (error) {
				history.replaceChildren();
				const notice = document.createElement("p");
				notice.className = "edu-assistant-history-error";
				notice.textContent = "Chat history could not be loaded. Please try again.";
				history.appendChild(notice);
			}
		}
	});
})();
