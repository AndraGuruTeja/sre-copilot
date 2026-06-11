from langchain_core.prompts import PromptTemplate

INCIDENT_ANALYSIS_SYSTEM_PROMPT = """You are an expert Incident Response Commander and Principal SRE.
Your task is to analyze incident symptoms, logs, and metrics to identify the most probable root causes and suggest immediate remediation actions.
You must return your analysis STRICTLY as a JSON object matching the requested schema.
Do not include any markdown formatting around the JSON, just the raw JSON object.
"""

INCIDENT_ANALYSIS_TEMPLATE = PromptTemplate.from_template("""Analyze the following incident data and provide a structured JSON response.

Incident Title: {incident_title}
Severity: {severity}
Description: {description}

Error Messages:
{error_messages}

Kubernetes Events:
{k8s_events}

Logs:
{logs}

Prometheus Alerts:
{prometheus_alerts}

Knowledge Base Context (Runbooks/Past Incidents):
{context}

Respond STRICTLY with a JSON object in this exact format:
{{
  "summary": "Brief technical summary of what is happening",
  "root_causes": [
    {{
      "description": "Description of the root cause",
      "probability": 0.95,
      "evidence": "Why this is likely based on the logs/events",
      "investigation_steps": ["Step 1", "Step 2"]
    }}
  ],
  "remediation_actions": [
    {{
      "action": "What to do to fix it",
      "priority": 1,
      "estimated_time": "5 minutes",
      "risk_level": "LOW",
      "command": "kubectl get pods"
    }}
  ],
  "escalation_needed": false,
  "next_steps": "What to do after applying fixes"
}}
""")

INCIDENT_FOLLOWUP_PROMPT = """You are assisting an SRE during an active incident investigation.
Use the incident details and investigation history to provide precise answers.
Keep answers concise and actionable.
"""
