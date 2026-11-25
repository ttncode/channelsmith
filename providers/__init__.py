"""Research providers: read-only adapters for competitor and trend data (design §2, principle 2)."""


class ProviderError(RuntimeError):
    """A provider could not answer: no key, quota spent, network or API error."""
