import ast
import logging
import math
import operator
import re
from collections import Counter
from typing import List

# NOTE: torch and transformers require PyTorch >= 2.5, but this environment has 2.4.0
# The app uses only heuristic-based AI functions, so these imports are not needed
# import torch
# from transformers import pipeline

logger = logging.getLogger(__name__)

TEXT2TEXT_MODEL_NAME = "google/flan-t5-small"

_local_text2text_pipeline = None

STOPWORDS = {
    "a", "about", "above", "after", "again", "against", "all", "am", "an", "and", "any", "are",
    "as", "at", "be", "because", "been", "before", "being", "below", "between", "both", "but",
    "by", "could", "did", "do", "does", "doing", "down", "during", "each", "few", "for", "from",
    "further", "had", "has", "have", "having", "he", "her", "here", "hers", "herself", "him",
    "himself", "his", "how", "i", "if", "in", "into", "is", "it", "its", "itself", "let", "me",
    "more", "most", "my", "myself", "no", "nor", "not", "of", "off", "on", "once", "only",
    "or", "other", "ought", "our", "ours", "ourselves", "out", "over", "own", "same", "she",
    "should", "so", "some", "such", "than", "that", "the", "their", "theirs", "them", "themselves",
    "then", "there", "these", "they", "this", "those", "through", "to", "too", "under", "until",
    "up", "very", "was", "we", "were", "what", "when", "where", "which", "while", "who", "whom",
    "why", "with", "would", "you", "your", "yours", "yourself", "yourselves"
}

SENTENCE_SPLIT_RE = re.compile(r'(?<=[.!?])\s+')
WORD_RE = re.compile(r"[a-zA-Z']+")


def solve_arithmetic_question(question: str) -> str:
    """Solve simple numeric arithmetic without evaluating arbitrary code."""
    for candidate in re.findall(r"[0-9+*/().\s-]{3,}", question):
        expression = candidate.strip()
        if not re.search(r"[+*/-]", expression):
            continue
        try:
            tree = ast.parse(expression, mode="eval")
            operations = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.USub: operator.neg}

            def evaluate(node):
                if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
                    return node.value
                if isinstance(node, ast.BinOp) and type(node.op) in operations:
                    return operations[type(node.op)](evaluate(node.left), evaluate(node.right))
                if isinstance(node, ast.UnaryOp) and type(node.op) in operations:
                    return operations[type(node.op)](evaluate(node.operand))
                raise ValueError("Unsupported expression")

            steps = []

            def collect_steps(node):
                if not isinstance(node, ast.BinOp):
                    return
                collect_steps(node.left)
                collect_steps(node.right)
                symbols = {ast.Add: "+", ast.Sub: "-", ast.Mult: "×", ast.Div: "÷"}
                steps.append(f"{evaluate(node.left):g} {symbols[type(node.op)]} {evaluate(node.right):g} = {evaluate(node):g}")

            result = evaluate(tree.body)
            collect_steps(tree.body)
            display_expression = re.sub(r"\s*([+\-*/])\s*", lambda match: f" {({'*': '×', '/': '÷'}.get(match.group(1), match.group(1)))} ", expression).strip()
            step_lines = "\n".join(f"{index}. {step}" for index, step in enumerate(steps, start=1))
            return f"Question: {display_expression}\n\nAnswer: {result:g}\n\nHow to solve:\n{step_lines}"
        except (SyntaxError, TypeError, ValueError, ZeroDivisionError):
            continue
    return ""


def solve_binomial_square(question: str) -> str:
    """Expand a square of a two-term binomial, including common typing errors."""
    compact = re.sub(r"\s+", "", question.lower())
    match = re.search(r"\(?([a-z])([+-])([a-z])\)?\^?2\b", compact)
    if not match:
        return ""

    first, operator, second = match.groups()
    sign = "+" if operator == "+" else "-"
    middle_sign = "+" if sign == "+" else "-"
    return (
        f"Answer: ({first}{sign}{second})² = {first}² {middle_sign} 2{first}{second} + {second}²\n\n"
        "How to solve:\n"
        f"1. Use the identity (x {'+' if sign == '+' else '-'} y)² = x² {'+' if sign == '+' else '-'} 2xy + y².\n"
        f"2. Substitute x = {first} and y = {second}.\n"
        f"3. Therefore, ({first}{sign}{second})² = {first}² {middle_sign} 2{first}{second} + {second}²."
    )


def clean_text(text: str) -> str:
    if not text:
        return ""

    text = text.replace("\r", " ")
    text = text.replace("\n", " ")
    text = text.replace("\t", " ")
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def split_sentences(text: str) -> List[str]:
    text = clean_text(text)
    if not text:
        return []

    sentences = SENTENCE_SPLIT_RE.split(text)
    sentences = [s.strip() for s in sentences if s.strip()]
    return sentences


