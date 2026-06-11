import streamlit as st
from utils.session import init_session_state, get_client, add_message
from components.chat_message import render_chat_message, render_quick_actions

st.set_page_config(page_title="Chat - SRE Copilot", page_icon="💬", layout="wide")
init_session_state()
client = get_client()

st.title("💬 SRE Copilot Chat")

cols = st.columns([2, 1, 1])
with cols[0]:
    context_type = st.selectbox(
        "Diagnostic Context",
        ["general", "kubernetes", "linux", "cloud", "incident"]
    )
with cols[1]:
    st.session_state.streaming_enabled = st.toggle("Enable Streaming", value=st.session_state.streaming_enabled)
with cols[2]:
    if not st.session_state.session_id:
        if st.button("Start New Session"):
            res = client.create_session()
            if "session_id" in res:
                st.session_state.session_id = res["session_id"]
                st.rerun()

def handle_quick_action(action: str):
    if not st.session_state.session_id:
        res = client.create_session()
        st.session_state.session_id = res.get("session_id")
    process_message(action)

render_quick_actions(handle_quick_action)
st.markdown("---")

# Display chat messages
for i, msg in enumerate(st.session_state.messages):
    render_chat_message(msg, i)

def process_message(prompt: str):
    add_message("user", prompt)
    with st.chat_message("user"):
        st.markdown(f'<div class="user-msg">{prompt}</div>', unsafe_allow_html=True)
        
    with st.chat_message("assistant"):
        if st.session_state.streaming_enabled:
            # Stream response
            stream = client.stream_chat(prompt, st.session_state.session_id, context_type)
            response_text = st.write_stream(stream)
            add_message("assistant", response_text)
        else:
            with st.spinner("Analyzing..."):
                res = client.chat(prompt, st.session_state.session_id, context_type)
                if "error" in res:
                    st.error(res["error"])
                else:
                    response_text = res.get("message", "")
                    sources = res.get("sources", [])
                    st.markdown(f'<div class="assistant-msg">{response_text}</div>', unsafe_allow_html=True)
                    add_message("assistant", response_text, sources)
                    if not st.session_state.session_id:
                        st.session_state.session_id = res.get("session_id")

if prompt := st.chat_input("Describe the issue or ask a question..."):
    if not st.session_state.session_id:
        res = client.create_session()
        st.session_state.session_id = res.get("session_id")
    process_message(prompt)
