"""Safe failures shared by provider clients."""


class ProviderError(Exception):
    category = "provider"
    message = "Provider request failed."

    def __init__(self, message: str | None = None):
        super().__init__(message or self.message)


class ProviderConfigurationError(ProviderError):
    category = "configuration"
    message = "Check provider settings in backend/.env."


class ProviderAuthenticationError(ProviderError):
    category = "authentication"
    message = "Access denied. Check credentials and account permissions."


class ProviderRateLimitError(ProviderError):
    category = "rate_limit"
    message = "Quota exceeded. Check limits and retry later."


class ProviderTimeoutError(ProviderError):
    category = "timeout"
    message = "Provider timed out. Check connectivity or increase the timeout."


class ProviderUnavailableError(ProviderError):
    category = "unavailable"
    message = "Provider unavailable. Check network access and retry later."


class ProviderResponseError(ProviderError):
    category = "response"
    message = "Unexpected provider response. Check request parameters and format."
