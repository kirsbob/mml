from __future__ import annotations

import os

import yaml

BASE = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", ".."))


def _read(path: str) -> str:
    with open(os.path.join(BASE, path), encoding="utf-8") as f:
        return f.read()


def test_docker_compose_yml():
    dc = yaml.safe_load(_read("docker-compose.yml"))
    assert "services" in dc
    assert set(dc["services"]) == {"api", "postgres", "redis"}

    api = dc["services"]["api"]
    assert api["build"]["dockerfile"] == "Dockerfile.dev"
    assert "postgres" in api["depends_on"]
    assert "redis" in api["depends_on"]
    assert "healthcheck" in api

    pg = dc["services"]["postgres"]
    assert pg["image"].startswith("postgres:16")
    assert "healthcheck" in pg

    redis = dc["services"]["redis"]
    assert redis["image"].startswith("redis:7")
    assert "healthcheck" in redis


def test_dockerfile_dev():
    content = _read("Dockerfile.dev")
    assert "curl" in content
    assert "--reload" in content
    assert "docker-entrypoint.sh" in content


def test_dockerfile():
    content = _read("Dockerfile")
    assert "docker-entrypoint.sh" in content
    assert "--reload" not in content


def test_docker_entrypoint():
    content = _read("docker-entrypoint.sh")
    assert "alembic upgrade head" in content
    assert "DATABASE_URL_SYNC" in content


def test_env_file():
    content = _read(".env")
    assert "DATABASE_URL=postgresql+asyncpg" in content
    assert "REDIS_URL=" in content
    assert "JWT_SECRET=" in content
    assert "APP_VERSION=1.0.0" in content
    assert "AI_PROVIDER=deepseek" in content
