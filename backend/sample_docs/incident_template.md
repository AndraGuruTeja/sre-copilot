# Post-Incident Root Cause Analysis (RCA)

## Incident Metadata
* **Incident ID:** INC-2024-XXXX
* **Title:** [Brief description of the incident]
* **Date:** YYYY-MM-DD
* **Duration:** [X] hours [Y] minutes
* **Severity:** [SEV-1 / SEV-2 / SEV-3]
* **Incident Commander:** [Name]
* **Lead Investigator:** [Name]

---

## 1. Executive Summary
*A brief summary for non-technical stakeholders.*
* **What happened:** [High-level summary of the issue]
* **Business Impact:** [Who was affected, financial/reputational impact]
* **Resolution:** [How the issue was ultimately fixed]

## 2. Impact Assessment
* **Services Affected:** [List of services]
* **User Impact:** [Number/percentage of users affected, specific features broken]
* **SLA Breach:** [Yes/No]

## 3. Timeline
*All times in UTC.*

| Time | Event | Actor |
|---|---|---|
| 10:00 | Alert triggered for High Latency | Prometheus |
| 10:05 | On-call engineer acknowledged alert | Alice |
| 10:15 | Incident declared, SEV-1 | Alice |
| 10:30 | Identified bad deployment | Bob |
| 10:45 | Rollback initiated | Bob |
| 11:00 | Service fully restored | System |

## 4. Root Cause Analysis (5 Whys)
*Focus on systemic failures, not human error.*

1. **Why did the service go down?** Because the database connections were exhausted.
2. **Why were the connections exhausted?** Because the new deployment introduced a connection leak.
3. **Why did the deployment introduce a leak?** Because the connection pool wasn't closed in the error handling block.
4. **Why wasn't this caught in testing?** Because our integration tests don't simulate error conditions.
5. **Why don't we test error conditions?** Because we lack a fault-injection testing framework.

**Root Cause:** Lack of fault-injection testing allowed a connection leak in an error path to reach production.

## 5. Contributing Factors
*What made this worse or harder to mitigate?*
* The alert fired 10 minutes late due to a misconfigured Prometheus evaluation interval.
* The runbook for this service was outdated, causing the on-call engineer to spend 15 minutes trying deprecated commands.

## 6. Corrective and Preventive Actions (CAPA)

| Action Item | Owner | Priority | Due Date | Status |
|---|---|---|---|---|
| Fix connection leak in the code | [Dev Team] | P0 | [Date] | Done |
| Update runbook with new troubleshooting steps | [SRE Team] | P1 | [Date] | To Do |
| Implement fault-injection in CI pipeline | [QA Team] | P2 | [Date] | To Do |
| Fix Prometheus evaluation interval | [SRE Team] | P1 | [Date] | Done |

## 7. Lessons Learned
* **What went well:** The rollback process was fast and effective.
* **What went wrong:** Alerting was delayed; documentation was stale.
* **Where we got lucky:** The incident happened during off-peak hours, minimizing user impact.
