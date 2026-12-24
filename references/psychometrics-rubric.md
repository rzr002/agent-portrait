# Psychometrics & Anti-Coding-Bias Rubric (HEXACO-6 / Big Five OCEAN + MBTI / Jungian Functions)

This rubric defines the scoring criteria, register weighting, Bayesian neutral shrinkage, and cognitive-function validation rules for `agent-portrait`. Its primary goal is **epistemic honesty**: preventing coding-register prompts from falsely inflating `INTJ`/`INTP` or generating Barnum-effect flattery.

---

## Table of Contents
1. [Register Classification & Psychometric Weights](#1-register-classification--psychometric-weights)
2. [Credibility Score (0–100) & Confidence Tiers](#2-credibility-score-0100--confidence-tiers)
3. [Anti-Coding-Bias Shrinkage Rules](#3-anti-coding-bias-shrinkage-rules)
4. [HEXACO-6 & Big Five (OCEAN) Dual Framework](#4-hexaco-6--big-five-ocean-dual-framework)
5. [MBTI + Jungian Cognitive Function Consistency Check](#5-mbti--jungian-cognitive-function-consistency-check)
6. [8-Dimension Engineering & Collaboration Style](#6-8-dimension-engineering--collaboration-style)

---

## 1. Register Classification & Psychometric Weights

Technical prompts ("fix this bug", "compare Redis vs Postgres", "refactor this loop") measure **task register**, not stable personality traits. Every utterance in `corpus_extract.json` is tagged with one of 7 registers carrying distinct psychometric weights:

| Register | Description | Psychometric Weight | Valid For |
|---|---|---|---|
| `pure_coding` | Syntax, error pastes, build/CI commands, git/shell directives, boilerplate | **0.2×** | Workflow/debugging habits ONLY; never sole basis for personality traits |
| `architecture_debug` | System design trade-offs, hypothesis testing, root-cause debates, verification rules | **0.5×** | Conscientiousness, Openness (inquisitiveness), Thinking process; NOT valid for Extraversion or Agreeableness |
| `research_learning` | Papers, first-principles curiosity, deep dives, conceptual comparisons | **0.8×** | Openness, Learning style, Cognitive style (`N/S`, `Ti/Te`) |
| `creative_ideation` | Visual/film direction, aesthetics, storytelling, naming, humor, divergent brainstorming | **1.0×** | Openness (aesthetic/unconventionality), Feeling/Values, Divergent intuition |
| `collaborative_negotiation` | Pushback, boundary setting, praise, frustration, meta-feedback to the AI, delegation dynamics | **1.2×** | Agreeableness, Honesty-Humility, Emotionality, Assertiveness, Transference |
| `life_planning` | Travel, finance/trading risk, career, daily habits, interpersonal dilemmas, shopping/health | **1.2×** | All HEXACO/OCEAN traits, real-world J/P & S/N, Risk/Emotionality |
| `meta_reflection` | Self-inquiry, psychology/philosophy, values, identity, emotional disclosure | **1.5×** | Deepest signal across Emotionality, Honesty-Humility, Openness, `Fi/Fe`, Lacanian structure |

### Anti-Trap Rule (Message Length Fallacy)
Never map raw message length directly to `E` or `I`. Real-world open-source tools contradict each other on this exact heuristic (`VibePortrait` maps >200 chars to `E`; `KnowMe` maps >500 chars to `I`). Message length reflects *context-packaging workflow*, not social extraversion.

---

## 2. Credibility Score (0–100) & Confidence Tiers

Compute an overall `credibility_score` (0–100) transparently from four components:
- **Sample Volume (0–30)**: `<20` msgs → 0–8; `20–49` → 10–15; `50–199` → 16–22; `200–499` → 23–26; `500+` → 27–30.
- **Register Diversity (0–30)**: Number of distinct non-`pure_coding` registers with ≥5 genuine messages (5 pts each, capped at 30). If `coding_register_ratio > 0.80`, cap this subscore at 12.
- **Temporal & Cross-Context Span (0–20)**: Span in days (`<3d` → 4; `3–14d` → 10; `15–60d` → 15; `>60d` → 20) + bonus if ≥2 platforms or ≥3 distinct projects.
- **Counter-Evidence Rigor (0–20)**: 20 if every scored dimension includes grounded counter-evidence and register caveats; deducted otherwise.

### Per-Dimension Confidence Tiers
- **HIGH**: Weighted non-coding evidence ≥ 10.0 across ≥ 2 distinct registers (or ≥ 2 distinct projects/domains) AND ≥ 1 counter-evidence item explicitly weighed.
- **MEDIUM**: Weighted non-coding evidence 5.0–9.9, OR ≥ 10 signals confined to a single register/project.
- **LOW**: Weighted non-coding evidence < 5.0, OR high contradiction between contexts without clear dominance.
- **UNSCORED**: Zero genuine behavioral signals (score forced to `3.0` / `50%`).

---

## 3. Anti-Coding-Bias Shrinkage Rules

To combat overconfident extrapolation from sparse or coding-heavy corpora, enforce **Neutral Shrinkage**:
1. **HEXACO-6 / OCEAN (1.0–5.0 scale, neutral = 3.0)**:
   - If `weighted_non_coding_signals < 5.0` (or `confidence == "LOW"`): final score MUST stay within **`[2.2, 3.8]`** (`|score - 3.0| <= 0.8`).
   - If `confidence == "UNSCORED"`: score MUST be **`3.0`**.
   - If `coding_register_ratio > 0.75` and a dimension is `Extraversion`, `Emotionality`, or `Honesty-Humility`: cap confidence at `MEDIUM` unless explicit non-coding (`life_planning`, `meta_reflection`, `collaborative_negotiation`) signals exceed 8.0 weighted points.
2. **MBTI Axes (0–100 scale, neutral = 50)**:
   - If `confidence == "LOW"` on an axis: preference strength MUST stay within **`[38, 62]`** (i.e., ≤62% toward either pole), and note the axis as **borderline / ambiguous** (e.g., `I/E uncertain`).
   - Never assign 85%+ certainty to `E/I` purely from solitary human-AI chat unless the user explicitly describes social recharge/drain patterns in `life_planning` or `meta_reflection`.

---

## 4. HEXACO-6 & Big Five (OCEAN) Dual Framework

Score every HEXACO factor on **1.0–5.0** (one decimal place), plus its mapped Big Five (OCEAN) equivalent. Every factor requires **supporting evidence (`msg_id`s)** AND **counter-evidence (`msg_id`s)**.

### H — Honesty-Humility (`honesty_humility`)
- **Facets**: Sincerity, Fairness, Greed-Avoidance, Modesty.
- **High (3.8–5.0) signals**: Admitting mistakes or knowledge gaps openly; rejecting deceptive/cheaty shortcuts ("anti-cheat", "don't fake metrics", "real evidence only"); fairness in trade-offs; modest framing of achievements.
- **Low (1.0–2.2) signals**: Seeking manipulative exploits, status-signaling/grandiosity, instrumentalizing others, gaming metrics over substance.
- **Coding-bias warning**: Demanding strict verification from an AI can indicate Conscientiousness OR fairness/sincerity — verify whether the motive is anti-bullshit integrity (`H+`) or pure technical precision (`C+`).

### E — Emotionality (`emotionality`) *(maps inversely/partially to Big Five Neuroticism)*
- **Facets**: Fearfulness, Anxiety, Dependence, Sentimentality.
- **High (3.8–5.0) signals**: Frequent worry about worst-case loss/failure, seeking reassurance, emotional attachment/empathy in stories or relationships, strong stress reactions to setbacks.
- **Low (1.0–2.2) signals**: Calm detachment under high-stakes failures, self-reliance, low anxiety even with big financial/technical risks, dry pragmatic tone in setbacks.
- **Important distinction**: Sharp impatience or annoyance at an AI mistake is **low Agreeableness (anger/patience)** in HEXACO, NOT high Emotionality! Do not conflate anger with anxiety/sentimentality.

### X — eXtraversion (`extraversion`) *(maps to Big Five Extraversion)*
- **Facets**: Social Self-Esteem, Social Boldness, Sociability, Liveliness.
- **High (3.8–5.0) signals**: Energetic/expressive tone, humor/banter, strong initiative and boldness in leading multi-party projects or public publishing, references to vibrant social engagement.
- **Low (1.0–2.2) signals**: Quiet, understated, self-contained energy, preference for deep solo focus, minimal social banter, conservative self-presentation.
- **Epistemic warning**: Human-AI chat is inherently dyadic and asynchronous. Distinguish *intellectual liveliness/boldness* (observable) from *social gregariousness* (often unobserved → shrink toward 3.0 if no life-register evidence).

### A — Agreeableness (`agreeableness`) *(HEXACO: Forgiveness, Gentleness, Flexibility, Patience)*
- **Facets**: Forgivingness, Gentleness, Flexibility, Patience.
- **High (3.8–5.0) signals**: Patient recovery after AI mistakes, polite collaborative framing ("麻烦看一下", "你觉得呢"), willingness to adjust plans when given reasons, forgiving tone.
- **Low (1.0–2.2) signals**: Blunt/abrasive criticism, low tolerance for deviation or verbosity, rigid insistence on own method, holding grudges or harsh sarcasm when AI errs.
- **Nuance**: Someone can be *polite yet uncompromising* (high Gentleness, low Flexibility) — explicitly call out facet splits instead of flattening!

### C — Conscientiousness (`conscientiousness`) *(maps to Big Five Conscientiousness)*
- **Facets**: Organization, Diligence, Perfectionism, Prudence.
- **High (3.8–5.0) signals**: Multi-step planning, strict verification/audit gates, checking edge cases, zero-tolerance for sloppy shortcuts, long sustained iteration loops.
- **Low (1.0–2.2) signals**: Impulsive "just ship/YOLO" shortcuts, skipping tests, abandoning threads before finishing, dislike of structure.
- **Facet split check**: Many high-Openness builders show **high Perfectionism + high Diligence** on passion projects alongside **low Prudence / high topic-hopping** across parallel projects! Document the facet tension explicitly.

### O — Openness to Experience (`openness`) *(maps to Big Five Openness)*
- **Facets**: Aesthetic Appreciation, Inquisitiveness, Creativity, Unconventionality.
- **High (3.8–5.0) signals**: Cross-domain exploration (e.g., systems engineering + literature + visual design + economics + music), strong aesthetic taste, first-principles curiosity, unconventional synthesis.
- **Low (1.0–2.2) signals**: Narrow adherence to proven conventional templates, indifference to aesthetics or theory, purely utilitarian scope.

### Big Five (OCEAN) Mapping Table
Provide explicit Big Five (1.0–5.0) values derived transparently from HEXACO + non-coding signals:
- **Openness (O)** ≈ HEXACO `O`
- **Conscientiousness (C)** ≈ HEXACO `C`
- **Extraversion (E)** ≈ HEXACO `X`
- **Agreeableness (A)** ≈ blend of HEXACO `A` (gentleness/patience) + `H` (sincerity/modesty) + sentimentality
- **Neuroticism (N)** ≈ HEXACO `E` (anxiety/fearfulness facets) + inverse of HEXACO `A` (anger/irritability facet)

---

## 5. MBTI + Jungian Cognitive Function Consistency Check

MBTI is presented as a **secondary interpretive lens** alongside HEXACO/OCEAN — never as a fixed clinical essence.

### Four Dichotomies (with Anti-Coding-Bias Definitions)
1. **E vs. I (Energy Orientation)**:
   - Look at externalized thinking-aloud, public-facing/audience orientation, interactive brainstorming (`E`) vs. internalized conceptual synthesis, self-contained processing, selective disclosure (`I`).
   - Always check if human-AI chat creates an artificial `I` bias!
2. **N vs. S (Information Processing)**:
   - `N`: Cross-domain analogies, structural patterns, first-principles abstractions, future possibilities, symbolic/metaphorical framing.
   - `S`: Concrete sensory/visual precision, empirical verification against real artifacts/pixels/logs, step-by-step pragmatic execution, distrust of vague abstraction.
   - *Watch out*: A user who BOTH builds grand abstract systems AND obsesses over pixel-level visual precision / real-log empirical proof is showing strong **N + S tension** (e.g., `Ni-Se` or `Ne-Si` axis!), not pure `N`!
3. **T vs. F (Decision Criteria)**:
   - `T`: Impersonal causal logic, falsifiability, ROI/edge/mechanics, objective structural consistency.
   - `F`: Personal resonance, aesthetic/emotional authenticity, values alignment, empathetic sensitivity to narrative/human experience.
   - *Coding-bias guardrail*: Exclude `pure_coding` syntax directives when scoring `T/F`! Judge `T/F` primarily from `creative_ideation`, `life_planning`, `meta_reflection`, and `collaborative_negotiation`.
4. **J vs. P (Outer-World Structure)**:
   - `J`: Closure-seeking, explicit milestones/gates/checklists, intolerance for drift, decisive convergence.
   - `P`: Open-ended exploration, frequent parallel rabbit holes, rapid pivoting when a richer thread appears, keeping options live.

### Mandatory Jungian Cognitive Function Verification
Once a tentative 4-letter type is inferred, verify its **8-function (at minimum 4-function) stack** against the evidence pool:
- `INTJ`: `Ni - Te - Fi - Se` | `INTP`: `Ti - Ne - Si - Fe`
- `ENTJ`: `Te - Ni - Se - Fi` | `ENTP`: `Ne - Ti - Fe - Si`
- `INFJ`: `Ni - Fe - Ti - Se` | `INFP`: `Fi - Ne - Si - Te`
- `ENFJ`: `Fe - Ni - Se - Ti` | `ENFP`: `Ne - Fi - Te - Si`
- `ISTJ`: `Si - Te - Fi - Ne` | `ISFJ`: `Si - Fe - Ti - Ne`
- `ESTJ`: `Te - Si - Ne - Fi` | `ESFJ`: `Fe - Si - Ne - Ti`
- `ISTP`: `Ti - Se - Ni - Fe` | `ISFP`: `Fi - Se - Ni - Te`
- `ESTP`: `Se - Ti - Fe - Ni` | `ESFP`: `Se - Fi - Te - Ni`

**Consistency Audit**:
- Explicitly distinguish **`Ni` vs `Ne`** (convergent singular vision/master-blueprint vs. divergent multi-project curiosity/branching exploration).
- Explicitly distinguish **`Ti` vs `Te`** (internal logical coherence / first-principles derivation vs. external measurable execution / pipelines / deliverables).
- Explicitly distinguish **`Fi` vs `Fe`** (private idiosyncratic aesthetic/moral taste vs. interpersonal harmony/audience emotional attunement).
- Explicitly distinguish **`Se` vs `Si`** (concrete sensory/aesthetic intensity & real-time empirical engagement vs. precedent, reliability, archival preservation).
- If the letters suggest `INTJ` (`Ni-Te`) but the evidence screams `Ne` (constant multi-domain branching across 20 projects) + `Ti` (first-principles obsession), **DO NOT blindly output `INTJ`** — revise to `INTP` or `ENTP`, or explicitly report the letter-vs-function conflict and present the **Runner-Up Type** with discriminating evidence!

---

## 6. 8-Dimension Engineering & Collaboration Style

In addition to psychological traits, summarize the user's actionable AI collaboration profile across 8 dimensions (inspired by `gsd-profile-user`, enhanced for multi-agent workflows):
1. `communication_style`: `terse-direct` | `conversational` | `detailed-structured` | `mixed`
2. `decision_speed`: `fast-intuitive` | `deliberate-informed` | `research-first` | `delegator`
3. `explanation_depth`: `code-only` | `concise` | `detailed` | `educational`
4. `debugging_approach`: `fix-first` | `diagnostic` | `hypothesis-driven` | `collaborative`
5. `aesthetic_ux_standard`: `function-first` | `pragmatic` | `design-conscious` | `auteur-perfectionist`
6. `tool_vendor_philosophy`: `pragmatic-fast` | `conservative` | `thorough-evaluator` | `opinionated-builder`
7. `frustration_triggers`: primary + secondary triggers (`scope-creep`, `hallucination-faking`, `verbosity`, `instruction-drift`, `regression`, `low-craft`)
8. `learning_style`: `self-directed` | `guided` | `first-principles-derivation` | `example-driven`

Always note **context-dependent splits** (e.g., "terse-direct during execution loops, detailed-structured when designing new skills or creative specs").