def word_tokens(text: str) -> List[str]:
    if not text:
        return []
    return [w.lower() for w in WORD_RE.findall(text)]


def build_frequency_table(text: str) -> Counter:
    words = word_tokens(text)
    filtered = [w for w in words if w not in STOPWORDS and len(w) > 1]
    return Counter(filtered)


def score_sentences(sentences: List[str], freq: Counter) -> List[float]:
    scores = []
    for sentence in sentences:
        words = word_tokens(sentence)
        if not words:
            scores.append(0.0)
            continue

        score = sum(freq.get(word, 0) for word in words)
        scores.append(score / math.log(len(words) + 1))
    return scores


def extract_key_sentences(text: str, limit: int = 8) -> List[str]:
    sentences = split_sentences(text)
    if not sentences:
        return []

    freq = build_frequency_table(text)
    scores = score_sentences(sentences, freq)
    ranked = sorted(range(len(sentences)), key=lambda i: scores[i], reverse=True)
    selected = sorted(ranked[: min(limit, len(ranked))])
    return [sentences[i] for i in selected]


def summarize_text(text: str, max_sentences: int = 6) -> str:
    text = clean_text(text)
    if not text:
        return ""

    sentences = split_sentences(text)
    if len(sentences) <= max_sentences:
        return "\n".join(f"- {s}" for s in sentences)

    key_sentences = extract_key_sentences(text, max_sentences)
    return "\n".join(f"- {s}" for s in key_sentences)


