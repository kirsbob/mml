# Coding Style

## Python

- PEP 8 compliant
- Type annotations on all functions
- Max line length: 100 characters
- Use `from __future__ import annotations` in all files

## Architecture Rules

### Clean Architecture
- **API** layer: validation, auth, call service, return response only
- **Service** layer: business logic only
- **Repository** layer: database access only
- **Adapter** layer: third-party API integration only
- **Domain** layer: entities and business rules only
- **Core** layer: config, logging, exceptions, DI only

### Prohibited
- Business logic in API endpoints
- Direct DB access in Service layer
- Cross-layer calls (e.g., API directly calling Repository)
- Global instances (use DI container)

## Dependency Injection

```python
# Good
class FundService:
    def __init__(self, repo: FundRepository, llm: LLMProvider) -> None:
        self._repo = repo
        self._llm = llm

# Bad
class FundService:
    def __init__(self) -> None:
        self._repo = FundRepository()  # direct instantiation
```

## Testing

- All services must support mocking via DI
- Test coverage > 80%
- Async tests with pytest-asyncio

## Git Commit Convention

```
feat: new feature
fix: bug fix
docs: documentation
test: tests
refactor: code refactoring
perf: performance improvement
style: code style change
build: build system
ci: CI configuration
```

## Token Saving

- Never regenerate existing files
- Output only new/modified files, diff, or patch
- Reuse existing code patterns
