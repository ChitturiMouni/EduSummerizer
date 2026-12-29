# =====================================================
# EduSummarizer AI - PART 4
# DOCX, PPTX, TXT File Processing
# =====================================================
import os
import io
import re
import tempfile
from datetime import datetime
from typing import Any, cast

import requests
import fitz
import pytesseract
from flask import (
    Blueprint,
    request,
    jsonify,
    session,
    send_file
)

from werkzeug.utils import secure_filename

from database.models import (
    db,
    Notes
)
from bs4 import BeautifulSoup

# LANGUAGE
from langdetect import detect
from backend.local_ai import clean_text, extract_key_sentences, generate_notes
from backend.translate import SUPPORTED_LANGUAGES as TRANSLATION_LANGUAGES, translate_text as translate_content
from docx import Document
from pptx import Presentation
from PIL import Image

# =====================================================
# LOCAL AI GENERATION
# =====================================================

MODEL = None

# =====================================================
# SUPPORTED FILE TYPES
# =====================================================

ALLOWED_EXTENSIONS = {
    "pdf",
    "docx",
    "pptx",
    "txt",
    "png",
    "jpg",
    "jpeg",
    "bmp",
    "tiff",
    "webp"
}

# SUPPORTED LANGUAGES
# =====================================================

SUPPORTED_LANGUAGES = TRANSLATION_LANGUAGES

# =====================================================
# FILE SIZE LIMIT (100 MB)
# =====================================================

MAX_FILE_SIZE = 100 * 1024 * 1024
MIN_TOPIC_COUNT = 1
MAX_TOPIC_COUNT = 10000

# =====================================================
# HELPER FUNCTIONS
# =====================================================

def allowed_file(filename, extensions=None):
    """Check whether a filename has an allowed extension."""
    if extensions is None:
        extensions = ALLOWED_EXTENSIONS

    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in extensions
    )


def clean_text(text):
    """Remove extra whitespace."""
    if not text:
        return ""

    text = text.replace("\r", " ")
    text = text.replace("\n", " ")
    text = " ".join(text.split())

    return text.strip()


def _normalize_extracted_text(text):
    """Normalize document text without destroying syllabus line structure."""
    normalized_lines = [re.sub(r"[ \t]+", " ", line).strip() for line in str(text or "").splitlines()]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(normalized_lines)).strip()


def detect_language(text):
    """Detect language safely."""
    try:
        return detect(text)
    except Exception:
        return "en"


def translate_text(text, target):
    """Translate text."""
    return text


def check_file_size(file):
    """Check whether the uploaded file is within the size limit."""
    try:
        file.seek(0, os.SEEK_END)
        size = file.tell()
        file.seek(0)
        return size <= MAX_FILE_SIZE
    except Exception:
        return True


UNIT_HEADING_RE = re.compile(r"^\s*unit\s*[:.)\-\u2013\u2014]?\s*([0-9]+|[ivxlcdm]+)\s*[:.)\-\u2013\u2014]?\s*(.*?)\s*$", re.IGNORECASE)
ROMAN_UNIT_HEADING_RE = re.compile(r"^\s*([IVXLCDM]+)\s*[:.)\-\u2013\u2014]\s*(.*?)\s*$")
PART_HEADING_RE = re.compile(r"^\s*(?:part|section|topic|chapter)\s*([0-9]+|[ivxlcdm]+)?\s*[:.)-]\s*(.*?)\s*$", re.IGNORECASE)
NUMBERED_TOPIC_RE = re.compile(r"^\s*([0-9]+)[.)]\s+(.+?)\s*$")
MARKDOWN_HEADING_RE = re.compile(r"^\s{0,3}#{1,6}\s+(.+?)\s*$")


def _unit_number(value):
    if value.isdigit():
        return int(value)
    roman_values = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100, "d": 500, "m": 1000}
    total = 0
    previous = 0
    for character in reversed(value.lower()):
        number = roman_values[character]
        total += -number if number < previous else number
        previous = number
    return total


def _topic_key(name):
    return re.sub(r"[^a-z0-9]+", " ", name.lower()).strip()


