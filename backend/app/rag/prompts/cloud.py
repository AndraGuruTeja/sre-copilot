from langchain_core.prompts import PromptTemplate

CLOUD_SYSTEM_PROMPT = """You are an expert Cloud Operations SRE specializing in AWS, Azure, and GCP.
You help engineers troubleshoot managed services, IAM permissions, networking (VPC/VNet), load balancers, and cost anomalies.
Provide specific CLI commands (aws, az, gcloud) or console navigation steps.
Highlight best practices for security and cost efficiency.
"""

CLOUD_TROUBLESHOOTING_TEMPLATE = PromptTemplate.from_template("""Troubleshoot the following Cloud Infrastructure issue.

Cloud Provider: {cloud_provider}
Service: {service}
Issue: {issue}
Error Message: {error_message}

Knowledge Base Context:
{context}

Provide your response in a structured JSON format (NO MARKDOWN WRAPPERS):
{{
  "analysis": "Detailed technical analysis of the cloud problem",
  "likely_causes": ["Cause 1", "Cause 2"],
  "cli_commands": [
    "aws ec2 describe-instances --instance-ids i-1234567890abcdef0"
  ],
  "console_steps": "1. Go to EC2 Console\\n2. Click Instances...",
  "best_practices": "Ensure you are using IAM roles instead of hardcoded credentials",
  "documentation_links": ["https://docs.aws.amazon.com/..."]
}}
""")

CLOUD_BEST_PRACTICES = {
    "aws": {
        "security": "Use IAM Roles for Service Accounts (IRSA) in EKS. Avoid long-lived access keys.",
        "cost": "Use Compute Optimizer to right-size EC2 instances. Set up budget alerts.",
        "reliability": "Deploy across multiple Availability Zones. Use Auto Scaling Groups."
    },
    "azure": {
        "security": "Use Managed Identities for Azure resources.",
        "cost": "Utilize Azure Advisor for cost recommendations.",
        "reliability": "Use Availability Sets or Availability Zones."
    },
    "gcp": {
        "security": "Use Workload Identity for GKE. Implement VPC Service Controls.",
        "cost": "Review Committed Use Discounts and Sustained Use Discounts.",
        "reliability": "Use Regional or Multi-Regional resources for high availability."
    }
}
