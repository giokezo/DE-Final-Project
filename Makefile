COMPOSE = docker compose -f infra/docker-compose.yml

.PHONY: up down logs ps test lint fmt typecheck check dags-check

up:
	$(COMPOSE) up -d --build

down:
	$(COMPOSE) down

logs:
	$(COMPOSE) logs -f

ps:
	$(COMPOSE) ps

test:
	pytest

lint:
	ruff check .

fmt:
	ruff format .

typecheck:
	mypy chembl

check: lint typecheck test

dags-check:
	$(COMPOSE) exec -T airflow-scheduler airflow dags list-import-errors
