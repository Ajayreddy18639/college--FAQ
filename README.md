# Raghu AI — College FAQ Chatbot

AI-powered student helpdesk assistant for **Raghu Engineering College** (Dakamarri, Visakhapatnam, Andhra Pradesh, India).

## Features
- Answers questions on **admissions, Category A/B fees, scholarships (JVD/RTF), R23 semester-wise subjects, hostel, transport, placements, and exams**.
- **Hybrid response engine**: handles greetings directly, retrieves targeted college documents / R23 syllabus sections, and uses **Google Gemini (`gemini-3.5-flash-lite`)** for conversational, context-aware answers.
- Falls back gracefully to local document retrieval when `GEMINI_API_KEY` is not set.
- Runs as a **FastAPI web app on Vercel** (`api/index.py` + `static/`) with browser `localStorage` chat history, and also retains the original **Streamlit UI** (`app.py`) for local use.

## Environment Variables
Copy `.env.example` to `.env` and set your Gemini API key:

```env
GEMINI_API_KEY=your_gemini_api_key_here
```

Optional:
```env
GEMINI_MODEL=gemini-3.5-flash-lite
```

> **Note:** On Vercel, add `GEMINI_API_KEY` in **Project Settings → Environment Variables** and redeploy.

## Run Locally (Web / FastAPI — same as Vercel)
Requires **Python 3.12** (recommended; avoid beta Python 3.15).

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn api.index:app --reload
```

Open `http://127.0.0.1:8000`.

## Run Locally (Streamlit UI)
```bash
pip install -r requirements-streamlit.txt
streamlit run app.py
```

## Project Structure
```text
├── api/
│   └── index.py              # Vercel FastAPI entrypoint (/api/chat, /api/health, /)
├── static/
│   ├── index.html            # Responsive web UI
│   ├── styles.css            # Styling
│   └── app.js                # Chat UI + localStorage history + Markdown renderer
├── src/
│   ├── college_data.py       # Knowledge base loader
│   ├── department_engine.py  # R23 department & semester syllabus extractor
│   ├── faq_engine.py         # Category router, context retrieval & local fallback
│   └── conversation.py       # Shared greeting + hybrid answer orchestration
├── data/college_documents/
│   ├── college_info.txt
│   ├── college_faq_detailed.txt
│   └── r23_subjects.txt
├── chatbot.py                # Gemini answer generator with conversation history
├── app.py                    # Original Streamlit app (local)
├── requirements.txt          # Vercel production dependencies
├── requirements-streamlit.txt# Local Streamlit dependencies
├── pyproject.toml            # Python version + Vercel FastAPI entrypoint config
├── .python-version           # Pins Python 3.12
└── vercel.json               # Function duration & bundle exclusions
```
