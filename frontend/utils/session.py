import os
import streamlit as st
from utils.api_client import SRECopilotClient

def init_session_state():
    if "messages" not in st.session_state:
        st.session_state.messages = []
    
    if "session_id" not in st.session_state:
        st.session_state.session_id = None
        
    if "backend_url" not in st.session_state:
        st.session_state.backend_url = os.getenv("BACKEND_URL", "http://localhost:8000")
        
    if "api_key" not in st.session_state:
        st.session_state.api_key = os.getenv("API_KEY", "")
        
    if "api_client" not in st.session_state:
        st.session_state.api_client = None
        
    if "current_page" not in st.session_state:
        st.session_state.current_page = "chat"
        
    if "incidents" not in st.session_state:
        st.session_state.incidents = []
        
    if "rca_reports" not in st.session_state:
        st.session_state.rca_reports = []
        
    if "kb_stats" not in st.session_state:
        st.session_state.kb_stats = None
        
    if "streaming_enabled" not in st.session_state:
        st.session_state.streaming_enabled = True

def get_client() -> SRECopilotClient:
    if st.session_state.api_client is None:
        st.session_state.api_client = SRECopilotClient(
            base_url=st.session_state.backend_url,
            api_key=st.session_state.api_key
        )
    return st.session_state.api_client

def add_message(role: str, content: str, sources: list = None):
    st.session_state.messages.append({
        "role": role,
        "content": content,
        "sources": sources or []
    })

def clear_messages():
    st.session_state.messages = []
    
def save_incident(incident: dict):
    st.session_state.incidents.append(incident)
    
def save_rca_report(report: dict):
    st.session_state.rca_reports.append(report)
