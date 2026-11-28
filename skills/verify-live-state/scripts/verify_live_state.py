#!/usr/bin/env python3
"""Live-State Verification Gate (verify_live_state.py).

Pure Python 3 standard library implementation (zero external dependencies).
Verifies concrete claims against live disk files, SHA-256 digests, file
contents, subprocess exit codes, and HTTP status codes. Exits 1 if any claim
is unverified or fails; exits 0 only when 100% of claims pass.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shlex
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


SUPPORTED_TYPES = {
    "file_exists",
    "file_sha256",
    "file_contains",
    "command_exit",
    "http_status",
}


def resolve_path(raw_path: str, base_dir: Path) -> Path:
    p = Path(raw_path)
    if p.is_absolute():
        return p
    return (base_dir / p).resolve()


def compute_sha256(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def check_file_exists(claim: dict[str, Any], base_dir: Path) -> dict[str, Any]:
    raw_path = claim.get("path")
    if not raw_path or not isinstance(raw_path, str):
        return {"passed": False, "expected": "valid path string", "observed": "missing 'path' field"}
    target = resolve_path(raw_path, base_dir)
    exists = target.is_file()
    return {
        "passed": exists,
        "expected": f"file exists at {raw_path}",
        "observed": f"exists ({target.stat().st_size} bytes)" if exists else f"not found ({target})",
    }


def check_file_sha256(claim: dict[str, Any], base_dir: Path) -> dict[str, Any]:
    raw_path = claim.get("path")
    expected = str(claim.get("expected_sha256", "")).strip().lower()
    if not raw_path or not expected:
        return {
            "passed": False,
            "expected": "path and expected_sha256",
            "observed": "missing 'path' or 'expected_sha256'",
        }
    target = resolve_path(str(raw_path), base_dir)
    if not target.is_file():
        return {
            "passed": False,
            "expected": expected,
            "observed": f"file not found ({target})",
        }
    actual = compute_sha256(target)
    return {
        "passed": actual == expected,
        "expected": expected,
        "observed": actual,
    }


def check_file_contains(claim: dict[str, Any], base_dir: Path) -> dict[str, Any]:
    raw_path = claim.get("path")
    expected_sub = claim.get("expected_substring")
    expected_regex = claim.get("expected_regex")
    if not raw_path or (expected_sub is None and expected_regex is None):
        return {
            "passed": False,
            "expected": "path plus expected_substring or expected_regex",
            "observed": "missing required fields",
        }
    target = resolve_path(str(raw_path), base_dir)
    if not target.is_file():
        return {
            "passed": False,
            "expected": str(expected_sub or expected_regex),
            "observed": f"file not found ({target})",
        }
    text = target.read_text(encoding="utf-8", errors="replace")
    if expected_sub is not None:
        sub_str = str(expected_sub)
        matched = sub_str in text
        return {
            "passed": matched,
            "expected": f"substring '{sub_str}'",
            "observed": "matched" if matched else "substring not found",
        }
    pattern = str(expected_regex)
    try:
        matched = re.search(pattern, text) is not None
    except re.error as exc:
        return {
            "passed": False,
            "expected": f"regex /{pattern}/",
            "observed": f"invalid regex: {exc}",
        }
    return {
        "passed": matched,
        "expected": f"regex /{pattern}/",
        "observed": "matched" if matched else "pattern not found",
    }


def normalize_command(raw_cmd: Any) -> list[str]:
    if isinstance(raw_cmd, list):
        argv = [str(part) for part in raw_cmd]
    elif isinstance(raw_cmd, str):
        argv = shlex.split(raw_cmd, posix=True)
    else:
        raise ValueError("command must be a non-empty string or list of strings")
    if not argv:
        raise ValueError("command cannot be empty")
    if argv[0].lower() in {"python", "python3"}:
        argv[0] = sys.executable
    return argv


def check_command_exit(
    claim: dict[str, Any], base_dir: Path, default_timeout: float
) -> dict[str, Any]:
    raw_cmd = claim.get("command")
    expected_code = int(claim.get("expected_exit_code", 0))
    expected_stdout = claim.get("expected_stdout_contains")
    timeout = float(claim.get("timeout_seconds", default_timeout))

    try:
        argv = normalize_command(raw_cmd)
    except ValueError as exc:
        return {"passed": False, "expected": f"exit {expected_code}", "observed": str(exc)}

    try:
        proc = subprocess.run(
            argv,
            cwd=str(base_dir),
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return {
            "passed": False,
            "expected": f"exit {expected_code} within {timeout}s",
            "observed": f"timed out after {timeout}s",
        }
    except OSError as exc:
        return {
            "passed": False,
            "expected": f"exit {expected_code}",
            "observed": f"execution error: {exc}",
        }

    code_ok = proc.returncode == expected_code
    stdout_ok = True
    if expected_stdout is not None:
        stdout_ok = str(expected_stdout) in proc.stdout

    stdout_preview = proc.stdout.strip().replace("\r\n", " ").replace("\n", " ")
    if len(stdout_preview) > 80:
        stdout_preview = stdout_preview[:77] + "..."

    observed = f"exit {proc.returncode}"
    if stdout_preview:
        observed += f" (stdout: '{stdout_preview}')"

    expected_desc = f"exit {expected_code}"
    if expected_stdout is not None:
        expected_desc += f" + stdout contains '{expected_stdout}'"

    return {
        "passed": code_ok and stdout_ok,
        "expected": expected_desc,
        "observed": observed,
    }


def check_http_status(claim: dict[str, Any], default_timeout: float) -> dict[str, Any]:
    url = claim.get("url")
    expected_status = int(claim.get("expected_status", 200))
    timeout = float(claim.get("timeout_seconds", default_timeout))
    if not url or not isinstance(url, str):
        return {
            "passed": False,
            "expected": f"HTTP {expected_status}",
            "observed": "missing 'url' field",
        }

    req = urllib.request.Request(
        url,
        headers={"User-Agent": "agensi-verify-live-state/1.0"},
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            actual_status = int(getattr(resp, "status", resp.getcode()))
            return {
                "passed": actual_status == expected_status,
                "expected": f"HTTP {expected_status}",
                "observed": f"HTTP {actual_status}",
            }
    except urllib.error.HTTPError as exc:
        return {
            "passed": int(exc.code) == expected_status,
            "expected": f"HTTP {expected_status}",
            "observed": f"HTTP {exc.code} ({exc.reason})",
        }
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        reason = getattr(exc, "reason", exc)
        return {
            "passed": False,
            "expected": f"HTTP {expected_status}",
            "observed": f"unreachable ({reason})",
        }


def evaluate_manifest(
    manifest: dict[str, Any], base_dir: Path, default_timeout: float
) -> dict[str, Any]:
    required_keys = ["task_id", "description", "claims"]
    missing = [k for k in required_keys if k not in manifest]
    if missing:
        raise ValueError(f"Claim manifest missing required keys: {', '.join(missing)}")
    claims = manifest["claims"]
    if not isinstance(claims, list) or not claims:
        raise ValueError("Claim manifest 'claims' must be a non-empty list.")

    results: list[dict[str, Any]] = []
    for idx, claim in enumerate(claims, start=1):
        claim_id = str(claim.get("id", f"CLM-{idx:02d}"))
        claim_type = str(claim.get("type", ""))
        desc = str(claim.get("description", ""))
        started = time.perf_counter()

        if claim_type not in SUPPORTED_TYPES:
            outcome = {
                "passed": False,
                "expected": f"one of {sorted(SUPPORTED_TYPES)}",
                "observed": f"unsupported claim type '{claim_type}'",
            }
        elif claim_type == "file_exists":
            outcome = check_file_exists(claim, base_dir)
        elif claim_type == "file_sha256":
            outcome = check_file_sha256(claim, base_dir)
        elif claim_type == "file_contains":
            outcome = check_file_contains(claim, base_dir)
        elif claim_type == "command_exit":
            outcome = check_command_exit(claim, base_dir, default_timeout)
        else:
            outcome = check_http_status(claim, default_timeout)

        elapsed_ms = round((time.perf_counter() - started) * 1000.0, 1)
        results.append(
            {
                "id": claim_id,
                "type": claim_type,
                "description": desc,
                "status": "VERIFIED" if outcome["passed"] else "FAIL",
                "expected": outcome["expected"],
                "observed": outcome["observed"],
                "duration_ms": elapsed_ms,
            }
        )

    passed_count = sum(1 for r in results if r["status"] == "VERIFIED")
    failed_count = len(results) - passed_count
    all_passed = failed_count == 0

    return {
        "gate": "verify_live_state",
        "status": "VERIFIED" if all_passed else "BLOCKED",
        "exit_code": 0 if all_passed else 1,
        "task_id": str(manifest["task_id"]),
        "description": str(manifest["description"]),
        "base_dir": str(base_dir),
        "summary": {
            "total_claims": len(results),
            "verified_claims": passed_count,
            "failed_claims": failed_count,
        },
        "claims": results,
    }


def format_human_report(report: dict[str, Any]) -> str:
    lines: list[str] = []
    lines.append("==================================================================")
    lines.append("VERIFY LIVE STATE GATE (Observe -> Diff -> Report)")
    lines.append("==================================================================")
    lines.append(f"Task     : {report['task_id']} -- {report['description']}")
    lines.append(f"Base Dir : {report['base_dir']}")
    lines.append("------------------------------------------------------------------")

    for clm in report["claims"]:
        tag = "[VERIFIED]" if clm["status"] == "VERIFIED" else "[FAIL]    "
        lines.append(
            f"{tag} {clm['id']} ({clm['type']}, {clm['duration_ms']:.1f}ms) | {clm['description']}"
        )
        if clm["status"] != "VERIFIED":
            lines.append(f"           expected : {clm['expected']}")
            lines.append(f"           observed : {clm['observed']}")
        else:
            lines.append(f"           observed : {clm['observed']}")

    summary = report["summary"]
    lines.append("------------------------------------------------------------------")
    if report["status"] == "VERIFIED":
        lines.append(
            f"[VERIFIED] PASS: {summary['verified_claims']}/{summary['total_claims']} "
            "live checks passed. Safe to report completion."
        )
    else:
        lines.append(
            f"[BLOCKED] FAIL: {summary['failed_claims']}/{summary['total_claims']} "
            "unverified claims detected. Do NOT report Done."
        )
    lines.append("==================================================================")
    return "\n".join(lines)


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Verify live system state against a JSON claim manifest."
    )
    parser.add_argument(
        "--manifest",
        required=True,
        help="Path to the claim manifest JSON file.",
    )
    parser.add_argument(
        "--base-dir",
        default=None,
        help="Base directory for relative file paths (default: current working directory).",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=5.0,
        help="Default timeout in seconds for HTTP and command checks (default: 5.0).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="Output machine-readable JSON report.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv if argv is not None else sys.argv[1:])
    manifest_path = Path(args.manifest)
    base_dir = Path(args.base_dir).resolve() if args.base_dir else Path.cwd().resolve()

    try:
        if not manifest_path.is_file():
            raise ValueError(f"Manifest file not found: {manifest_path}")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if not isinstance(manifest, dict):
            raise ValueError("Manifest root must be a JSON object.")
        report = evaluate_manifest(manifest, base_dir, args.timeout)
    except (ValueError, json.JSONDecodeError) as exc:
        if args.as_json:
            print(
                json.dumps(
                    {
                        "gate": "verify_live_state",
                        "status": "ERROR",
                        "exit_code": 1,
                        "error": str(exc),
                    },
                    indent=2,
                )
            )
        else:
            print(f"[ERROR] {exc}", file=sys.stderr)
        return 1

    if args.as_json:
        print(json.dumps(report, indent=2))
    else:
        print(format_human_report(report))

    return int(report["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
