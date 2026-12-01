.PHONY: dev build up down seed test

dev:
	uvicorn api.main:app --reload --port 8000 & \
	cd web && npm run dev

build:
	docker compose build

up:
	docker compose up -d

down:
	docker compose down

seed:
	python scripts/generate_samples.py
	python -m api.seed

test:
	pytest api/tests -v
