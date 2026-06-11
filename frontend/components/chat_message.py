import streamlit as st
from components.source_citation import render_source_citations

def render_chat_message(message: dict, index: int):
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        if message.get("sources"):
            render_source_citations(message["sources"])

def render_quick_actions(callback):
    st.markdown("### Quick Diagnostic Queries")
    cols = st.columns(3)
    actions = [
        "Pod in CrashLoopBackOff",
        "High CPU Usage on Node",
        "Service Unreachable",
        "Disk Space 99% Full",
        "Potential Memory Leak",
        "HPA Not Scaling Up"
    ]
    
    for i, action in enumerate(actions):
        with cols[i % 3]:
            if st.button(action, key=f"qa_{i}", use_container_width=True):
                callback(action)
