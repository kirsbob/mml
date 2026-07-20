# Performance

## Database

- Indexes on frequently queried columns (fund_code, date, user_id)
- Connection pooling with SQLAlchemy (pool_size=10, max_overflow=20)
- Redis caching for frequently accessed data
- Alembic migrations for schema versioning

## Caching

- NavHistory: cache by fund_code + date range
- Market indices: cache by date
- Analysis results: cache until next analysis cycle
- Cache TTL: 300 seconds (configurable)

## AI

- Stream responses for long generation tasks
- Rate limiting on API calls
- Configurable model selection (light/heavy)
- Parallel agent execution where possible

## API

- Async endpoints
- Pagination for list endpoints
- Response compression
- Request timeout limits
