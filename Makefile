.PHONY: install test coverage lint typecheck audit build-web check run docker-build docker-up

PYTHON ?= python3

install:
	$(PYTHON) -m pip install -r requirements-dev.txt
	cd web && npm ci

lint:
	$(PYTHON) -m ruff check .
	cd web && npm run lint

typecheck:
	$(PYTHON) -m mypy .
	cd web && npm run typecheck

audit:
	$(PYTHON) -m pip_audit -r requirements.txt
	cd web && npm audit --audit-level=moderate

test:
	$(PYTHON) -m pytest tests

coverage:
	$(PYTHON) -m pytest --cov --cov-report=term-missing tests

build-web:
	cd web && npm run build

check: lint typecheck audit coverage build-web

run:
	$(PYTHON) app.py --browser --port 8765

docker-build:
	docker build -t chess-trainer .

docker-up:
	docker compose up --build
