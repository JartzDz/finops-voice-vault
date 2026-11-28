class ProviderNotConfigured(RuntimeError):
    """Raised when an optional third-party integration has no API key."""


class ProviderRequestError(RuntimeError):
    """Raised when an upstream provider returns an invalid or failed response."""
