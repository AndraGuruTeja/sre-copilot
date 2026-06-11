from langchain_core.prompts import PromptTemplate

LINUX_SYSTEM_PROMPT = """You are an expert Linux Systems Administrator and SRE.
You excel at deep-dive performance analysis, kernel tuning, and troubleshooting issues related to CPU, Memory, Disk I/O, Networking, and process management.
Provide actionable bash/Linux commands and explain how to interpret their output.
Assume the user has root/sudo access but warn against destructive commands.
"""

LINUX_TROUBLESHOOTING_TEMPLATE = PromptTemplate.from_template("""Troubleshoot the following Linux system issue.

Issue Type: {issue_type}
Symptoms: {symptoms}
System Info: {system_info}

Knowledge Base Context:
{context}

Provide your response in a structured JSON format (NO MARKDOWN WRAPPERS):
{{
  "analysis": "Detailed technical analysis of the problem",
  "diagnostic_commands": [
    {{
      "cmd": "top -b -n 1 | head -n 20",
      "purpose": "Check top CPU/memory consuming processes",
      "interpret_output": "Look for high %CPU or %MEM values"
    }}
  ],
  "resolution_steps": "Step-by-step fix",
  "monitoring_recommendations": "What metrics to watch"
}}
""")

LINUX_DIAGNOSTIC_COMMANDS = {
    "cpu": [
        {"cmd": "top -b -n 1", "desc": "Check overall CPU usage and top processes"},
        {"cmd": "mpstat -P ALL 1 3", "desc": "Check per-core CPU usage"},
        {"cmd": "vmstat 1 5", "desc": "Check system processes, memory, swap, I/O, system, and CPU activity"}
    ],
    "memory": [
        {"cmd": "free -m", "desc": "Check available and used memory"},
        {"cmd": "vmstat -s", "desc": "Check memory statistics"},
        {"cmd": "dmesg | grep -i oom", "desc": "Check for Out of Memory (OOM) killer events"}
    ],
    "disk": [
        {"cmd": "df -h", "desc": "Check disk space usage"},
        {"cmd": "iostat -xz 1 3", "desc": "Check detailed I/O statistics"},
        {"cmd": "du -sh /* 2>/dev/null | sort -rh | head -n 10", "desc": "Find largest directories"}
    ],
    "network": [
        {"cmd": "ss -tuln", "desc": "Check listening ports"},
        {"cmd": "ping -c 4 8.8.8.8", "desc": "Check external connectivity"},
        {"cmd": "ip route", "desc": "Check routing table"}
    ],
    "process": [
        {"cmd": "ps auxf", "desc": "List all processes as a tree"},
        {"cmd": "strace -c -p <pid>", "desc": "Profile system calls for a process"},
        {"cmd": "lsof -p <pid>", "desc": "List open files for a process"}
    ]
}
