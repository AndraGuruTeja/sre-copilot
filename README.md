# 🤖 AI-Powered SRE Copilot

[![Python Version](https://img.shields.io/badge/python-3.11-blue.svg)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.111-00a393.svg)](https://fastapi.tiangolo.com)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.35-FF4B4B.svg)](https://streamlit.io)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

An enterprise-ready AI assistant designed for Site Reliability Engineers (SRE), DevOps, and Platform Engineers to diagnose infrastructure issues, analyze incidents, and automate Root Cause Analysis (RCA).

## ✨ Features

- **💬 Context-Aware Chat**: Streaming chat assistant powered by LangChain and Google Gemini, utilizing Retrieval-Augmented Generation (RAG) over your internal runbooks.
- **🚨 Incident Analyzer**: Automatically parses error logs, K8s events, and metrics to identify root causes and suggest remediation commands.
- **📋 Automated RCA Generation**: Generates comprehensive, blameless Post-Incident Reports in Markdown format.
- **📚 Knowledge Base Ingestion**: Processes PDFs, Markdown, JSON, and raw text into ChromaDB for semantic search.
- **📊 Observability Integration**: Native integration with Prometheus and Loki for live metrics and log correlation.

## 🏗️ Architecture

- **Backend**: FastAPI, LangChain, Google Gemini API, ChromaDB
- **Frontend**: Streamlit
- **Observability**: Prometheus, Grafana, Loki
- **Infrastructure**: Docker Compose (Local), Kubernetes (Production)

## 🚀 Quick Start

1. **Clone the repository**
2. **Configure Environment**
   ```bash
   cp .env.example .env
   # Add your Google Gemini API Key to .env
   ```
3. **Run with Docker Compose**
   ```bash
   make up
   ```

### Access Points

| Service | URL |
|---------|-----|
| Frontend UI | http://localhost:8501 |
| Backend API | http://localhost:8000/docs |
| Grafana | http://localhost:3000 |
| Prometheus | http://localhost:9090 |

## 🛠️ Local Development

To run locally without Docker:
```bash
# Install dependencies
make install

# Start Backend (Terminal 1)
make dev-backend

# Start Frontend (Terminal 2)
make dev-frontend
```

## 📜 License
MIT
