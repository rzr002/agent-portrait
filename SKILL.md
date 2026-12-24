---
name: agent-portrait
description: Build a rigorous, evidence-grounded personal portrait from local multi-agent conversation history (Claude Code, Codex, Antigravity, Orca desktop DB, plus optional ChatGPT/Claude web exports). Combines HEXACO-6 + Big Five (OCEAN) + MBTI with Jungian cognitive function verification, anti-coding-bias register weighting and neutral shrinkage, a mechanically verified two-layer evidence pool with mandatory counter-evidence, 3-layer secret/PII redaction, an optional Lacanian psychoanalysis reading (Borromean RSI knot, S1->S2 Master Signifiers, Big Other/transference, Objet petit a & Jouissance, Four Discourses), and a self-contained offline interactive HTML portrait page. Trigger whenever the user asks to analyze their personality, MBTI, Big Five, HEXACO, psychological profile, collaboration habits, Lacanian psychoanalytic self-reading, or personal portrait from their AI chat/agent history ("根据对话历史分析性格", "测测我的 MBTI/大五/HEXACO", "个人画像", "用拉康精神分析分析我自己", "analyze my personality from Claude/Codex/Antigravity logs").
---

# Agent Portrait — Multi-Agent Psychometric & Lacanian Personal Portrait

Build an epistemically honest, 100% local, evidence-verified personal portrait from a user's real multi-agent conversation archive (Claude Code, Codex, Antigravity, Orca desktop, and optional ChatGPT/Claude web exports).

## Why This Architecture Matters

Naive "read chat logs -> guess MBTI" prompts systematically fail in four ways:
1. **Coding-register bias**: Technical prompts look logical, structured, and solitary, inflating `INTJ`/`INTP` even for warmly expressive people. We separate 7 conversational registers, weight non-coding signals higher, and enforce neutral shrinkage when non-coding evidence is sparse.
2. **Sycophancy & Barnum flattery**: Unconstrained LLMs invent flattering archetypes and cherry-pick quotes. We split extraction (`corpus_extract.json`) from evidence curation (`evidence_pool.json`) and synthesis (`profile_analysis.json`), and run a deterministic validator that checks **verbatim quote grounding** and **mandatory counter-evidence**.
3. **Subagent & harness contamination**: Modern agent logs contain injected `AGENTS.md` instructions, `tool_result` blocks, and subagent prompts. Our collector strips harness noise and filters out subagent sessions so only genuine human speech is analyzed.
4. **High-sensitivity credential leakage**: Local agent logs frequently contain raw API keys, tokens, emails, and username file paths. Everything runs 100% offline with 3-layer redaction (Layer 0 file exclusion, Layer 1 deterministic scrubbing before LLM context, Layer 2 pre-render audit gate + Layer 3 HTML Privacy Share Mode).

---

## Workflow (6 Stages)

Determine the skill's directory path (`SKILL_DIR`, the folder containing this `SKILL.md`) and choose a clean output directory (`OUT_DIR`, e.g., `./agent-portrait-output/` — **never** write user data inside `SKILL_DIR`).

### Stage 0 — Consent, Scope & Lens Confirmation

Reading local agent histories is a high-privilege operation. Before scanning files, verify you have explicit user consent (if the user already explicitly asked to analyze their local logs now, proceed directly and briefly state the scope):
- **Sources**: default `all` (`claude_code`, `codex`, `antigravity`, `orca`, plus any user-supplied `--export-file` for ChatGPT/Claude.ai `conversations.json`). Offer `--since-days` and `--exclude-project` if the user wants to restrict scope.
- **Lenses**:
  - Core (always on): Behavioral Telemetry + 8-Dim Collaboration Style + **HEXACO-6 & Big Five (OCEAN)** + **MBTI + Jungian Cognitive Function Audit**.
  - **Lacanian Psychoanalysis Lens** (`lacan`): Include whenever the user asks for psychoanalysis/Lacan/deep unconscious/desire reading OR chooses full portrait; omit cleanly (`lacanian_analysis: {"enabled": false}`) if the user asks for standard psychometrics only.

### Stage 1 — Deterministic Multi-Source Collection & Layer-1 Redaction

Run the stdlib-only collector script (never read raw logs directly into context before redaction):

```bash
python3 "<SKILL_DIR>/scripts/collect_history.py" \
  --output-dir "<OUT_DIR>" \
  --sources all \
  --max-sample 260
```

Useful optional flags:
- `--sources claude,codex,antigravity,orca`
- `--export-file /path/to/chatgpt_conversations.json` (repeatable)
- `--since-days 90`
- `--exclude-project sensitive-work-repo` (repeatable)
- `--max-sample 350` (increase when analyzing very rich multi-month archives)
- `--include-headless-cli` (opt-in to include headless `codex exec` / `antigravity-cli` automation sessions, which are skipped by default)

Inspect the printed summary and `<OUT_DIR>/telemetry.json`:
- If `total_genuine_messages < 20` (`sample_mode == "insufficient"`): inform the user honestly, set low/unscored confidences with neutral shrinkage, and offer targeted follow-up questions rather than guessing.
- Note `coding_register_ratio`, `platform_counts`, `late_night_ratio`, `interaction_dynamics`, `top_projects`, and `top_signifier_candidates`.

### Stage 2 — Load the Analytical Rubrics

Before interpreting a single utterance, read the relevant reference documents in `<SKILL_DIR>/references/`:
1. Always read `references/psychometrics-rubric.md` (register weights, shrinkage bounds, HEXACO/OCEAN mapping, MBTI/Jung consistency rules).
2. Always read `references/evidence-and-redaction.md` (two-layer grounding rules, counter-evidence requirements, anti-Barnum rules).
3. Always read `references/output-schemas.md` (exact JSON contracts for `evidence_pool.json` and `profile_analysis.json`).
4. If the Lacanian lens is enabled, read `references/lacan-framework.md` (RSI Borromean topology, $S_1 \to S_2$ & scansion, Big Other $A \to \not{A}$, Objet petit $a$ & Jouissance, Four Discourses, and strict non-clinical ethical boundaries).

