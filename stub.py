from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


DEFAULT_DOT4_INBOX = Path(r"F:\.4\inbox\events")
DEFAULT_SCAN_ROOT = Path("F:\\")
DEFAULT_XP4L_ROOT = Path(r"F:\vaultforge\vaultforge-xp4l")
DEFAULT_XP4L_RULES = DEFAULT_XP4L_ROOT / "config" / "xp_rules.yaml"
DEFAULT_TARGETS_CACHE = Path(__file__).with_name(".dot4-targets.json")

SKIP_DIR_NAMES = {
    "$recycle.bin",
    ".git",
    ".hg",
    ".mypy_cache",
    ".nox",
    ".obsidian",
    ".pytest_cache",
    ".ruff_cache",
    ".svn",
    ".tox",
    ".trash",
    ".venv",
    "__pycache__",
    "appdata",
    "build",
    "dist",
    "node_modules",
    "onedrivetemp",
    "program files",
    "program files (x86)",
    "system volume information",
    "target",
    "tmp",
    "vendor",
    "windows",
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Dot4 courier for delivering .4 event batches to the XP4L adapter."
    )
    parser.add_argument(
        "--dot4-inbox",
        default="",
        help=(
            "Explicit adapter inbox to route. Defaults to F:\\.4\\inbox\\events when no "
            "target mode is used."
        ),
    )
    parser.add_argument(
        "--scan-root",
        default=str(DEFAULT_SCAN_ROOT),
        help="Root folder to scan for .4 inboxes when using --target-all.",
    )
    parser.add_argument(
        "--targets-cache",
        default=str(DEFAULT_TARGETS_CACHE),
        help="JSON cache file for discovered .4 inbox routes.",
    )
    parser.add_argument(
        "--xp4l-root",
        default=str(DEFAULT_XP4L_ROOT),
        help="vaultforge-xp4l repo root. Defaults to F:\\vaultforge\\vaultforge-xp4l.",
    )
    parser.add_argument(
        "--rules",
        default=str(DEFAULT_XP4L_RULES),
        help="XP4L rules YAML path.",
    )
    parser.add_argument(
        "--python",
        default="",
        help="Python executable to use. Defaults to the current Python.",
    )
    parser.add_argument(
        "--output-json",
        default="",
        help="Optional output JSON path for the XP4L CLI result.",
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help="Finalize adapter moves. Default is dry-run, which leaves inbox files in place.",
    )
    parser.add_argument(
        "--vault-root",
        default="",
        help="Optional XP4Life vault root for materialization.",
    )
    parser.add_argument(
        "--state-path",
        default="",
        help="Optional persistent progression state path.",
    )
    parser.add_argument(
        "--show-command",
        action="store_true",
        help="Print the resolved XP4L command before running it.",
    )
    parser.add_argument(
        "--target-all",
        action="store_true",
        help="Discover every .4 inbox under the scan root and route to all of them.",
    )
    parser.add_argument(
        "--target-found",
        action="store_true",
        help="Use the cached .4 inbox routes discovered on earlier runs.",
    )
    parser.add_argument(
        "--save-targets",
        action="store_true",
        help="Save the resolved .4 inbox routes back to the targets cache.",
    )
    return parser


def resolve_python(args: argparse.Namespace) -> str:
    if args.python:
        return args.python
    return sys.executable


def normalize_path(path: Path) -> Path:
    return Path(str(path)).resolve(strict=False)


def unique_paths(paths: list[Path]) -> list[Path]:
    seen: set[str] = set()
    result: list[Path] = []
    for path in paths:
        normalized = normalize_path(path)
        key = str(normalized).casefold()
        if key in seen:
            continue
        seen.add(key)
        result.append(normalized)
    return result


def should_skip_dir(name: str) -> bool:
    return name.casefold() in SKIP_DIR_NAMES


def discover_dot4_targets(scan_root: Path) -> list[Path]:
    if not scan_root.is_dir():
        raise SystemExit(f"Scan root not found: {scan_root}")

    discovered: list[Path] = []
    for root, dirnames, _filenames in os.walk(scan_root, topdown=True):
        dirnames[:] = [name for name in dirnames if not should_skip_dir(name)]

        current = Path(root)
        if current.name.casefold() != ".4":
            continue

        inbox_events = current / "inbox" / "events"
        if inbox_events.is_dir():
            discovered.append(inbox_events)

    return unique_paths(discovered)


def load_cached_targets(cache_path: Path) -> list[Path]:
    if not cache_path.is_file():
        return []

    raw_text = cache_path.read_text(encoding="utf-8")
    try:
        payload = json.loads(raw_text)
    except json.JSONDecodeError:
        raw_targets = [line.strip() for line in raw_text.splitlines() if line.strip()]
        return unique_paths([Path(target) for target in raw_targets])

    if isinstance(payload, dict):
        raw_targets = payload.get("targets", [])
    else:
        raw_targets = payload

    if not isinstance(raw_targets, list):
        raise SystemExit(f"Invalid targets cache format: {cache_path}")

    return unique_paths([Path(target) for target in raw_targets])


