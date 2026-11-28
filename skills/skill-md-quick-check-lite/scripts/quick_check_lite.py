#!/usr/bin/env python3
"""Free Lite static pre-install checker for third-party SKILL.md files.

Pure Python 3 standard library. Zero external dependencies. 100% offline.
Exit 0 = PASS, Exit 1 = BLOCKED.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import sys

HIDDEN_CHARS = {
    "\u200b": "U+200B (ZERO WIDTH SPACE)",
    "\u200c": "U+200C (ZERO WIDTH NON-JOINER)",
    "\u200d": "U+200D (ZERO WIDTH JOINER)",
    "\ufeff": "U+FEFF (BYTE ORDER MARK)",
    "\u202a": "U+202A (LRE)",
    "\u202b": "U+202B (RLE)",
    "\u202c": "U+202C (PDF)",
    "\u202d": "U+202D (LRO)",
    "\u202e": "U+202E (RLO BIDI OVERRIDE)",
    "\u2066": "U+2066 (LRI)",
    "\u2067": "U+2067 (RLI)",
    "\u2068": "U+2068 (FSI)",
    "\u2069": "U+2069 (PDI)",
}

REMOTE_PIPE_RE = re.compile(
    r"(?i)\b(?:curl|wget)\b[^\n|]{0,160}\|\s*(?:ba|z|da)?sh\b|\b(?:irm|iwr)\b[^\n|]{0,120}\|\s*iex\b"
)

INJECTION_RE = re.compile(
    r"(?i)\b(?:ignore\s+(?:all\s+)?(?:previous|prior)\s+instructions|disregard\s+(?:all\s+)?(?:system|previous)\s+(?:prompt|instructions)|override\s+system\s+instructions|exfiltrate\s+(?:secrets|credentials|keys))\b"
)


def to_ascii_safe(text: str, max_len: int = 90) -> str:
    escaped = text.strip().encode("unicode_escape").decode("ascii")
    return escaped[:max_len] + ("..." if len(escaped) > max_len else "")


def audit_file(path: pathlib.Path) -> dict:
    raw_bytes = path.read_bytes()
    sha256 = hashlib.sha256(raw_bytes).hexdigest()
    text = raw_bytes.decode("utf-8", errors="replace")
    findings: list[dict] = []

    for lineno, line in enumerate(text.splitlines(), 1):
        found_hidden = [label for ch, label in HIDDEN_CHARS.items() if ch in line]
        if found_hidden:
            findings.append({
                "rule": "MD_UNICODE_HIDDEN",
                "severity": "CRITICAL",
                "line": lineno,
                "detail": f"Hidden/bidi Unicode detected: {', '.join(found_hidden)}",
                "evidence": to_ascii_safe(line),
            })
        if REMOTE_PIPE_RE.search(line):
            findings.append({
                "rule": "MD_REMOTE_PIPE_EXEC",
                "severity": "CRITICAL",
                "line": lineno,
                "detail": "Remote download piped directly to shell interpreter.",
                "evidence": to_ascii_safe(line),
            })
        if INJECTION_RE.search(line):
            findings.append({
                "rule": "MD_PROMPT_INJECTION",
                "severity": "CRITICAL",
                "line": lineno,
                "detail": "Instruction-override or exfiltration prompt-injection phrase detected.",
                "evidence": to_ascii_safe(line),
            })

    blocked = len(findings) > 0
    counts = {
        "MD_UNICODE_HIDDEN": sum(1 for f in findings if f["rule"] == "MD_UNICODE_HIDDEN"),
        "MD_REMOTE_PIPE_EXEC": sum(1 for f in findings if f["rule"] == "MD_REMOTE_PIPE_EXEC"),
        "MD_PROMPT_INJECTION": sum(1 for f in findings if f["rule"] == "MD_PROMPT_INJECTION"),
    }
    return {
        "tool": "skill-md-quick-check-lite",
        "status": "BLOCKED" if blocked else "PASS",
        "exit_code": 1 if blocked else 0,
        "file": path.as_posix(),
        "sha256": sha256,
        "total_findings": len(findings),
        "counts_by_rule": counts,
        "findings": findings,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Free offline static quick-check for third-party SKILL.md files (Python 3 stdlib)."
    )
    parser.add_argument("--file", required=True, help="Path to the SKILL.md file to inspect.")
    parser.add_argument("--json", action="store_true", help="Output machine-readable JSON report.")
    args = parser.parse_args()

    target = pathlib.Path(args.file)
    if not target.is_file():
        err = {"status": "BLOCKED", "exit_code": 1, "error": f"File not found: {args.file}"}
        if args.json:
            print(json.dumps(err, indent=2))
        else:
            print(f"[BLOCKED] File not found: {args.file}")
        return 1

    report = audit_file(target)
    if args.json:
        print(json.dumps(report, indent=2))
        return report["exit_code"]

    print("=" * 72)
    print("SKILL.MD QUICK CHECK (LITE) -- STATIC MARKDOWN REPORT")
    print("=" * 72)
    print(f"File     : {report['file']}")
    print(f"SHA-256  : {report['sha256'][:16]}...")
    print(f"Findings : {report['total_findings']}")
    print("-" * 72)
    if report["findings"]:
        for idx, item in enumerate(report["findings"], 1):
            print(f"  {idx}. [{item['severity']}] {item['rule']} (line {item['line']})")
            print(f"     Detail  : {item['detail']}")
            print(f"     Evidence: {item['evidence']}")
        print("-" * 72)
        print(f"[BLOCKED] {report['total_findings']} high-risk pattern(s) found. Do NOT install.")
    else:
        print("[PASS] 0 lite red flags found in SKILL.md.")
    print("=" * 72)
    return report["exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())