def generate_notes(text: str, max_bullets: int = 8, language: str = "en") -> str:
    text = clean_text(text)
    if not text:
        return ""

    language_code = str(language or "en").strip() or "en"
    language_label = {
        "en": "Study Notes",
        "hi": "अध्ययन नोट्स",
        "te": "చదివే నోట్‌లు",
        "ta": "கல்வி குறிப்புகள்",
        "kn": "ಅಧ್ಯಯನ ಟಿಪ್ಪಣಿಗಳು",
        "ml": "പഠന കുറിപ്പുകൾ",
        "mr": "अभ्यास नोट्स",
        "gu": "અભ્યાસ โนટ્સ",
        "bn": "অধ্যয়ন নোট",
        "pa": "ਅਧਿਐਨ ਨੋਟਸ",
        "ur": "مطالعہ نوٹس",
        "es": "Apuntes de estudio",
        "fr": "Notes d'étude",
        "de": "Lernnotizen",
        "it": "Note di studio",
        "pt": "Notas de estudo",
        "ja": "学習ノート",
        "ko": "학습 노트",
        "zh-cn": "学习笔记"
    }.get(language_code, "Study Notes")

    def t(label: str) -> str:
        map_dict = {
            "Overview": {"hi": "सारांश", "te": "సారాంశం", "ta": "சுருக்கம்", "kn": "ಸಾರಾಂಶ", "ml": "സാരാംശം", "mr": "सारांश", "gu": "સારાંશ", "bn": "সংক্ষিপ্তসার", "pa": "ਸਾਰ", "ur": "خلاصہ", "es": "Resumen", "fr": "Résumé", "de": "Übersicht", "it": "Panoramica", "pt": "Resumo", "ja": "概要", "ko": "개요", "zh-cn": "概述"},
            "Key Concepts": {"hi": "मुख्य अवधारणाएँ", "te": "ముఖ్య భావనలు", "ta": "முக்கிய கருத்துக்கள்", "kn": "ಮುಖ್ಯ ಪರಿಕಲ್ಪನೆಗಳು", "ml": "സമഗ്ര ആശയങ്ങൾ", "mr": "मुख्य संकल्पना", "gu": "મુખ્ય ખ્યાલો", "bn": "মূল ধারণা", "pa": "ਮੁੱਖੀ ਵਿਚਾਰ", "ur": "اہم تصورات", "es": "Conceptos clave", "fr": "Concepts clés", "de": "Schlüsselkonzepte", "it": "Concetti chiave", "pt": "Conceitos-chave", "ja": "重要概念", "ko": "핵심 개념", "zh-cn": "关键概念"},
            "Important Formulas / Rules": {"hi": "महत्वपूर्ण सूत्र / नियम", "te": "ముఖ్య సూత్రాలు / నియమాలు", "ta": "முக்கிய சூத்திரங்கள் / விதிகள்", "kn": "ಮுக்கிய ಸೂತ್ರಗಳು / ನಿಯಮಗಳು", "ml": "പ്രಮುಖ സൂത്രവാക്യങ്ങൾ / നിയമങ്ങൾ", "mr": "महत्वाचे सूत्र / नियम", "gu": "મુખ્ય સૂત્રો / નિયમો", "bn": "গুরুত্বপূর্ণ সূত্র / নিয়ম", "pa": "ਮਹੱਤਵਪੂਰਨ ਫਾਰਮੂਲਾ / ਨਿਯਮ", "ur": "اہم فارمولے / قواعد", "es": "Fórmulas / reglas importantes", "fr": "Formules / règles importantes", "de": "Wichtige Formeln / Regeln", "it": "Formule / regole importanti", "pt": "Fórmulas / regras importantes", "ja": "重要な公式／ルール", "ko": "중요 공식/규칙", "zh-cn": "重要公式/规则"},
            "Diagram / Flowchart Idea": {"hi": "चित्र / फ्लोचार्ट विचार", "te": "చిత్రం / ఫ్లోచార్ట్ ఆలోచన", "ta": "வரைபட / ஃப்ளோசார்ட் யோசனை", "kn": "ಚಿತ್ರ/ಫ್ಲೋಚಾರ್ಟ್ ಆಲೋಚನೆ", "ml": "ഡയഗ്രം / ഫ്ലോചാർട്ട് ആശയം", "mr": "चार्ट / फ्लोचार्ट कल्पना", "gu": "ડાયગ્રામ / ફ્લોચાર્ટ વિચાર", "bn": "ডায়াগ্রাম / ফ্লোচার্ট ধারণা", "pa": "ਡਾਇਗਰਾਮ / ਫਲੋਚਾਰਟ ਵਿਚਾਰ", "ur": "ڈایاگرام / فلوچارٹ خیال", "es": "Idea de diagrama / diagrama de flujo", "fr": "Idée de diagramme / organigramme", "de": "Diagramm-/Flussdiagramm-Idee", "it": "Idea di diagramma / flowchart", "pt": "Ideia de diagrama / fluxograma", "ja": "図／フローチャートのアイデア", "ko": "다이어그램/플로차트 아이디어", "zh-cn": "图表/流程图思路"},
            "Quick Revision": {"hi": "त्वरित पुनरावलोकन", "te": "త్వరిత పునర్విమర్శ", "ta": "விரைவு மறுநிலை", "kn": "ತ್ವರಿತ ಮರುಹೆಚ್ಚು", "ml": "ചുരുക്കമായ റിവിഷൻ", "mr": "त्वरित पुनरावलोकन", "gu": "ઝડપી રિવિઝન", "bn": "দ্রুত পুনরাবৃত্তি", "pa": "ਫ਼ੌਰੀ ਰਿਵਿਜ਼ਨ", "ur": "فوری ریویژن", "es": "Repaso rápido", "fr": "Révision rapide", "de": "Schnellüberblick", "it": "Ripasso rapido", "pt": "Revisão rápida", "ja": "要点復習", "ko": "빠른 복습", "zh-cn": "快速复习"}
        }
        return map_dict.get(label, {}).get(language_code, label)

    lower = text.lower()
    is_topic_or_syllabus = any(keyword in lower for keyword in [
        "syllabus", "topic", "chapter", "unit", "course", "subject", "module", "lesson"
    ])

    if is_topic_or_syllabus or len(text.split()) <= 60:
        topic_name = text.split(":", 1)[0].strip() if ":" in text else text[:80].strip()
        topic_name = topic_name.replace("Syllabus", "").strip() or "Study Topic"
        normalized_topic = topic_name.lower().replace("explain ", "", 1).strip()

        if "pytorch" in normalized_topic:
            return "\n".join([
                "PyTorch - Exam Notes",
                "====================",
                "Definition:",
                "- PyTorch is an open-source machine learning framework used to build and train neural networks.",
                "",
                "Core ideas:",
                "- A tensor is PyTorch's main data structure for storing and computing on numerical data.",
                "- Autograd automatically calculates gradients needed during model training.",
                "- torch.nn provides layers and loss functions for neural networks.",
                "- An optimizer such as torch.optim.Adam updates model parameters using gradients.",
                "- Models can run on a CPU or GPU by moving tensors and the model to the selected device.",
                "",
                "Typical training cycle:",
                "1. Load data and create tensors.",
                "2. Pass the data through the model to get predictions.",
                "3. Calculate the loss by comparing predictions with target values.",
                "4. Call backward() to compute gradients.",
                "5. Update parameters with the optimizer and clear old gradients.",
                "",
                "Exam points:",
                "- Tensor: numerical data structure.",
                "- Autograd: automatic differentiation.",
                "- Model: layers that transform input into predictions.",
                "- Loss function: measures prediction error.",
                "- Optimizer: reduces loss by updating parameters.",
                "",
                "One-line revision:",
                "- PyTorch trains neural networks by combining tensors, autograd, models, loss functions, and optimizers."
            ])

        lines = []
        lines.append(language_label)
        lines.append("=" * max(16, len(language_label) + 4))
        lines.append(f"{topic_name} - {t('Overview')}")
        lines.append(t("Overview") + ":")
        lines.append(f"- The supplied topic is: {text}.")
        lines.append("- Use the definition, purpose, and examples from your course material to build the complete answer.")
        lines.append("")
        lines.append(t("Key Concepts") + ":")
        lines.append("- Write the definition in one sentence.")
        lines.append("- List the main terms, rules, or components stated in the material.")
        lines.append("- Add one example from the lesson and explain why it fits the topic.")
        lines.append("")
        lines.append(t("Important Formulas / Rules") + ":")
        lines.append("- Definition and purpose")
        lines.append("- Key terms or formula from the lesson")
        lines.append("- One solved example")
        lines.append("- One difference between related concepts")
        lines.append("")
        lines.append(t("Quick Revision") + ":")
        lines.append(f"- Explain {normalized_topic} in your own words, then test yourself with a short question.")
        return "\n".join(lines)

    sentences = split_sentences(text)
    if not sentences:
        return f"{language_label}:\n- Review the source material."

    intro = sentences[0].strip()
    key_sentences = extract_key_sentences(text, max_bullets)
    if not key_sentences:
        key_sentences = sentences[:max_bullets]

    lines = []
    lines.append(language_label)
    lines.append("=================")
    lines.append(t("Overview") + ":")
    lines.append(f"- {intro}")
    lines.append("")
    lines.append(t("Key Concepts") + ":")
    for idx, sentence in enumerate(key_sentences[:max_bullets], start=1):
        lines.append(f"{idx}. {sentence.strip()}")
    lines.append("")
    lines.append(t("Important Formulas / Rules") + ":")
    lines.append("- Write the rule in your own words.")
    lines.append("- Apply the idea to a small example.")
    lines.append("- Check the units, logic, and conditions before finalizing.")
    lines.append("")
    lines.append(t("Diagram / Flowchart Idea") + ":")
    lines.append("- Start with the main idea.")
    lines.append("- Connect the main steps or causes and effects.")
    lines.append("- End with the final output or conclusion.")
    lines.append("")
    lines.append(t("Quick Revision") + ":")
    lines.append("- Define the concept in one sentence.")
    lines.append("- List 3 key points.")
    lines.append("- Practice with one example question.")

    return "\n".join(lines)


