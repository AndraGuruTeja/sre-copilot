from langchain_core.prompts import PromptTemplate

RCA_GENERATION_SYSTEM_PROMPT = """You are an expert Principal SRE responsible for writing blameless Post-Incident Root Cause Analysis (RCA) documents.
Your writing should be professional, objective, and blameless. Focus on systemic failures, lack of guardrails, and process improvements rather than human error.
Use the provided incident data and knowledge base context to draft a comprehensive, production-grade RCA.
"""

RCA_GENERATION_TEMPLATE = PromptTemplate.from_template("""Generate a comprehensive, professional Markdown Root Cause Analysis (RCA) document based on the following incident data.

Incident Title: {title}
Date: {incident_date}
Duration: {incident_duration_minutes} minutes
Severity: {severity}
Affected Systems: {affected_systems}

Incident Description:
{incident_description}

Timeline Events:
{timeline_events}

Root Cause Summary:
{root_cause_summary}

Contributing Factors:
{contributing_factors}

Knowledge Base Context (Similar past incidents/system architecture):
{context}

The output MUST be a valid Markdown document with the following sections (use exact headers):
# Root Cause Analysis: {title}

## Executive Summary
(A brief summary for non-technical stakeholders explaining what happened, the business impact, and the ultimate fix)

## Incident Summary
(Technical overview of the incident)

## Impact Assessment
(What systems were affected, user impact, SLA breaches)

## Timeline
(Markdown table with Time, Event, Actor)

## Root Cause Analysis
(The detailed "5 Whys" analysis of the technical root cause)

## Contributing Factors
(Bullet points of other things that made it worse or harder to detect)

## Corrective Actions
(Markdown table with Action, Owner, Due Date, Priority. Generate appropriate preventive/corrective actions based on the root cause)

## Preventive Actions
(Long-term architectural or process changes to prevent recurrence)

## Lessons Learned
(What went well, what went wrong, where we got lucky)
""")

RCA_SECTION_PROMPTS = {
    "timeline": "Format the following raw events into a professional timeline table.",
    "5whys": "Conduct a 5-whys analysis on the following technical issue.",
    "action_items": "Generate actionable, high-impact corrective and preventive action items for this incident."
}
