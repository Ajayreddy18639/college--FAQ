import re

from src.faq_engine import find_answer_with_source
from chatbot import generate_ai_answer, is_faq_fallback


def normal_conversation(question):
    q = re.sub(r"[^a-z0-9\s]", "", str(question).lower()).strip()

    greetings = [
        "hi", "hello", "hey", "hii", "hiii",
        "good morning", "good afternoon",
        "good evening", "good night"
    ]

    if q in greetings:
        if "morning" in q:
            return (
                "Good morning! ☀️ Welcome to Raghu AI.\n\n"
                "How can I help you today?"
            )
        if "afternoon" in q:
            return "Good afternoon! 😊 How can I assist you?"
        if "evening" in q:
            return "Good evening! 🌙 Welcome to Raghu AI."
        if "night" in q:
            return "Good night! 🌙 Have a great day ahead."

        return (
            "Hello! 👋 Welcome to Raghu AI.\n\n"
            "I'm your Raghu Engineering College assistant. "
            "You can ask me about academics, fees, admissions, "
            "placements and other college information."
        )

    if q in ["how are you", "how are you doing", "how r u"]:
        return (
            "I'm doing great! 😊 Thanks for asking.\n\n"
            "What would you like to know about Raghu Engineering College?"
        )

    if q in ["thank you", "thanks", "thank u", "thx"]:
        return (
            "You're very welcome! 😊\n\n"
            "Feel free to ask me whenever you need help."
        )

    if q in ["who are you", "what are you", "introduce yourself"]:
        return (
            "I'm Raghu AI 🎓, an AI-powered student helpdesk "
            "for Raghu Engineering College.\n\n"
            "I can help with admissions, departments, syllabus, "
            "fees, hostel, transport and placements."
        )

    if q in [
        "what is raghu ai",
        "tell me about yourself",
        "what can you do",
        "what can you help me with"
    ]:
        return (
            "I'm Raghu AI, your digital college companion! 🎓\n\n"
            "I can help you with:\n\n"
            "- Admissions and eligibility\n"
            "- College fees and scholarships\n"
            "- Departments and courses\n"
            "- Semester-wise subjects\n"
            "- Hostel and transport\n"
            "- Placements and academics\n\n"
            "Just type your question!"
        )

    if q in ["bye", "goodbye", "see you", "see you later"]:
        return (
            "Goodbye! 👋 Take care and have a wonderful day.\n\n"
            "I'm here whenever you need assistance."
        )

    if q in ["ok", "okay", "alright", "fine"]:
        return "Alright! 😊 Let me know if you need any help."

    if q in ["nice", "great", "awesome", "cool"]:
        return "Glad you think so! 😊 What else can I help you with?"

    return None


def generate_raghu_answer(question, college_info, conversation_history=None):
    """
    Shared hybrid engine used by both the FastAPI web app and Streamlit UI.
    Returns (answer, source).
    """
    casual_answer = normal_conversation(question)
    if casual_answer:
        return casual_answer, "greeting"

    try:
        answer, source = find_answer_with_source(
            question,
            college_info,
            conversation_history=conversation_history
        )

        # Return Gemini or non-fallback local FAQ answer directly.
        if source == "gemini":
            return str(answer), "gemini"

        if answer and not is_faq_fallback(answer):
            return str(answer), source

        # If local retrieval couldn't find an exact match and Gemini failed
        # earlier only because the section was narrow, try full-document Gemini
        # ONLY when an API key is configured.
        from chatbot import is_ai_configured
        if is_ai_configured():
            ai_answer = generate_ai_answer(
                question=question,
                college_info=college_info,
                conversation_history=conversation_history
            )
            return ai_answer, "gemini"

        return str(answer), source

    except Exception as error:
        print("Answer engine error:", type(error).__name__, error)
        from chatbot import is_ai_configured
        if is_ai_configured():
            return generate_ai_answer(
                question=question,
                college_info=college_info,
                conversation_history=conversation_history
            ), "gemini"

        return (
            "Sorry, I couldn't process that question right now. "
            "Please try again with more specific words.",
            "fallback"
        )
