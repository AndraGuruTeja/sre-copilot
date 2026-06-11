.PHONY: help install dev-backend dev-frontend build up down logs clean k8s-deploy k8s-delete test lint format

help:
	@echo "Available commands:"
	@echo "  install      - Install dependencies for backend and frontend"
	@echo "  dev-backend  - Run FastAPI backend locally"
	@echo "  dev-frontend - Run Streamlit frontend locally"
	@echo "  build        - Build Docker images"
	@echo "  up           - Start all services with Docker Compose"
	@echo "  down         - Stop all services"
	@echo "  logs         - Tail Docker Compose logs"
	@echo "  clean        - Remove all containers and volumes"
	@echo "  test         - Run pytest"

install:
	pip install -r backend/requirements.txt
	pip install -r frontend/requirements.txt

dev-backend:
	cd backend && uvicorn app.main:app --reload --port 8000

dev-frontend:
	cd frontend && streamlit run app.py --server.port 8501

build:
	docker-compose -f infrastructure/docker/docker-compose.yml build

up:
	docker-compose -f infrastructure/docker/docker-compose.yml up -d

down:
	docker-compose -f infrastructure/docker/docker-compose.yml down

logs:
	docker-compose -f infrastructure/docker/docker-compose.yml logs -f

clean:
	docker-compose -f infrastructure/docker/docker-compose.yml down -v --remove-orphans

test:
	pytest backend/tests/ -v

lint:
	ruff check backend/ frontend/
	mypy backend/app/

format:
	ruff format backend/ frontend/

k8s-deploy:
	kubectl apply -f infrastructure/kubernetes/

k8s-delete:
	kubectl delete -f infrastructure/kubernetes/
