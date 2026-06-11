import streamlit as st
from utils.session import init_session_state, get_client

st.set_page_config(page_title="Knowledge Base", page_icon="📚", layout="wide")
init_session_state()
client = get_client()

st.title("📚 Knowledge Base")
st.markdown("Ingest documentation to empower the SRE Copilot context.")

stats = client.get_kb_stats()
if "error" not in stats:
    c1, c2, c3 = st.columns(3)
    c1.metric("Total Chunks in Vector Store", stats.get("total_chunks", 0))
    c2.metric("Collections", 1)

tab1, tab2, tab3, tab4 = st.tabs(["Upload Files", "Ingest URL", "Ingest Text", "Search KB"])

with tab1:
    uploaded_files = st.file_uploader("Upload Runbooks, Logs, or Docs (.md, .txt, .pdf, .json)", accept_multiple_files=True)
    category = st.selectbox("Document Category", ["KUBERNETES", "LINUX", "AWS", "AZURE", "GCP", "RUNBOOK", "OTHER"])
    tags = st.text_input("Tags (comma separated)")
    
    if st.button("Process & Ingest Files"):
        if uploaded_files:
            for f in uploaded_files:
                with st.spinner(f"Ingesting {f.name}..."):
                    res = client.ingest_file(f.getvalue(), f.name, category, [t.strip() for t in tags.split(",") if t.strip()])
                    if "error" in res:
                        st.error(f"Failed {f.name}: {res['message']}")
                    else:
                        st.success(f"Ingested {f.name} ({res.get('chunks_created')} chunks)")
        else:
            st.warning("Select files first.")

with tab2:
    url = st.text_input("URL to ingest")
    url_cat = st.selectbox("Category", ["KUBERNETES", "LINUX", "AWS", "AZURE", "GCP", "RUNBOOK", "OTHER"], key="url_cat")
    if st.button("Ingest URL"):
        with st.spinner("Fetching and ingesting..."):
            res = client.ingest_url(url, url_cat, [])
            if "error" in res:
                st.error(res["message"])
            else:
                st.success(f"Ingested ({res.get('chunks_created')} chunks)")

with tab3:
    doc_name = st.text_input("Document Name")
    text_content = st.text_area("Paste Content Here", height=200)
    text_cat = st.selectbox("Category", ["KUBERNETES", "LINUX", "AWS", "AZURE", "GCP", "RUNBOOK", "OTHER"], key="text_cat")
    
    if st.button("Ingest Text"):
        with st.spinner("Ingesting..."):
            res = client.ingest_text(text_content, doc_name or "Pasted Text", text_cat, [])
            if "error" in res:
                st.error(res["message"])
            else:
                st.success(f"Ingested ({res.get('chunks_created')} chunks)")

with tab4:
    query = st.text_input("Search Query")
    top_k = st.slider("Results", 1, 20, 5)
    if st.button("Search"):
        with st.spinner("Searching..."):
            results = client.search_kb(query, top_k)
            if results and not "error" in results:
                for res in results:
                    st.markdown(f"**{res.get('source_file')}** (Score: {res.get('similarity_score', 0):.2f})")
                    st.info(res.get('content'))
