.PHONY: dev backend frontend test lint eval format install-backend install-frontend docker-up

install-backend:
	cd backend && python -m pip install -e ".[dev]"

install-frontend:
	cd frontend && npm install

backend:
	cd backend && uvicorn astra.main:app --reload --port 8000

frontend:
	cd frontend && npm run dev

dev:
	@echo "Run in two terminals:"
	@echo "  make backend"
	@echo "  make frontend"

test:
	cd backend && pytest -q

lint:
	cd backend && ruff check src tests
	cd backend && mypy src tests

format:
	cd backend && ruff check --fix src tests
	cd backend && ruff format src tests

eval:
	cd backend && pytest -q tests/eval/test_eval_commands.py

docker-up:
	docker compose up --build
