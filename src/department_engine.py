
import re
from pathlib import Path


# Supported B.Tech departments
DEPARTMENTS = {
    "CSE": [
        "cse",
        "computer science",
        "computer science and engineering"
    ],
    "CSM": [
        "csm",
        "aiml",
        "ai ml",
        "artificial intelligence and machine learning"
    ],
    "CSD": [
        "csd",
        "data science"
    ],
    "CSC": [
        "csc",
        "cyber security",
        "cybersecurity"
    ],
    "CSO": [
        "cso",
        "iot",
        "internet of things"
    ],
    "ECE": [
        "ece",
        "electronics and communication"
    ],
    "EEE": [
        "eee",
        "electrical and electronics"
    ],
    "ME": [
        "me",
        "mechanical",
        "mechanical engineering"
    ],
    "CE": [
        "ce",
        "civil",
        "civil engineering"
    ]
}


def normalize(text):
    """Normalize text for matching."""
    text = text.lower()
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return " ".join(text.split())


def identify_department(question):
    """Identify the department mentioned in a question."""

    q = normalize(question)

    # Check longer names before short abbreviations.
    for department, aliases in DEPARTMENTS.items():

        for alias in sorted(aliases, key=len, reverse=True):

            if re.search(r"\b" + re.escape(alias) + r"\b", q):
                return department

    return None


 
def identify_semester(question):
    """Identify semester number from different question formats."""

    q = normalize(question)

    semester_names = {
        "first": 1,
        "second": 2,
        "third": 3,
        "fourth": 4,
        "fifth": 5,
        "sixth": 6,
        "seventh": 7,
        "eighth": 8
    }

    # Match formats such as 3rd semester, semester 3, third sem
    pattern = (
        r"\b(1st|2nd|3rd|4th|5th|6th|7th|8th|[1-8]|"
        r"first|second|third|fourth|fifth|sixth|seventh|eighth)"
        r"\s*(?:semester|sem)\b|"
        r"\b(?:semester|sem)\s*"
        r"(1st|2nd|3rd|4th|5th|6th|7th|8th|[1-8]|"
        r"first|second|third|fourth|fifth|sixth|seventh|eighth)\b"
    )

    match = re.search(pattern, q)

    if not match:
        return None

    value = match.group(1) or match.group(2)

    ordinal_numbers = {
        "1st": 1,
        "2nd": 2,
        "3rd": 3,
        "4th": 4,
        "5th": 5,
        "6th": 6,
        "7th": 7,
        "8th": 8
    }

    if value in ordinal_numbers:
        return ordinal_numbers[value]

    if value in semester_names:
        return semester_names[value]

    return int(value) if value.isdigit() else None

# Syllabus document location
BASE_DIR = Path(__file__).resolve().parent.parent

SYLLABUS_FILE = (
    BASE_DIR / "data" / "college_documents" / "r23_subjects.txt"
)


def load_syllabus():
    """Load the complete R23 syllabus."""

    if not SYLLABUS_FILE.exists():
        return ""

    return SYLLABUS_FILE.read_text(encoding="utf-8")


 
def extract_department_syllabus(department, semester=None):
    """Extract subjects for a department and optional semester."""

    syllabus = load_syllabus()

    if not syllabus:
        return "Syllabus file is not available."

    department_pattern = (
        r"(?im)^DEPARTMENT:\s*[^\r\n]*\b"
        + re.escape(department)
        + r"\b[^\r\n]*$"
    )

    department_matches = list(
        re.finditer(department_pattern, syllabus)
    )

    if not department_matches:
        return f"No syllabus found for {department}."

    start = department_matches[0].start()

    next_department = re.search(
        r"(?im)^DEPARTMENT:",
        syllabus[department_matches[0].end():]
    )

    if next_department:
        end = department_matches[0].end() + next_department.start()
        section = syllabus[start:end]
    else:
        section = syllabus[start:]

    semester_matches = list(
        re.finditer(r"(?im)^SEMESTER\s+(\d+)\s*$", section)
    )

    results = []

    for index, match in enumerate(semester_matches):

        semester_number = int(match.group(1))

        if semester is not None and semester_number != semester:
            continue

        section_start = match.end()

        section_end = (
            semester_matches[index + 1].start()
            if index + 1 < len(semester_matches)
            else len(section)
        )

        semester_text = section[section_start:section_end]

        subject_matches = list(re.finditer(
            r"(?m)^\s*\d+\.\s+(.+?)\s*$",
            semester_text
        ))

        if subject_matches:
            results.append(f"SEMESTER {semester_number}")

            for subject_match in subject_matches:

                name = subject_match.group(1).strip()

                remaining_text = semester_text[subject_match.end():]
                next_line = remaining_text.splitlines()[0:2]

                code_line = next(
                    (line.strip() for line in next_line
                     if "Code:" in line),
                    None
                )

                if code_line:
                    results.append(f"{name} | {code_line}")
                else:
                    results.append(name)

    if not results:
        return "No matching subjects found in the syllabus document."

    return "\n".join(results)