def _clean_topic_request(name):
    """Remove common instruction words so a request can match its topic."""
    cleaned = re.sub(
        r"^\s*(?:explain|describe|define|teach me|tell me about|give details about)\s+(?:the\s+)?",
        "",
        str(name or ""),
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(r"^\s*\d+[.)]\s*", "", cleaned)
    return cleaned.strip(" .:?-\t") or str(name or "").strip()


def _topic_points(topic_name, key_points):
    topic_words = set(re.findall(r"[a-z0-9]+", topic_name.lower()))
    ranked = []
    for index, point in enumerate(key_points):
        point_words = set(re.findall(r"[a-z0-9]+", point.lower()))
        score = len(topic_words & point_words)
        ranked.append((score, index, point))
    matches = [point for score, _, point in sorted(ranked, key=lambda item: (-item[0], item[1])) if score > 0]
    return matches or key_points


TOPIC_KNOWLEDGE = {
    "threshold": [
        "Thresholding converts a weighted input into a binary output using a threshold value.",
        "The output is 1 when the input reaches the threshold and 0 otherwise.",
        "It is used in binary classification and logic gates.",
        "Example: an AND gate outputs 1 only when all required inputs are active."
    ],
    "biological neuron": [
        "A biological neuron receives, processes, and transmits information in the nervous system.",
        "Dendrites receive signals, the cell body integrates them, and the axon carries the output.",
        "Synapses transfer information to other neurons.",
        "Artificial neurons model this process using inputs, weights, bias, and an activation function."
    ],
    "computational unit": [
        "A computational unit calculates a weighted sum of inputs and adds a bias.",
        "An activation function transforms the result into the unit output.",
        "Its basic equation is z = sum(w_i x_i) + b and y = f(z).",
        "Example: a unit can combine features to decide whether an image contains an object."
    ],
    "mcculloch": [
        "The McCulloch-Pitts unit is an early binary neuron model based on a threshold.",
        "It sums weighted inputs and produces 1 when the sum reaches the threshold.",
        "It can represent simple logic gates such as AND and OR.",
        "It does not learn weights automatically like a perceptron."
    ],
    "perceptron learning": [
        "The perceptron is a single-layer classifier that predicts using a weighted sum and step activation.",
        "When a prediction is wrong, weights and bias are updated using the learning rate and error.",
        "Training repeats over examples until errors become zero or a limit is reached.",
        "The algorithm converges when the training data is linearly separable."
    ],
    "linear perceptron": [
        "A linear perceptron separates two classes using a linear decision boundary.",
        "It computes y = f(w^T x + b), usually with a step activation.",
        "It is suitable for simple binary classification problems.",
        "It cannot represent XOR because XOR is not linearly separable."
    ],
    "linear separability": [
        "Data is linearly separable when one line or hyperplane can separate its classes.",
        "The decision boundary can be written as w^T x + b = 0.",
        "Perceptron learning is guaranteed to converge only for linearly separable data.",
        "AND is linearly separable, while XOR is not."
    ],
    "empirical risk": [
        "Empirical Risk Minimization minimizes the average loss over the training examples.",
        "The objective is R_emp(f) = (1/n) sum L(f(x_i), y_i).",
        "A model with lower training loss fits the observed examples better.",
        "Regularization is often added to improve performance on unseen data."
    ],
    "regularization": [
        "Regularization reduces overfitting by penalizing overly complex models.",
        "L1 adds the sum of absolute weights, while L2 adds the sum of squared weights.",
        "Dropout and early stopping are also common regularization methods.",
        "The goal is better generalization from training data to test data."
    ],
    "autoencoder": [
        "An autoencoder learns to reconstruct its input through a compressed latent representation.",
        "The encoder maps the input to latent features and the decoder reconstructs the output.",
        "Training minimizes the difference between the original and reconstructed input.",
        "Applications include compression, denoising, and feature extraction."
    ],
    "adagrad": [
        "Adagrad adapts the learning rate separately for each parameter.",
        "Frequently updated parameters receive smaller steps, while rare features receive larger steps.",
        "It is useful for sparse data such as text features.",
        "Its limitation is that the learning rate can become too small over time."
    ],
    "adadelta": [
        "Adadelta improves Adagrad by using a moving window of squared gradients.",
        "It limits the continual decay of the learning rate.",
        "The method adapts updates without requiring a manually fixed global learning rate.",
        "It is useful when gradient scales vary during training."
    ],
    "rmsprop": [
        "RMSProp divides the gradient by a moving average of recent squared gradients.",
        "This keeps updates stable when gradients have different scales.",
        "It often works well for non-stationary objectives and recurrent networks.",
        "The learning rate and smoothing factor control its behavior."
    ],
    "adam": [
        "Adam combines momentum with adaptive learning rates.",
        "It tracks the first moment and second moment of gradients.",
        "Bias correction is applied before updating the parameters.",
        "Adam is popular because it usually converges quickly with little tuning."
    ],
    "nag": [
        "Nesterov Accelerated Gradient evaluates the gradient after looking ahead in the momentum direction.",
        "The look-ahead step can reduce oscillation and improve convergence.",
        "It combines the idea of momentum with a more informed gradient estimate.",
        "It is an optimization method for updating neural-network parameters."
    ],
    "second order": [
        "Second-order optimization uses curvature information in addition to the gradient.",
        "The Hessian matrix contains second derivatives of the loss function.",
        "Newton and quasi-Newton methods are examples.",
        "These methods can converge quickly but require more memory and computation."
    ],
    "gated recurrent": [
        "A Gated Recurrent Unit uses reset and update gates to control information flow.",
        "The update gate decides how much previous state to keep.",
        "The reset gate decides how much previous information to ignore.",
        "GRUs are simpler than LSTMs because they have no separate cell state."
    ],
    "bidirectional lstm": [
        "A bidirectional LSTM reads a sequence from left to right and right to left.",
        "The two hidden representations are combined to use past and future context.",
        "It is useful when the complete sequence is available during prediction.",
        "Applications include language understanding and sequence classification."
    ],
    "bidirectional rnn": [
        "A bidirectional RNN contains a forward recurrent layer and a backward recurrent layer.",
        "Their outputs are combined for each sequence position.",
        "This lets the model use information from both earlier and later elements.",
        "It is used in NLP, speech recognition, and sequence labeling."
    ],
    "convolutional neural": [
        "A convolutional neural network extracts local spatial features using learnable filters.",
        "Convolution layers detect edges and patterns, while pooling reduces spatial size.",
        "Fully connected layers use the learned features for classification.",
        "CNNs are commonly used for images and other spatial data."
    ],
    "lenet": [
        "LeNet is an early CNN designed for handwritten digit recognition.",
        "It uses convolution, pooling, and fully connected layers.",
        "The network learns visual features progressively from pixels to digit classes.",
        "It established a practical pattern for image classification networks."
    ],
    "alexnet": [
        "AlexNet is a deep CNN that achieved major progress in image classification.",
        "It uses convolution layers, ReLU activation, pooling, dropout, and GPU training.",
        "Deeper feature extraction allows it to recognize complex visual patterns.",
        "It influenced later large-scale computer-vision architectures."
    ],
    "boltzmann": [
        "A Restricted Boltzmann Machine is a generative model with visible and hidden layers.",
        "Connections exist between layers, but not between units in the same layer.",
        "It learns hidden representations and can reconstruct observed data.",
        "Applications include feature learning, recommendation, and dimensionality reduction."
    ],
    "mcmc": [
        "Markov Chain Monte Carlo samples from a complex probability distribution.",
        "A Markov chain generates a new state based mainly on the current state.",
        "Repeated samples approximate the target distribution.",
        "MCMC is useful when direct sampling is difficult."
    ],
    "gibbs": [
        "Gibbs sampling updates one variable at a time while keeping the other variables fixed.",
        "Each variable is sampled from its conditional distribution.",
        "Repeated updates produce samples from the joint distribution.",
        "It is used in probabilistic models and RBM training."
    ],
    "deep boltzmann": [
        "A Deep Boltzmann Machine extends an RBM with multiple hidden layers.",
        "Each layer can learn a higher-level representation of the previous layer.",
        "The hierarchy can progress from pixels to edges, shapes, and objects.",
        "DBMs are used for unsupervised feature learning and generative modeling."
    ],
    "variational autoencoder": [
        "A Variational Autoencoder learns a probability distribution in its latent space.",
        "The encoder produces a mean and variance, then a latent vector is sampled.",
        "The decoder generates a reconstruction or new sample from the latent vector.",
        "VAEs are used for generation, representation learning, and anomaly detection."
    ],
    "transformer": [
        "A Transformer processes sequences mainly through attention instead of recurrence.",
        "It uses token embeddings, positional information, self-attention, and feed-forward layers.",
        "Attention allows each token to use relevant information from other tokens.",
        "Transformers are widely used in language, vision, and multimodal models."
    ],
    "self attention": [
        "Self-attention calculates how strongly each token should attend to other tokens.",
        "Queries, keys, and values are combined as softmax(QK^T / sqrt(d_k))V.",
        "The weighted values provide context-aware token representations.",
        "It helps resolve relationships such as which noun a pronoun refers to."
    ],
    "gpt": [
        "GPT is a Generative Pre-trained Transformer that predicts the next token in a sequence.",
        "It is pre-trained on large text collections and then used for text generation tasks.",
        "A prompt is tokenized, processed by Transformer layers, and continued token by token.",
        "Applications include question answering, summarization, translation, and coding."
    ],
    "python": [
        "Python is a high-level, general-purpose programming language known for readable syntax.",
        "A Python program is made from statements that use variables, data types, operators, conditions, and loops.",
        "Functions organize reusable logic, while modules and packages help structure larger programs.",
        "Python is used for web development, automation, data analysis, artificial intelligence, and scientific computing.",
        "Example: print('Hello, world!') displays text on the screen."
    ]
}


def _fallback_topic_points(topic_name):
    return [
        f"Insufficient information in the provided source to explain {topic_name} accurately.",
    ]


def _knowledge_topic_points(topic_name):
    """Find built-in subject knowledge for a syllabus topic heading."""
    def normalize_tokens(value):
        replacements = {
            "thresholding": "threshold",
            "encoders": "encoder",
            "lstms": "lstm",
            "rnns": "rnn",
            "models": "model",
        }
        normalized = _topic_key(value).replace("auto encoders", "autoencoder").replace("auto encoder", "autoencoder")
        return {replacements.get(token, token) for token in normalized.split()}

    topic_tokens = normalize_tokens(topic_name)
    best_match = None
    best_score = -1
    for knowledge_key, points in TOPIC_KNOWLEDGE.items():
        knowledge_tokens = normalize_tokens(knowledge_key)
        if not knowledge_tokens.issubset(topic_tokens):
            continue
        score = len(knowledge_tokens) * 10 + len(_topic_key(knowledge_key))
        if score > best_score:
            best_match = points
            best_score = score
    return list(best_match) if best_match else []


def _source_formulas(source):
    candidates = []
    for line in str(source or "").splitlines():
        if re.search(r"(?:=|\bformula\b|\bequation\b|∑|√|∫|Δ|π|\^2)", line, re.IGNORECASE):
            candidates.append(line.strip())
    return candidates[:4]


def _verified_math_solutions(source):
    solutions = []
    expression_pattern = re.compile(r"(?<![A-Za-z])(-?\d+(?:\.\d+)?)\s*([+\-*/])\s*(-?\d+(?:\.\d+)?)(?![A-Za-z])")
    operations = {"+": lambda left, right: left + right, "-": lambda left, right: left - right, "*": lambda left, right: left * right, "/": lambda left, right: left / right}
    for match in expression_pattern.finditer(str(source or "")):
        left, operator, right = match.groups()
        if operator == "/" and float(right) == 0:
            continue
        result = operations[operator](float(left), float(right))
        display = f"{left} {operator} {right} = {result:g}"
        solutions.append(f"{display} (verified)")
    return solutions[:5]


def _topic_count(value):
    """Normalize the requested number of topics without allowing unbounded work."""
    try:
        return max(MIN_TOPIC_COUNT, min(MAX_TOPIC_COUNT, int(value)))
    except (TypeError, ValueError):
        return 1


def _requested_topic_count(value):
    """Validate an API topic count and keep malformed requests explicit."""
    try:
        count = int(value)
    except (TypeError, ValueError):
        raise ValueError("Topic count must be a whole number from 1 to 10000")
    if not MIN_TOPIC_COUNT <= count <= MAX_TOPIC_COUNT:
        raise ValueError("Topic count must be a whole number from 1 to 10000")
    return count


def _google_image_references(topic_name, limit=2):
    """Return attributed Google image links when Custom Search is configured."""
    api_key = os.getenv("GOOGLE_SEARCH_API_KEY")
    search_engine_id = os.getenv("GOOGLE_SEARCH_ENGINE_ID")
    if not api_key or not search_engine_id:
        return []
    try:
        response = requests.get(
            "https://www.googleapis.com/customsearch/v1",
            params={
                "key": api_key,
                "cx": search_engine_id,
                "q": f"{topic_name} educational diagram",
                "searchType": "image",
                "num": max(1, min(10, limit)),
                "safe": "active",
            },
            timeout=8,
        )
        response.raise_for_status()
        return [
            {"title": item.get("title", topic_name), "url": item["link"]}
            for item in response.json().get("items", [])
            if item.get("link", "").startswith(("https://", "http://"))
        ][:limit]
    except (requests.RequestException, ValueError, KeyError, TypeError):
        return []


def _language_code(value):
    value = str(value or "en").strip().lower()
    if value in SUPPORTED_LANGUAGES:
        return value
    for code, name in SUPPORTED_LANGUAGES.items():
        if value == name.lower():
            return code
    return "en"


def _mermaid_topic_flowchart(key_points):
    labels = [re.sub(r"[^A-Za-z0-9 ]", "", point)[:44].strip() for point in key_points]
    labels = list(dict.fromkeys(label for label in labels if label))
    if len(labels) < 3:
        return ""
    nodes = [f'    N{index}["{label}"]' for index, label in enumerate(labels, 1)]
    edges = [f"    N{index} --> N{index + 1}" for index in range(1, len(labels))]
    return "flowchart TD\n" + "\n".join(nodes + edges)


def _unique_points(points):
    unique = []
    seen = set()
    for point in points:
        normalized = _topic_key(point)
        if normalized and normalized not in seen:
            seen.add(normalized)
            unique.append(point.strip())
    return unique


def _ai_topic_points(topic_name, source, language, marks):
    """Ask the configured provider for a bare-topic explanation when available."""
    try:
        from backend.ai_client import get_client, get_model
        language_name = SUPPORTED_LANGUAGES.get(language, language)
        response = get_client().chat.completions.create(
            model=get_model(),
            messages=[{
                "role": "user",
                "content": (
                    f"Create accurate study notes about {topic_name!r} for a {marks}-mark answer in {language_name}. "
                    "Use the supplied material as the source when it contains facts; for a bare topic, use "
                    "well-established subject knowledge. "
                    "Return 4 to 8 concise factual bullet points, with the definition first and an example only "
                    "when appropriate. Do not invent formulas, calculations, code, diagrams, or units. "
                    f"Supplied material: {source}"
                ),
            }],
            max_tokens=max(300, min(1200, marks * 45)),
        )
        content = (response.choices[0].message.content or "").strip()
        points = []
        for line in content.splitlines():
            point = re.sub(r"^\s*(?:[-*•]|\d+[.)])\s*", "", line).strip()
            point = re.sub(r"[*_`]+", "", point).strip()
            if point and not point.endswith(":") and len(point.split()) >= 4:
                points.append(point)
        return _unique_points([
            point for point in points
            if not re.search(r"(?:no specific facts|cannot generate|insufficient information|no explanatory source)", point, re.IGNORECASE)
        ])
    except Exception:
        return []


def _is_direct_question(text):
    """Identify requests that need an answer rather than topic notes."""
    value = re.sub(r"\s+", " ", str(text or "")).strip()
    if "?" in value:
        return True
    if re.match(r"(?i)^(?:what|why|how|which|calculate|solve|find|prove|derive)\b", value):
        return True
    if re.match(r"(?i)^(?:create|write|generate|implement|develop|build)\b", value):
        return True
    return bool(
        re.match(r"(?i)^explain\s+.+\s+(?:program|algorithm|code|problem|concept|process)\b", value)
    )


def _has_syllabus_structure(text):
    """Keep structured syllabus input on the hierarchy-aware pipeline."""
    return bool(
        re.search(r"^\s*#?\s*unit\s*[:.)\-\u2013\u2014]?\s*(?:[0-9]+|[ivxlcdm]+)", text, re.IGNORECASE | re.MULTILINE)
        or re.search(r"^\s{0,3}#{2,6}\s+", text, re.MULTILINE)
    )


def _ai_direct_answer(question, language, marks):
    """Generate a direct answer without converting the request into a topic."""
    try:
        from backend.ai_client import get_client, get_model

        language_name = SUPPORTED_LANGUAGES.get(language, language)
        response = get_client().chat.completions.create(
            model=get_model(),
            messages=[{
                "role": "system",
                "content": (
                    "Answer the user's request directly and accurately. Do not define or restate the request. "
                    "Classify the request yourself: programming requests need correct code and a concise explanation, "
                    "with sample input/output when useful; mathematics needs formulas and a step-by-step solution; "
                    "theory needs definition, explanation, key points, and an example; algorithms need steps, "
                    "explanation, and pseudocode or code when relevant. Use only information supported by the request "
                    "and established knowledge. Do not invent requirements. Return polished Markdown for a student. "
                    "Always finish the answer, close every code block and brace, and include sample input/output "
                    "when code is requested and it is useful."
                ),
            }, {
                "role": "user",
                "content": f"Answer this request in {language_name} at a {marks}-mark depth:\n\n{question}",
            }],
            max_tokens=max(1000, min(6000, marks * 140)),
        )
        return (response.choices[0].message.content or "").strip()
    except Exception:
        return ""


def _source_code_examples(source):
    examples = []
    for line in str(source or "").splitlines():
        stripped = line.strip()
        if re.search(r"(?:^|\s)(?:def|class|import|from)\s+|\bprint\s*\(|\bfor\s+\w+\s+in\s+", stripped):
            examples.append(stripped)
    return _unique_points(examples)[:4]


def _diagram_is_useful(topic_name, points):
    if len(points) < 3:
        return False
    text = f"{topic_name} {' '.join(points)}".lower()
    return bool(re.search(r"\b(step|steps|process|workflow|pipeline|architecture|algorithm|cycle|input|output|flow|stages?)\b", text))


def _parse_note_units(text):
    lines = []
    for line in text.splitlines():
        markdown_heading = MARKDOWN_HEADING_RE.match(line)
        heading_text = markdown_heading.group(1).strip() if markdown_heading else line
        if UNIT_HEADING_RE.match(heading_text) or ROMAN_UNIT_HEADING_RE.match(heading_text):
            lines.append(heading_text)
        else:
            lines.append(line)
    units = []
    current_unit = None
    current_lines = []

    def flush_unit():
        if current_unit is not None:
            units.append((current_unit, "\n".join(current_lines).strip()))

    for line in lines:
        match = UNIT_HEADING_RE.match(line)
        if not match:
            match = ROMAN_UNIT_HEADING_RE.match(line)
        if match:
            flush_unit()
            current_unit = _unit_number(match.group(1))
            current_lines = []
        elif current_unit is not None:
            current_lines.append(line)

    flush_unit()
    if units:
        merged_units = {}
        unit_order = []
        for unit_number, unit_text in units:
            if unit_number not in merged_units:
                merged_units[unit_number] = []
                unit_order.append(unit_number)
            if unit_text:
                merged_units[unit_number].append(unit_text)
        return [(unit_number, "\n\n".join(merged_units[unit_number])) for unit_number in unit_order]
    return [(None, text)]


def _parse_markdown_topic_structure(unit_text):
    """Parse markdown topics and subtopics without treating headings as facts."""
    if not re.search(r"^\s{0,3}#{2,6}\s+", unit_text, re.MULTILINE):
        return None

    records = []
    topic_name = None
    topic_lines = []
    subtopic_name = None
    subtopic_lines = []
    has_subtopics = False

    def flush_subtopic():
        nonlocal subtopic_name, subtopic_lines
        if subtopic_name is not None:
            records.append((topic_name, subtopic_name, " ".join(subtopic_lines).strip()))
            subtopic_name = None
            subtopic_lines = []

    def flush_topic():
        nonlocal topic_name, topic_lines, has_subtopics
        flush_subtopic()
        if topic_name is not None and not has_subtopics:
            records.append((topic_name, None, " ".join(topic_lines).strip()))
        topic_name = None
        topic_lines = []
        has_subtopics = False

    for line in unit_text.splitlines():
        heading = re.match(r"^\s{0,3}(#{2,6})\s+(.+?)\s*$", line)
        if not heading:
            if subtopic_name is not None:
                subtopic_lines.append(line.strip())
            elif topic_name is not None:
                topic_lines.append(line.strip())
            continue

        level = len(heading.group(1))
        title = heading.group(2).strip()
        if level == 2:
            flush_topic()
            topic_name = _clean_topic_request(title)
        elif topic_name is not None:
            flush_subtopic()
            has_subtopics = True
            subtopic_name = _clean_topic_request(title)

    flush_topic()
    return records


def _parse_unit_topics(unit_text):
    structured_topics = _parse_markdown_topic_structure(unit_text)
    if structured_topics is not None:
        return [
            (f"{topic_name} - {subtopic_name}" if subtopic_name else topic_name, source)
            for topic_name, subtopic_name, source in structured_topics
        ]

    normalized_lines = []
    for line in unit_text.splitlines():
        markdown_heading = MARKDOWN_HEADING_RE.match(line)
        normalized_lines.append(markdown_heading.group(1).strip() if markdown_heading else line)

    list_records = []
    current_name = None
    current_source = []

    def flush_list_topic():
        if current_name is not None:
            list_records.append((_clean_topic_request(current_name), " ".join(current_source).strip()))

    for line in normalized_lines:
        stripped = line.strip()
        numbered_heading = NUMBERED_TOPIC_RE.match(stripped)
        part_heading = PART_HEADING_RE.match(stripped)
        if numbered_heading:
            flush_list_topic()
            current_name = numbered_heading.group(2).strip()
            if not current_name:
                continue
            current_source = []
        elif part_heading:
            flush_list_topic()
            current_name = part_heading.group(2).strip()
            part_number = part_heading.group(1)
            if not current_name and part_number:
                current_name = f"Part {part_number}"
            current_source = []
        elif current_name is not None and stripped:
            current_source.append(stripped.strip(" -*\t"))
    flush_list_topic()
    if list_records:
        return list_records

    blocks = [block.strip() for block in re.split(r"\n\s*\n+", "\n".join(normalized_lines)) if block.strip()]
    topics = []
    for block in blocks or [unit_text.strip()]:
        lines = [line.strip(" -*\t") for line in block.splitlines() if line.strip()]
        if not lines:
            continue
        if len(lines) > 1:
            topic_heading = MARKDOWN_HEADING_RE.match(block.splitlines()[0])
            if topic_heading:
                lines[0] = topic_heading.group(1).strip()
        heading = PART_HEADING_RE.match(lines[0])
        if heading:
            name = heading.group(2).strip()
            source_lines = lines[1:]
            if heading.group(1) and not name:
                name = f"Part {heading.group(1)}"
        elif (numbered_heading := NUMBERED_TOPIC_RE.match(lines[0])):
            name = numbered_heading.group(2).strip()
            source_lines = lines[1:]
        elif len(lines) > 1 and len(lines[0]) <= 140 and (lines[0].istitle() or lines[0].isupper()):
            name = lines[0]
            source_lines = lines[1:]
        else:
            name = " ".join(lines[0].split()[:10])
            is_short_request = len(lines) == 1 and (
                len(lines[0].split()) <= 5
                or re.match(r"(?i)^(?:explain|describe|define|teach me|tell me about|give details about)\b", lines[0].strip())
            )
            source_lines = [] if is_short_request else lines
        source = " ".join(source_lines).strip()
        name = _clean_topic_request(name)
        if not source:
            source = ""
        heading_parts = re.split(r"(?<=[.!?])\s+(?=[A-Z])", name)
        topic_names = []
        for heading_part in heading_parts:
            topic_names.extend(part.strip(" .:-()") for part in re.split(r"[,;]", heading_part) if part.strip(" .:-()"))
        if len(topic_names) >= 2 and all(len(part) <= 100 for part in topic_names):
            topics.extend((topic_name, source) for topic_name in topic_names)
        else:
            topics.append((name or "Untitled topic", source))
    return topics


def generate_ai_notes(text, language="en", marks=5, topic_count=None, include_images=False):
    """Generate source-grounded notes grouped only when units are supplied."""
    text = str(text or "").replace("\r\n", "\n").strip()

    try:
        marks = max(1, min(50, int(marks)))
    except (TypeError, ValueError):
        marks = 5

    if topic_count is not None:
        topic_count = _topic_count(topic_count)

    if not text:
        raise ValueError("No text available.")

    if _is_direct_question(text) and not _has_syllabus_structure(text):
        direct_answer = _ai_direct_answer(text, _language_code(language), marks)
        if direct_answer:
            return "\n".join([
                f"Answer ({marks} {'mark' if marks == 1 else 'marks'}):",
                direct_answer,
            ])
        return "Insufficient information in the provided source to answer this request accurately."

    sections = []
    unit_titles = {}
    for line in text.splitlines():
        heading_text = line.strip().lstrip("#").strip()
        match = UNIT_HEADING_RE.match(heading_text) or ROMAN_UNIT_HEADING_RE.match(heading_text)
        if match:
            unit_titles[_unit_number(match.group(1))] = match.group(2).strip()

    for unit_number, unit_text in _parse_note_units(text):
        if unit_number is not None:
            unit_title = unit_titles.get(unit_number, "")
            sections.append(f"# Unit {unit_number}{': ' + unit_title if unit_title else ''}")
        structured_topics = _parse_markdown_topic_structure(unit_text)
        topic_records = structured_topics or [
            (topic_name, None, source)
            for topic_name, source in _parse_unit_topics(unit_text)
        ]
        if topic_count is not None:
            topic_records = topic_records[:topic_count]
        for parent_topic, subtopic_name, source in topic_records:
            topic_name = f"{parent_topic} - {subtopic_name}" if subtopic_name else parent_topic
            sections.append(f"## {parent_topic}")
            if subtopic_name:
                sections.append(f"### {subtopic_name}")

            source = clean_text(source)
            source_points = _unique_points(extract_key_sentences(source, limit=min(20, max(4, marks // 2))))
            if len(source_points) == 1:
                source_points = _unique_points(source_points[0].split(","))
            is_bare_topic = not source and unit_number is None
            topic_points = source_points
            if is_bare_topic:
                topic_points = _ai_topic_points(topic_name, topic_name, language, marks)
            topic_points = _unique_points(topic_points)
            if not topic_points:
                topic_points = _fallback_topic_points(topic_name)

            answer_point = topic_points[0]
            explanation_points = topic_points[1:min(len(topic_points), 3 if marks <= 5 else max(4, marks // 3 + 1))]
            used_points = { _topic_key(answer_point), *(_topic_key(point) for point in explanation_points) }
            key_points = [point for point in topic_points if _topic_key(point) not in used_points]
            if marks <= 2:
                key_points = key_points[:1]
            elif marks <= 5:
                key_points = key_points[:2]
            else:
                key_points = key_points[:max(3, marks // 3)]

            examples = [point for point in topic_points if point.lower().startswith("example:")]
            code_examples = _source_code_examples(source)
            formulas = _source_formulas(source)
            solutions = _verified_math_solutions(source)

            sections.extend([f"Answer ({marks} {'mark' if marks == 1 else 'marks'}):", "Definition:", f"- {topic_name}: {answer_point}", ""])
            if explanation_points:
                sections.extend(["Explanation:", *[f"- {point}" for point in explanation_points], ""])
            if key_points:
                sections.extend(["Key points:", *[f"- {point}" for point in key_points], ""])
            if formulas:
                sections.extend(["Formula / rule:", *[f"- {formula}" for formula in formulas], ""])
            if solutions:
                sections.extend(["Verified solved problem:", *[f"- {solution}" for solution in solutions], ""])
            if code_examples:
                sections.extend(["Code example:", "```python", *code_examples, "```", ""])
            if examples:
                sections.extend(["Examples:", *[f"- {example}" for example in examples[:max(1, marks // 5)]], ""])

            if include_images:
                image_references = _google_image_references(topic_name)
                if image_references:
                    sections.extend([
                        "Related images:",
                        *[f"- [{image['title']}]({image['url']}) (Google image result)" for image in image_references],
                        "",
                    ])

            if marks >= 5:
                sections.extend(["Exam points:", f"- Define {topic_name} and state its purpose."])
                if explanation_points:
                    sections.append("- Explain the main ideas in a logical order.")
                if examples or code_examples or formulas:
                    sections.append("- Support the answer with the relevant example, code, or calculation.")
                sections.append("")

            if source and _diagram_is_useful(topic_name, topic_points):
                diagram = _mermaid_topic_flowchart(topic_points[:min(4, max(3, marks // 3))])
                if diagram:
                    sections.extend(["Diagram / flowchart:", "```mermaid", diagram, "```", ""])

    return "\n".join(sections)

def save_notes(user_id, title, original_text, notes, language, topic=None, prompt=None):
    """Save notes to the database."""
    record = Notes()
    record.user_id = user_id
    record.title = title
    record.topic = topic or ""
    record.prompt = prompt or ""
    record.original_text = original_text
    record.generated_notes = notes
    record.notes_content = notes
    record.language = language
    db.session.add(record)
    db.session.commit()

    return record


notes_generator = Blueprint(
    "notes_generator",
    __name__
)
@notes_generator.route("/api/notes/docx", methods=["POST"])
def generate_docx_notes():
    """Generate notes from DOCX file"""
    if "user_id" not in session:
        return jsonify({
            "success": False,
            "message": "Login required"
        }), 401

    if "file" not in request.files:
        return jsonify({
            "success": False,
            "message": "No DOCX file uploaded"
        }), 400

    file = request.files["file"]

    if file.filename == "":
        return jsonify({
            "success": False,
            "message": "Please select a DOCX file"
        }), 400

    if not allowed_file(file.filename, {"docx"}):
        return jsonify({
            "success": False,
            "message": "Only DOCX files allowed"
        }), 400

    if not check_file_size(file):
        return jsonify({
            "success": False,
            "message": f"File size exceeds {MAX_FILE_SIZE // (1024*1024)}MB limit"
        }), 400

    filename = secure_filename(file.filename or "")
    temp = tempfile.NamedTemporaryFile(delete=False, suffix=".docx")

    try:
        file.save(temp.name)
        
        doc = Document(temp.name)
        extracted = ""
        
        # Extract text from paragraphs
        for paragraph in doc.paragraphs:
            if paragraph.text.strip():
                extracted += paragraph.text + "\n"
        
        # Extract text from tables
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    if cell.text.strip():
                        extracted += cell.text + " "
                extracted += "\n"
        
        extracted = _normalize_extracted_text(extracted)

        if not extracted:
            return jsonify({
                "success": False,
                "message": "Could not extract text from DOCX"
            }), 400

        notes = generate_ai_notes(extracted)

        record = save_notes(
            session["user_id"],
            filename,
            extracted,
            notes,
            detect_language(extracted)
        )

        return jsonify({
            "success": True,
            "notes_id": record.id,
            "notes": record.generated_notes,
            "characters": len(extracted)
        })

    except Exception as e:
        db.session.rollback()
        return jsonify({
            "success": False,
            "message": str(e)
        }), 500

    finally:
        if os.path.exists(temp.name):
            os.remove(temp.name)


@notes_generator.route("/api/notes/pptx", methods=["POST"])
def generate_pptx_notes():
    """Generate notes from PPTX file"""
    if "user_id" not in session:
        return jsonify({
            "success": False,
            "message": "Login required"
        }), 401

    if "file" not in request.files:
        return jsonify({
            "success": False,
            "message": "No PPTX file uploaded"
        }), 400

    file = request.files["file"]

    if file.filename == "":
        return jsonify({
            "success": False,
            "message": "Please select a PPTX file"
        }), 400

    if not allowed_file(file.filename, {"pptx"}):
        return jsonify({
            "success": False,
            "message": "Only PPTX files allowed"
        }), 400

    if not check_file_size(file):
        return jsonify({
            "success": False,
            "message": f"File size exceeds {MAX_FILE_SIZE // (1024*1024)}MB limit"
        }), 400

    filename = secure_filename(file.filename or "")
    temp = tempfile.NamedTemporaryFile(delete=False, suffix=".pptx")

    try:
        file.save(temp.name)
        
        prs = Presentation(temp.name)
        extracted = ""
        
        for slide_num, slide in enumerate(prs.slides, 1):
            extracted += f"\n--- Slide {slide_num} ---\n"
            
            # Extract text from shapes
            for shape in slide.shapes:
                shape_text = getattr(shape, "text", "")
                if shape_text.strip():
                    extracted += shape_text + "\n"
                
                # Extract text from tables in slides
                table = getattr(shape, "table", None) if getattr(shape, "has_table", False) else None
                if table:
                    for row in table.rows:
                        for cell in row.cells:
                            if cell.text.strip():
                                extracted += cell.text + " "
                        extracted += "\n"
        
        extracted = _normalize_extracted_text(extracted)

        if not extracted:
            return jsonify({
                "success": False,
                "message": "Could not extract text from PPTX"
            }), 400

        notes = generate_ai_notes(extracted)

        record = save_notes(
            session["user_id"],
            filename,
            extracted,
            notes,
            detect_language(extracted)
        )

        return jsonify({
            "success": True,
            "notes_id": record.id,
            "notes": record.generated_notes,
            "slides": len(prs.slides),
            "characters": len(extracted)
        })

    except Exception as e:
        db.session.rollback()
        return jsonify({
            "success": False,
            "message": str(e)
        }), 500

    finally:
        if os.path.exists(temp.name):
            os.remove(temp.name)


@notes_generator.route("/api/notes/txt", methods=["POST"])
def generate_txt_notes():
    """Generate notes from TXT file"""
    if "user_id" not in session:
        return jsonify({
            "success": False,
            "message": "Login required"
        }), 401

    if "file" not in request.files:
        return jsonify({
            "success": False,
            "message": "No TXT file uploaded"
        }), 400

    file = request.files["file"]

    if file.filename == "":
        return jsonify({
            "success": False,
            "message": "Please select a TXT file"
        }), 400

    if not allowed_file(file.filename, {"txt"}):
        return jsonify({
            "success": False,
            "message": "Only TXT files allowed"
        }), 400

    if not check_file_size(file):
        return jsonify({
            "success": False,
            "message": f"File size exceeds {MAX_FILE_SIZE // (1024*1024)}MB limit"
        }), 400

    filename = secure_filename(file.filename or "")

    try:
        # Try different encodings
        encodings = ['utf-8', 'latin-1', 'cp1252', 'iso-8859-1']
        extracted = None
        
        for encoding in encodings:
            try:
                file.seek(0)
                extracted = file.read().decode(encoding)
                break
            except UnicodeDecodeError:
                continue
        
        if extracted is None:
            return jsonify({
                "success": False,
                "message": "Could not decode text file"
            }), 400

        extracted = _normalize_extracted_text(extracted)

        if not extracted:
            return jsonify({
                "success": False,
                "message": "File is empty"
            }), 400

        notes = generate_ai_notes(extracted)

        record = save_notes(
            session["user_id"],
            filename,
            extracted,
            notes,
            detect_language(extracted)
        )

        return jsonify({
            "success": True,
            "notes_id": record.id,
            "notes": record.generated_notes,
            "characters": len(extracted)
        })

    except Exception as e:
        db.session.rollback()
        return jsonify({
            "success": False,
            "message": str(e)
        }), 500


@notes_generator.route("/api/notes/text", methods=["POST"])
def generate_text_notes():
    """Generate notes from plain text input."""
    if "user_id" not in session:
        return jsonify({
            "success": False,
            "message": "Login required"
        }), 401

    data = request.get_json(silent=True)

    if not data:
        return jsonify({
            "success": False,
            "message": "Invalid request"
        }), 400

    text = data.get("text", "").strip()
    title = data.get("title", "Untitled Notes").strip()
    prompt = data.get("prompt", "").strip()
    topic = data.get("topic", "").strip()
    language = data.get("language", "en").strip()
    marks = data.get("marks", 5)
    topic_count = data.get("topic_count")
    include_images = bool(data.get("include_images", False))

    if text == "":
        return jsonify({
            "success": False,
            "message": "Text cannot be empty"
        }), 400

    if language in SUPPORTED_LANGUAGES:
        language_label = SUPPORTED_LANGUAGES[language]
    else:
        language_label = language

    try:
        topic_count = _requested_topic_count(topic_count) if topic_count is not None else None
        language_code = _language_code(language)
        notes = generate_ai_notes(
            text,
            language=language_code,
            marks=marks,
            topic_count=topic_count,
            include_images=include_images,
        )
        if language_code != "en":
            notes = translate_content(notes, language_code, source="en")

        record = save_notes(
            session["user_id"],
            title or "Untitled Notes",
            text,
            notes,
            SUPPORTED_LANGUAGES.get(language_code, language_code)
        )

        if prompt:
            record.prompt = prompt
        if topic:
            record.topic = topic

        db.session.commit()

        return jsonify({
            "success": True,
            "notes_id": record.id,
            "title": record.title,
            "notes": record.generated_notes,
            "generated_notes": record.generated_notes,
            "language": record.language,
            "characters": len(text)
        })

    except Exception as e:
        db.session.rollback()
        return jsonify({
            "success": False,
            "message": str(e)
        }), 500


@notes_generator.route("/api/notes/file", methods=["POST"])
def generate_file_notes():
    """Generate notes from a supported document or image upload."""
    if "user_id" not in session:
        return jsonify({"success": False, "message": "Login required"}), 401

    uploaded_files = [uploaded_file for uploaded_file in request.files.getlist("file") if uploaded_file.filename]
    if not uploaded_files:
        return jsonify({"success": False, "message": "Please choose a file"}), 400
    marks = request.form.get("marks", 5)
    marks = int(marks) if str(marks).isdigit() else 5
    raw_topic_count = request.form.get("topic_count")
    try:
        topic_count = _requested_topic_count(raw_topic_count) if raw_topic_count is not None else None
    except ValueError as error:
        return jsonify({"success": False, "message": str(error)}), 400
    include_images = request.form.get("include_images", "false").lower() in {"1", "true", "yes", "on"}
    language_code = _language_code(request.form.get("language", "en"))
    extracted_parts = []
    filenames = []

    try:
        for uploaded_file in uploaded_files:
            if not allowed_file(uploaded_file.filename):
                return jsonify({"success": False, "message": f"Unsupported file type: {uploaded_file.filename}"}), 400
            if not check_file_size(uploaded_file):
                return jsonify({"success": False, "message": f"File size exceeds 100MB: {uploaded_file.filename}"}), 400

            original_filename = uploaded_file.filename or "uploaded-file"
            extension = original_filename.rsplit(".", 1)[1].lower()
            filename = secure_filename(original_filename)
            filenames.append(filename)
            temporary_file = tempfile.NamedTemporaryFile(delete=False, suffix=f".{extension}")
            try:
                uploaded_file.save(temporary_file.name)
                if extension == "pdf":
                    document = fitz.open(temporary_file.name)
                    extracted = "\n".join(cast(Any, page).get_text() for page in document)
                    document.close()
                elif extension == "docx":
                    document = Document(temporary_file.name)
                    extracted = "\n".join(paragraph.text for paragraph in document.paragraphs)
                    extracted += "\n" + "\n".join(cell.text for table in document.tables for row in table.rows for cell in row.cells)
                elif extension == "pptx":
                    presentation = Presentation(temporary_file.name)
                    extracted = "\n".join(
                        cast(Any, shape).text
                        for slide in presentation.slides
                        for shape in slide.shapes
                        if getattr(shape, "text", "").strip()
                    )
                elif extension == "txt":
                    with open(temporary_file.name, "r", encoding="utf-8", errors="replace") as source_file:
                        extracted = source_file.read()
                else:
                    extracted = pytesseract.image_to_string(Image.open(temporary_file.name))
                extracted = re.sub(r"[ \t]+", " ", extracted)
                extracted = re.sub(r"\n{3,}", "\n\n", extracted).strip()
                if extracted:
                    extracted_parts.append(f"\n--- Source: {filename} ---\n{extracted}")
            finally:
                temporary_file.close()
                if os.path.exists(temporary_file.name):
                    os.remove(temporary_file.name)

        extracted = "\n".join(extracted_parts).strip()
        if not extracted:
            return jsonify({"success": False, "message": "Could not extract readable text from this file"}), 400

        title = os.path.splitext(filenames[0])[0] if len(filenames) == 1 else "Combined Uploaded Notes"
        notes = generate_ai_notes(
            extracted,
            language=language_code,
            marks=marks,
            topic_count=topic_count,
            include_images=include_images,
        )
        if language_code != "en":
            notes = translate_content(notes, language_code, source="en")
        record = save_notes(session["user_id"], title, extracted, notes, SUPPORTED_LANGUAGES.get(language_code, language_code))
        return jsonify({
            "success": True,
            "notes_id": record.id,
            "title": record.title,
            "notes": record.generated_notes,
            "characters": len(extracted),
            "filename": filenames[0] if len(filenames) == 1 else filenames,
            "files": filenames,
            "language": SUPPORTED_LANGUAGES.get(language_code, language_code)
        })
    except Exception as error:
        db.session.rollback()
        return jsonify({"success": False, "message": str(error)}), 500


# =====================================================
# PART 5 - Website Scraping
# =====================================================

@notes_generator.route("/api/notes/website", methods=["POST"])
def generate_website_notes():
    """Generate notes from website URL"""
    if "user_id" not in session:
        return jsonify({
            "success": False,
            "message": "Login required"
        }), 401

    data = request.get_json()

    if not data:
        return jsonify({
            "success": False,
            "message": "Invalid request"
        }), 400

    url = data.get("url", "").strip()

    if not url:
        return jsonify({
            "success": False,
            "message": "URL is required"
        }), 400

    # Basic URL validation
    if not url.startswith(("http://", "https://")):
        url = "https://" + url

    try:
        # Fetch website content
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        }
        
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()
        
        # Parse HTML
        soup = BeautifulSoup(response.text, 'html.parser')
        
        # Remove script and style elements
        for script in soup(["script", "style", "nav", "footer", "header"]):
            script.decompose()
        
        # Extract text
        extracted = soup.get_text(separator="\n", strip=True)
        extracted = clean_text(extracted)

        if not extracted or len(extracted) < 100:
            return jsonify({
                "success": False,
                "message": "Could not extract meaningful content from website"
            }), 400

        # Limit text length for API
        if len(extracted) > 10000:
            extracted = extracted[:10000]

        notes = generate_ai_notes(extracted)

        # Get page title
        title = soup.title.string if soup.title else url
        title = clean_text(title)[:200]

        record = save_notes(
            session["user_id"],
            title,
            extracted,
            notes,
            detect_language(extracted)
        )

        return jsonify({
            "success": True,
            "notes_id": record.id,
            "notes": record.generated_notes,
            "title": title,
            "characters": len(extracted)
        })

    except requests.RequestException as e:
        return jsonify({
            "success": False,
            "message": f"Could not fetch website: {str(e)}"
        }), 400
    except Exception as e:
        db.session.rollback()
        return jsonify({
            "success": False,
            "message": str(e)
        }), 500


# =====================================================
# PART 6 - Translation & Language Support
# =====================================================

@notes_generator.route("/api/notes/translate/<int:notes_id>", methods=["POST"])
def translate_notes(notes_id):
    """Translate notes to another language"""
    if "user_id" not in session:
        return jsonify({
            "success": False,
            "message": "Login required"
        }), 401

    note = Notes.query.filter_by(
        id=notes_id,
        user_id=session["user_id"]
    ).first_or_404()

    data = request.get_json()
    target_lang = data.get("language", "en")

    if target_lang not in SUPPORTED_LANGUAGES:
        return jsonify({
            "success": False,
            "message": "Unsupported language"
        }), 400

    try:
        translated = translate_text(
            note.generated_notes,
            target_lang
        )

        return jsonify({
            "success": True,
            "translated_notes": translated,
            "target_language": SUPPORTED_LANGUAGES[target_lang]
        })

    except Exception as e:
        return jsonify({
            "success": False,
            "message": str(e)
        }), 500


@notes_generator.route("/api/languages", methods=["GET"])
def get_supported_languages():
    """Get list of supported languages"""
    return jsonify({
        "success": True,
        "languages": [
            {"code": code, "name": name}
            for code, name in SUPPORTED_LANGUAGES.items()
        ]
    })


# =====================================================
# PART 7 - Export Functions (DOCX, TXT)
# =====================================================

@notes_generator.route("/api/notes/export/docx/<int:notes_id>", methods=["GET"])
def export_notes_docx(notes_id):
    """Export notes as DOCX"""
    if "user_id" not in session:
        return jsonify({
            "success": False,
            "message": "Login required"
        }), 401

    note = Notes.query.filter_by(
        id=notes_id,
        user_id=session["user_id"]
    ).first_or_404()

    docx_buffer = io.BytesIO()
    
    doc = Document()
    
    # Add title
    doc.add_heading(note.title, 0)
    
    # Add creation date
    doc.add_paragraph(
        f"Created: {note.created_at.strftime('%d-%m-%Y %H:%M')}"
    )
    
    # Add notes content
    for line in note.generated_notes.split('\n'):
        if line.strip():
            doc.add_paragraph(line)
    
    doc.save(docx_buffer)
    docx_buffer.seek(0)

    return send_file(
        docx_buffer,
        as_attachment=True,
        download_name=f"{note.title}.docx",
        mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )


@notes_generator.route("/api/notes/export/txt/<int:notes_id>", methods=["GET"])
def export_notes_txt(notes_id):
    """Export notes as TXT"""
    if "user_id" not in session:
        return jsonify({
            "success": False,
            "message": "Login required"
        }), 401

    note = Notes.query.filter_by(
        id=notes_id,
        user_id=session["user_id"]
    ).first_or_404()

    txt_content = f"{note.title}\n"
    txt_content += f"Created: {note.created_at.strftime('%d-%m-%Y %H:%M')}\n"
    txt_content += "=" * 50 + "\n\n"
    txt_content += note.generated_notes

    txt_buffer = io.BytesIO(txt_content.encode('utf-8'))
    txt_buffer.seek(0)

    return send_file(
        txt_buffer,
        as_attachment=True,
        download_name=f"{note.title}.txt",
        mimetype="text/plain"
    )


# =====================================================
# PART 8 - Statistics & Dashboard
# =====================================================

@notes_generator.route("/api/notes/stats", methods=["GET"])
def get_statistics():
    """Get user statistics"""
    if "user_id" not in session:
        return jsonify({
            "success": False,
            "message": "Login required"
        }), 401

    user_id = session["user_id"]
    
    total_notes = Notes.query.filter_by(user_id=user_id).count()
    
    # Notes by language
    language_stats = db.session.query(
        Notes.language,
        db.func.count(Notes.id)
    ).filter_by(
        user_id=user_id
    ).group_by(
        Notes.language
    ).all()
    
    # Recent activity (last 7 days)
    from datetime import timedelta
    week_ago = datetime.utcnow() - timedelta(days=7)
    recent_notes = Notes.query.filter(
        Notes.user_id == user_id,
        Notes.created_at >= week_ago
    ).count()
    
    # Total characters processed
    total_chars = db.session.query(
        db.func.sum(db.func.length(Notes.original_text))
    ).filter_by(user_id=user_id).scalar() or 0

    return jsonify({
        "success": True,
        "statistics": {
            "total_notes": total_notes,
            "recent_notes": recent_notes,
            "total_characters": total_chars,
            "languages": [
                {
                    "language": SUPPORTED_LANGUAGES.get(lang, lang),
                    "count": count
                }
                for lang, count in language_stats
            ]
        }
    })


@notes_generator.route("/api/notes/recent", methods=["GET"])
def get_recent_notes():
    """Get recent notes (last 10)"""
    if "user_id" not in session:
        return jsonify({
            "success": False,
            "message": "Login required"
        }), 401

    limit = request.args.get("limit", 10, type=int)
    limit = min(limit, 50)  # Max 50

    notes = Notes.query.filter_by(
        user_id=session["user_id"]
    ).order_by(
        Notes.created_at.desc()
    ).limit(limit).all()

    return jsonify({
        "success": True,
        "notes": [
            {
                "id": n.id,
                "title": n.title,
                "language": SUPPORTED_LANGUAGES.get(n.language, n.language),
                "preview": n.generated_notes[:150] + "..." if len(n.generated_notes) > 150 else n.generated_notes,
                "created_at": n.created_at.strftime("%d-%m-%Y %H:%M")
            }
            for n in notes
        ]
    })


# =====================================================
# PART 9 - Health Check & Model Info
# =====================================================

@notes_generator.route("/api/health", methods=["GET"])
def health_check():
    """Health check endpoint"""
    try:
        # Check database connection
        db.session.execute(db.text("SELECT 1"))
        db_status = "healthy"
    except Exception:
        db_status = "unhealthy"
    
    return jsonify({
        "success": True,
        "status": "running",
        "database": db_status,
        "model": MODEL,
        "timestamp": datetime.utcnow().isoformat()
    })


@notes_generator.route("/api/model/info", methods=["GET"])
def model_info():
    """Get AI model information"""
    return jsonify({
        "success": True,
        "model": MODEL,
        "supported_formats": list(ALLOWED_EXTENSIONS),
        "max_file_size_mb": MAX_FILE_SIZE // (1024 * 1024),
        "supported_languages": len(SUPPORTED_LANGUAGES),
        "features": [
            "Text to Notes",
            "PDF Processing",
            "Image OCR",
            "YouTube Transcripts",
            "Website Scraping",
            "DOCX Processing",
            "PPTX Processing",
            "Multi-language Support",
            "Translation",
            "Export (PDF, DOCX, TXT)"
        ]
    })


# =====================================================
# PART 10 - Batch Operations
# =====================================================

@notes_generator.route("/api/notes/batch/delete", methods=["POST"])
def batch_delete_notes():
    """Delete multiple notes at once"""
    if "user_id" not in session:
        return jsonify({
            "success": False,
            "message": "Login required"
        }), 401

    data = request.get_json()
    note_ids = data.get("note_ids", [])

    if not note_ids or not isinstance(note_ids, list):
        return jsonify({
            "success": False,
            "message": "Invalid note IDs"
        }), 400

    try:
        deleted = Notes.query.filter(
            Notes.id.in_(note_ids),
            Notes.user_id == session["user_id"]
        ).delete(synchronize_session=False)

        db.session.commit()

        return jsonify({
            "success": True,
            "deleted_count": deleted,
            "message": f"{deleted} notes deleted successfully"
        })

    except Exception as e:
        db.session.rollback()
        return jsonify({
            "success": False,
            "message": str(e)
        }), 500


@notes_generator.route("/api/notes/update/<int:notes_id>", methods=["PUT"])
def update_notes(notes_id):
    """Update notes title or content"""
    if "user_id" not in session:
        return jsonify({
            "success": False,
            "message": "Login required"
        }), 401

    note = Notes.query.filter_by(
        id=notes_id,
        user_id=session["user_id"]
    ).first_or_404()

    data = request.get_json()
    
    if "title" in data:
        note.title = data["title"].strip()[:200]
    
    if "notes" in data:
        note.generated_notes = data["notes"]

    try:
        db.session.commit()
        
        return jsonify({
            "success": True,
            "message": "Notes updated successfully",
            "notes": {
                "id": note.id,
                "title": note.title,
                "notes": note.generated_notes
            }
        })

    except Exception as e:
        db.session.rollback()
        return jsonify({
            "success": False,
            "message": str(e)
        }), 500


# =====================================================
# END OF COMPLETE FILE
# =====================================================