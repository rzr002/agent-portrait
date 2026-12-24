<div align="center">

# ✒️ Agent Portrait Atelier

### **Your AI chat logs know you better than any 100-question quiz.**
### *Stop letting naive prompts stamp every developer `INTJ` — meet the hand-drawn, evidence-verified, 100% offline personal portrait & Lacanian psychoanalysis Skill.*

[![Live Interactive Demo](https://img.shields.io/badge/🎨_Live_Interactive_Demo-Open_Atelier-B23A2A?style=for-the-badge)](https://rzr002.github.io/agent-portrait/)
[![CI](https://img.shields.io/github/actions/workflow/status/rzr002/agent-portrait/ci.yml?style=for-the-badge&label=Tests%20%26%20Audit)](https://github.com/rzr002/agent-portrait/actions)
[![License: MIT](https://img.shields.io/badge/License-MIT-2E5A88?style=for-the-badge)](LICENSE)
[![100% Offline](https://img.shields.io/badge/100%25_Offline-Zero_CDN_%C2%B7_Zero_Upload-2F6B4F?style=for-the-badge)](#privacy--3-layer-redaction)

**English** · [简体中文](README_zh.md) · [Interactive Live Demo →](https://rzr002.github.io/agent-portrait/)

<br/>

<a href="https://rzr002.github.io/agent-portrait/">
  <img src="docs/previews/hero-blueprint.jpg" alt="Agent Portrait Atelier — Cyanotype Blueprint Theme" width="100%" />
</a>

*Cyanotype Blueprint theme featuring the live Da Vinci **HEXACO × 24H Circadian Astrolabe**, adjustable **工笔 ↔ 狂草** roughness slider, 4 cyclable hand-inked hatch styles, and clickable Borromean core.*

</div>

---

## 🎨 Visual Showcase — Hand-Drawn Atelier Frontend

Built as a **single self-contained offline HTML artifact** (zero CDN requests, zero external fonts/scripts) powered by locally vendored MIT-licensed [**Rough.js**](https://roughjs.com/), [**Rough Notation**](https://roughnotation.com/), and [**Perfect Freehand**](https://github.com/steveruizok/perfect-freehand):

| Archival Paper (`宣纸`) | Charcoal Night (`碳笔`) |
| :---: | :---: |
| <img src="docs/previews/hero-archival.jpg" alt="Archival Ink Paper Theme" width="100%" /> | <img src="docs/previews/hero-charcoal.jpg" alt="Charcoal Night Theme" width="100%" /> |
| **HEXACO-6 Radar + Raw-vs-Shrunk Audit + OCEAN Gauges** | **Interactive Lacanian Borromean Knot (`✂ Cut Ring` & `∞ Weave Sinthome`)** |
| <img src="docs/previews/psychometrics-hexaco.jpg" alt="HEXACO Radar and OCEAN Gauges" width="100%" /> | <img src="docs/previews/lacan-borromean.jpg" alt="Lacanian Borromean RSI Knot" width="100%" /> |

> 💡 **Try it right now without installing anything**: Open the [**Live Synthetic Demo**](https://rzr002.github.io/agent-portrait/) → switch between **宣纸 / 碳笔 / 蓝晒 / 古籍**, drag the **工笔 ↔ 狂草** roughness slider, toggle **批注画笔** to draw pressure-sensitive margin notes (and export them as `.svg`), or click **✂ 剪断一环演示** inside the Lacanian Borromean Knot! *(Demo uses a 100% fictional synthetic archive.)*

---

## 🧠 Why Existing "Chat-to-MBTI" Skills Fail — And How `agent-portrait` Fixes Them

Most conversation-history personality skills fall into four traps:

1. **The "Everyone Is INTJ" Coding-Register Bias** — Technical prompts are concise, logical, and solitary by nature. Naive prompts mistake *debugging register* for *personality*, stamping warm, expressive builders as `INTJ`/`INTP`.
   - **Our Fix**: Separates every message into **7 weighted registers** (`meta_reflection 1.5×`, `life_planning 1.4×`, `collaborative_negotiation 1.3×`, `creative_ideation 1.2×`, `research_learning 1.1×`, `architecture_debug 0.7×`, `pure_coding 0.3×`) and enforces **neutral shrinkage** (`[2.2, 3.8]` for HEXACO, `[38, 62]` for MBTI) whenever non-coding signals are sparse.
2. **Sycophancy, Barnum Flattery & Hallucinated Quotes** — Unconstrained LLMs invent flattering genius archetypes and paraphrase quotes that never existed.
   - **Our Fix**: Strict **3-layer pipeline** (`corpus_extract.json` → `evidence_pool.json` → `profile_analysis.json`) gated by a deterministic Python validator ([`scripts/validate_profile.py`](scripts/validate_profile.py)) that **mechanically fails** on fabricated quotes, missing counter-evidence, shrinkage violations, Jungian stack contradictions, or clinical diagnoses.
3. **Subagent & Harness Log Pollution** — Modern agent logs mix human speech with injected `AGENTS.md`, `tool_result`, headless `codex exec` runs, scheduled cron triggers, and memory tidy-ups.
   - **Our Fix**: Multi-agent collector ([`scripts/collect_history.py`](scripts/collect_history.py)) reads **Claude Code**, **Codex**, **Antigravity**, **Orca Desktop**, and **ChatGPT/Claude.ai exports**, stripping harness noise, subagents, and forked-session duplicates so only genuine human speech survives.
4. **Silent Secret & PII Leaks** — Local coding logs routinely hold API keys, JWTs, intranet URLs, emails, and username paths.
   - **Our Fix**: **3-Layer Redaction** (Layer 0 sensitive filename blocklist → Layer 1 deterministic scrubbing *before* any LLM reads a byte → Layer 2 pre-render leak audit → Layer 3 1-click **🔒 Privacy Share Mode** inside the HTML page).

---

## ⚖️ Comparison With Existing Open-Source Skills

| Capability | **Agent Portrait** | VibePortrait | KnowMe | collab-audit | gsd-profile-user | Claude `/insights` |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| **Claude Code + Codex + Antigravity + Orca** | ✅ All 4 + Exports | Claude + Codex | Exports + Feishu | Claude + Codex | Claude only | Claude only |
| **HEXACO-6 + Big Five (OCEAN) + MBTI + Jung** | ✅ Full Dual | MBTI only | MBTI (regex) | Multi-framework | 8 dev dims | Friction only |
| **Anti-Coding-Bias Register Weighting & Shrinkage** | ✅ Enforced | ❌ | ❌ | Partial | Partial | N/A |
| **Mechanical Verbatim Quote & Counter-Evidence Gate** | ✅ `validate_profile.py` | ❌ | Regex quotes | Prompt rules | Prompt rules | ❌ |
| **Optional Lacanian Psychoanalysis (RSI / $S_1$ / 4 Discourses)** | ✅ Interactive | ❌ | ❌ | ❌ | ❌ | ❌ |
| **Hand-Drawn Offline HTML Atelier (Rough.js / Freehand)** | ✅ 4 Themes + Pen | Standard HTML | Markdown | Markdown | Markdown | Standard HTML |
| **3-Layer Secret Redaction + 1-Click Privacy Share Mode** | ✅ Audited | Basic | Local regex | Basic | 2-layer | Local only |

---

## ⚡ Quick Start (30 Seconds)

### Option 1: Universal Skills CLI (Claude Code, Codex, Cursor, Antigravity, OpenClaw)

```bash
npx skills add rzr002/agent-portrait
```

### Option 2: Claude Code Plugin Marketplace

```text
/plugin marketplace add rzr002/agent-portrait
/plugin install agent-portrait@agent-portrait
```

### Option 3: Manual Clone & Symlink (Zero Dependencies, Python 3.9+ stdlib only)

```bash
git clone https://github.com/rzr002/agent-portrait.git ~/.agents/skills/agent-portrait

# Link to whichever agent runtimes you use:
ln -s ~/.agents/skills/agent-portrait ~/.claude/skills/agent-portrait
ln -s ~/.agents/skills/agent-portrait ~/.codex/skills/agent-portrait
ln -s ~/.agents/skills/agent-portrait ~/.gemini/config/skills/agent-portrait
```

### Trigger It In Chat

Just tell your agent:

- *"Analyze my personality, HEXACO, MBTI, and give me a Lacanian psychoanalytic portrait from my local agent history."*
- *"根据我的多端对话历史，给我生成一份带拉康精神分析视角的个人手绘画像。"*
- *(Prefer standard psychometrics without psychoanalysis?)* *"Build my HEXACO + MBTI personal portrait from my agent logs without the Lacanian lens."*

---

## 🧪 Try the Offline Pipeline Locally (Synthetic Demo Included)

Verify the validator and render the included 100% synthetic demo (`examples/demo/`) in 2 seconds with zero dependencies:

```bash
python3 scripts/validate_profile.py \
  --corpus examples/demo/corpus_extract.json \
  --evidence examples/demo/evidence_pool.json \
  --profile examples/demo/profile_analysis.json \
  --telemetry examples/demo/telemetry.json

python3 scripts/render_portrait.py \
  --telemetry examples/demo/telemetry.json \
  --evidence examples/demo/evidence_pool.json \
  --profile examples/demo/profile_analysis.json \
  --output-dir ./demo-out

open ./demo-out/portrait.html
```

---

## 🏗️ 6-Stage Evidence-Verified Architecture

```mermaid
flowchart LR
    S["Local Logs (Read-Only)<br/>Claude Code · Codex<br/>Antigravity · Orca · Exports"] --> C["Stage 1: collect_history.py<br/>Strip Harness + Layer-1 Redact"]
    C --> T["telemetry.json<br/>+ corpus_extract.json"]
    T --> E["Stage 2–3: Evidence Curation<br/>45–80 Verbatim Quotes + Counter-Evidence"]
    E --> P["Stage 4: Synthesis<br/>HEXACO · OCEAN · MBTI/Jung · Lacan"]
    P --> V{"Stage 5: validate_profile.py<br/>Grounding · Shrinkage · Leaks · Ethics"}
    V -->|Fail| E
    V -->|Pass 0 Errors| R["Stage 6: render_portrait.py<br/>portrait.html · portrait-report.md · COLLAB-PROFILE.md"]
```

### Deliverables Generated Per Run

| File | Description |
|---|---|
| `portrait.html` | Self-contained offline **Hand-Drawn Atelier** dossier (4 themes, Astrolabe, roughness/hatch controls, HEXACO radar + Raw-vs-Shrunk overlay, Borromean Cut/Sinthome topology, Four Discourses wheel, pressure-sensitive Doodle Pen + SVG export, searchable Evidence Cabinet, Privacy Share Mode, Print CSS) |
| `portrait-report.md` | Complete archival Markdown report with verbatim citations & counter-evidence |
| `COLLAB-PROFILE.md` | Actionable 8-dimension collaboration directives ready to paste into `CLAUDE.md` / `AGENTS.md` |
| `corpus_extract.json` / `telemetry.json` / `evidence_pool.json` / `profile_analysis.json` | Reproducible, auditable JSON trail |

---

## 🔒 Privacy & 3-Layer Redaction

1. **100% Local Execution**: Pure Python standard library (`collect_history.py`, `redactor.py`, `validate_profile.py`, `render_portrait.py`) + locally vendored MIT frontend assets. Zero telemetry, zero analytics, zero remote API calls, zero CDN URLs.
2. **Layer 0 — File Exclusion**: Hard-blocks `.env*`, `auth.json`, `*oauth*`, `*token*`, `*.pem`, `*.key`, `credentials*`, and `Cookies`.
3. **Layer 1 — Deterministic Pre-LLM Scrubbing**: Redacts OpenAI/Anthropic/Stripe/GitHub/AWS/Google keys, JWTs, `Bearer`/`Basic` credentials, URL query tokens (`?access_token=`, `orca://pair?code=...`), `KEY=VALUE` secrets, high-entropy tokens, PEM blocks, emails, phone numbers, IPs, intranet hostnames, macOS/Windows/Linux username paths, and `/var/folders` hashes *before* the LLM reads your extract.
4. **Layer 2 & 3 — Pre-Render Leak Gate + Share Mode**: `validate_profile.py` recursively scans every output JSON for leaks; `portrait.html` adds a 1-click **🔒 Privacy Share Mode** that masks verbatim quotes, project titles, and timestamps (and disables hidden-quote search) before taking screenshots.

> **Non-Clinical Ethics Boundary**: Both the psychometric and Lacanian modules are **discursive and reflective self-inquiry tools** — never clinical psychology, psychiatric diagnosis, or hiring/evaluation instruments. The validator programmatically blocks clinical pathology labels.

---

## 🧰 Development & Testing

```bash
python3 -m pytest tests/ -v
python3 -W error -m compileall -q scripts tests
node --check assets/portrait-atelier.js
```

## 📄 License & Credits

Released under the [MIT License](LICENSE). Locally vendored hand-drawn libraries ([`assets/vendor/THIRD_PARTY_LICENSES.md`](assets/vendor/THIRD_PARTY_LICENSES.md)):
- **Rough.js** (`v4.6.6`, MIT) & **Rough Notation** (`v0.5.1`, MIT) by Preet Shihn
- **Perfect Freehand** (`v1.2.3`, MIT) by Steve Ruiz
