 
from pathlib import Path

# Main project directory
BASE_DIR = Path(__file__).resolve().parent.parent

# College documents directory
DOCUMENTS_DIR = BASE_DIR / "data" / "college_documents"

# Knowledge base files
COLLEGE_FILE = DOCUMENTS_DIR / "college_info.txt"
DETAILED_FILE = DOCUMENTS_DIR / "college_faq_detailed.txt"
SYLLABUS_FILE = DOCUMENTS_DIR / "r23_subjects.txt"


def read_document(file_path):
    """Read a text document safely."""

    if not file_path.exists():
        print(f"WARNING: File not found: {file_path.name}")
        return ""

    try:
        return file_path.read_text(encoding="utf-8").strip()

    except UnicodeDecodeError:
        print(f"ERROR: Unable to decode {file_path.name}")
        return ""


def load_college_information():
    """Load all college knowledge documents."""

    documents = [
        read_document(COLLEGE_FILE),
        read_document(DETAILED_FILE),
        read_document(SYLLABUS_FILE)
    ]

    # Remove empty documents
    documents = [doc for doc in documents if doc]

    return "\n\n".join(documents)


def get_document_status():
    """Check which knowledge files are available."""

    files = [
        COLLEGE_FILE,
        DETAILED_FILE,
        SYLLABUS_FILE
    ]

    return {
        file.name: file.exists()
        for file in files
    }


if __name__ == "__main__":

    information = load_college_information()

    print("\nCOLLEGE KNOWLEDGE BASE STATUS")
    print("-" * 35)

    for filename, available in get_document_status().items():
        status = "AVAILABLE" if available else "MISSING"
        print(f"{filename}: {status}")

    print("\nTotal characters loaded:", len(information))

 