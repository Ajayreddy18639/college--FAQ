import streamlit as st
import streamlit.components.v1 as components
import sqlite3
import json
import uuid
import re
import html

from pathlib import Path
from datetime import datetime, date, timedelta

from src.college_data import load_college_information
from src.conversation import generate_raghu_answer


# =========================================================
# 1. PAGE CONFIGURATION
# =========================================================

st.set_page_config(
    page_title="Raghu AI | Student Helpdesk",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded"
)


# =========================================================
# 2. DATABASE CONFIGURATION
# =========================================================

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "chat_history.db"

DATA_DIR.mkdir(parents=True, exist_ok=True)


def get_connection():
    return sqlite3.connect(DB_PATH)


def initialize_database():

    with get_connection() as conn:

        conn.execute("""
            CREATE TABLE IF NOT EXISTS conversations (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                messages TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)

        conn.commit()


def load_conversations():

    with get_connection() as conn:

        rows = conn.execute("""
            SELECT id, title, messages, created_at, updated_at
            FROM conversations
            ORDER BY updated_at DESC
        """).fetchall()

    conversations = []

    for row in rows:

        try:
            messages = json.loads(row[2])

        except (json.JSONDecodeError, TypeError):
            messages = []

        conversations.append({
            "id": row[0],
            "title": row[1],
            "messages": messages,
            "created_at": row[3],
            "updated_at": row[4]
        })

    return conversations


def save_conversation(chat):

    with get_connection() as conn:

        conn.execute("""
            INSERT INTO conversations
            (id, title, messages, created_at, updated_at)

            VALUES (?, ?, ?, ?, ?)

            ON CONFLICT(id) DO UPDATE SET
                title = excluded.title,
                messages = excluded.messages,
                updated_at = excluded.updated_at
        """, (
            chat["id"],
            chat["title"],
            json.dumps(chat["messages"], ensure_ascii=False),
            chat["created_at"],
            chat["updated_at"]
        ))

        conn.commit()


def remove_conversation(chat_id):

    with get_connection() as conn:

        conn.execute(
            "DELETE FROM conversations WHERE id = ?",
            (chat_id,)
        )

        conn.commit()


def remove_all_conversations():

    with get_connection() as conn:

        conn.execute("DELETE FROM conversations")

        conn.commit()


# =========================================================
# 3. INITIALIZE DATA
# =========================================================

initialize_database()


@st.cache_data
def load_data():

    return load_college_information()


college_info = load_data()


# =========================================================
# 4. SESSION STATE
# =========================================================

if "conversations" not in st.session_state:
    st.session_state.conversations = load_conversations()

if "active_chat_id" not in st.session_state:
    st.session_state.active_chat_id = None

if "history_search" not in st.session_state:
    st.session_state.history_search = ""

if "show_clear_confirmation" not in st.session_state:
    st.session_state.show_clear_confirmation = False

if "scroll_to_answer" not in st.session_state:
    st.session_state.scroll_to_answer = False


# =========================================================
# 5. CHAT MANAGEMENT
# =========================================================

def create_new_chat():

    now = datetime.now().isoformat(timespec="seconds")

    chat = {
        "id": str(uuid.uuid4()),
        "title": "New Chat",
        "messages": [],
        "created_at": now,
        "updated_at": now
    }

    st.session_state.conversations.insert(0, chat)

    st.session_state.active_chat_id = chat["id"]

    st.session_state.scroll_to_answer = False

    save_conversation(chat)


def get_active_chat():

    for chat in st.session_state.conversations:

        if chat["id"] == st.session_state.active_chat_id:
            return chat

    create_new_chat()

    return st.session_state.conversations[0]


def delete_chat(chat_id):

    remove_conversation(chat_id)

    st.session_state.conversations = [
        chat
        for chat in st.session_state.conversations
        if chat["id"] != chat_id
    ]

    if st.session_state.active_chat_id == chat_id:
        st.session_state.active_chat_id = None

    st.session_state.scroll_to_answer = False

    if not st.session_state.conversations:

        create_new_chat()

    elif st.session_state.active_chat_id is None:

        st.session_state.active_chat_id = (
            st.session_state.conversations[0]["id"]
        )


def clear_all_history():

    remove_all_conversations()

    st.session_state.conversations = []

    st.session_state.active_chat_id = None

    st.session_state.scroll_to_answer = False

    create_new_chat()


# =========================================================
# 6. HYBRID AI ANSWER ENGINE (shared with FastAPI backend)
# =========================================================

def generate_answer(question, conversation_history=None):
    answer, _ = generate_raghu_answer(
        question=question,
        college_info=college_info,
        conversation_history=conversation_history
    )
    return answer


# =========================================================
# 8. ASK QUESTION
# =========================================================

def ask_question(question):

    question = question.strip()

    if not question:
        return

    chat = get_active_chat()

    # Send previous messages as context to Gemini.
    previous_messages = list(chat["messages"])

    answer = generate_answer(
        question,
        conversation_history=previous_messages
    )

    chat["messages"].append({
        "role": "user",
        "content": question
    })

    chat["messages"].append({
        "role": "assistant",
        "content": answer
    })

    if chat["title"] == "New Chat":

        chat["title"] = question[:38]

        if len(question) > 38:
            chat["title"] += "..."

    chat["updated_at"] = datetime.now().isoformat(
        timespec="seconds"
    )

    st.session_state.conversations.remove(chat)

    st.session_state.conversations.insert(0, chat)

    save_conversation(chat)

    st.session_state.scroll_to_answer = True


if not st.session_state.conversations:
    create_new_chat()


# =========================================================
# 9. DATE GROUPING
# =========================================================

def get_date_group(timestamp):

    try:

        chat_date = datetime.fromisoformat(timestamp).date()

    except (ValueError, TypeError):

        return "Older"

    today = date.today()

    if chat_date == today:
        return "Today"

    if chat_date == today - timedelta(days=1):
        return "Yesterday"

    if chat_date >= today - timedelta(days=7):
        return "Previous 7 Days"

    return "Older"


# =========================================================
# 10. CUSTOM CSS
# =========================================================

st.markdown("""
<style>

.stApp {
    background: #f7f8fc !important;
    color: #1f2937 !important;
}

.block-container {
    max-width: 1200px;
    padding-top: 1.5rem;
    padding-bottom: 3rem;
}

/* SIDEBAR */

[data-testid="stSidebar"] {
    background: #202123 !important;
}

[data-testid="stSidebar"] h1,
[data-testid="stSidebar"] h2,
[data-testid="stSidebar"] h3,
[data-testid="stSidebar"] p,
[data-testid="stSidebar"] label,
[data-testid="stSidebar"] span {
    color: #ffffff !important;
}

[data-testid="stSidebar"] input {
    background: #343541 !important;
    color: #ffffff !important;
    border: 1px solid #565869 !important;
}

[data-testid="stSidebar"] input::placeholder {
    color: #b5b5c0 !important;
}

[data-testid="stSidebar"] hr {
    border-color: #444654;
}

/* HISTORY */

[data-testid="stSidebar"] .st-key-history_list {
    gap: 0 !important;
}

[data-testid="stSidebar"] .st-key-history_list
[data-testid="stVerticalBlock"] {
    gap: 2px !important;
}

[data-testid="stSidebar"] .st-key-history_list
[data-testid="stHorizontalBlock"] {
    gap: 3px !important;
    align-items: center !important;
    margin: 0 !important;
}

[data-testid="stSidebar"] .st-key-history_list
[data-testid="column"] {
    padding: 0 !important;
    min-width: 0 !important;
}

[data-testid="stSidebar"] .st-key-history_list
div.stButton {
    margin: 0 !important;
    padding: 0 !important;
    width: 100% !important;
}

[data-testid="stSidebar"] .st-key-history_list
div.stButton > button {
    width: fit-content !important;
    max-width: 100% !important;
    min-width: 0 !important;
    min-height: 28px !important;
    height: 28px !important;
    padding: 2px 8px !important;
    margin: 0 !important;
    background: transparent !important;
    border: none !important;
    border-radius: 5px !important;
    color: #eeeeee !important;
    font-size: 12px !important;
    font-weight: 500 !important;
    text-align: left !important;
    white-space: nowrap !important;
    overflow: hidden !important;
    text-overflow: ellipsis !important;
    box-shadow: none !important;
}

[data-testid="stSidebar"] .st-key-history_list
div.stButton > button p {
    color: #eeeeee !important;
    font-size: 12px !important;
    margin: 0 !important;
    padding: 0 !important;
    white-space: nowrap !important;
    overflow: hidden !important;
    text-overflow: ellipsis !important;
}

[data-testid="stSidebar"] .st-key-history_list
div.stButton > button:hover {
    background: #343541 !important;
}

[data-testid="stSidebar"] .st-key-history_list
[data-testid="column"]:last-child div.stButton > button {
    width: 27px !important;
    min-width: 27px !important;
    max-width: 27px !important;
    height: 27px !important;
    min-height: 27px !important;
    padding: 0 !important;
    margin: 0 !important;
    font-size: 16px !important;
    text-align: center !important;
}

[data-testid="stSidebar"] .st-key-history_list
[data-testid="stCaptionContainer"] {
    margin-top: 5px !important;
    margin-bottom: 2px !important;
    padding: 0 !important;
    font-size: 11px !important;
}

[data-testid="stSidebar"] div.stButton > button {
    color: #ffffff !important;
}

/* INPUT */

.stTextInput input {
    color: #111827 !important;
    background: #ffffff !important;
    border: 1px solid #d1d5db !important;
    border-radius: 10px;
}

.stTextInput input::placeholder {
    color: #6b7280 !important;
}

/* BUTTONS */

div.stButton > button {
    border-radius: 10px;
    min-height: 42px;
    font-weight: 600;
}

div.stFormSubmitButton > button {
    background: #1765a8 !important;
    color: #ffffff !important;
    border: none !important;
    min-height: 45px;
    border-radius: 10px;
}

div.stFormSubmitButton > button:hover {
    background: #104d83 !important;
}

/* QUESTION */

.latest-question {
    background: #eaf2ff;
    border: 1px solid #cbdcf5;
    border-radius: 12px;
    padding: 14px 18px;
    margin-top: 15px;
    margin-bottom: 12px;
    color: #172b4d !important;
    overflow-wrap: anywhere;
}

/* ANSWER */

.st-key-latest_answer {
    background: #ffffff !important;
    border: 1px solid #e5e7eb !important;
    border-radius: 14px !important;
    padding: 20px !important;
    margin-bottom: 15px !important;
    color: #111827 !important;
    line-height: 1.7;
    overflow-wrap: anywhere;
}

.st-key-latest_answer p,
.st-key-latest_answer li,
.st-key-latest_answer strong,
.st-key-latest_answer em,
.st-key-latest_answer h1,
.st-key-latest_answer h2,
.st-key-latest_answer h3 {
    color: #111827 !important;
}

.st-key-latest_answer a {
    color: #075985 !important;
}

.st-key-latest_answer code {
    color: #111827 !important;
    background: #eef2f7 !important;
    padding: 2px 4px;
    border-radius: 4px;
}

.st-key-latest_answer pre {
    background: #f1f5f9 !important;
    color: #111827 !important;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    padding: 12px;
    overflow-x: auto;
}

.st-key-latest_answer pre code {
    background: transparent !important;
    color: #111827 !important;
}

.st-key-latest_answer table {
    color: #111827 !important;
}

.st-key-latest_answer th,
.st-key-latest_answer td {
    color: #111827 !important;
    border-color: #d1d5db !important;
}

/* METRICS */

div[data-testid="stMetric"] {
    background: #ffffff !important;
    border: 1px solid #e5e7eb !important;
    border-radius: 12px;
    padding: 15px;
}

/* SECTION HEADINGS */

.section-title {
    font-size: 21px;
    font-weight: 750;
    margin-top: 20px;
    margin-bottom: 12px;
    color: #172b4d !important;
}

/* FOOTER */

.footer {
    text-align: center;
    padding: 25px;
    color: #64748b;
    font-size: 13px;
}

/* RESPONSIVE */

@media (max-width: 768px) {

    .block-container {
        padding-left: 1rem;
        padding-right: 1rem;
    }

    .st-key-latest_answer {
        padding: 14px !important;
    }
}

</style>
""", unsafe_allow_html=True)


# =========================================================
# 11. LEFT SIDEBAR - CHAT HISTORY
# =========================================================

with st.sidebar:

    st.title("🎓 Raghu AI")

    st.caption("YOUR COLLEGE AI ASSISTANT")

    st.divider()

    if st.button(
        "＋ New Chat",
        key="new_chat_button",
        use_container_width=True
    ):

        create_new_chat()

        st.rerun()

    st.markdown("### 🔍 Search Chats")

    st.text_input(
        "Search history",
        key="history_search",
        placeholder="Search conversations...",
        label_visibility="collapsed"
    )

    st.divider()

    st.markdown("### Your Chats")

    search_text = (
        st.session_state.history_search.lower().strip()
    )

    saved_chats = [
        chat
        for chat in st.session_state.conversations
        if chat["messages"]
    ]

    if search_text:

        saved_chats = [
            chat
            for chat in saved_chats
            if search_text in chat["title"].lower()
            or any(
                search_text in message["content"].lower()
                for message in chat["messages"]
            )
        ]

    groups = [
        "Today",
        "Yesterday",
        "Previous 7 Days",
        "Older"
    ]

    if not saved_chats:

        st.caption("No conversations found.")

    else:

        with st.container(key="history_list"):

            for group in groups:

                group_chats = [
                    chat
                    for chat in saved_chats
                    if get_date_group(chat["updated_at"]) == group
                ]

                if not group_chats:
                    continue

                st.caption(group)

                for chat in group_chats:

                    is_active = (
                        chat["id"] == st.session_state.active_chat_id
                    )

                    short_title = chat["title"]

                    if len(short_title) > 26:
                        short_title = short_title[:26] + "..."

                    label = (
                        ("● " if is_active else "💬 ")
                        + short_title
                    )

                    chat_col, delete_col = st.columns(
                        [5, 0.65],
                        gap="small"
                    )

                    with chat_col:

                        if st.button(
                            label,
                            key=f"history_{chat['id']}",
                            help=chat["title"]
                        ):

                            st.session_state.active_chat_id = chat["id"]

                            st.session_state.scroll_to_answer = False

                            st.rerun()

                    with delete_col:

                        if st.button(
                            "⋯",
                            key=f"delete_menu_{chat['id']}",
                            help="Delete conversation"
                        ):

                            st.session_state[
                                f"confirm_delete_{chat['id']}"
                            ] = True

                    if st.session_state.get(
                        f"confirm_delete_{chat['id']}", False
                    ):

                        st.caption("Delete this conversation?")

                        confirm_col, cancel_col = st.columns(2)

                        with confirm_col:

                            if st.button(
                                "Delete",
                                key=f"confirm_{chat['id']}"
                            ):

                                st.session_state[
                                    f"confirm_delete_{chat['id']}"
                                ] = False

                                delete_chat(chat["id"])

                                st.rerun()

                        with cancel_col:

                            if st.button(
                                "Cancel",
                                key=f"cancel_{chat['id']}"
                            ):

                                st.session_state[
                                    f"confirm_delete_{chat['id']}"
                                ] = False

                                st.rerun()

    st.divider()

    st.markdown("### ⚙️ Settings")

    if st.button(
        "🗑️ Clear All History",
        key="clear_all",
        use_container_width=True
    ):

        st.session_state.show_clear_confirmation = True

    if st.session_state.show_clear_confirmation:

        st.warning("Delete all saved conversations?")

        yes_col, no_col = st.columns(2)

        with yes_col:

            if st.button("Yes", key="confirm_clear"):

                st.session_state.show_clear_confirmation = False

                clear_all_history()

                st.rerun()

        with no_col:

            if st.button("Cancel", key="cancel_clear"):

                st.session_state.show_clear_confirmation = False

                st.rerun()

    st.divider()

    st.markdown("### 🏫 College")

    st.caption("Raghu Engineering College")

    st.caption("Dakamarri, Visakhapatnam")

    st.caption("Andhra Pradesh, India")

    st.divider()

    st.caption("Raghu AI | Version 5.6")


# =========================================================
# 12. HERO SECTION
# =========================================================

with st.container(border=True):

    st.caption("✨ YOUR DIGITAL COLLEGE COMPANION")

    st.title("🎓 Raghu Engineering College")

    st.subheader("AI Student Helpdesk")

    st.write(
        "Ask questions, have normal conversations and "
        "explore everything about your college in one place."
    )


# =========================================================
# 13. SEARCH BAR
# =========================================================

st.markdown(
    '<p class="section-title">💬 Ask Raghu AI</p>',
    unsafe_allow_html=True
)

with st.form("main_search", clear_on_submit=True):

    col1, col2 = st.columns([5, 1])

    with col1:

        search_question = st.text_input(
            "Your message",
            placeholder="Ask anything... Try saying Hi!",
            label_visibility="collapsed"
        )

    with col2:

        search_clicked = st.form_submit_button(
            "Send ➤",
            use_container_width=True
        )

    if search_clicked:

        if search_question.strip():

            ask_question(search_question)

            st.rerun()

        else:

            st.warning("Please enter a message.")


# =========================================================
# 14. LATEST QUESTION AND ANSWER
# =========================================================

active_chat = get_active_chat()

if active_chat["messages"]:

    messages = active_chat["messages"]

    latest_question = None
    latest_answer = None

    for message in reversed(messages):

        if latest_answer is None and message["role"] == "assistant":
            latest_answer = message["content"]

        elif latest_question is None and message["role"] == "user":
            latest_question = message["content"]

        if latest_question is not None and latest_answer is not None:
            break

    st.markdown("### 💬 Latest Response")

    question_count = sum(
        1
        for message in messages
        if message["role"] == "user"
    )

    st.caption(
        f"{question_count} questions in this conversation. "
        "Showing the latest exchange."
    )

    if latest_question:

        safe_question = html.escape(latest_question)

        st.markdown(
            f"""
            <div class="latest-question">
                <b>👤 Your question</b><br><br>
                {safe_question}
            </div>
            """,
            unsafe_allow_html=True
        )

    if latest_answer:

        with st.container(key="latest_answer"):

            st.markdown("### 🎓 Raghu AI's Answer")

            st.markdown(latest_answer)

        if st.session_state.scroll_to_answer:

            components.html(
                """
                <script>
                    function scrollToLatestAnswer() {

                        try {

                            const target =
                                window.parent.document.querySelector(
                                    '.st-key-latest_answer'
                                );

                            if (target) {

                                target.scrollIntoView({
                                    behavior: 'smooth',
                                    block: 'center'
                                });

                            }

                        } catch (error) {

                            console.log(
                                'Automatic scrolling unavailable:',
                                error
                            );

                        }

                    }

                    setTimeout(scrollToLatestAnswer, 250);

                    setTimeout(scrollToLatestAnswer, 700);

                </script>
                """,
                height=0,
                scrolling=False
            )

            st.session_state.scroll_to_answer = False

else:

    with st.container(border=True):

        st.markdown("### 👋 Welcome to Raghu AI!")

        st.write(
            "Hello! I'm your college assistant. "
            "You can ask college-related questions or "
            "just start a normal conversation."
        )

        st.write(
            "**Try:** Hi, Who are you?, What are CSE subjects?, "
            "What are the bus fees?"
        )


# =========================================================
# 15. DASHBOARD METRICS
# =========================================================

st.divider()

total_conversations = len([
    chat
    for chat in st.session_state.conversations
    if chat["messages"]
])

total_questions = sum(
    1
    for chat in st.session_state.conversations
    for message in chat["messages"]
    if message["role"] == "user"
)

metric1, metric2, metric3 = st.columns(3)

with metric1:
    st.metric("🏢 Departments", "9+")

with metric2:
    st.metric("💬 Conversations", total_conversations)

with metric3:
    st.metric("❓ Questions Asked", total_questions)


# =========================================================
# 16. QUICK ACCESS
# =========================================================

st.markdown(
    '<p class="section-title">⚡ Explore College Information</p>',
    unsafe_allow_html=True
)

quick_questions = [
    ("🎓 Admissions", "How can I get admission?"),
    ("💰 Fees", "What are the college fees?"),
    ("🏢 Departments", "What departments are available?"),
    ("📚 Subjects", "What are the subjects of CSE department?"),
    ("💼 Placements", "Tell me about placements."),
    ("🏠 Hostel", "What hostel facilities are available?"),
    ("🚌 Transport", "Are college buses available?"),
    ("🏅 Scholarships", "What scholarships are available?")
]

quick_columns = st.columns(4)

for index, (label, question) in enumerate(quick_questions):

    with quick_columns[index % 4]:

        if st.button(
            label,
            key=f"quick_{index}",
            use_container_width=True
        ):

            ask_question(question)

            st.rerun()


# =========================================================
# 17. SUGGESTED QUESTIONS
# =========================================================

st.divider()

st.markdown(
    '<p class="section-title">✨ Suggested Questions</p>',
    unsafe_allow_html=True
)

suggested_questions = [
    "How can I get admission?",
    "What is Category B admission?",
    "What documents are required?",
    "What are CSE subjects?",
    "Show ECE 3rd semester subjects",
    "What are placement opportunities?",
    "What scholarships are available?"
]

suggestion_columns = st.columns(2)

for index, question in enumerate(suggested_questions):

    with suggestion_columns[index % 2]:

        if st.button(
            question,
            key=f"suggestion_{index}",
            use_container_width=True
        ):

            ask_question(question)

            st.rerun()


# =========================================================
# 18. FOOTER
# =========================================================

st.divider()

st.markdown(
    """
    <div class="footer">
        <b>Raghu Engineering College</b><br><br>
        AI-Powered Student Information Assistant<br>
        Designed to make college information accessible.
    </div>
    """,
    unsafe_allow_html=True
)

 