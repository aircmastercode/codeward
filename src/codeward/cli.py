"""CodeWard command-line interface."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __author__, __url__, __version__
from .config import Config
from .models import Severity
from .registry import Registry
from .scanner import scan
from .scoring import score_package

EXIT_OK = 0
EXIT_FINDINGS = 1
EXIT_ERROR = 2

_HOOK_SCRIPT = """#!/usr/bin/env bash
# CodeWard pre-commit hook. Scans staged changes for hallucinated packages,
# leaked secrets, and license risk before each commit.
# Bypass once with: git commit --no-verify
exec codeward scan --staged
"""


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        parser.print_help()
        return EXIT_OK
    try:
        return args.func(args)
    except KeyboardInterrupt:
        print("\nInterrupted.", file=sys.stderr)
        return EXIT_ERROR


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="codeward",
        description="A safety net for AI-generated code. Catches hallucinated packages, "
        "leaked secrets, AI-specific code smells, and license/provenance risk.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"codeward {__version__}\ncreated by {__author__} — {__url__}",
    )
    sub = parser.add_subparsers(dest="command")

    # scan
    p_scan = sub.add_parser("scan", help="Scan changes for issues (default: staged diff).")
    p_scan.add_argument("path", nargs="?", default=".", help="Repository root (default: .)")
    group = p_scan.add_mutually_exclusive_group()
    group.add_argument("--staged", action="store_true", help="Scan staged changes (default).")
    group.add_argument("--working", action="store_true", help="Scan uncommitted changes vs HEAD.")
    group.add_argument("--range", metavar="BASE", help="Scan BASE...HEAD (for CI).")
    group.add_argument("--all", action="store_true", help="Scan the entire working tree.")
    p_scan.add_argument(
        "--format", choices=["terminal", "json", "sarif"], default="terminal", help="Output format."
    )
    p_scan.add_argument(
        "--fail-on", choices=["info", "warn", "block", "never"], default=None,
        help="Exit non-zero when a finding at/above this severity exists (default: block).",
    )
    p_scan.add_argument("--config", metavar="PATH", help="Path to a config file.")
    p_scan.add_argument("--no-color", action="store_true", help="Disable colored output.")
    p_scan.add_argument(
        "--smells", "--llm", dest="smells", action="store_true",
        help="Enable Check 3 (AI code smells; uses LLM review if an API key is set).",
    )
    p_scan.add_argument("--no-packages", action="store_true", help="Skip the package check.")
    p_scan.add_argument("--no-secrets", action="store_true", help="Skip the secrets check.")
    p_scan.add_argument("--no-licenses", action="store_true", help="Skip the license check.")
    p_scan.add_argument("-o", "--output", metavar="FILE", help="Write report to FILE instead of stdout.")
    p_scan.set_defaults(func=_cmd_scan)

    # install-hook
    p_hook = sub.add_parser("install-hook", help="Install the git pre-commit hook.")
    p_hook.add_argument("path", nargs="?", default=".", help="Repository root (default: .)")
    p_hook.add_argument("--force", action="store_true", help="Overwrite an existing hook.")
    p_hook.set_defaults(func=_cmd_install_hook)

    # check-package
    p_pkg = sub.add_parser("check-package", help="Check a single package name for risk.")
    p_pkg.add_argument("name", help="Package name to check.")
    p_pkg.add_argument("--ecosystem", choices=["pypi", "npm"], default="pypi")
    p_pkg.set_defaults(func=_cmd_check_package)

    return parser


def _cmd_scan(args: argparse.Namespace) -> int:
    root = Path(args.path).resolve()
    if not root.exists():
        print(f"error: path not found: {root}", file=sys.stderr)
        return EXIT_ERROR

    cfg = Config.load(root, Path(args.config) if args.config else None)
    if args.no_packages:
        cfg.enable_packages = False
    if args.no_secrets:
        cfg.enable_secrets = False
    if args.no_licenses:
        cfg.enable_licenses = False
    if args.smells:
        cfg.enable_smells = True

    mode, full_scan, base = "staged", False, None
    if args.all:
        full_scan = True
    elif args.working:
        mode = "working"
    elif args.range:
        mode, base = "range", args.range

    report = scan(root, cfg, mode=mode, base=base, full_scan=full_scan)

    from .reporters import render

    output = render(report, args.format, color=not args.no_color)
    if args.output:
        Path(args.output).write_text(output + "\n", encoding="utf-8")
        print(f"wrote {args.format} report to {args.output}", file=sys.stderr)
    else:
        print(output)

    fail_on = _resolve_fail_on(args.fail_on, cfg)
    if fail_on is None:
        return EXIT_OK
    max_sev = report.max_severity()
    if max_sev is not None and max_sev >= fail_on:
        return EXIT_FINDINGS
    return EXIT_OK


def _resolve_fail_on(cli_value: str | None, cfg: Config) -> Severity | None:
    if cli_value == "never":
        return None
    if cli_value:
        return Severity.from_str(cli_value)
    return cfg.fail_on


def _cmd_install_hook(args: argparse.Namespace) -> int:
    root = Path(args.path).resolve()
    git_dir = root / ".git"
    if not git_dir.exists():
        print(f"error: {root} is not a git repository.", file=sys.stderr)
        return EXIT_ERROR
    hooks_dir = git_dir / "hooks"
    hooks_dir.mkdir(parents=True, exist_ok=True)
    hook_path = hooks_dir / "pre-commit"
    if hook_path.exists() and not args.force:
        print(
            f"error: {hook_path} already exists. Re-run with --force to overwrite, "
            "or add 'codeward scan --staged' to your existing hook.",
            file=sys.stderr,
        )
        return EXIT_ERROR
    hook_path.write_text(_HOOK_SCRIPT, encoding="utf-8")
    hook_path.chmod(0o755)
    print(f"✓ Installed CodeWard pre-commit hook at {hook_path}")
    print("  It runs `codeward scan --staged` before each commit.")
    return EXIT_OK


def _cmd_check_package(args: argparse.Namespace) -> int:
    registry = Registry()
    info = registry.fetch(args.name, args.ecosystem)
    severity, reasons, evidence = score_package(info)
    print(f"{args.ecosystem}: {args.name}")
    print(f"  exists: {info.exists}")
    if info.exists:
        print(f"  latest: {info.latest_version}  versions: {info.version_count}")
        if info.first_release:
            print(f"  first release: {info.first_release} ({info.age_days()} days ago)")
        if info.monthly_downloads is not None:
            print(f"  downloads/month: {info.monthly_downloads}")
        print(f"  license: {info.license}")
        print(f"  repo: {info.repo_url}")
    if severity is None:
        print("  verdict: \033[32mlooks fine\033[0m")
        return EXIT_OK
    print(f"  verdict: {severity.label.upper()}")
    for r in reasons:
        print(f"    - {r}")
    return EXIT_FINDINGS if severity >= Severity.WARN else EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
