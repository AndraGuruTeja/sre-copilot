import streamlit as st
import datetime
from utils.session import init_session_state, get_client

st.set_page_config(page_title="RCA Generator", page_icon="📋", layout="wide")
init_session_state()
client = get_client()

st.title("📋 RCA Generator")
st.markdown("Generate professional, blameless Post-Incident Root Cause Analysis documents.")

tab1, tab2, tab3, tab4 = st.tabs(["1. Incident Info", "2. Timeline", "3. Analysis", "4. Generated Report"])

with tab1:
    title = st.text_input("Incident Title", key="rca_title")
    col1, col2, col3 = st.columns(3)
    date = col1.date_input("Date")
    duration = col2.number_input("Duration (minutes)", min_value=1, value=60)
    severity = col3.selectbox("Severity", ["CRITICAL", "HIGH", "MEDIUM", "LOW"], key="rca_sev")
    
    systems = st.text_input("Affected Systems (comma separated)")
    description = st.text_area("Incident Description", height=150)

with tab2:
    st.markdown("### Timeline Events")
    if "timeline" not in st.session_state:
        st.session_state.timeline = []
        
    c1, c2, c3, c4 = st.columns([2, 4, 2, 1])
    t_time = c1.text_input("Time (UTC)", placeholder="14:00")
    t_event = c2.text_input("Event Description")
    t_actor = c3.text_input("Actor (System/Person)")
    
    if c4.button("Add Event", use_container_width=True) and t_time and t_event:
        st.session_state.timeline.append({"time": t_time, "event": t_event, "actor": t_actor})
        st.rerun()
        
    for i, ev in enumerate(st.session_state.timeline):
        st.markdown(f"- **{ev['time']}**: {ev['event']} *({ev['actor']})*")

with tab3:
    summary = st.text_area("Root Cause Summary", height=100)
    factors = st.text_area("Contributing Factors (one per line)", height=100)
    
    if st.button("Generate RCA Report", type="primary"):
        with st.spinner("Drafting RCA document..."):
            payload = {
                "title": title or "Untitled Incident",
                "incident_date": date.isoformat(),
                "incident_duration_minutes": duration,
                "severity": severity,
                "affected_systems": [s.strip() for s in systems.split(",")] if systems else [],
                "incident_description": description,
                "timeline_events": st.session_state.timeline,
                "root_cause_summary": summary,
                "contributing_factors": [f.strip() for f in factors.split('\n') if f.strip()]
            }
            
            res = client.generate_rca(payload)
            if "error" in res:
                st.error(res["message"])
            else:
                st.session_state.generated_rca = res["full_markdown"]
                st.success("RCA Generated! View it in the next tab.")

with tab4:
    if "generated_rca" in st.session_state:
        st.download_button("Download Markdown", st.session_state.generated_rca, file_name="RCA.md")
        st.markdown("---")
        st.markdown(st.session_state.generated_rca)
    else:
        st.info("Fill out the forms and generate the report in Tab 3.")
