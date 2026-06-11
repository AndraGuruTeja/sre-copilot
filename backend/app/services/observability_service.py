import httpx
import structlog
from typing import Dict, List, Optional
from datetime import datetime
from langchain_google_genai import ChatGoogleGenerativeAI

from app.core.config import get_settings

logger = structlog.get_logger(__name__)

class ObservabilityService:
    def __init__(self):
        self.settings = get_settings()
        self.llm = ChatGoogleGenerativeAI(
            model=self.settings.GEMINI_MODEL,
            temperature=0.1,
            google_api_key=self.settings.GOOGLE_API_KEY
        )

    async def query_prometheus(self, promql: str, time: Optional[str] = None) -> dict:
        logger.info("Querying Prometheus", query=promql)
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                params = {"query": promql}
                if time:
                    params["time"] = time
                
                url = f"{self.settings.PROMETHEUS_URL}/api/v1/query"
                response = await client.get(url, params=params)
                
                if response.status_code == 200:
                    return response.json()
                else:
                    logger.warning("Prometheus returned non-200", status=response.status_code)
                    return self.get_mock_prometheus_data()
        except Exception as e:
            logger.error("Failed to query Prometheus", error=str(e))
            return self.get_mock_prometheus_data()

    async def get_active_alerts(self) -> List[dict]:
        logger.info("Fetching active alerts")
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                url = f"{self.settings.PROMETHEUS_URL}/api/v1/alerts"
                response = await client.get(url)
                
                if response.status_code == 200:
                    data = response.json()
                    return data.get("data", {}).get("alerts", [])
                else:
                    return self.get_mock_alerts()
        except Exception as e:
            logger.error("Failed to fetch alerts", error=str(e))
            return self.get_mock_alerts()

    async def query_loki_logs(self, query: str, start: str, end: str, limit: int = 100) -> List[dict]:
        logger.info("Querying Loki", query=query)
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                params = {
                    "query": query,
                    "start": start,
                    "end": end,
                    "limit": limit
                }
                url = f"{self.settings.LOKI_URL}/loki/api/v1/query_range"
                response = await client.get(url, params=params)
                
                if response.status_code == 200:
                    data = response.json()
                    result = data.get("data", {}).get("result", [])
                    logs = []
                    for stream in result:
                        labels = stream.get("stream", {})
                        for val in stream.get("values", []):
                            logs.append({
                                "timestamp": val[0],
                                "message": val[1],
                                "labels": labels
                            })
                    return logs
                else:
                    return self.get_mock_loki_logs()
        except Exception as e:
            logger.error("Failed to query Loki", error=str(e))
            return self.get_mock_loki_logs()

    async def explain_metric(self, metric_name: str, metric_value: float, labels: dict) -> str:
        prompt = f"Explain what the prometheus metric '{metric_name}' means. Current value is {metric_value}. Labels: {labels}. Is this value concerning?"
        try:
            response = await self.llm.ainvoke(prompt)
            return response.content
        except Exception as e:
            logger.error("LLM failed to explain metric", error=str(e))
            return "Failed to explain metric."

    async def correlate_alerts_with_logs(self, alerts: List[dict], logs: List[dict]) -> str:
        prompt = f"I have the following active Prometheus alerts:\n{alerts}\n\nAnd these recent logs:\n{logs}\n\nCan you correlate them and suggest a root cause?"
        try:
            response = await self.llm.ainvoke(prompt)
            return response.content
        except Exception as e:
            logger.error("LLM failed to correlate", error=str(e))
            return "Failed to correlate alerts and logs."

    def get_mock_prometheus_data(self) -> dict:
        return {
            "status": "success",
            "data": {
                "resultType": "vector",
                "result": [
                    {
                        "metric": {"__name__": "mock_metric", "job": "mock"},
                        "value": [datetime.utcnow().timestamp(), "42.0"]
                    }
                ]
            }
        }

    def get_mock_alerts(self) -> List[dict]:
        return [
            {
                "labels": {"alertname": "HighCPUUsage", "severity": "warning", "instance": "pod-123"},
                "annotations": {"description": "CPU usage is above 80%"},
                "state": "firing",
                "activeAt": datetime.utcnow().isoformat()
            }
        ]

    def get_mock_loki_logs(self) -> List[dict]:
        return [
            {
                "timestamp": str(int(datetime.utcnow().timestamp() * 1e9)),
                "message": "Mock log entry: Connection refused to database.",
                "labels": {"job": "backend"}
            }
        ]
