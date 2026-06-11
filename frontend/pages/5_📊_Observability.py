import streamlit as st
from utils.session import init_session_state, get_client
from components.metrics_panel import render_alerts_panel, render_prometheus_chart, render_log_stream

st.set_page_config(page_title="Observability", page_icon="📊", layout="wide")
init_session_state()
client = get_client()

st.title("📊 Observability Integration")

c1, c2, c3 = st.columns(3)
c1.success("🟢 Prometheus Connected")
c2.success("🟢 Loki Connected")
c3.info("🔗 Grafana Dashboard")

st.markdown("---")
alerts = client.get_alerts()
render_alerts_panel(alerts)

st.markdown("---")
st.subheader("Prometheus Query (PromQL)")
c1, c2 = st.columns([3, 1])
query = c1.text_input("Query", "rate(request_count_total[5m])")
if c2.button("Run PromQL", use_container_width=True):
    with st.spinner("Querying..."):
        res = client.query_prometheus(query)
        if "error" in res:
            st.error(res["message"])
        else:
            render_prometheus_chart(res, "Query Results")

st.markdown("---")
st.subheader("Loki Logs (LogQL)")
lc1, lc2, lc3 = st.columns([3, 1, 1])
log_query = lc1.text_input("Log Query", '{job="sre-copilot"} |~ "error"')
limit = lc2.number_input("Limit", min_value=10, value=50)
if lc3.button("Run LogQL", use_container_width=True):
    with st.spinner("Querying..."):
        logs = client.get_logs(log_query, limit=limit)
        if type(logs) is dict and "error" in logs:
            st.error(logs["message"])
        else:
            render_log_stream(logs)
