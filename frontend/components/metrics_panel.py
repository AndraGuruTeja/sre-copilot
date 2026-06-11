import streamlit as st
import pandas as pd
import plotly.express as px

def render_system_metrics(metrics: dict):
    cols = st.columns(len(metrics))
    for i, (key, value) in enumerate(metrics.items()):
        with cols[i]:
            st.metric(label=key, value=value)

def render_alerts_panel(alerts: list):
    st.subheader("Active Alerts")
    if not alerts:
        st.success("No active alerts.")
        return
        
    for alert in alerts:
        labels = alert.get("labels", {})
        severity = labels.get("severity", "info").lower()
        color = "red" if severity == "critical" else "orange" if severity == "warning" else "blue"
        
        st.markdown(f"""
        <div style="border-left: 4px solid {color}; padding: 10px; margin-bottom: 10px; background-color: rgba(255,255,255,0.05);">
            <strong>{labels.get('alertname', 'Unknown Alert')}</strong> 
            <span style="float: right; color: {color};">{severity.upper()}</span><br/>
            <small>{alert.get('annotations', {}).get('description', '')}</small><br/>
            <small style="color: #888;">Instance: {labels.get('instance', 'N/A')}</small>
        </div>
        """, unsafe_allow_html=True)

def render_prometheus_chart(data: dict, title: str):
    if not data or data.get("status") != "success":
        st.warning("No data to display.")
        return
        
    results = data.get("data", {}).get("result", [])
    if not results:
        st.info("Query returned empty result.")
        return
        
    # Simplified parsing for demo
    chart_data = []
    for res in results:
        metric_name = res.get("metric", {}).get("__name__", "value")
        for val in res.get("values", []):
            chart_data.append({
                "Time": pd.to_datetime(val[0], unit='s'),
                "Value": float(val[1]),
                "Metric": metric_name
            })
            
    if chart_data:
        df = pd.DataFrame(chart_data)
        fig = px.line(df, x="Time", y="Value", color="Metric", title=title)
        fig.update_layout(template="plotly_dark", margin=dict(l=0, r=0, t=40, b=0))
        st.plotly_chart(fig, use_container_width=True)

def render_log_stream(logs: list):
    st.subheader("Log Stream")
    if not logs:
        st.info("No logs found.")
        return
        
    log_text = ""
    for log in logs:
        try:
            ts = pd.to_datetime(int(log["timestamp"]) / 1e9, unit='s').strftime('%Y-%m-%d %H:%M:%S')
        except:
            ts = log["timestamp"]
        log_text += f"[{ts}] {log['message']}\n"
        
    st.code(log_text, language="log")
