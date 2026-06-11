import streamlit as st

def get_category_color(category: str) -> str:
    colors = {
        "KUBERNETES": "#007acc",
        "LINUX": "#339933",
        "AWS": "#ff9900",
        "AZURE": "#008ad7",
        "GCP": "#4285f4",
        "RUNBOOK": "#663399",
        "OTHER": "#555555"
    }
    return colors.get(category.upper(), "#555555")

def render_citation_badge(count: int):
    st.markdown(f"*{count} sources cited*", unsafe_allow_html=True)

def render_source_citations(sources: list):
    if not sources:
        return
        
    render_citation_badge(len(sources))
    with st.expander("View Sources"):
        for i, source in enumerate(sources):
            cat = source.get("category", "OTHER")
            color = get_category_color(cat)
            
            st.markdown(f"""
            <div style="border-left: 3px solid {color}; padding-left: 10px; margin-bottom: 10px;">
                <strong>Source {i+1}:</strong> {source.get('source_file', 'Unknown')} 
                <span style="background-color: {color}; color: white; padding: 2px 6px; border-radius: 4px; font-size: 0.8em;">{cat}</span><br/>
                <em>Similarity: {source.get('similarity_score', 0.0):.2f}</em>
            </div>
            """, unsafe_allow_html=True)
            st.info(source.get("content_snippet", ""))
