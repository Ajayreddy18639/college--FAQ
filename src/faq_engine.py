import os
import re
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types

from src.department_engine import (
    identify_department,
    identify_semester,
    extract_department_syllabus
)


# =========================================================
# 1. CONFIGURATION
# =========================================================

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env", override=False)

DEFAULT_MODEL = "gemini-3.5-flash-lite"

_cached_key = None
_cached_client = None


def get_api_key():
    """Read Gemini API key dynamically from environment."""
    return (
        os.getenv("GEMINI_API_KEY")
        or os.getenv("GOOGLE_API_KEY")
        or ""
    ).strip()


def get_model_name():
    """Read Gemini model name from environment or use default."""
    return (os.getenv("GEMINI_MODEL") or DEFAULT_MODEL).strip()


def get_ai_client():
    """Create or reuse the Gemini client for the active API key."""
    global _cached_key, _cached_client

    api_key = get_api_key()
    if not api_key:
        return None

    if _cached_client is None or _cached_key != api_key:
        _cached_client = genai.Client(api_key=api_key)
        _cached_key = api_key

    return _cached_client


# =========================================================
# 2. TEXT NORMALIZATION
# =========================================================

def normalize(text):
    text = str(text).lower()
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return " ".join(text.split())


def contains_keyword(question, keywords):
    q = normalize(question)
    return any(
        re.search(r"\b" + re.escape(normalize(word)) + r"\b", q)
        for word in keywords
    )


# =========================================================
# 3. QUESTION CATEGORY DETECTION
# =========================================================

CATEGORY_KEYWORDS = {
    "ADMISSIONS": [
        "admission", "join", "eligibility", "apply",
        "application", "category a", "category b",
        "management quota", "convener quota",
        "eapcet", "ecet", "pgcet", "documents"
    ],
    "FEES": [
        "fee", "fees", "tuition", "payment",
        "cost", "amount", "price", "installment"
    ],
    "TRANSPORT": [
        "bus", "transport", "route", "pickup",
        "drop", "bus facility", "bus timing",
        "bus fee", "bus fees"
    ],
    "HOSTEL": [
        "hostel", "room", "mess", "accommodation",
        "dormitory", "hostel fee", "hostel facilities"
    ],
    "SCHOLARSHIPS": [
        "scholarship", "jvd", "rtf", "mtf",
        "reimbursement", "fee reimbursement",
        "financial assistance"
    ],
    "DEPARTMENTS": [
        "department", "branch", "branches",
        "courses offered", "available courses"
    ],
    "EXAMINATIONS": [
        "exam", "examination", "timetable",
        "result", "backlog", "attendance",
        "cgpa", "marks", "internal", "external",
        "semester regulations"
    ],
    "PLACEMENTS": [
        "placement", "company", "companies",
        "job", "jobs", "package", "salary",
        "recruitment", "internship", "highest package",
        "average package"
    ],
    "FACULTY": [
        "faculty", "professor", "hod", "teacher",
        "library", "laboratory", "campus", "sports"
    ]
}


def get_category(question):
    q = normalize(question)

    if contains_keyword(q, ["bus", "transport", "route", "pickup"]):
        return "TRANSPORT"

    if contains_keyword(q, ["hostel", "mess", "room", "accommodation"]):
        return "HOSTEL"

    if contains_keyword(q, ["scholarship", "jvd", "rtf", "mtf", "reimbursement"]):
        return "SCHOLARSHIPS"

    if contains_keyword(q, ["fee", "fees", "tuition", "payment", "cost", "installment"]):
        return "FEES"

    for category, keywords in CATEGORY_KEYWORDS.items():
        if contains_keyword(q, keywords):
            return category

    return None


# =========================================================
# 4. COLLEGE DOCUMENT SECTION EXTRACTION
# =========================================================