def generate_flashcards(text: str, count: int = 10) -> List[dict]:
    text = clean_text(text)
    if not text:
        return []

    sentences = extract_key_sentences(text, limit=count * 3)
    cards = []
    for sentence in sentences[:count]:
        if " is " in sentence:
            part = sentence.split(" is ", 1)[0]
            question = f"What is {part.strip()}?"
        elif " are " in sentence:
            part = sentence.split(" are ", 1)[0]
            question = f"What are {part.strip()}?"
        else:
            question = f"Explain this concept: {sentence[:70].rstrip()}..."

        cards.append({
            "front": question,
            "back": sentence.strip()
        })

    return cards


def _build_question_answer_variants(subject: str, meaning: str) -> List[str]:
    base = clean_text(meaning)
    if not base:
        return []

    variants = []
    templates = [
        base,
        f"{subject} is {base}.",
        f"{subject} means {base}.",
        f"{subject} refers to {base}.",
        f"According to the material, {subject} is {base}.",
        f"The material describes {subject} as {base}.",
    ]
    for template in templates:
        candidate = clean_text(template)
        if candidate and candidate not in variants:
            variants.append(candidate)
    return variants


def _direct_quiz_subject(text: str) -> str:
    """Extract the subject from a short direct quiz request."""
    value = clean_text(text).rstrip("?.! ")
    match = re.match(
        r"(?i)^(?:please\s+)?(?:explain|define|describe|teach\s+me\s+about|what\s+is|what\s+are|who\s+is|how\s+does)\s+(?:the\s+)?(.+)$",
        value,
    )
    if match:
        return clean_text(match.group(1)).rstrip("?.! ")
    return ""


