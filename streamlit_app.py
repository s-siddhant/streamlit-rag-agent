import streamlit as st
import requests
import os

st.set_page_config(page_title="PDF RAG Chatbot", layout="centered")
st.title("PDF RAG Chatbot")

# Backend URL from environment or default to localhost
BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")

if 'pdf_uploaded' not in st.session_state:
    st.session_state['pdf_uploaded'] = False
if 'chat_history' not in st.session_state:
    st.session_state['chat_history'] = []

st.sidebar.header("Upload PDF")
pdf_file = st.sidebar.file_uploader("Choose a PDF file", type=["pdf"])

if pdf_file is not None and not st.session_state['pdf_uploaded']:
    # Send PDF to backend
    files = {'file': pdf_file}
    response = requests.post(f"{BACKEND_URL}/upload/", files=files)
    if response.status_code == 200:
        st.session_state['pdf_uploaded'] = True
        st.sidebar.success("PDF uploaded and processed!")
    else:
        st.sidebar.error("Failed to upload PDF.")

if st.session_state['pdf_uploaded']:
    st.sidebar.info("You can now ask questions about your PDF.")
    st.write("### Chat with your PDF")
    for q, a in st.session_state['chat_history']:
        st.markdown(f"**You:** {q}")
        st.markdown(f"**Bot:** {a}")
    question = st.text_input("Ask a question:")
    if st.button("Send") and question:
        data = {'question': question}
        response = requests.post(f"{BACKEND_URL}/ask/", data=data)
        if response.status_code == 200:
            answer = response.json().get('answer', 'No answer returned.')
            st.session_state['chat_history'].append((question, answer))
            st.markdown(f"**You:** {question}")
            st.markdown(f"**Bot:** {answer}")
        else:
            st.error("Failed to get answer from backend.")
else:
    st.info("Please upload a PDF to start chatting.")
