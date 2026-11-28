#!/usr/bin/env python3
"""Verify all free skills in agent-guardrails-lite (Python 3 stdlib only)."""

from __future__ import annotations

import ast
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent


def check_stdlib(py_path: pathlib.Path) -> list[str]:
    tree = ast.parse(py_path.read_text(encoding="utf-8"), filename=py_path.name)
    stdlib = sys.stdlib_module_names
    errors = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".")[0]
                if top not in stdlib:
                    errors.append(f"Non-stdlib import '{alias.name}' in {py_path.name}")
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0 and node.module:
                top = node.module.split(".")[0]
                if top not in stdlib:
                    errors.append(f"Non-stdlib import '{node.module}' in {py_path.name}")
    return errors


def run_case(label: str, cwd: pathlib.Path, cmd: list[str], expected_rc: int, expect_json: bool = False) -> bool:
    proc = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True, encoding="utf-8", errors="replace")
    json_ok = True
    if expect_json:
        try:
            json.loads(proc.stdout)
        except Exception:
            json_ok = False
    ok = (proc.returncode == expected_rc) and json_ok
    tag = "PASS" if ok else "FAIL"
    print(f"[{tag}] {label} (exit={proc.returncode}, expected={expected_rc}, json_ok={json_ok})")
    if not ok and proc.stderr:
        print("  stderr:", proc.stderr.strip()[:200])
    return ok


def main() -> int:
    py = sys.executable
    failures = 0
    checks = 0

    for py_file in sorted(ROOT.rglob("*.py")):
        checks += 1
        errs = check_stdlib(py_file)
        if errs:
            failures += len(errs)
            print(f"[FAIL] AST {py_file.relative_to(ROOT).as_posix()}: {errs}")
        else:
            print(f"[PASS] AST stdlib-only: {py_file.relative_to(ROOT).as_posix()}")

    vls = ROOT / "skills" / "verify-live-state"
    qcl = ROOT / "skills" / "skill-md-quick-check-lite"

    cases = [
        ("verify-live-state FAIL text", vls, [py, "scripts/verify_live_state.py", "--manifest", "examples/sample_claims_fail.json"], 1, False),
        ("verify-live-state PASS text", vls, [py, "scripts/verify_live_state.py", "--manifest", "examples/sample_claims_pass.json"], 0, False),
        ("verify-live-state PASS json", vls, [py, "scripts/verify_live_state.py", "--manifest", "examples/sample_claims_pass.json", "--json"], 0, True),
        ("skill-md-quick-check-lite FAIL text", qcl, [py, "scripts/quick_check_lite.py", "--file", "examples/sample_fail_SKILL.md"], 1, False),
        ("skill-md-quick-check-lite PASS text", qcl, [py, "scripts/quick_check_lite.py", "--file", "examples/sample_pass_SKILL.md"], 0, False),
        ("skill-md-quick-check-lite FAIL json", qcl, [py, "scripts/quick_check_lite.py", "--file", "examples/sample_fail_SKILL.md", "--json"], 1, True),
    ]
    for label, cwd, cmd, rc, is_json in cases:
        checks += 1
        if not run_case(label, cwd, cmd, rc, is_json):
            failures += 1

    print("=" * 64)
    print(f"REPO VERIFICATION COMPLETE: {checks} checks, {failures} failures")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
