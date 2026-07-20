.PHONY: dev test lint clean build migrate

# Development
dev:
	uvicorn src.main:app --reload --host 0.0.0.0 --port 8000

dev-docker:
	docker compose up -d postgres redis
	uvicorn src.main:app --reload --host 0.0.0.0 --port 8000

# Testing
test:
	python -m pytest -x -q --tb=short -W error::sqlalchemy.exc.SAWarning

test-cov:
	python -m pytest --cov=src --cov-report=term --cov-report=html -x -q

test-file:
	python -m pytest $(file) -x --tb=short -q

# Lint
lint:
	ruff check src/ tests/
	mypy src/ --ignore-missing-imports || true

# Database
migrate:
	python -m scripts.run_migration

migrate-new:
	python -m scripts.generate_migration

# Docker
docker-build:
	docker compose build

docker-up:
	docker compose up -d

docker-down:
	docker compose down

docker-prod:
	docker compose -f docker-compose.prod.yml up -d

docker-prod-build:
	docker compose -f docker-compose.prod.yml build

# Production
prod-check:
	python -m pytest tests/test_deploy/ -x -q

# Clean
clean:
	rm -rf __pycache__ .pytest_cache htmlcov .coverage
	rm -rf src/**/__pycache__ tests/**/__pycache__
	rm -rf .mypy_cache .ruff_cache
