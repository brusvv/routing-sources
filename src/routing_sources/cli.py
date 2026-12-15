"""Command-line interface for listing and building routing templates."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

import yaml

from .builder import build_template
from .errors import RoutingSourcesError
from .manifest import discover_manifests


def _root_argument(value: str | None) -> Path:
    return Path(value).resolve() if value else Path.cwd().resolve()


def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="routing-sources")
    parser.add_argument("--root", help="Repository root (default: current directory)")
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("list", help="List available versioned templates")

    build = commands.add_parser("build", help="Build one template in its declared output format")
    build.add_argument("template_id")
    build.add_argument("-o", "--output", help="Output file (default: stdout)")
    build.add_argument("--var", action="append", default=[], metavar="NAME=VALUE")
    build.add_argument("--var-file", help="JSON object containing template variables")
    return parser


def _parse_variables(args: argparse.Namespace) -> dict:
    variables = {}
    if args.var_file:
        loaded = json.loads(Path(args.var_file).read_text(encoding="utf-8"))
        if not isinstance(loaded, dict):
            raise ValueError("--var-file must contain a JSON object")
        variables.update(loaded)
    for pair in args.var:
        if "=" not in pair:
            raise ValueError(f"Invalid --var value {pair!r}; expected NAME=VALUE")
        key, raw_value = pair.split("=", 1)
        if not key:
            raise ValueError(f"Invalid --var value {pair!r}; variable name is empty")
        try:
            value = json.loads(raw_value)
        except json.JSONDecodeError:
            value = raw_value
        variables[key] = value
    return variables


def main(argv: Sequence[str] | None = None) -> int:
    parser = make_parser()
    args = parser.parse_args(argv)
    root = _root_argument(args.root)
    try:
        manifests = discover_manifests(root / "templates")
        if args.command == "list":
            for _, item in manifests:
                print(f"{item.id:28} {item.target:12} v{item.version}  {item.name}")
            return 0

        selected = next((item for _, item in manifests if item.id == args.template_id), None)
        if selected is None:
            print(f"routing-sources: error: unknown template id: {args.template_id}", file=sys.stderr)
            return 2
        variables = _parse_variables(args)
        result = build_template(root, selected, variables)
        if selected.output_type == "yaml":
            rendered = yaml.safe_dump(result, allow_unicode=True, sort_keys=False)
        else:
            rendered = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
        if args.output:
            output = Path(args.output).resolve()
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(rendered, encoding="utf-8")
        else:
            sys.stdout.write(rendered)
        return 0
    except (RoutingSourcesError, OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"routing-sources: error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