### Stage 3 — Curate Layer 2: `evidence_pool.json` (Evidence Before Conclusions)

Read `<OUT_DIR>/corpus_extract.json` thoroughly (in chunks if large). Do NOT decide on an archetype first; first curate **45–80 grounded observations** into `<OUT_DIR>/evidence_pool.json` covering:
- `hexaco` (both `supporting` AND `counter` items for each of the 6 factors)
- `mbti` (supporting AND counter items for `ei`, `ns`, `tf`, `jp` + cognitive functions `Ni/Ne/Ti/Te/Fi/Fe/Si/Se`)
- `behavior` (signals for the 8 collaboration dimensions + context-dependent splits)
- `lacan` (if enabled: verbatim Master Signifiers $S_1$, scansion/interruption moments, RSI tensions, AI-as-Big-Other transference & barring moments, Objet $a$ / Jouissance loops, Four Discourses shifts, plus counter-evidence)

**Grounding discipline**: Every `quote` MUST be copied **verbatim** from the redacted `text` of its cited `msg_id` in `corpus_extract.json` (you may trim with `...`, but never paraphrase or alter words). Never copy any secret or raw username path.

### Stage 4 — Synthesize Layer 3: `profile_analysis.json`

Synthesize `<OUT_DIR>/profile_analysis.json` strictly from `<OUT_DIR>/telemetry.json` and `<OUT_DIR>/evidence_pool.json` following `references/output-schemas.md`:
- Compute `credibility` transparently (volume + register diversity + temporal span + counter-evidence).
- Enforce **neutral shrinkage**: any HEXACO factor with `LOW` confidence or `< 5.0` non-coding weighted signals MUST remain within `[2.2, 3.8]`; any `LOW`-confidence MBTI axis MUST remain within `[38, 62]`.
- Perform the **Jungian cognitive function consistency check** and explicitly contrast `primary_type` against `runner_up_type`.
- Balance every strength with concrete, corpus-specific **blind spots / friction loops** (no generic Barnum flattery).
- If `lacanian_analysis` is enabled: complete all 6 modules in `references/lacan-framework.md`, preserving strict **non-clinical ethics** (analyze discursive/transferential structures, NEVER diagnose clinical neurosis/psychosis/perversion/psychiatric disorders) and include ≥3 non-psychoanalytic counter-readings + ≥3 open reflective questions.

### Stage 5 — Mechanical Audit Gate (`validate_profile.py`)

Run the deterministic validator BEFORE rendering anything:

```bash
python3 "<SKILL_DIR>/scripts/validate_profile.py" \
  --corpus "<OUT_DIR>/corpus_extract.json" \
  --evidence "<OUT_DIR>/evidence_pool.json" \
  --profile "<OUT_DIR>/profile_analysis.json" \
  --telemetry "<OUT_DIR>/telemetry.json"
```

If validation fails (exit code 1):
- Fix every reported `[SECRET_LEAK]`, `[GROUNDING]`, `[COUNTER_EVIDENCE]`, `[SHRINKAGE]`, `[JUNG_CONSISTENCY]`, `[LACAN_ETHICS]`, or `[SCHEMA]` error.
- Re-run until `"passed": true` with zero errors. Never bypass validation.

### Stage 6 — Render Deliverables & Present Findings

Generate the interactive offline HTML portrait, full Markdown report, and copyable Agent collaboration profile:

```bash
python3 "<SKILL_DIR>/scripts/render_portrait.py" \
  --telemetry "<OUT_DIR>/telemetry.json" \
  --evidence "<OUT_DIR>/evidence_pool.json" \
  --profile "<OUT_DIR>/profile_analysis.json" \
  --output-dir "<OUT_DIR>"
```

Deliverables produced in `<OUT_DIR>`:
- `portrait.html` — self-contained offline Atelier hand-drawn interactive dossier powered by locally vendored Rough.js + Rough Notation + Perfect Freehand (live Da Vinci psychometric/circadian Astrolabe, 4 pigment media themes: Archival Ink / Charcoal Night / Cyanotype Blueprint / Vermilion Folio, adjustable 工笔↔狂草 roughness dial, dual-mode circadian Bars/Polar Rose, interactive HEXACO radar with Raw-vs-Shrunk overlay, Jungian cognitive stack flow, topological Borromean RSI knot with Cut/Sinthome demo, Master Signifier constellation, Seminar XVII Four Discourses quarter-turn wheel, calligraphic margin annotation pen, searchable Evidence+Counter-Evidence cabinet, 1-click 🔒 Privacy Share Mode, and optional Web Audio paper/pen foley).
- `portrait-report.md` — archival long-form Markdown report.
- `COLLAB-PROFILE.md` — actionable directives ready to paste into `CLAUDE.md` / `AGENTS.md`.
- `corpus_extract.json`, `telemetry.json`, `evidence_pool.json`, `profile_analysis.json` — full reproducible audit trail.

Present a concise, honest synthesis to the user highlighting:
1. Data footprint, coding-register ratio, and redaction audit counts;
2. Key psychometric findings (HEXACO + Big Five + MBTI & Runner-Up + low-confidence caveats);
3. Key Lacanian insights (if enabled) + open reflective questions;
4. Direct file links to `portrait.html`, `portrait-report.md`, and `COLLAB-PROFILE.md`, and offer to refine low-confidence dimensions via targeted follow-up questions.
