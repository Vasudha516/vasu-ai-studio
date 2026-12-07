class ProviderError(Exception):
    """A problem with an AI provider. The message is safe to show to the user."""


class ProviderNotConfigured(ProviderError):
    """The provider needs credentials/settings that the site owner has not added yet."""
