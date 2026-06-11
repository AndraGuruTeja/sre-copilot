import streamlit as st
import os
from utils.session import init_session_state, get_client

st.set_page_config(
    page_title="SRE Copilot",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Load CSS
css_path = os.path.join(os.path.dirname(__file__), "static", "style.css")
try:
    with open(css_path) as f:
        st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)
except Exception:
    pass

init_session_state()

with st.sidebar:
    st.markdown("## 🤖 SRE Copilot")
    st.markdown("---")
    
    st.session_state.backend_url = st.text_input("Backend URL", value=st.session_state.backend_url)
    st.session_state.api_key = st.text_input("API Key", type="password", value=st.session_state.api_key)
    
    client = get_client()
    health = client.health_check()
    
    if "error" in health:
        st.error("🔴 Backend Offline")
    else:
        st.success("🟢 Backend Connected")
        
    st.markdown("---")
    st.markdown("### Navigation")
    st.page_link("pages/1_💬_Chat.py", label="Chat Assistant")
    st.page_link("pages/2_🚨_Incident_Analyzer.py", label="Incident Analyzer")
    st.page_link("pages/3_📋_RCA_Generator.py", label="RCA Generator")
    st.page_link("pages/4_📚_Knowledge_Base.py", label="Knowledge Base")
    st.page_link("pages/5_📊_Observability.py", label="Observability")
    
    st.markdown("---")
    st.markdown(f"<small>Session: {st.session_state.session_id or 'None'}</small>", unsafe_allow_html=True)
    if st.button("Clear Conversation"):
        if st.session_state.session_id:
            client.clear_session(st.session_state.session_id)
        st.session_state.messages = []
        st.session_state.session_id = None
        st.rerun()

st.title("Welcome to AI-Powered SRE Copilot 🚀")
st.markdown("Your intelligent assistant for resolving infrastructure issues faster.")

cols = st.columns(3)
with cols[0]:
    st.info("💬 **Context-Aware Chat**\n\nAsk questions about your infrastructure and get answers based on your internal runbooks.")
    st.info("🚨 **Incident Analysis**\n\nPaste error logs to get probable root causes and immediate remediation steps.")
with cols[1]:
    st.info("📋 **RCA Generation**\n\nAutomatically draft professional, blameless Post-Incident Reports.")
    st.info("📚 **Knowledge Base**\n\nIngest Kubernetes, Linux, and Cloud documentation into the vector store.")
with cols[2]:
    st.info("📊 **Observability**\n\nIntegrate directly with Prometheus and Loki for live metrics and logs.")
    
st.markdown("---")
st.markdown("### Getting Started")
st.markdown("""
1. Ensure the Backend is connected (check the sidebar indicator).
2. Go to the **Knowledge Base** to ingest some sample runbooks.
3. Open the **Chat** to start troubleshooting!
""")
