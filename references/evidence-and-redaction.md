# Two-Layer Evidence Pool, Counter-Evidence & 3-Layer Secret Redaction Policy

This document governs data hygiene, privacy guarantees, and the strict two-layer separation between **evidence extraction** and **psychological/psychoanalytic inference**.

---

## 1. Three-Layer Privacy & Secret Redaction Architecture

Reading local AI Agent logs (`~/.claude/`, `~/.codex/`, `~/.gemini/antigravity/`, Orca DBs) is a **highest-sensitivity privilege**. This skill operates 100% locally with zero outbound network calls and enforces three defense-in-depth layers:

### Layer 0 — File & Artifact Exclusion (Never Read)
The collector MUST NEVER open or parse:
- `.env`, `.env.*`, `*.pem`, `*.key`, `*.p12`, `*.pfx`
- `*credentials*`, `*secret*`, `*oauth*`, `auth.json`, `mcp_oauth_tokens.json`, `Cookies`, `Local State`, `orca-e2ee-keypair.json`, `agent-session-authority.key`, `mcp-server-set-key.sealed`
- Binary blobs, images, attachment binaries, shell environment dumps.

### Layer 1 — Deterministic Text Redaction (`scripts/redactor.py`)
Before ANY utterance enters `corpus_extract.json`, `redactor.py` scrubs:
1. **Provider & Cloud API Keys / Tokens**:
   - OpenAI / Anthropic (`sk-...`, `sk-proj-...`, `sk-ant-...`)
   - Google / Gemini (`AIza[0-9A-Za-z\-_]{20,}`)
   - AWS Access Keys (`AKIA[0-9A-Z]{16}`, `ASIA[0-9A-Z]{16}`)
   - GitHub / GitLab (`ghp_...`, `gho_...`, `ghu_...`, `ghs_...`, `github_pat_...`, `glpat-...`)
   - Slack (`xox[baprs]-...`), Stripe (`sk_live_...`, `rk_live_...`), HuggingFace (`hf_...`), Telegram bot tokens, Discord tokens
   - Bearer / Basic auth headers (`Bearer <token>`, `Basic <b64>`)
   - JWTs (`eyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}`)
   - PEM Private Key blocks (`-----BEGIN .* PRIVATE KEY----- ... -----END .* PRIVATE KEY-----`)
   - Database / Proxy URLs with embedded credentials (`(postgres|mysql|mongodb|redis|amqp|https?)://user:pass@host`)
2. **Credential Key-Value Assignments**:
   - `(api[_-]?key|secret[_-]?key|access[_-]?token|refresh[_-]?token|private[_-]?key|password|passwd|pwd|client_secret)\s*[:=]\s*['"]?[^\s'",;}{]{6,}['"]?`
   - Chinese credential assignments: `(密码|口令|密钥|私钥)\s*[:：]\s*\S{4,}`
3. **High-Entropy Token Heuristic (Context-Scoped)**:
   - Standalone tokens ≥24 chars with mixed character classes and Shannon entropy ≥ 3.8 when appearing within 60 chars of credential cue words (`key`, `token`, `secret`, `auth`, `cookie`, `credential`, `password`, `apikey`), avoiding false positives on normal URLs, UUIDs, or git commit SHAs.
