from __future__ import annotations


class FundPilotError(Exception):
    """Base exception for FundPilot AI."""

    def __init__(self, message: str, code: str = "UNKNOWN_ERROR") -> None:
        self.message = message
        self.code = code
        super().__init__(message)


class NotFoundError(FundPilotError):
    def __init__(self, entity: str, entity_id: str | int) -> None:
        super().__init__(
            message=f"{entity} not found: {entity_id}",
            code="NOT_FOUND",
        )


class ValidationError(FundPilotError):
    def __init__(self, message: str) -> None:
        super().__init__(message=message, code="VALIDATION_ERROR")


class AuthenticationError(FundPilotError):
    def __init__(self, message: str = "Authentication failed") -> None:
        super().__init__(message=message, code="AUTHENTICATION_ERROR")


class AuthorizationError(FundPilotError):
    def __init__(self, message: str = "Permission denied") -> None:
        super().__init__(message=message, code="AUTHORIZATION_ERROR")


class DataSourceError(FundPilotError):
    def __init__(self, source: str, detail: str = "") -> None:
        super().__init__(
            message=f"Data source error [{source}]: {detail}",
            code="DATA_SOURCE_ERROR",
        )


class AIProviderError(FundPilotError):
    def __init__(self, provider: str, detail: str = "") -> None:
        super().__init__(
            message=f"AI provider error [{provider}]: {detail}",
            code="AI_PROVIDER_ERROR",
        )


class ConfigError(FundPilotError):
    def __init__(self, message: str) -> None:
        super().__init__(message=message, code="CONFIG_ERROR")