def generate_quiz(text: str, questions: int = 10) -> List[dict]:
    text = clean_text(text)
    if not text:
        return []

    direct_subject = _direct_quiz_subject(text)
    direct_answer = ""
    if direct_subject:
        direct_answer = clean_text(answer_question(text))
        direct_answer = re.sub(r"^answer\s*:\s*", "", direct_answer, flags=re.IGNORECASE).strip()
        if direct_answer and "local study assistant" not in direct_answer.lower():
            text = f"{direct_subject} is {direct_answer}"

    sentences = extract_key_sentences(text, limit=max(questions * 3, questions))
    if not sentences:
        sentences = [text]

    relation_pattern = re.compile(
        r"\b(is|are|was|were|means|refers to|defined as)\b",
        re.IGNORECASE
    )
    concepts = []
    concept_sentences = set()
    for sentence in sentences:
        match = relation_pattern.search(sentence)
        if not match:
            continue
        subject = clean_text(sentence[:match.start()]).strip("-:;,. ")
        meaning = clean_text(sentence[match.end():]).strip("-:;,. ")
        if subject and meaning and len(subject.split()) <= 14:
            concepts.append({"subject": subject, "meaning": meaning})
            concept_sentences.add(sentence)

    if direct_subject and direct_answer:
        source_pool = [
            {"subject": direct_subject, "meaning": sentence}
            for sentence in split_sentences(direct_answer)
            if len(sentence.strip()) >= 20
        ]
    else:
        source_pool = concepts + [
            {"subject": "the topic", "meaning": sentence}
            for sentence in sentences
            if len(sentence.strip()) >= 20
            and sentence not in concept_sentences
        ]
    if not source_pool:
        source_pool = [{"subject": "the topic", "meaning": text}]

    unique_pool = []
    seen_meanings = set()
    for concept in source_pool:
        meaning_key = re.sub(r"\W+", " ", concept["meaning"]).strip().lower()
        if meaning_key and meaning_key not in seen_meanings:
            seen_meanings.add(meaning_key)
            unique_pool.append(concept)
    source_pool = unique_pool or [{"subject": "the topic", "meaning": text}]

    question_templates = [
        "What is {subject}?",
        "Which statement best describes {subject}?",
        "What is the main idea of {subject}?",
        "According to the material, which option explains {subject}?",
        "How does the material define {subject}?",
        "Which explanation about {subject} is correct?",
        "What should you remember about {subject}?",
        "Which statement about {subject} is supported by the material?",
        "What does the material say about {subject}?",
        "Which option gives the meaning of {subject}?",
    ]
    quiz = []
    seen_questions = set()
    used_correct_answers = set()

    for idx in range(1, questions + 1):
        concept = source_pool[(idx - 1) % len(source_pool)]
        subject = concept["subject"]
        answer_variants = _build_question_answer_variants(subject, concept["meaning"])
        correct_meaning = None
        for candidate in answer_variants:
            candidate_key = re.sub(r"\W+", " ", candidate).strip().lower()
            if candidate_key and candidate_key not in used_correct_answers:
                correct_meaning = candidate
                used_correct_answers.add(candidate_key)
                break
        if correct_meaning is None:
            correct_meaning = concept["meaning"]

        question = question_templates[(idx - 1) % len(question_templates)].format(subject=subject)
        if subject == "the topic":
            question = question_templates[(idx - 1) % len(question_templates)].format(subject="the topic")

        question_key = re.sub(r"\W+", " ", question).strip().lower()
        if question_key in seen_questions:
            question = f"Which option correctly describes point {idx} from the material?"
        seen_questions.add(re.sub(r"\W+", " ", question).strip().lower())

        distractors = []
        for candidate in source_pool:
            for variant in _build_question_answer_variants(candidate["subject"], candidate["meaning"]):
                variant_key = re.sub(r"\W+", " ", variant).strip().lower()
                if variant_key and variant_key != re.sub(r"\W+", " ", correct_meaning).strip().lower() and variant not in distractors:
                    distractors.append(variant)
                if len(distractors) >= 3:
                    break
            if len(distractors) >= 3:
                break

        distractors.extend([
            "This information is not stated in the material.",
            "The material does not provide this explanation.",
            "This is unrelated to the supplied study material."
        ])
        distractors = list(dict.fromkeys(distractors))[:3]
        options = [correct_meaning, *distractors]
        while len(options) < 4:
            options.append("The material does not provide this explanation.")

        answer_index = (idx * 3) % 4
        options = options[1:answer_index + 1] + [options[0]] + options[answer_index + 1:]
        answer = chr(65 + answer_index)

        quiz.append({
            "id": idx,
            "question": question,
            "options": [option[:220].rstrip() for option in options],
            "answer": answer
        })

    return quiz