4. **PII & Local Identity**:
   - Email addresses → `[REDACTED_EMAIL]`
   - Phone numbers (international & Chinese 11-digit mobile `1[3-9]\d{9}` with word boundaries) → `[REDACTED_PHONE]`
   - Non-loopback IPv4 addresses (preserving `127.0.0.1`, `0.0.0.0`, and version strings like `v1.2.3.4`) → `[REDACTED_IP]`
   - Local OS home directory paths containing usernames: `/Users/<username>/` → `~/`, `/home/<username>/` → `~/`, `C:\Users\<username>\` → `~\` (applied globally to both content and project paths!).
5. **Zero-Leak Audit Counters**:
   - Record only `{category: count}` in `sensitive_excluded` — NEVER log or store the matched secret value.

### Layer 2 — Validation Gate (`scripts/validate_profile.py`)
Before rendering HTML or Markdown, `validate_profile.py` scans every string inside `evidence_pool.json` and `profile_analysis.json` using the same redactor patterns + raw username path detector. If ANY unredacted secret or raw `/Users/<name>/` path survives, validation **FAILS** and blocks rendering until fixed.

### Layer 3 — HTML Privacy Share Mode
The interactive HTML portrait includes a 1-click **🔒 Privacy Share Mode** toggle that obscures project names, timestamps, and verbatim personal quotes (replacing them with signal-only abstracts) so the user can share screenshots safely.

---

## 2. Two-Layer Evidence Architecture (Anti-Hallucination & Falsification)

To prevent the LLM from hallucinating quotes or fitting a flattering archetype first and cherry-picking quotes later, analysis MUST proceed strictly in two separated artifacts:

### Layer 1: Deterministic Extract (`corpus_extract.json` + `telemetry.json`)
- Produced exclusively by `scripts/collect_history.py`.
- Every genuine human message receives a stable immutable ID (`M0001`, `M0002`, ...), platform tag (`claude_code`, `codex`, `antigravity`, `export`), timestamp, anonymized project label, register classification, and redacted text.
- Subagent prompts, system/harness injections (`# AGENTS.md instructions`, `<environment_context>`, `<system-reminder>`, `tool_result`, smoke-test health checks) are stripped before indexing.

### Layer 2: Curated Evidence Pool (`evidence_pool.json`)
- Built BEFORE writing the final personality/Lacanian synthesis.
- Every evidence item MUST contain:
  - `evidence_id` (`E001`, `E002`, ...)
  - `msg_id` (exact ID from `corpus_extract.json`)
  - `framework`: `"hexaco"` | `"mbti"` | `"behavior"` | `"lacan"`
  - `dimension`: e.g. `"openness"`, `"agreeableness"`, `"mbti_tf"`, `"lacan_rsi_symbolic"`, `"lacan_four_discourses"`
  - `polarity`: `"supporting"` | `"counter"`
  - `register`: copied from the source message (or refined with justification)
  - `platform`: `"claude_code"` | `"codex"` | `"antigravity"` | `"export"`
  - `quote`: **verbatim substring** (redacted, ~20–180 chars) copied directly from `corpus_extract.json[msg_id].text` — verified mechanically by `validate_profile.py`!
  - `signal_note`: concise explanation of what behavioral/discursive pattern the quote demonstrates (or contradicts).

### Mandatory Counter-Evidence & Falsification Rules
1. **No Unchallenged Claims**: Every scored HEXACO factor, every MBTI axis, and every major Lacanian hypothesis MUST reference **at least 1 `counter` evidence item** (or, if genuinely zero counter-examples exist in the corpus, an explicit `counter_evidence_note` explaining what counter-signal was searched for and why the corpus lacked opportunity to show it — e.g., single-domain bias).
2. **Quote Grounding Guarantee**: `validate_profile.py` checks that every `quote` in `evidence_pool.json` matches the actual redacted text of its referenced `msg_id` in `corpus_extract.json` (allowing `...` ellipsis segments where each non-ellipsis span ≥ 8 chars must match verbatim after whitespace normalization). Fabricated or paraphrased "quotes" fail validation!
3. **Anti-Sycophancy & Anti-Barnum Checklist**:
   - Every strength MUST be paired with its **structural shadow / cost / friction mode**.
   - Avoid generic Barnum sentences ("you value both creativity and logic", "you can be social when needed but enjoy alone time", "you are a strategic visionary"). Replace them with **falsifiable, corpus-specific behavioral observations** (e.g., "across 14 threads you interrupted the agent whenever output looked unverified, yet in 6 creative sessions you delegated broad stylistic freedom").
   - Never default to `INTJ` without explicitly testing and ruling out `INTP`, `ENTP`, `ENTJ`, and `ISTJ/ISTP` using cognitive function evidence.
