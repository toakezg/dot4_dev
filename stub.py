from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path


DEFAULT_DOT4_INBOX = Path(r"F:\.4\inbox\events")
DEFAULT_XP4L_ROOT = Path(r"F:\vaultforge\vaultforge-xp4l")
DEFAULT_XP4L_RULES = DEFAULT_XP4L_ROOT / "config" / "xp_rules.yaml"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Dot4 courier for delivering .4 event batches to the XP4L adapter."
    )
    parser.add_argument(
        "--dot4-inbox",
        default=str(DEFAULT_DOT4_INBOX),
        help="Adapter inbox to scan. Defaults to F:\\.4\\inbox\\events.",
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
    return parser


def resolve_python(args: argparse.Namespace) -> str:
    if args.python:
        return args.python
    return sys.executable


def build_command(args: argparse.Namespace) -> tuple[list[str], dict[str, str], Path]:
    xp4l_root = Path(args.xp4l_root)
    dot4_inbox = Path(args.dot4_inbox)
    rules = Path(args.rules)

    if not xp4l_root.is_dir():
        raise SystemExit(f"vaultforge-xp4l root not found: {xp4l_root}")
    if not dot4_inbox.is_dir():
        raise SystemExit(f".4 inbox not found: {dot4_inbox}")
    if not rules.is_file():
        raise SystemExit(f"XP4L rules file not found: {rules}")

    command = [
        resolve_python(args),
        "-m",
        "vaultforge_xp4l",
        "--dot4-inbox",
        str(dot4_inbox),
        "--rules",
        str(rules),
    ]

    if args.vault_root:
        command.extend(["--vault-root", args.vault_root])
    if args.state_path:
        command.extend(["--state-path", args.state_path])
    if args.output_json:
        command.extend(["--output-json", args.output_json])
    if not args.live:
        command.append("--dry-run")

    env = os.environ.copy()
    src_path = str(xp4l_root / "src")
    existing_pythonpath = env.get("PYTHONPATH")
    env["PYTHONPATH"] = (
        src_path if not existing_pythonpath else f"{src_path}{os.pathsep}{existing_pythonpath}"
    )
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return command, env, xp4l_root


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    command, env, xp4l_root = build_command(args)

    print("DOT4 COURIER START", flush=True)
    print("Mode:", "live" if args.live else "dry-run", flush=True)
    print("XP4L root:", xp4l_root, flush=True)
    print("Inbox:", args.dot4_inbox, flush=True)

    if args.show_command:
        print("Command:", " ".join(command), flush=True)

    result = subprocess.run(command, cwd=xp4l_root, env=env, text=True)

    print("DOT4 COURIER SUMMARY", flush=True)
    print("Exit code:", result.returncode, flush=True)
    print("Done.", flush=True)
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