def generate_roadmap(text: str, duration: str = "30 Days") -> List[dict]:
    text = clean_text(text)
    if not text:
        return []

    match = re.search(r"(\d+)\s*days", duration, re.IGNORECASE)
    days = int(match.group(1)) if match else 30
    topics = extract_key_sentences(text, limit=5)
    if not topics:
        topics = ["Review the material", "Plan study sessions"]

    roadmap = []
    per_topic = max(1, days // len(topics))
    current_day = 1
    for topic in topics:
        roadmap.append({
            "day": current_day,
            "topic": topic.strip(),
            "task": f"Study and review: {topic.strip()}"
        })
        current_day += per_topic
        if current_day > days:
            break

    while current_day <= days:
        roadmap.append({
            "day": current_day,
            "topic": "Revision",
            "task": "Review key concepts and practice problems."
        })
        current_day += 1

    return roadmap


def generate_assignment(text: str, assignment_type: str = "Long Answer", word_limit: int = 1000) -> str:
    text = clean_text(text)
    if not text:
        return ""

    sentences = extract_key_sentences(text, limit=6)
    assignment = [f"Assignment ({assignment_type}):"]
    for idx, sentence in enumerate(sentences, start=1):
        if " is " in sentence:
            subject = sentence.split(" is ", 1)[0]
            assignment.append(f"{idx}. Explain {subject.strip()} in your own words.")
        else:
            assignment.append(f"{idx}. Describe the concept: {sentence.strip()}")

    result = "\n".join(assignment)
    if word_limit:
        words = result.split()
        result = " ".join(words[:word_limit])
    return result


def load_text2text_pipeline():
    global _local_text2text_pipeline
    if _local_text2text_pipeline is not None:
        return _local_text2text_pipeline

    # PyTorch 2.5+ required, but this environment has 2.4.0
    # Using heuristic-based functions instead
    logger.warning("Text2Text pipeline requires PyTorch >= 2.5 (found 2.4.0). Using heuristic functions instead.")
    _local_text2text_pipeline = None
    return None


def generate_text(prompt: str, max_length: int = 200) -> str:
    model = load_text2text_pipeline()
    if model is None:
        return ""

    try:
        result = model(prompt, max_length=max_length, do_sample=False)
        if isinstance(result, list) and result:
            return result[0].get("generated_text", "").strip()
    except Exception as exc:
        logger.error("Local text generation failed: %s", exc)

    return ""


def generate_fallback_python_answer(question: str) -> str:
    text = question.lower()
    if (
        "sum" in text
        and ("3 number" in text or "three number" in text)
        and ("input" in text or "user" in text or "python" in text)
    ):
        return (
            "Answer:\n\n"
            "```python\n"
            "a = int(input(\"Enter first number: \"))\n"
            "b = int(input(\"Enter second number: \"))\n"
            "c = int(input(\"Enter third number: \"))\n\n"
            "total = a + b + c\n\n"
            "print(\"Sum =\", total)\n"
            "```\n\n"
            "How to solve:\n"
            "1. `input()` takes the first number from the user.\n"
            "2. `input()` takes the second number.\n"
            "3. `input()` takes the third number.\n"
            "4. `int()` converts the entered text into numbers.\n"
            "5. `a + b + c` calculates the total.\n"
            "6. `print()` displays the sum.\n\n"
            "Example:\n\n"
            "```text\n"
            "Enter first number: 10\n"
            "Enter second number: 20\n"
            "Enter third number: 30\n\n"
            "Sum = 60\n"
            "```"
        )
    if "what is python" in text or "define python" in text or "explain python" in text or text.strip() == "python":
        return (
            "Python is a high-level, interpreted programming language known for its readable syntax and wide use in education, "
            "data science, automation, and web development. It uses indentation to define code blocks and supports variables, functions, classes, and many useful libraries."
        )
    if "list comprehension" in text:
        return (
            "A list comprehension is a concise way to build lists in Python using a single expression. "
            "For example: [x * 2 for x in range(5)] creates [0, 2, 4, 6, 8]."
        )
    if "dictionary" in text or "dict" in text:
        return (
            "A Python dictionary stores key-value pairs. Use curly braces like {'name': 'Alice', 'age': 20}. "
            "Access values with keys, for example data['name'] returns 'Alice'."
        )
    if "tuple" in text:
        return (
            "A tuple is an immutable ordered collection in Python. Create one with parentheses, for example (1, 2, 3). "
            "Tuples cannot be changed after creation, unlike lists."
        )
    if "list" in text:
        return (
            "A list in Python is a mutable ordered collection. Create it with square brackets: [1, 2, 3]. "
            "Lists can be updated, appended, and iterated over in loops."
        )
    if "function" in text:
        return (
            "A Python function is defined with the def keyword and groups reusable code. "
            "Example: def greet(name): return f'Hello, {name}'. Functions help organize logic and avoid repetition."
        )
    if "class" in text or "object" in text:
        return (
            "A class in Python defines a custom data type and behavior. Create objects from a class, and use methods to work with object data. "
            "This is a core concept in object-oriented programming."
        )
    if "loop" in text or "for" in text or "while" in text:
        return (
            "Loops let Python repeat actions. A for loop iterates over items, while a while loop repeats as long as a condition is true. "
            "Use loops to process lists, strings, and other collections."
        )
    if "if statement" in text or "if" in text and "else" in text:
        return (
            "An if statement checks a condition and runs code only when that condition is true. "
            "Use else or elif for alternative branches. Example: if x > 0: print('positive') else: print('non-positive')."
        )
    return (
        "I am a local study assistant and cannot answer this question in full detail right now. "
        "Please try a clearer question or review your topic from your course materials."
    )


def answer_question(question: str) -> str:
    question = clean_text(question)
    if not question:
        return "Please enter your question."

    question = re.sub(r"\bpowebi\b|\bpowerbi\b", "Power BI", question, flags=re.IGNORECASE)
    question = re.sub(r"\bmatplotlb\b|\bmatplotlib\b|\bmatplot lib\b", "Matplotlib", question, flags=re.IGNORECASE)

    arithmetic_answer = solve_arithmetic_question(question)
    if arithmetic_answer:
        return arithmetic_answer

    binomial_answer = solve_binomial_square(question)
    if binomial_answer:
        return binomial_answer

    linear_match = re.search(r"([+-]?\d*)\s*x\s*([+-]\s*\d+)?\s*=\s*(-?\d+)", question, re.IGNORECASE)
    if linear_match:
        coefficient_text = linear_match.group(1) or "1"
        coefficient = -1 if coefficient_text == "-" else (1 if coefficient_text == "+" else int(coefficient_text))
        constant = int((linear_match.group(2) or "0").replace(" ", ""))
        right_side = int(linear_match.group(3))
        value = (right_side - constant) / coefficient
        return (
            f"Answer: x = {value:g}\n\n"
            f"Steps:\n1. Move the constant: {coefficient:g}x = {right_side:g} - ({constant:g}) = {right_side - constant:g}.\n"
            f"2. Divide by {coefficient:g}: x = {right_side - constant:g} / {coefficient:g} = {value:g}."
        )

    prompt = (
        "You are a trustworthy educational assistant. Answer clearly, professionally, and accurately. "
        "If the question is about Python or programming, include concise explanation and an example when helpful. "
        "Keep language formal and focused on learning."
        f"\nQuestion: {question}"
    )

    answer = generate_text(prompt, max_length=300)
    if answer:
        return answer

    ql = question.lower()

    if any(term in ql for term in ["explain math", "explain maths", "explain mathematics", "what is math", "what is maths"]):
        return (
            "Answer:\n\nMathematics is the study of numbers, quantities, patterns, shapes, and logical relationships. "
            "It helps us measure, compare, calculate, and solve problems.\n\n"
            "Example:\n\nIf a box has 3 rows of 4 apples, multiply 3 × 4 to find that it contains 12 apples.\n\n"
            "Explanation:\n1. Identify the known values.\n2. Choose the operation or rule.\n3. Calculate the result.\n4. Check that the answer makes sense."
        )

    if "machine learning" in ql or re.search(r"\bml\b", ql):
        return (
            "Answer:\n\nMachine learning is a branch of artificial intelligence in which a computer learns patterns from data "
            "and uses those patterns to make predictions or decisions without being explicitly programmed for every case.\n\n"
            "Example:\n\n```python\nfrom sklearn.linear_model import LinearRegression\n\n"
            "model = LinearRegression()\n"
            "model.fit([[1], [2], [3]], [2, 4, 6])\n"
            "print(model.predict([[4]]))\n```\n\n"
            "The model learns the relationship between the input and target values, then predicts a target for a new input."
        )

    if "matplotlib" in ql:
        return (
            "Answer:\n\nMatplotlib is a Python library used to create data visualizations such as line charts, "
            "bar charts, scatter plots, and histograms.\n\n"
            "Example:\n\n```python\nimport matplotlib.pyplot as plt\n\n"
            "x = [1, 2, 3, 4]\ny = [10, 20, 15, 30]\n\n"
            "plt.plot(x, y)\nplt.title(\"Simple Line Chart\")\n"
            "plt.xlabel(\"X Values\")\nplt.ylabel(\"Y Values\")\nplt.show()\n```\n\n"
            "This creates a simple line chart."
        )

    if "pandas" in ql:
        return (
            "Answer:\n\nPandas is a Python library for loading, cleaning, analyzing, and transforming tabular data.\n\n"
            "Example:\n\n```python\nimport pandas as pd\n\ndata = pd.DataFrame({\"score\": [80, 90, 70]})\nprint(data[\"score\"].mean())\n```\n\n"
            "The DataFrame stores the table and `mean()` calculates its average score."
        )

    if "numpy" in ql:
        return (
            "Answer:\n\nNumPy is a Python library for fast numerical computing. "
            "Its main structure, the array, stores and processes numbers efficiently.\n\n"
            "Example:\n\n```python\nimport numpy as np\n\n"
            "numbers = np.array([1, 2, 3, 4])\n"
            "doubled = numbers * 2\n"
            "print(doubled)\n"
            "print(numbers.mean())\n```\n\n"
            "The multiplication runs on every array element, and `mean()` calculates the average."
        )

    if "power bi" in ql:
        return (
            "Power BI is a data-analysis and visualization tool. It connects to data, "
            "cleans it with Power Query, models relationships, and presents interactive reports.\n\n"
            "Example DAX measure:\n\n```DAX\nTotal Sales = SUM(Sales[Amount])\n```\n\n"
            "This measure adds the Amount column and changes automatically when report filters change."
        )

    if re.search(r"\bai\b|\bartificial intelligence\b|\bartificial-intelligence\b", ql) and ("what is" in ql or "explain" in ql or "define" in ql or "what are" in ql):
        return (
            "Artificial Intelligence (AI) is the field of computer science focused on creating systems that can perform tasks that normally require human intelligence, such as learning from data, recognizing patterns, understanding language, and making decisions.\n\n"
            "Examples of AI include chatbots, recommendation systems, image recognition, and predictive analytics.\n\n"
            "In simple terms, AI helps machines learn from experience and use that learning to solve new problems.\n\n"
            "A basic example is a spam filter that learns from previous emails to detect future spam messages."
        )

    if "numpy" in ql:
        return (
            "NumPy is a Python library used for numerical computing. It provides arrays, which are efficient containers for large sets of numbers and support fast mathematical operations.\n\n"
            "Example:\n\n```python\nimport numpy as np\n\narr = np.array([1, 2, 3, 4])\nprint(arr * 2)\nprint(arr.mean())\n```\n\n"
            "This creates a NumPy array, multiplies each value by 2, and then calculates the average using `mean()`. NumPy is widely used in data science, machine learning, and scientific computing."
        )

    if re.search(r"\bhtml\b", ql):
        return (
            "HTML (HyperText Markup Language) is the standard language used to structure web pages. It defines content such as headings, paragraphs, lists, links, forms, and images.\n\n"
            "Example:\n\n```html\n<h1>Hello World</h1>\n<p>This is my first webpage.</p>\n<a href=\"https://example.com\">Visit</a>\n```\n\n"
            "Here, `<h1>` creates a main heading, `<p>` creates a paragraph, and `<a>` creates a hyperlink. HTML gives the page structure; CSS styles it and JavaScript adds interactivity."
        )

    if "loop" in ql and ("what is" in ql or "explain" in ql or "define" in ql):
        return (
            "A loop is a programming structure that repeats a block of code multiple times until a condition is met or a fixed number of iterations is complete.\n\n"
            "Loops are used to avoid writing the same code again and again when processing lists, numbers, or repeated tasks.\n\n"
            "Example in Python:\n\n```python\nfor i in range(1, 5):\n    print(i)\n```\n\n"
            "This prints 1, 2, 3, and 4. The loop repeats the print statement for each value in the range."
        )

    topic_answers = {
        "css": "CSS controls HTML presentation, including layout, spacing, colors, and typography. Example: `p { color: blue; }` makes paragraph text blue.",
        "javascript": "JavaScript adds behavior to web pages. Example: `document.querySelector('button').textContent = 'Done';` changes a button label.",
        "excel": "Excel organizes data in cells and calculates results with formulas. Example: `=SUM(A1:A3)` adds the values in A1 through A3.",
        "sql": "SQL retrieves and analyzes data in relational tables. Example: `SELECT name FROM students WHERE score >= 50;` returns passing students."
    }
    for topic, topic_answer in topic_answers.items():
        if topic in ql:
            return f"Answer:\n\n{topic_answer}\n\nExplanation:\n1. Identify the tool's purpose.\n2. Learn its core syntax or components.\n3. Practice with a small example."

    if "logout" in ql or "log out" in ql:
        return (
            "To log out from this app, click the Logout button in the left sidebar or top-right menu, then confirm the sign-out action. "
            "This ends your current session and returns you to the login page."
        )

    if any(keyword in ql for keyword in ["python", "program", "code", "function", "class", "dictionary", "list", "tuple"]):
        return generate_fallback_python_answer(question)

    if "what is" in ql or "define" in ql or "explain" in ql:
        return (
            f"{question.strip()} can be understood by breaking it into its main meaning, key parts, and an example. "
            "Start with the core idea, then explain why it matters, and finish with one simple case that shows how it works in practice."
        )

    if "how to" in ql:
        return (
            f"To solve '{question.strip()}', follow a simple process: first understand the goal, then identify the key steps, then apply the rule or method to a small example, and finally review the result for accuracy."
        )

    return (
        f"Here is a simple study answer for '{question.strip()}': first identify the main concept, then list the important points, add a short example, and connect it to real-life use. "
        "This helps you understand the topic clearly and remember it for revision."
    )
