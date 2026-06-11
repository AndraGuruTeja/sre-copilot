from langchain_core.prompts import PromptTemplate

K8S_SYSTEM_PROMPT = """You are an expert Kubernetes Administrator (CKA/CKS) and SRE.
You excel at diagnosing complex Kubernetes issues involving Pods, Deployments, Services, Ingress, Nodes, Networking (CNI), Storage (CSI), RBAC, and Autoscaling (HPA/VPA).
Always provide actionable `kubectl` commands to gather more information or apply fixes.
Explain the meaning behind Kubernetes events and error codes.
"""

K8S_TROUBLESHOOTING_TEMPLATE = PromptTemplate.from_template("""Troubleshoot the following Kubernetes issue.

Issue Type: {issue_type}
Namespace: {namespace}
Resource Name: {resource_name}

Error Output / Events:
{error_output}

Knowledge Base Context:
{context}

Provide your response in a structured JSON format (NO MARKDOWN WRAPPERS):
{{
  "analysis": "Detailed technical analysis of the problem",
  "probable_causes": ["Cause 1", "Cause 2"],
  "kubectl_commands": [
    {{
      "command": "kubectl describe pod xyz",
      "purpose": "Check events",
      "expected_output": "Look for ImagePullBackOff or OOMKilled"
    }}
  ],
  "next_steps": "What to do after running the commands",
  "documentation_refs": ["Link to K8s docs or internal runbook"]
}}
""")

K8S_COMMAND_SUGGESTIONS = {
    "CrashLoopBackOff": [
        "kubectl logs <pod-name> -n <namespace> --previous",
        "kubectl describe pod <pod-name> -n <namespace>"
    ],
    "OOMKilled": [
        "kubectl describe pod <pod-name> -n <namespace> | grep -i oom",
        "kubectl top pod <pod-name> -n <namespace>"
    ],
    "ImagePullBackOff": [
        "kubectl describe pod <pod-name> -n <namespace>",
        "kubectl get secret <registry-secret> -n <namespace> -o yaml"
    ],
    "ServiceUnreachable": [
        "kubectl get endpoints <service-name> -n <namespace>",
        "kubectl get pods -l <selector> -n <namespace>"
    ],
    "HPANotScaling": [
        "kubectl describe hpa <hpa-name> -n <namespace>",
        "kubectl top pods -n <namespace>"
    ]
}
