import streamlit as st
from utils.session import init_session_state, get_client

st.set_page_config(page_title="Incident Analyzer", page_icon="🚨", layout="wide")
init_session_state()
client = get_client()

st.title("🚨 Incident Analyzer")
st.markdown("Paste logs, events, and descriptions to automatically identify the root cause.")

col1, col2 = st.columns([1, 1.2])

with col1:
    with st.form("incident_form"):
        title = st.text_input("Incident Title", placeholder="e.g. API Service Returning 503")
        
        c1, c2 = st.columns(2)
        severity = c1.selectbox("Severity", ["CRITICAL", "HIGH", "MEDIUM", "LOW"])
        incident_type = c2.selectbox("Issue Type", ["POD_CRASH", "HIGH_CPU", "DISK_FULL", "SERVICE_UNAVAILABLE", "DB_CONNECTION", "NETWORK_LATENCY", "CUSTOM"])
        
        description = st.text_area("Description / Symptoms", height=100)
        error_messages = st.text_area("Raw Error Messages", height=150)
        k8s_events = st.text_area("Kubernetes Events (Optional)", height=100)
        
        submit = st.form_submit_button("🔍 Analyze Incident", type="primary")

with col2:
    if submit:
        if not title or not description:
            st.error("Title and Description are required.")
        else:
            with st.spinner("AI is analyzing incident data across the knowledge base..."):
                payload = {
                    "title": title,
                    "description": description,
                    "severity": severity,
                    "error_messages": [e.strip() for e in error_messages.split('\n') if e.strip()],
                    "k8s_events": k8s_events,
                    "affected_services": []
                }
                
                result = client.analyze_incident(payload)
                
                if "error" in result:
                    st.error(result["message"])
                    st.write(result["error"])
                else:
                    st.success("Analysis Complete")
                    st.markdown(f"### Summary\n{result.get('summary')}")
                    
                    st.markdown("### Probable Root Causes")
                    for cause in result.get("root_causes", []):
                        prob = cause.get('probability', 0)
                        st.progress(prob, text=f"{prob*100:.0f}% Probability")
                        st.info(f"**{cause.get('description')}**\n\n*Evidence:* {cause.get('evidence')}")
                        
                    st.markdown("### Remediation Actions")
                    for i, action in enumerate(result.get("remediation_actions", [])):
                        st.markdown(f"**Step {i+1}: {action.get('action')}**")
                        if action.get('command'):
                            st.code(action.get('command'), language="bash")
