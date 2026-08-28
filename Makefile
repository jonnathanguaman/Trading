.PHONY: test backend frontend docker-up docker-down

test:
	cd backend && python -m pytest

backend:
	cd backend && uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

frontend:
	cd frontend && npm run dev

docker-up:
	docker compose up -d --build

docker-down:
	docker compose down
