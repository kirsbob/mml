# Deployment

## Production

```bash
docker compose -f docker-compose.yml up -d
```

## Development

```bash
# Start infrastructure
docker compose up -d postgres redis

# Start API with hot reload
uvicorn src.main:app --reload --host 0.0.0.0 --port 8000
```

## Environment Variables

See `.env.example` for all required variables.

## Database Migrations

```bash
# Generate migration
alembic revision --autogenerate -m "description"

# Apply migration
alembic upgrade head

# Rollback
alembic downgrade -1
```

## Health Check

```
GET /api/v1/system/health
```

## Monitoring

- System metrics: `/api/v1/system/metrics`
- System logs: `/api/v1/system/logs`
- Log files: `logs/fundpilot_*.log`
