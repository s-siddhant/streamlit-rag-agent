import os
import uuid
import shutil
from datetime import datetime, timedelta
from typing import Dict, Optional
from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Query
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from fastapi.requests import Request

from app.rag.loader import load_pdf
from app.rag.chunker import split_documents
from app.rag.embeddings import get_embeddings
from app.rag.vectorstore import create_vectorstore
from app.rag.chain import create_qa_chain

app = FastAPI()
templates = Jinja2Templates(directory="app/templates")

# Session management
class SessionData:
    def __init__(self, session_id: str):
        self.session_id = session_id
        self.vectorstore = None
        self.qa_chain = None
        self.created_at = datetime.now()
        self.last_accessed = datetime.now()
        self.temp_file_path = None
    
    def update_access_time(self):
        self.last_accessed = datetime.now()

sessions: Dict[str, SessionData] = {}
SESSION_TIMEOUT_MINUTES = 30
TEMP_DIR = "temp_uploads"

# Ensure temp directory exists
os.makedirs(TEMP_DIR, exist_ok=True)

def cleanup_session(session_id: str):
    """Clean up session data and temporary files"""
    if session_id in sessions:
        session = sessions[session_id]
        if session.temp_file_path and os.path.exists(session.temp_file_path):
            try:
                os.remove(session.temp_file_path)
            except Exception as e:
                print(f"Error removing temp file {session.temp_file_path}: {e}")
        del sessions[session_id]

def cleanup_old_sessions():
    """Remove expired sessions"""
    current_time = datetime.now()
    expired_sessions = [
        session_id for session_id, session in sessions.items()
        if (current_time - session.last_accessed).total_seconds() > SESSION_TIMEOUT_MINUTES * 60
    ]
    for session_id in expired_sessions:
        cleanup_session(session_id)

def get_or_create_session(session_id: Optional[str] = None) -> str:
    """Get existing session or create new one"""
    cleanup_old_sessions()
    
    if session_id and session_id in sessions:
        sessions[session_id].update_access_time()
        return session_id
    
    new_session_id = str(uuid.uuid4())
    sessions[new_session_id] = SessionData(new_session_id)
    return new_session_id


@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


@app.post("/session/create/")
async def create_session():
    """Create a new session"""
    session_id = get_or_create_session()
    return {"session_id": session_id}


@app.post("/session/cleanup/{session_id}")
async def cleanup_session_endpoint(session_id: str):
    """Cleanup session and its resources"""
    cleanup_session(session_id)
    return {"message": "Session cleaned up"}


@app.post("/upload/")
async def upload_pdf(session_id: str = Query(...), request: Request = None, file: UploadFile = File(...)):
    """Upload and process PDF for a specific session"""
    
    # Get or validate session
    if session_id not in sessions:
        raise HTTPException(status_code=400, detail="Invalid session ID")
    
    session = sessions[session_id]
    session.update_access_time()
    
    # Create session-specific temp file
    file_path = os.path.join(TEMP_DIR, f"{session_id}_{file.filename}")
    
    try:
        # Write uploaded file
        with open(file_path, "wb") as f:
            f.write(await file.read())
        
        session.temp_file_path = file_path
        
        # Process PDF
        documents = load_pdf(file_path)
        chunks = split_documents(documents)
        embeddings = get_embeddings()
        session.vectorstore = create_vectorstore(chunks, embeddings)
        session.qa_chain = create_qa_chain(session.vectorstore)
        
        return {
            "message": "PDF processed successfully",
            "session_id": session_id,
            "status": "ready"
        }
    
    except Exception as e:
        # Clean up on error
        if os.path.exists(file_path):
            os.remove(file_path)
        raise HTTPException(status_code=500, detail=f"Error processing PDF: {str(e)}")
    
    finally:
        # Remove temp file after processing (vectorstore is created)
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
                session.temp_file_path = None
            except Exception as e:
                print(f"Error removing temp file: {e}")


@app.post("/ask/")
async def ask_question(session_id: str = Query(...), question: str = Form(...)):
    """Ask a question about the uploaded PDF"""
    
    if session_id not in sessions:
        raise HTTPException(status_code=400, detail="Invalid session ID")
    
    session = sessions[session_id]
    session.update_access_time()
    
    if not session.qa_chain:
        raise HTTPException(status_code=400, detail="Upload a PDF first")
    
    try:
        response = session.qa_chain.invoke(question)
        return {"answer": response, "session_id": session_id}
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error processing question: {str(e)}")