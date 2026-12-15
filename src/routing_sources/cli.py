"""Command-line interface for listing and building routing templates/profiles."""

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
from .profiles import build_profile, discover_profiles


def _root_argument(value: str | None) -> Path:
    return Path(value).resolve() if value else Path.cwd().resolve()


def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="routing-sources")
    parser.add_argument("--root", help="Repository root (default: current directory)")
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("list", help="List available versioned templates")
    commands.add_parser("profiles", help="List available multi-artifact build profiles")

    deeplinks = commands.add_parser(
        "deeplinks", help="List documented client subscription import links"
    )
    deeplinks.add_argument("--platform", help="Filter by platform (for example: android)")
    deeplinks.add_argument(
        "--status",
        choices=[
            "ready",
            "ready-for-standard-remnawave-url",
            "requires-encoded-placeholder",
        ],
        help="Filter by current Remnawave TemplateEngine compatibility",
    )
    deeplinks.add_argument(
        "--json", action="store_true", help="Print matching registry records as JSON"
    )

    build = commands.add_parser("build", help="Build one template in its declared output format")
    build.add_argument("template_id")
    build.add_argument("-o", "--output", help="Output file (default: stdout)")
    build.add_argument("--var", action="append", default=[], metavar="NAME=VALUE")
    build.add_argument("--var-file", help="JSON object containing template variables")

    profile = commands.add_parser(
        "build-profile", help="Build a complete multi-artifact client profile"
    )
    profile.add_argument("profile_id")
    profile.add_argument(
        "-o", "--output-dir", required=True, help="Directory for the complete artifact bundle"
    )
    profile.add_argument("--var", action="append", default=[], metavar="NAME=VALUE")
    profile.add_argument("--var-file", help="JSON object containing profile variables")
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


def _write_profile_artifacts(output_dir: Path, artifacts) -> list[Path]:
    """Write a previously built bundle while refusing path/symlink escapes."""
    root = output_dir.resolve()
    destinations: list[tuple[Path, str]] = []
    for artifact in artifacts:
        destination = root.joinpath(*Path(artifact.path).parts)
        resolved = destination.resolve()
        try:
            resolved.relative_to(root)
        except ValueError as exc:
            raise ValueError(
                f"Profile artifact path escapes output directory: {artifact.path}"
            ) from exc
        destinations.append((resolved, artifact.content))

    written: list[Path] = []
    for destination, content in destinations:
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(content, encoding="utf-8")
        written.append(destination)
    return written


def main(argv: Sequence[str] | None = None) -> int:
    parser = make_parser()
    args = parser.parse_args(argv)
    root = _root_argument(args.root)
    try:
        manifest_items = discover_manifests(root / "templates")
        manifests = {item.id: item for _, item in manifest_items}

        if args.command == "list":
            for _, item in manifest_items:
                print(f"{item.id:36} {item.target:12} v{item.version}  {item.name}")
            return 0

        if args.command == "profiles":
            for _, profile in discover_profiles(root / "profiles", manifests):
                response_types = ",".join(profile.remnawave_response_types) or "-"
                preset = profile.feature_preset or "-"
                print(
                    f"{profile.id:36} {profile.target:12} "
                    f"{response_types:20} {preset:24} "
                    f"{profile.delivery_mode:18} v{profile.version}  {profile.name}"
                )
                if profile.client_agents:
                    print(f"  clients: {', '.join(profile.client_agents)}")
            return 0

        if args.command == "deeplinks":
            registry_path = root / "integrations" / "remnawave" / "deeplink-registry.json"
            registry = json.loads(registry_path.read_text(encoding="utf-8"))
            if registry.get("schema_version") != 1:
                raise ValueError(
                    f"Unsupported deeplink registry schema: {registry.get('schema_version')!r}"
                )
            clients = [
                client
                for client in registry.get("clients", [])
                if (args.platform is None or args.platform in client.get("platforms", []))
                and (args.status is None or args.status == client.get("template_engine_status"))
            ]
            if args.json:
                print(json.dumps(clients, indent=2, ensure_ascii=False))
                return 0

            print(
                f"{'ID':24} {'PLATFORMS':32} {'RESPONSE':14} "
                f"{'DEFAULT RULE':24} {'TEMPLATE STATUS':36} DEEPLINK"
            )
            for client in clients:
                platforms = ",".join(client.get("platforms", []))
                response_type = client.get("response_type") or "-"
                default_rule = client.get("default_response_rule") or "-"
                print(
                    f"{client['id']:24} {platforms:32} {response_type:14} "
                    f"{default_rule:24} {client['template_engine_status']:36} "
                    f"{client['deeplink_template']}"
                )
            return 0

        variables = _parse_variables(args)
        if args.command == "build-profile":
            profiles = discover_profiles(root / "profiles", manifests)
            selected = next(
                (profile for _, profile in profiles if profile.id == args.profile_id), None
            )
            if selected is None:
                print(
                    f"routing-sources: error: unknown profile id: {args.profile_id}",
                    file=sys.stderr,
                )
                return 2
            artifacts = build_profile(selected, manifests, root, variables)
            written = _write_profile_artifacts(Path(args.output_dir), artifacts)
            for path in written:
                print(path)
            return 0

        selected_template = next(
            (item for _, item in manifest_items if item.id == args.template_id), None
        )
        if selected_template is None:
            print(
                f"routing-sources: error: unknown template id: {args.template_id}",
                file=sys.stderr,
            )
            return 2
        result = build_template(root, selected_template, variables)
        if selected_template.output_type == "yaml":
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
