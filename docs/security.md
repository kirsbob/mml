# Security

## API Security

- JWT authentication for all API endpoints
- Password hashing with bcrypt
- Rate limiting per user
- CORS configured for allowed origins only

## Data Security

- API keys stored in environment variables, never in code
- Database credentials managed via .env
- No secrets in git repository

## AI Security

- AI agents never execute trades directly
- All recommendations require human review
- Risk checks mandatory before any suggestion

## Audit

- All operations logged to system_logs table
- AI agent actions logged with full context
- User actions tracked with IP and timestamp
