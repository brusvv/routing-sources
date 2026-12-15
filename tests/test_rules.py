from pathlib import Path

import pytest

from routing_sources.errors import BuildError
from routing_sources.rules import Matcher, parse_domain_source, parse_ip_source


def test_domain_source_parser_returns_typed_records_with_provenance():
    rules = parse_domain_source(
        "# managed list\n\ndomain:example.org\nfull:login.example.org\n"
        "regexp:^tracker[0-9]+\\\\.example\\\\.net$\n",
        "sources/domains/example.txt",
    )

    assert [rule.matcher for rule in rules] == [
        Matcher.DOMAIN_SUFFIX,
        Matcher.DOMAIN,
        Matcher.DOMAIN_REGEX,
    ]
    assert [rule.line for rule in rules] == [3, 4, 5]
    assert rules[0].location == "sources/domains/example.txt:3"
    assert rules[2].as_xray_domain().startswith("regexp:")


def test_ip_source_parser_keeps_original_and_canonical_cidr():
    rules = parse_ip_source(
        "# networks\n192.0.2.7/24\n2001:db8::1/64\n",
        "sources/ip/example.txt",
    )

    assert [rule.matcher for rule in rules] == [Matcher.IP_CIDR, Matcher.IP_CIDR]
    assert rules[0].value == "192.0.2.7/24"
    assert rules[0].as_cidr() == "192.0.2.0/24"
    assert rules[0].as_xray_ip() == "192.0.2.7/24"
    assert rules[1].as_cidr() == "2001:db8::/64"
    assert rules[1].location == "sources/ip/example.txt:3"


def test_invalid_domain_matcher_reports_source_line():
    with pytest.raises(BuildError, match=r"Unsupported domain matcher at .*:2"):
        parse_domain_source("# comment\nnot-a-supported-matcher\n", "lists/domains.txt")


def test_invalid_cidr_reports_source_line():
    with pytest.raises(BuildError, match=r"Invalid CIDR at .*:2"):
        parse_ip_source("# comment\nnot-a-network\n", "lists/networks.txt")


def test_wrong_serializer_rejects_mismatched_matcher():
    rule = parse_domain_source("domain:example.org\n", "domains.txt")[0]

    with pytest.raises(BuildError, match="Xray IP matcher"):
        rule.as_xray_ip()
