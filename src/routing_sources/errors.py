"""Domain errors exposed by the build engine."""


class RoutingSourcesError(Exception):
    """Base error for expected routing-sources failures."""


class ManifestError(RoutingSourcesError):
    """A template manifest is malformed or unsupported."""


class BuildError(RoutingSourcesError):
    """A template cannot be rendered safely."""


class ValidationError(RoutingSourcesError):
    """Rendered output failed validation."""