SECTION_MARKERS = {
    "ADMISSIONS": ("ADMISSIONS", "END OF ADMISSIONS"),
    "FEES": ("FEES AND SCHOLARSHIPS", "END OF FEES AND SCHOLARSHIPS"),
    "SCHOLARSHIPS": ("FEES AND SCHOLARSHIPS", "END OF FEES AND SCHOLARSHIPS"),
    "DEPARTMENTS": ("DEPARTMENTS AND COURSES", "END OF DEPARTMENTS AND COURSES"),
    "EXAMINATIONS": ("EXAMINATIONS AND ACADEMICS", "END OF EXAMINATIONS AND ACADEMICS"),
    "PLACEMENTS": ("PLACEMENTS AND CAREERS", "END OF PLACEMENTS AND CAREERS"),
    "HOSTEL": ("HOSTEL FACILITIES", "END OF HOSTEL FACILITIES"),
    "TRANSPORT": ("TRANSPORT FACILITIES", "END OF TRANSPORT FACILITIES"),
    "FACULTY": ("FACULTY AND CAMPUS FACILITIES", "END OF FACULTY AND CAMPUS FACILITIES")
}


def get_major_section(college_info, category):
    if category not in SECTION_MARKERS:
        return ""

    start_marker, end_marker = SECTION_MARKERS[category]

    start_pattern = (
        r"RAGHU ENGINEERING COLLEGE\s*-\s*"
        + re.escape(start_marker)
    )

    start_match = re.search(start_pattern, college_info, re.IGNORECASE)

    if not start_match:
        start_match = re.search(
            re.escape(start_marker),
            college_info,
            re.IGNORECASE
        )

    if not start_match:
        return ""

    remaining_text = college_info[start_match.start():]
    end_match = re.search(re.escape(end_marker), remaining_text, re.IGNORECASE)

    if not end_match:
        return remaining_text

    return remaining_text[:end_match.end()]


# =========================================================
# 5. RELEVANT CONTEXT RETRIEVAL
# =========================================================

def get_relevant_context(question, college_info):
    q = normalize(question)
    category = get_category(question)
    department = identify_department(question)

    subject_keywords = [
        "subject", "subjects", "syllabus",
        "curriculum", "course structure",
        "semester", "credits", "elective"
    ]

    if department and contains_keyword(q, subject_keywords):
        semester = identify_semester(question)
        syllabus = extract_department_syllabus(department, semester)

        if syllabus and "no matching subjects" not in normalize(syllabus):
            heading = f"{department} — Semester {semester} Subjects" if semester else f"{department} Syllabus"
            return f"DEPARTMENT SYLLABUS INFORMATION\n### {heading}\n\n{syllabus}"

    if category:
        section = get_major_section(college_info, category)
        if section:
            return f"COLLEGE CATEGORY: {category}\n\n{section}"

    return college_info[:100000]


# =========================================================
# 6. FALLBACK ANSWER ENGINE
# =========================================================

STOP_WORDS = {
    "what", "is", "are", "the", "a", "an", "of", "for", "to",
    "in", "on", "me", "my", "can", "i", "tell", "about", "how",
    "do", "does", "please", "show", "give", "and", "or", "with"
}


def fallback_answer(question, context):
    """Basic local retrieval when Gemini is unavailable."""
    if not context:
        return "The required information is not available."

    # Format extracted syllabus directly without truncating subjects.
    if context.startswith("DEPARTMENT SYLLABUS INFORMATION"):
        body = context.replace("DEPARTMENT SYLLABUS INFORMATION", "", 1).strip()
        lines = []
        for raw_line in body.splitlines():
            line = raw_line.strip()
            if not line:
                lines.append("")
            elif line.startswith("###") or line.upper().startswith("SEMESTER "):
                lines.append(f"\n**{line.lstrip('#').strip()}**")
            else:
                lines.append(f"- {line}")
        return "\n".join(lines).strip()

    q_words = set(normalize(question).split()) - STOP_WORDS
    if not q_words:
        q_words = set(normalize(question).split())

    paragraphs = re.split(r"\n\s*\n", context)
    scored = []

    for paragraph in paragraphs:
        cleaned = paragraph.strip()
        if not cleaned or cleaned.startswith("====="):
            continue
        if cleaned.startswith("COLLEGE CATEGORY:") or "END OF " in cleaned:
            continue

        p_words = set(normalize(cleaned).split())
        score = len(q_words.intersection(p_words))
        if score > 0:
            scored.append((score, cleaned))

    scored.sort(key=lambda item: item[0], reverse=True)

    if scored:
        return "\n\n".join(paragraph for _, paragraph in scored[:3])

    return (
        "I couldn't identify the exact answer in the available "
        "college documents. Please try using more specific words."
    )


