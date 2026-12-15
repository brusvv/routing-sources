"""Canonical, target-neutral representation of source matchers.

A SourceRule records what a source line matches and where it came from. Target
adapters decide how that matcher is represented in a client-native config.
"""

from __future__ import annotations

import ipaddress
from dataclasses import dataclass
from enum import Enum
from typing import Iterable

from .errors import BuildError


class Matcher(str, Enum):
    """Matcher types shared by the routing-source adapters."""

    DOMAIN_SUFFIX = "domain_suffix"
    DOMAIN = "domain"
    DOMAIN_REGEX = "domain_regex"
    IP_CIDR = "ip_cidr"


@dataclass(frozen=True, slots=True)
class SourceRule:
    """A parsed source record with stable provenance."""

    matcher: Matcher
    value: str
    source: str
    line: int
    normalized_value: str | None = None

    @property
    def location(self) -> str:
        return f"{self.source}:{self.line}"

    def as_xray_domain(self) -> str:
        """Serialize a domain matcher in Xray's source-list syntax."""
        prefixes = {
            Matcher.DOMAIN_SUFFIX: "domain",
            Matcher.DOMAIN: "full",
            Matcher.DOMAIN_REGEX: "regexp",
        }
        try:
            prefix = prefixes[self.matcher]
        except KeyError as exc:
            raise BuildError(
                f"Cannot serialize {self.matcher.value} as an Xray domain matcher "
                f"({self.location})"
            ) from exc
        return f"{prefix}:{self.value}"

    def as_xray_ip(self) -> str:
        """Serialize an IP matcher using the source's original CIDR spelling."""
        if self.matcher is not Matcher.IP_CIDR:
            raise BuildError(
                f"Cannot serialize {self.matcher.value} as an Xray IP matcher "
                f"({self.location})"
            )
        return self.value

    def as_cidr(self) -> str:
        """Return the canonical CIDR form for targets that require normalization."""
        if self.matcher is not Matcher.IP_CIDR:
            raise BuildError(
                f"Cannot serialize {self.matcher.value} as a CIDR ({self.location})"
            )
        return self.normalized_value or self.value


_DOMAIN_PREFIXES = {
    "domain": Matcher.DOMAIN_SUFFIX,
    "full": Matcher.DOMAIN,
    "regexp": Matcher.DOMAIN_REGEX,
}


def parse_domain_line(entry: str, source: str, line: int = 1) -> SourceRule:
    """Parse one Xray-compatible domain matcher into the canonical model."""
    prefix, separator, value = entry.partition(":")
    if not separator or prefix not in _DOMAIN_PREFIXES:
        raise BuildError(
            f"Unsupported domain matcher at {source}:{line}: {entry}"
        )
    if not value or value != value.strip():
        raise BuildError(f"Empty or malformed domain matcher at {source}:{line}: {entry}")
    if any(character in value for character in "\r\n"):
        raise BuildError(f"Malformed domain matcher at {source}:{line}: {entry}")
    return SourceRule(
        matcher=_DOMAIN_PREFIXES[prefix],
        value=value,
        source=source,
        line=line,
    )


def parse_ip_line(entry: str, source: str, line: int = 1) -> SourceRule:
    """Validate one CIDR and retain both its original and canonical spelling."""
    try:
        network = ipaddress.ip_network(entry, strict=False)
    except ValueError as exc:
        raise BuildError(f"Invalid CIDR at {source}:{line}: {entry}") from exc
    return SourceRule(
        matcher=Matcher.IP_CIDR,
        value=entry,
        source=source,
        line=line,
        normalized_value=str(network),
    )


def _content_lines(content: str | Iterable[str]) -> list[tuple[int, str]]:
    raw_lines = content.splitlines() if isinstance(content, str) else list(content)
    return [
        (line_number, stripped)
        for line_number, raw in enumerate(raw_lines, start=1)
        if (stripped := raw.strip()) and not stripped.startswith("#")
    ]


def parse_domain_source(content: str | Iterable[str], source: str) -> list[SourceRule]:
    """Parse a complete domain source while preserving original line numbers."""
    return [
        parse_domain_line(entry, source, line_number)
        for line_number, entry in _content_lines(content)
    ]


def parse_ip_source(content: str | Iterable[str], source: str) -> list[SourceRule]:
    """Parse a complete CIDR source while preserving original line numbers."""
    return [
        parse_ip_line(entry, source, line_number)
        for line_number, entry in _content_lines(content)
    ]
