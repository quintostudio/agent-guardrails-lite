# Agent Guardrails Lite — Deterministic Python-Stdlib Gates for AI Agents

Free, offline, zero-dependency **3-layer agent skills** (`SKILL.md` SOP + JSON Schema + pure Python 3 standard-library exit-code gates) built for **Claude Code**, **Cursor**, and **Codex CLI**.

> **Core rule:** *The model proposes; the Python script disposes.* Exit `0` = verified pass, Exit `1` = hard gate blocked.

---

## Install in 10 Seconds

### Option A — Via `skills.sh` CLI (Claude Code, Cursor, Codex CLI, Copilot)
```bash
npx skills add duyplus2022/agent-guardrails-lite
```

### Option B — Via Claude Code Plugin Marketplace
```text
/plugin marketplace add duyplus2022/agent-guardrails-lite
```

### Option C — Clone & Test Locally in 60 Seconds
```bash
git clone https://github.com/duyplus2022/agent-guardrails-lite.git
cd agent-guardrails-lite
python scripts/verify_repo.py
```

---

## Included Free Skills (MIT License)

| Skill | What It Prevents | Quick Test Command |
|---|---|---|
| **`skills/verify-live-state/`** | Stops AI agents from claiming "Done!" based on edits or intent alone—checks live files, SHA-256 checksums, commands, and HTTP responses first. | `cd skills/verify-live-state && python scripts/verify_live_state.py --manifest examples/sample_claims_fail.json` |
| **`skills/skill-md-quick-check-lite/`** | Free offline static pre-install scan for third-party `SKILL.md` files—catches hidden zero-width/bidi Unicode, `curl \| bash` pipes, and prompt-injection override phrases before copying into `.claude/skills/`. | `cd skills/skill-md-quick-check-lite && python scripts/quick_check_lite.py --file examples/sample_fail_SKILL.md` |

---

## Full 3-Layer Deterministic Guardrail Catalog (Agensi Store)

If these two free gates fit how you work, the complete catalog of specialized offline Python-stdlib gates (each with Draft 2020-12 JSON Schemas, PASS/FAIL test packs, and zero pip/API dependencies) is available on Agensi:

**Store (affiliate link):** https://www.agensi.io/r/DUYLAM

- **Security & Pre-Deploy:**
  - *SKILL.md Supply-Chain & Prompt-Injection Auditor* (`$15`) — full folder scan adding Python AST analysis (`eval`/`exec`/`shell=True`, outbound network imports), `.env`/SSH secret rules, and SHA-256 inventories
  - *Vibe-App Pre-Deploy Secrets & RLS Audit Gate* (`$19`) — static scan for `NEXT_PUBLIC_`/`VITE_` leaks, hardcoded keys, `.gitignore` gaps, and Postgres tables missing Row-Level Security
  - *MCP Config & Tool-Rug-Pull Hash Lock* (`$15`) — `.mcp.json` pin/secret audit + SHA-256 lockfile over `tools/list` schemas
  - *Claude Code Hooks & Plugin Config Linter* (`$15`) — catches silent exit-1 hooks, unknown events, wrong-case matchers, and duplicate plugin caches
- **Finance & E-commerce:**
  - *Bank CSV & Invoice Reconciliation Gate* (`$19`) — `decimal.Decimal` exact cent-level matching, duplicate SHA-256 detection, and sign-flip checks
  - *Year-End Expense & 1099 Tax-Prep Audit Gate* (`$19`) — Schedule C category rollups, missing receipt thresholds, and 1099-NEC W-9 flags
  - *Shopify & Google Merchant Feed Preflight Gate* (`$15`) — GS1 mod-10 GTIN validation, Decimal price-inversion checks, and required GMC columns
- **Ops & Faceless AI Video Pipelines:**
  - *Live DB Import Guardrail*, *Safe Retention Cleanup*, *Multi-Account Browser Lock*, *Agent Flight Recorder*, *AI Video Character Lock*, *AI Video Budget Router*, *Faceless Retention Gate*, *Reused-Content Shield*, *Safe-Zone Repurpose Gate*

Every skill runs 100% locally on Python 3 standard library—no subscriptions, no cloud uploads, no external packages.