# =========================================================
# 7. AI SYSTEM INSTRUCTIONS
# =========================================================

SYSTEM_INSTRUCTIONS = """
You are Raghu AI, an intelligent student helpdesk assistant
for Raghu Engineering College, Andhra Pradesh, India.

Your job is to answer student questions accurately using
the supplied college information.

IMPORTANT RULES:

1. Understand questions written in natural language.
2. Answer conversationally, like a helpful AI assistant.
3. Use ONLY the supplied college information for college-specific facts.
4. Never invent fees, dates, admission rules, bus routes,
   subject names, faculty details, placement statistics or policies.
5. If the exact answer is missing, clearly say that the information
   is not available in the provided college records.
6. Do not confuse different departments or semesters.
7. For subject questions, show the correct department and semester.
8. For fee questions, provide only the requested fee information.
9. For bus fee questions, provide only the requested route's fee.
10. For admission questions, distinguish Category A, Category B,
    B.Tech, M.Tech and lateral entry.
11. If the user asks a general question, answer it naturally.
12. If the user asks a greeting, respond politely.
13. If the question is ambiguous, ask one short clarification.
14. Do not provide unrelated information.
15. Do not claim that an unverified fact is officially confirmed.

ANSWER FORMATTING:

- Use clear and simple English.
- Use headings when useful.
- Use bullet points for lists.
- Use tables for comparing multiple items.
- Keep simple answers short.
- Explain complicated questions properly.
- Do not unnecessarily repeat the question.

SOURCE PRIORITY:

The supplied college documents are the source of truth.
If the information is absent, do not guess.
"""


# =========================================================
# 8. GEMINI AI ANSWER GENERATION
# =========================================================

def generate_ai_answer(question, context, conversation_history=None):
    client = get_ai_client()
    if client is None:
        return None

    history_block = ""
    if conversation_history:
        lines = []
        for msg in conversation_history[-8:]:
            role = "Student" if msg.get("role") == "user" else "Raghu AI"
            content = str(msg.get("content", "")).strip()
            if content:
                lines.append(f"{role}: {content}")
        if lines:
            history_block = (
                "\n==================================================\n"
                "RECENT CONVERSATION\n"
                "==================================================\n\n"
                + "\n".join(lines)
                + "\n"
            )

    prompt = f"""
{SYSTEM_INSTRUCTIONS}

==================================================
COLLEGE INFORMATION
==================================================

{context}
{history_block}
==================================================
STUDENT QUESTION
==================================================

{question}

==================================================
YOUR ANSWER
==================================================

Answer the student's question using the supplied information.
Be accurate, relevant and easy to understand.
"""

    try:
        response = client.models.generate_content(
            model=get_model_name(),
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0.2,
                max_output_tokens=1500
            )
        )

        if response and response.text:
            answer = response.text.strip()
            if answer:
                return answer

        return None

    except Exception as error:
        print("Gemini API error:", type(error).__name__, str(error))
        return None


# =========================================================
# 9. MAIN FAQ FUNCTION
# =========================================================

def find_answer_with_source(question, college_info, conversation_history=None):
    """Return (answer, source) where source is 'gemini', 'local_faq', or 'fallback'."""
    question = str(question).strip()
    if not question:
        return "Please enter a question.", "fallback"

    context = get_relevant_context(question, college_info)
    if not context:
        return (
            "I couldn't find the required information in the college documents.",
            "fallback"
        )

    ai_answer = generate_ai_answer(
        question,
        context,
        conversation_history=conversation_history
    )
    if ai_answer:
        return ai_answer, "gemini"

    local_answer = fallback_answer(question, context)
    return local_answer, "local_faq"


def find_answer(question, college_info):
    """Backward-compatible wrapper returning only the answer string."""
    answer, _ = find_answer_with_source(question, college_info)
    return answer
