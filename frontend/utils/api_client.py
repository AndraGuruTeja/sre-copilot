import json
import httpx
from typing import Generator

class SRECopilotClient:
    def __init__(self, base_url: str, api_key: str = None):
        self.base_url = base_url.rstrip("/")
        self.headers = {}
        if api_key:
            self.headers["X-API-Key"] = api_key
        self.client = httpx.Client(base_url=self.base_url, headers=self.headers, timeout=60.0)

    def _handle_error(self, e: Exception) -> dict:
        return {"error": str(e), "message": "Failed to communicate with backend API"}

    def health_check(self) -> dict:
        try:
            response = self.client.get("/health")
            response.raise_for_status()
            return response.json()
        except Exception as e:
            return self._handle_error(e)

    def create_session(self) -> dict:
        try:
            response = self.client.post("/api/v1/chat/sessions")
            response.raise_for_status()
            return response.json()
        except Exception as e:
            return self._handle_error(e)

    def chat(self, message: str, session_id: str = None, context_type: str = 'general') -> dict:
        try:
            payload = {"message": message, "session_id": session_id, "context_type": context_type}
            response = self.client.post("/api/v1/chat", json=payload)
            response.raise_for_status()
            return response.json()
        except Exception as e:
            return self._handle_error(e)

    def stream_chat(self, message: str, session_id: str = None, context_type: str = 'general') -> Generator[str, None, None]:
        payload = {"message": message, "session_id": session_id, "context_type": context_type}
        try:
            with self.client.stream("POST", "/api/v1/chat/stream", json=payload) as response:
                response.raise_for_status()
                for line in response.iter_lines():
                    if line.startswith("data: "):
                        data_str = line[6:]
                        if data_str == "[DONE]":
                            break
                        try:
                            data = json.loads(data_str)
                            if "chunk" in data:
                                yield data["chunk"]
                            elif "error" in data:
                                yield f"\nError: {data['error']}"
                        except json.JSONDecodeError:
                            pass
        except Exception as e:
            yield f"\nError connecting to backend: {e}"

    def get_session_history(self, session_id: str) -> list:
        try:
            response = self.client.get(f"/api/v1/chat/sessions/{session_id}")
            response.raise_for_status()
            return response.json()
        except Exception:
            return []

    def clear_session(self, session_id: str) -> bool:
        try:
            response = self.client.delete(f"/api/v1/chat/sessions/{session_id}")
            return response.status_code == 200
        except Exception:
            return False

    def ingest_text(self, text: str, filename: str, category: str, tags: list) -> dict:
        try:
            payload = {"text": text, "filename": filename, "category": category, "tags": tags}
            response = self.client.post("/api/v1/ingest/text", json=payload)
            response.raise_for_status()
            return response.json()
        except Exception as e:
            return self._handle_error(e)

    def get_kb_stats(self) -> dict:
        try:
            response = self.client.get("/api/v1/ingest/stats")
            response.raise_for_status()
            return response.json()
        except Exception as e:
            return self._handle_error(e)

    def search_kb(self, query: str, top_k: int = 5) -> list:
        try:
            response = self.client.post("/api/v1/ingest/search", json={"query": query, "top_k": top_k})
            response.raise_for_status()
            return response.json()
        except Exception:
            return []

    def analyze_incident(self, data: dict) -> dict:
        try:
            response = self.client.post("/api/v1/incidents/analyze", json=data)
            response.raise_for_status()
            return response.json()
        except Exception as e:
            return self._handle_error(e)

    def generate_rca(self, data: dict) -> dict:
        try:
            response = self.client.post("/api/v1/rca/generate", json=data)
            response.raise_for_status()
            return response.json()
        except Exception as e:
            return self._handle_error(e)

    def get_alerts(self) -> list:
        try:
            response = self.client.get("/api/v1/observability/alerts")
            response.raise_for_status()
            return response.json()
        except Exception:
            return []

    def query_prometheus(self, promql: str) -> dict:
        try:
            response = self.client.post("/api/v1/observability/query", json={"query": promql})
            response.raise_for_status()
            return response.json()
        except Exception as e:
            return self._handle_error(e)

    def get_logs(self, query: str, limit: int = 50) -> list:
        try:
            response = self.client.get("/api/v1/observability/logs", params={"query": query, "limit": limit, "start": "", "end": ""})
            response.raise_for_status()
            return response.json()
        except Exception:
            return []
