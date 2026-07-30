COMPOSE = docker compose -f infra/docker-compose.yml

.PHONY: up down logs ps test lint fmt typecheck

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
