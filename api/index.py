import sys
from pathlib import Path
from typing import List, Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

# Ensure project root is importable when deployed as api/index.py on Vercel.
BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from chatbot import get_model_name, is_ai_configured
from src.college_data import get_document_status, load_college_information
from src.conversation import generate_raghu_answer


# Load college knowledge base once per warm instance.
COLLEGE_INFO = load_college_information()
DOC_STATUS = get_document_status()

STATIC_DIR = BASE_DIR / "static"

app = FastAPI(
    title="Raghu AI | Student Helpdesk API",
    version="1.0.0",
    description="AI-powered FAQ chatbot for Raghu Engineering College"
)

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(default="", max_length=8000)


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    history: List[ChatMessage] = Field(default_factory=list, max_length=20)


class ChatResponse(BaseModel):
    answer: str
    source: str
    ai_configured: bool


@app.get("/", include_in_schema=False)
def read_index():
    index_file = STATIC_DIR / "index.html"
    if not index_file.exists():
        raise HTTPException(status_code=404, detail="Frontend not found")
    return FileResponse(index_file)


@app.get("/api/health")
def health_check():
    return {
        "status": "ok",
        "documents": DOC_STATUS,
        "total_chars": len(COLLEGE_INFO),
        "ai_configured": is_ai_configured(),
        "model": get_model_name()
    }


@app.post("/api/chat", response_model=ChatResponse)
def chat(payload: ChatRequest):
    question = payload.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="Please enter a message.")

    history = [
        {"role": msg.role, "content": msg.content}
        for msg in payload.history[-10:]
    ]

    answer, source = generate_raghu_answer(
        question=question,
        college_info=COLLEGE_INFO,
        conversation_history=history
    )

    return ChatResponse(
        answer=answer,
        source=source,
        ai_configured=is_ai_configured()
    )
