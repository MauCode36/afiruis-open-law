.PHONY: help up down db-up seed backend-dev frontend-dev test lint

help:
	@echo "AFIRUIS — Open Law Bolivia (Comandos disponibles)"
	@echo ""
	@echo "  make up            Levanta todo el stack (PostgreSQL + Backend + Frontend) con Docker Compose"
	@echo "  make down          Detiene y elimina los contenedores de Docker Compose"
	@echo "  make db-up         Levanta únicamente PostgreSQL + pgvector (puerto 5434)"
	@echo "  make seed          Carga el mini-corpus boliviano de demostración (BM25)"
	@echo "  make backend-dev   Inicia el servidor FastAPI en modo desarrollo (puerto 8000)"
	@echo "  make frontend-dev  Inicia el servidor Vite en modo desarrollo (puerto 5173)"
	@echo "  make test          Ejecuta la suite de tests unitarios (excluye integración)"
	@echo "  make lint          Ejecuta ruff sobre el código del backend"

up:
	docker compose up -d --build

down:
	docker compose down

db-up:
	docker compose up -d postgres

seed:
	cd jurisprudencia-mcp && python scripts/seed_demo.py

backend-dev:
	cd jurisprudencia-mcp && uvicorn src.api.app:app --host 0.0.0.0 --port 8000 --reload

frontend-dev:
	cd frontend && npm run dev

test:
	cd jurisprudencia-mcp && pytest -m "not integration"

lint:
	cd jurisprudencia-mcp && ruff check src tests scripts/seed_demo.py