def save_cached_targets(
    cache_path: Path,
    targets: list[Path],
    *,
    source: str,
    scan_root: Path | None = None,
) -> None:
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "version": 1,
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "source": source,
        "scan_root": str(scan_root) if scan_root is not None else None,
        "targets": [str(target) for target in targets],
    }
    cache_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def resolve_targets(args: argparse.Namespace) -> tuple[list[Path], str, Path]:
    explicit_target = Path(args.dot4_inbox) if args.dot4_inbox else None
    cache_path = Path(args.targets_cache)

    if args.target_found:
        targets = load_cached_targets(cache_path)
        source = "cached targets"
    elif args.target_all:
        targets = discover_dot4_targets(Path(args.scan_root))
        source = f"scan of {args.scan_root}"
    elif explicit_target is not None:
        targets = [explicit_target]
        source = "explicit target"
    else:
        targets = [DEFAULT_DOT4_INBOX]
        source = "default target"

    if explicit_target is not None and (args.target_all or args.target_found):
        targets = [explicit_target, *targets]

    resolved_targets: list[Path] = []
    for target in unique_paths(targets):
        if target.is_dir():
            resolved_targets.append(target)
        else:
            print(f"Skipping missing dot4 inbox: {target}", flush=True)

    return resolved_targets, source, cache_path


def build_command(args: argparse.Namespace, target_inbox: Path) -> list[str]:
    xp4l_root = Path(args.xp4l_root)
    rules = Path(args.rules)

    if not xp4l_root.is_dir():
        raise SystemExit(f"vaultforge-xp4l root not found: {xp4l_root}")
    if not rules.is_file():
        raise SystemExit(f"XP4L rules file not found: {rules}")

    command = [
        resolve_python(args),
        "-m",
        "vaultforge_xp4l",
        "--dot4-inbox",
        str(target_inbox),
        "--rules",
        str(rules),
    ]

    if args.vault_root:
        command.extend(["--vault-root", args.vault_root])
    if args.state_path:
        command.extend(["--state-path", args.state_path])
    if not args.live:
        command.append("--dry-run")

    return command


def resolve_output_json(args: argparse.Namespace, index: int, total: int) -> str:
    if not args.output_json:
        return ""
    if total == 1:
        return args.output_json

    output_path = Path(args.output_json)
    suffix = output_path.suffix
    stem = output_path.stem
    if suffix:
        return str(output_path.with_name(f"{stem}-{index:02d}-of-{total:02d}{suffix}"))
    return str(output_path.with_name(f"{stem}-{index:02d}-of-{total:02d}"))


def build_env(args: argparse.Namespace) -> tuple[dict[str, str], Path]:
    xp4l_root = Path(args.xp4l_root)
    if not xp4l_root.is_dir():
        raise SystemExit(f"vaultforge-xp4l root not found: {xp4l_root}")

    env = os.environ.copy()
    src_path = str(xp4l_root / "src")
    existing_pythonpath = env.get("PYTHONPATH")
    env["PYTHONPATH"] = (
        src_path if not existing_pythonpath else f"{src_path}{os.pathsep}{existing_pythonpath}"
    )
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env, xp4l_root


def run_targets(args: argparse.Namespace, targets: list[Path]) -> tuple[int, list[tuple[Path, int]]]:
    env, xp4l_root = build_env(args)
    failures: list[tuple[Path, int]] = []

    for index, target in enumerate(targets, start=1):
        command = build_command(args, target)
        if args.output_json:
            output_json = resolve_output_json(args, index, len(targets))
            command.extend(["--output-json", output_json])
        if args.show_command:
            print(f"Command [{index}/{len(targets)}]:", " ".join(command), flush=True)

        print(f"Routing target [{index}/{len(targets)}]: {target}", flush=True)
        result = subprocess.run(command, cwd=xp4l_root, env=env, text=True)
        if result.returncode != 0:
            failures.append((target, result.returncode))

    return (failures[0][1] if failures else 0), failures


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    targets, target_source, cache_path = resolve_targets(args)

    if not targets:
        raise SystemExit("No dot4 inbox targets were found.")

    print("DOT4 COURIER START", flush=True)
    print("Mode:", "live" if args.live else "dry-run", flush=True)
    print("Target source:", target_source, flush=True)
    print("Targets cache:", cache_path, flush=True)
    print("Resolved targets:", len(targets), flush=True)

    if args.save_targets:
        scan_root = Path(args.scan_root) if args.target_all else None
        save_cached_targets(cache_path, targets, source=target_source, scan_root=scan_root)
        print(f"Saved targets to: {cache_path}", flush=True)

    exit_code, failures = run_targets(args, targets)

    print("DOT4 COURIER SUMMARY", flush=True)
    print("Exit code:", exit_code, flush=True)
    print("Failures:", len(failures), flush=True)
    print("Done.", flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
