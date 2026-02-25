import os
from fastapi import FastAPI, UploadFile, File, Form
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

vectorstore = None
qa_chain = None


@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


@app.post("/upload/")
async def upload_pdf(request: Request, file: UploadFile = File(...)):
    global vectorstore, qa_chain

    file_path = f"temp_{file.filename}"
    with open(file_path, "wb") as f:
        f.write(await file.read())

    documents = load_pdf(file_path)
    chunks = split_documents(documents)
    embeddings = get_embeddings()
    vectorstore = create_vectorstore(chunks, embeddings)
    qa_chain = create_qa_chain(vectorstore)

    os.remove(file_path)

    # Render homepage with success message
    from fastapi.requests import Request
    # Accept request as parameter for proper rendering
    return templates.TemplateResponse(
        "index.html",
        {"request": request, "success_message": "PDF processed successfully"}
    )


@app.post("/ask/")
async def ask_question(question: str = Form(...)):
    global qa_chain

    if not qa_chain:
        return {"error": "Upload a PDF first"}

    response = qa_chain.invoke(question)

    return {"answer": response}