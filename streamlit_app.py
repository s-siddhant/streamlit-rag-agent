import streamlit as st
import requests
import os

st.set_page_config(page_title="PDF RAG Chatbot", layout="centered")
st.title("PDF RAG Chatbot")

# Backend URL from environment or default to localhost
BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")

# Initialize session state
if 'session_id' not in st.session_state:
    response = requests.post(f"{BACKEND_URL}/session/create/")
    if response.status_code == 200:
        st.session_state['session_id'] = response.json()['session_id']
    else:
        st.error("Failed to create session")
        st.stop()

if 'pdf_uploaded' not in st.session_state:
    st.session_state['pdf_uploaded'] = False
if 'chat_history' not in st.session_state:
    st.session_state['chat_history'] = []

session_id = st.session_state['session_id']

# Sidebar
st.sidebar.header("PDF RAG Chatbot")
st.sidebar.write(f"Session ID: `{session_id[:8]}...`")

if st.sidebar.button("New Session"):
    response = requests.post(f"{BACKEND_URL}/session/cleanup/{session_id}")
    st.session_state['session_id'] = None
    st.session_state['pdf_uploaded'] = False
    st.session_state['chat_history'] = []
    st.rerun()

st.sidebar.divider()
st.sidebar.header("Upload PDF")
pdf_file = st.sidebar.file_uploader("Choose a PDF file", type=["pdf"])

if pdf_file is not None and not st.session_state['pdf_uploaded']:
    # Send PDF to backend with session ID
    files = {'file': pdf_file}
    
    with st.spinner("Processing PDF..."):
        response = requests.post(
            f"{BACKEND_URL}/upload/?session_id={session_id}",
            files=files
        )
    
    if response.status_code == 200:
        st.session_state['pdf_uploaded'] = True
        st.sidebar.success("✅ PDF uploaded and processed!")
    else:
        error_detail = response.json().get('detail', 'Unknown error')
        st.sidebar.error(f"❌ Upload failed: {error_detail}")

# Main chat interface
if st.session_state['pdf_uploaded']:
    st.sidebar.info("You can now ask questions about your PDF.")
    st.divider()
    st.write("### 💬 Chat with your PDF")
    
    # Display chat history
    for q, a in st.session_state['chat_history']:
        st.markdown(f"**You:** {q}")
        st.markdown(f"**Bot:** {a}")
        st.divider()
    
    # Question input
    col1, col2 = st.columns([4, 1])
    with col1:
        question = st.text_input("Ask a question:", key="question_input")
    with col2:
        send_button = st.button("Send", use_container_width=True)
    
    if send_button and question:
        data = {'question': question}
        
        with st.spinner("Getting answer..."):
            response = requests.post(f"{BACKEND_URL}/ask/?session_id={session_id}", data=data)
        
        if response.status_code == 200:
            answer = response.json().get('answer', 'No answer returned.')
            st.session_state['chat_history'].append((question, answer))
            st.rerun()
        else:
            error_detail = response.json().get('detail', 'Unknown error')
            st.error(f"❌ Error: {error_detail}")
else:
    st.info("📁 Please upload a PDF to start chatting.")
