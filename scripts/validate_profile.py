#!/usr/bin/env python3
"""
Deterministic auditor & schema validator for agent-portrait.
Enforces:
  1. JSON schema completeness (HEXACO-6, Big Five OCEAN, MBTI+Jung, 8-dim Collab, optional Lacan)
  2. Layer-2 zero-leak secret/PII/username-path audit
  3. Verbatim quote grounding against corpus_extract.json (anti-hallucination)
  4. Mandatory counter-evidence / falsification coverage
  5. Anti-coding-bias neutral shrinkage bounds
  6. Jungian cognitive function stack consistency
  7. Lacanian non-clinical ethics boundary (blocks clinical diagnosis while allowing discourse terms & disclaimers)

Python 3.9+ stdlib only.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

try:
    from scripts.redactor import scan_for_leaks
except ImportError:
    from redactor import scan_for_leaks  # type: ignore

HEXACO_KEYS = (
    "honesty_humility",
    "emotionality",
    "extraversion",
    "agreeableness",
    "conscientiousness",
    "openness",
)
OCEAN_KEYS = ("openness", "conscientiousness", "extraversion", "agreeableness", "neuroticism")
MBTI_AXES = ("ei", "ns", "tf", "jp")
COLLAB_KEYS = (
    "communication_style",
    "decision_speed",
    "explanation_depth",
    "debugging_approach",
    "aesthetic_ux_standard",
    "tool_vendor_philosophy",
    "frustration_triggers",
    "learning_style",
)
VALID_CONFIDENCES = {"HIGH", "MEDIUM", "LOW", "UNSCORED"}

CANONICAL_JUNG_STACKS: Dict[str, Tuple[str, str, str, str]] = {
    "INTJ": ("Ni", "Te", "Fi", "Se"),
    "INTP": ("Ti", "Ne", "Si", "Fe"),
    "ENTJ": ("Te", "Ni", "Se", "Fi"),
    "ENTP": ("Ne", "Ti", "Fe", "Si"),
    "INFJ": ("Ni", "Fe", "Ti", "Se"),
    "INFP": ("Fi", "Ne", "Si", "Te"),
    "ENFJ": ("Fe", "Ni", "Se", "Ti"),
    "ENFP": ("Ne", "Fi", "Te", "Si"),
    "ISTJ": ("Si", "Te", "Fi", "Ne"),
    "ISFJ": ("Si", "Fe", "Ti", "Ne"),
    "ESTJ": ("Te", "Si", "Ne", "Fi"),
    "ESFJ": ("Fe", "Si", "Ne", "Ti"),
    "ISTP": ("Ti", "Se", "Ni", "Fe"),
    "ISFP": ("Fi", "Se", "Ni", "Te"),
    "ESTP": ("Se", "Ti", "Fe", "Ni"),
    "ESFP": ("Se", "Fi", "Te", "Ni"),
}

# Forbidden clinical diagnosis patterns in Lacanian module (ignoring explicit negations in the SAME clause)
_FORBIDDEN_CLINICAL_PATTERNS = (
    re.compile(r"(?<!不)(?<!非)(?<!绝非)(?<!不是)(?:临床诊断(?:为|[:：])|确诊(?:为|[:：])?|属于(?:临床)?(?:精神病|倒错|强迫型?神经症|歇斯底里症)结构)"),
    re.compile(r"(?:你是|你属于|可诊断为)(?:典型的)?(?:强迫型?神经症|强迫症|精神病患者|精神分裂|边缘型人格|自恋型人格|抑郁症患者)"),
    re.compile(r"(?i)\b(?:you (?:are|have) (?:an? )?(?:obsessional neurotic|psychotic|pervert|borderline|narcissist|npd|bpd|adhd|depression|psychosis)|clinical diagnosis(?: of)?|diagnosed with (?:npd|bpd|adhd|psychosis|neurosis|depression))\b"),
)
_NEGATION_CONTEXT_RE = re.compile(
    r"(?:绝不|并非|不是|不做|不构成|严禁|禁止|而非|not a clinical|never issues|does not diagnose|no clinical diagnosis|cannot diagnose)",
    re.IGNORECASE,
)


def _is_number(val: Any) -> bool:
    return isinstance(val, (int, float)) and not isinstance(val, bool)


def _norm_ws(s: str) -> str:
    return re.sub(r"\s+", " ", s.strip())


def quote_matches_corpus(quote: str, corpus_text: str) -> bool:
    """
    Verify quote is a verbatim (whitespace-normalized) excerpt of corpus_text, allowing '...' / '…' splits.
    All non-empty segments must appear in strictly monotonic order (blocks fabricated short prefixes and splicing).
    """
    q = _norm_ws(quote)
    c = _norm_ws(corpus_text)
    if not q or not c:
        return False
    # Strip leading/trailing quotes if LLM accidentally wrapped them
    q = q.strip('"\'“”‘’').strip()
    if len(q) < 4:
        return False
    if q in c:
        return True
    segments = [seg.strip() for seg in re.split(r"\.{3}|…", q) if seg.strip()]
    if not segments:
        return False
    # Require total matched content >= 4 chars and EVERY segment to match in order
    if sum(len(seg) for seg in segments) < 4:
        return False
    cursor = 0
    for seg in segments:
        pos = c.find(seg, cursor)
        if pos == -1:
            return False
        cursor = pos + len(seg)
    return True


def _collect_strings(obj: Any, path: str = "$") -> List[Tuple[str, str]]:
    out: List[Tuple[str, str]] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            out.extend(_collect_strings(v, f"{path}.{k}"))
    elif isinstance(obj, list):
        for i, item in enumerate(obj):
            out.extend(_collect_strings(item, f"{path}[{i}]"))
    elif isinstance(obj, str):
        out.append((path, obj))
    return out


def _collect_evidence_refs(obj: Any, path: str = "$") -> List[Tuple[str, str]]:
    refs: List[Tuple[str, str]] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k.endswith("evidence_ids") and isinstance(v, list):
                for idx, eid in enumerate(v):
                    if isinstance(eid, str):
                        refs.append((f"{path}.{k}[{idx}]", eid))
            else:
                refs.extend(_collect_evidence_refs(v, f"{path}.{k}"))
    elif isinstance(obj, list):
        for i, item in enumerate(obj):
            refs.extend(_collect_evidence_refs(item, f"{path}[{i}]"))
    return refs


def validate_artifacts(
    corpus: Dict[str, Any],
    evidence_pool: Dict[str, Any],
    profile: Dict[str, Any],
    strict: bool = True,
    telemetry: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Validate corpus + evidence_pool + profile_analysis (plus optional telemetry sync).
    Returns {"passed": bool, "errors": [...], "warnings": [...], "stats": {...}}.
    """
    errors: List[str] = []
    warnings: List[str] = []

    # --- 1. Index corpus messages ---
    msg_index: Dict[str, str] = {}
    for m in corpus.get("messages", []):
        if isinstance(m, dict) and m.get("msg_id"):
            msg_index[str(m["msg_id"])] = str(m.get("text") or "")
    if not msg_index:
        warnings.append("corpus_extract.json contains 0 messages.")

    # --- 2. Layer-2 Secret/PII Leak Audit (HARD FAIL) ---
    leak_targets: List[Tuple[str, Dict[str, Any]]] = [
        ("corpus_extract", corpus),
        ("evidence_pool", evidence_pool),
        ("profile_analysis", profile),
    ]
    if isinstance(telemetry, dict):
        leak_targets.append(("telemetry", telemetry))
    for label, payload in leak_targets:
        leaks = scan_for_leaks(payload)
        for lk in leaks:
            errors.append(
                f"[SECRET_LEAK] Potential unredacted {lk['category']} in {label} at {lk['path']} (count={lk['count']})."
            )

    # --- 3. Evidence Pool Integrity & Verbatim Quote Grounding ---
    ev_items = evidence_pool.get("items")
    if not isinstance(ev_items, list) or not ev_items:
        errors.append("[SCHEMA] evidence_pool.items must be a non-empty list.")
        ev_items = []

    ev_by_id: Dict[str, Dict[str, Any]] = {}
    grounded_count = 0
    counter_pool_count = 0
    for idx, item in enumerate(ev_items):
        if not isinstance(item, dict):
            errors.append(f"[SCHEMA] evidence_pool.items[{idx}] must be an object.")
            continue
        eid = str(item.get("evidence_id") or "").strip()
        mid = str(item.get("msg_id") or "").strip()
        quote = str(item.get("quote") or "").strip()
        pol = str(item.get("polarity") or "").strip()
        fw = str(item.get("framework") or "").strip()

        if not eid:
            errors.append(f"[SCHEMA] evidence_pool.items[{idx}] missing evidence_id.")
            continue
        if eid in ev_by_id:
            errors.append(f"[SCHEMA] Duplicate evidence_id '{eid}'.")
        ev_by_id[eid] = item

        if pol not in ("supporting", "counter"):
            errors.append(f"[SCHEMA] {eid} has invalid polarity '{pol}' (expected 'supporting' or 'counter').")
        elif pol == "counter":
            counter_pool_count += 1

        if fw not in ("hexaco", "mbti", "behavior", "lacan"):
            errors.append(f"[SCHEMA] {eid} has invalid framework '{fw}'.")

        if not mid or mid not in msg_index:
            errors.append(f"[GROUNDING] {eid} references unknown msg_id '{mid}' not found in corpus_extract.json.")
        else:
            if not quote_matches_corpus(quote, msg_index[mid]):
                errors.append(
                    f"[GROUNDING] {eid} quote does not match corpus_extract[{mid}] verbatim (possible fabrication/paraphrase)."
                )
            else:
                grounded_count += 1

    # --- 4. Profile Top-Level Schema & Reference Resolution ---
    for key in ("headline", "credibility", "anti_bias_audit", "hexaco", "big_five_ocean", "mbti", "collaboration_style"):
        if key not in profile or not isinstance(profile[key], dict):
            errors.append(f"[SCHEMA] profile_analysis missing required object '{key}'.")

    # Verify every evidence_id referenced in profile exists in evidence_pool
    all_refs = _collect_evidence_refs(profile)
    for ref_path, eid in all_refs:
        if eid not in ev_by_id:
            errors.append(f"[REFERENCE] Unknown evidence_id '{eid}' referenced at {ref_path}.")

    cred = profile.get("credibility", {}) if isinstance(profile.get("credibility"), dict) else {}
    sample_mode = str(cred.get("sample_mode") or corpus.get("sample_mode") or "full")
    coding_ratio = float(cred["coding_register_ratio"]) if _is_number(cred.get("coding_register_ratio")) else 0.0

    # Optional telemetry synchronization audit
    if isinstance(telemetry, dict):
        tel_ratio = telemetry.get("coding_register_ratio")
        if _is_number(tel_ratio) and abs(float(tel_ratio) - coding_ratio) > 0.005:
            errors.append(
                f"[SYNC] profile.credibility.coding_register_ratio ({coding_ratio}) differs from telemetry.coding_register_ratio ({tel_ratio})."
            )
        tel_mode = telemetry.get("sample_mode")
        if isinstance(tel_mode, str) and tel_mode and sample_mode != tel_mode:
            errors.append(
                f"[SYNC] profile.credibility.sample_mode ({sample_mode!r}) differs from telemetry.sample_mode ({tel_mode!r})."
            )

    # Credibility arithmetic & bounds check
    ov_score = cred.get("overall_score")
    if not _is_number(ov_score) or not (0 <= float(ov_score) <= 100):
        errors.append(f"[SCHEMA] credibility.overall_score must be a number in [0, 100], got {ov_score!r}.")
    else:
        sub_specs = (
            ("volume_score", 30),
            ("register_diversity_score", 30),
            ("temporal_span_score", 20),
            ("counter_evidence_score", 20),
        )
        present_subs: List[float] = []
        for skey, smax in sub_specs:
            if skey in cred:
                sv = cred[skey]
                if not _is_number(sv) or not (0 <= float(sv) <= smax):
                    errors.append(f"[SCHEMA] credibility.{skey} must be in [0, {smax}], got {sv!r}.")
                else:
                    present_subs.append(float(sv))
        if len(present_subs) == 4:
            sub_sum = sum(present_subs)
            if abs(float(ov_score) - sub_sum) > 1.0:
                errors.append(
                    f"[SCHEMA] credibility.overall_score ({ov_score}) does not equal sum of 4 subscores ({sub_sum})."
                )

    # --- 5. HEXACO-6 Validation + Shrinkage + Counter-Evidence ---
    hexaco = profile.get("hexaco", {}) if isinstance(profile.get("hexaco"), dict) else {}
    hexaco_with_counter = 0
    for dim in HEXACO_KEYS:
        d = hexaco.get(dim)
        if not isinstance(d, dict):
            errors.append(f"[SCHEMA] hexaco.{dim} missing.")
            continue
        score = d.get("score")
        conf = str(d.get("confidence") or "")
        nc_sig = d.get("non_coding_weighted_signals")
        supp = d.get("supporting_evidence_ids") or []
        cnt = d.get("counter_evidence_ids") or []
        cnt_note = str(d.get("counter_evidence_note") or "").strip()

        if conf not in VALID_CONFIDENCES:
            errors.append(f"[SCHEMA] hexaco.{dim}.confidence invalid: '{conf}'.")
        if not _is_number(score) or not (1.0 <= float(score) <= 5.0):
            errors.append(f"[SCHEMA] hexaco.{dim}.score must be float in [1.0, 5.0], got {score!r}.")
            continue
        fscore = float(score)

        # Prevent same evidence_id being cited as both support and counter in the same dimension
        overlap = set(supp) & set(cnt)
        if overlap:
            errors.append(
                f"[EVIDENCE] hexaco.{dim} cites the same evidence_id(s) {sorted(overlap)} in both supporting and counter lists."
            )

        # Shrinkage enforcement
        if conf == "UNSCORED":
            if abs(fscore - 3.0) > 0.05:
                errors.append(f"[SHRINKAGE] hexaco.{dim} is UNSCORED but score={fscore} (must be 3.0).")
        else:
            if not supp:
                errors.append(f"[EVIDENCE] hexaco.{dim} has confidence={conf} but zero supporting_evidence_ids.")
            if cnt:
                hexaco_with_counter += 1
            elif not cnt_note:
                errors.append(
                    f"[COUNTER_EVIDENCE] hexaco.{dim} lacks both counter_evidence_ids and counter_evidence_note."
                )

            if conf == "LOW" and not (2.2 <= fscore <= 3.8):
                errors.append(
                    f"[SHRINKAGE] hexaco.{dim} has LOW confidence so score={fscore} must shrink within [2.2, 3.8]."
                )
            if not _is_number(nc_sig) or float(nc_sig) < 0:
                errors.append(
                    f"[SCHEMA] hexaco.{dim}.non_coding_weighted_signals must be a non-negative number when confidence={conf}."
                )
            else:
                if float(nc_sig) < 5.0:
                    if conf == "HIGH":
                        errors.append(
                            f"[SHRINKAGE] hexaco.{dim} has non_coding_weighted_signals={nc_sig} < 5.0; cannot be HIGH confidence."
                        )
                    if not (2.2 <= fscore <= 3.8):
                        errors.append(
                            f"[SHRINKAGE] hexaco.{dim} has non_coding_weighted_signals={nc_sig} < 5.0; score={fscore} must shrink within [2.2, 3.8]."
                        )
                # Rubric rule: if coding_register_ratio > 0.75, cap E/X/H at MEDIUM unless non-coding signals > 8.0
                if (
                    coding_ratio > 0.75
                    and dim in ("extraversion", "emotionality", "honesty_humility")
                    and conf == "HIGH"
                    and float(nc_sig) <= 8.0
                ):
                    errors.append(
                        f"[SHRINKAGE] hexaco.{dim} cannot be HIGH when coding_register_ratio={coding_ratio:.2f} > 0.75 and non_coding_weighted_signals={nc_sig} <= 8.0."
                    )

    if sample_mode == "full" and strict and hexaco_with_counter < 4:
        errors.append(
            f"[COUNTER_EVIDENCE] In full mode, at least 4/6 HEXACO dimensions must cite concrete counter_evidence_ids (found {hexaco_with_counter})."
        )

    # --- 6. Big Five OCEAN ---
    ocean = profile.get("big_five_ocean", {}) if isinstance(profile.get("big_five_ocean"), dict) else {}
    for dim in OCEAN_KEYS:
        d = ocean.get(dim)
        if not isinstance(d, dict):
            errors.append(f"[SCHEMA] big_five_ocean.{dim} missing.")
            continue
        sc = d.get("score")
        if not _is_number(sc) or not (1.0 <= float(sc) <= 5.0):
            errors.append(f"[SCHEMA] big_five_ocean.{dim}.score must be in [1.0, 5.0], got {sc!r}.")

    # --- 7. MBTI + Jungian Cognitive Function Consistency ---
    mbti = profile.get("mbti", {}) if isinstance(profile.get("mbti"), dict) else {}
    ptype = str(mbti.get("primary_type") or "").upper()
    rtype = str(mbti.get("runner_up_type") or "").upper()
    if ptype not in CANONICAL_JUNG_STACKS:
        errors.append(f"[SCHEMA] mbti.primary_type '{ptype}' is not a valid 4-letter MBTI code.")
    if rtype not in CANONICAL_JUNG_STACKS:
        errors.append(f"[SCHEMA] mbti.runner_up_type '{rtype}' is not a valid 4-letter MBTI code.")
    elif rtype == ptype:
        errors.append(f"[SCHEMA] mbti.runner_up_type must differ from primary_type ('{ptype}').")

    axes = mbti.get("axes", {}) if isinstance(mbti.get("axes"), dict) else {}
    axis_letters = {"ei": ("E", "I", 0), "ns": ("N", "S", 1), "tf": ("T", "F", 2), "jp": ("J", "P", 3)}
    for ax in MBTI_AXES:
        a = axes.get(ax)
        if not isinstance(a, dict):
            errors.append(f"[SCHEMA] mbti.axes.{ax} missing.")
            continue
        sc = a.get("score_toward_first_letter")
        conf = str(a.get("confidence") or "")
        pole = str(a.get("pole") or "").upper()
        first_l, second_l, pos_idx = axis_letters[ax]
        if conf not in VALID_CONFIDENCES:
            errors.append(f"[SCHEMA] mbti.axes.{ax}.confidence invalid: '{conf}'.")
        if not _is_number(sc) or not (0 <= float(sc) <= 100):
            errors.append(f"[SCHEMA] mbti.axes.{ax}.score_toward_first_letter must be in [0, 100].")
        else:
            fsc = float(sc)
            if conf == "UNSCORED" and abs(fsc - 50.0) > 1.0:
                errors.append(
                    f"[SHRINKAGE] mbti.axes.{ax} is UNSCORED; score={sc} must be neutral (50)."
                )
            elif conf == "LOW" and not (38 <= fsc <= 62):
                errors.append(
                    f"[SHRINKAGE] mbti.axes.{ax} is LOW confidence; score={sc} must shrink within [38, 62]."
                )
            if pole not in (first_l, second_l):
                errors.append(f"[SCHEMA] mbti.axes.{ax}.pole must be '{first_l}' or '{second_l}', got '{pole}'.")
            else:
                if pole == first_l and fsc < 50:
                    errors.append(
                        f"[SCHEMA] mbti.axes.{ax} pole='{pole}' contradicts score_toward_first_letter={sc} (< 50)."
                    )
                elif pole == second_l and fsc > 50:
                    errors.append(
                        f"[SCHEMA] mbti.axes.{ax} pole='{pole}' contradicts score_toward_first_letter={sc} (> 50)."
                    )
                if ptype in CANONICAL_JUNG_STACKS and pole != ptype[pos_idx]:
                    errors.append(
                        f"[SCHEMA] mbti.axes.{ax} pole='{pole}' contradicts primary_type='{ptype}'."
                    )
        supp_ax = a.get("supporting_evidence_ids") or []
        cnt_ax = a.get("counter_evidence_ids") or []
        if set(supp_ax) & set(cnt_ax):
            errors.append(
                f"[EVIDENCE] mbti.axes.{ax} cites overlapping evidence_ids in supporting and counter lists."
            )
        if sample_mode == "full" and conf != "UNSCORED":
            if not supp_ax:
                errors.append(f"[EVIDENCE] mbti.axes.{ax} missing supporting_evidence_ids.")
            if not cnt_ax:
                errors.append(f"[COUNTER_EVIDENCE] mbti.axes.{ax} missing counter_evidence_ids.")

    jung = mbti.get("jungian_functions", {}) if isinstance(mbti.get("jungian_functions"), dict) else {}
    stack = jung.get("stack", [])
    if not isinstance(stack, list) or len(stack) != 4:
        errors.append("[SCHEMA] mbti.jungian_functions.stack must have exactly 4 functions.")
    elif ptype in CANONICAL_JUNG_STACKS:
        got_funcs = tuple(str(s.get("function") or "") for s in stack if isinstance(s, dict))
        expected = CANONICAL_JUNG_STACKS[ptype]
        if got_funcs != expected:
            verdict = str(jung.get("consistency_verdict") or "")
            expl = str(jung.get("consistency_explanation") or "").strip()
            if verdict == "TENSION_DETECTED" and len(expl) >= 20:
                warnings.append(
                    f"[JUNG_TENSION] Listed stack {got_funcs} differs from canonical {ptype} stack {expected} (explicitly documented as TENSION_DETECTED)."
                )
            else:
                errors.append(
                    f"[JUNG_CONSISTENCY] Listed stack {got_funcs} does not match canonical {ptype} stack {expected} (set consistency_verdict='TENSION_DETECTED' with explanation or align primary_type)."
                )

    # --- 8. 8-Dimension Collaboration Style ---
    collab = profile.get("collaboration_style", {}) if isinstance(profile.get("collaboration_style"), dict) else {}
    for ckey in COLLAB_KEYS:
        c = collab.get(ckey)
        if not isinstance(c, dict):
            errors.append(f"[SCHEMA] collaboration_style.{ckey} missing.")
            continue
        if not str(c.get("agent_directive") or "").strip():
            errors.append(f"[SCHEMA] collaboration_style.{ckey}.agent_directive must be non-empty.")

    # --- 9. Optional Lacanian Psychoanalysis Module ---
    lacan = profile.get("lacanian_analysis")
    lacan_enabled = isinstance(lacan, dict) and lacan.get("enabled") is True
    if lacan_enabled:
        if not str(lacan.get("epistemic_disclaimer") or "").strip():
            errors.append("[LACAN] lacanian_analysis.epistemic_disclaimer is required.")

        # Non-clinical ethics gate (clause-bounded negation check prevents cross-clause bypasses)
        for spath, sval in _collect_strings(lacan, "$.lacanian_analysis"):
            if spath.endswith("epistemic_disclaimer"):
                continue
            for pat in _FORBIDDEN_CLINICAL_PATTERNS:
                m = pat.search(sval)
                if m:
                    # Isolate only the current clause (delimited by sentence/clause punctuation)
                    clause_start = max((sval.rfind(ch, 0, m.start()) for ch in "，。；;！!？?\n"), default=-1) + 1
                    clause_end_cands = [sval.find(ch, m.end()) for ch in "，。；;！!？?\n"]
                    clause_end = min((idx for idx in clause_end_cands if idx != -1), default=len(sval))
                    clause = sval[clause_start:clause_end]
                    if not _NEGATION_CONTEXT_RE.search(clause):
                        errors.append(
                            f"[LACAN_ETHICS] Forbidden clinical diagnostic phrasing at {spath}: '{m.group(0)}'. Reframe strictly as discursive/structural reading."
                        )

        rsi = lacan.get("three_orders_rsi")
        if not isinstance(rsi, dict):
            errors.append("[LACAN] lacanian_analysis.three_orders_rsi missing.")
        else:
            sal = rsi.get("salience_pct", {})
            if not isinstance(sal, dict):
                errors.append("[LACAN] three_orders_rsi.salience_pct must be an object.")
            else:
                vals = [sal.get(k) for k in ("symbolic", "imaginary", "real")]
                if not all(_is_number(v) and 0 <= float(v) <= 100 for v in vals):
                    errors.append(f"[LACAN] three_orders_rsi.salience_pct values must each be in [0, 100], got {sal!r}.")
                else:
                    s_sum = sum(float(v) for v in vals)
                    if not (98 <= s_sum <= 102):
                        errors.append(f"[LACAN] three_orders_rsi.salience_pct must sum to 100 (got {s_sum}).")
            for order in ("symbolic", "imaginary", "real"):
                o = rsi.get(order)
                if not isinstance(o, dict) or not o.get("evidence_ids"):
                    errors.append(f"[LACAN] three_orders_rsi.{order} missing or has no evidence_ids.")

        ms = lacan.get("master_signifiers", {})
        sigs = ms.get("signifiers") if isinstance(ms, dict) else None
        if not isinstance(sigs, list) or len(sigs) < 3:
            errors.append("[LACAN] master_signifiers.signifiers must contain at least 3 recurring S1 items.")

        bot = lacan.get("big_other_and_transference")
        if not isinstance(bot, dict) or not bot.get("evidence_ids"):
            errors.append("[LACAN] big_other_and_transference missing or has no evidence_ids.")

        oa = lacan.get("objet_a_and_jouissance")
        if not isinstance(oa, dict) or not oa.get("evidence_ids"):
            errors.append("[LACAN] objet_a_and_jouissance missing or has no evidence_ids.")

        fd = lacan.get("four_discourses")
        if not isinstance(fd, dict):
            errors.append("[LACAN] four_discourses missing.")
        else:
            dist = fd.get("distribution_pct", {})
            if not isinstance(dist, dict):
                errors.append("[LACAN] four_discourses.distribution_pct must be an object.")
            else:
                dvals = [dist.get(k) for k in ("master", "university", "hysteric", "analyst")]
                if not all(_is_number(v) and 0 <= float(v) <= 100 for v in dvals):
                    errors.append(f"[LACAN] four_discourses.distribution_pct values must each be in [0, 100], got {dist!r}.")
                else:
                    d_sum = sum(float(v) for v in dvals)
                    if not (98 <= d_sum <= 102):
                        errors.append(f"[LACAN] four_discourses.distribution_pct must sum to 100 (got {d_sum}).")
            if not fd.get("evidence_ids"):
                errors.append("[LACAN] four_discourses missing evidence_ids.")

        ncr = lacan.get("non_psychoanalytic_counter_readings")
        if not isinstance(ncr, list) or len(ncr) < 3:
            errors.append("[LACAN] non_psychoanalytic_counter_readings must contain at least 3 alternative readings.")
        oaq = lacan.get("open_analytic_questions")
        if not isinstance(oaq, list) or len(oaq) < 3:
            errors.append("[LACAN] open_analytic_questions must contain at least 3 reflective questions.")

    return {
        "passed": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "stats": {
            "corpus_messages": len(msg_index),
            "evidence_pool_items": len(ev_items),
            "grounded_quotes": grounded_count,
            "counter_evidence_items_in_pool": counter_pool_count,
            "hexaco_dimensions_with_counter": hexaco_with_counter,
            "lacan_enabled": lacan_enabled,
        },
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    p = argparse.ArgumentParser(description="Validate evidence_pool.json and profile_analysis.json against corpus_extract.json.")
    p.add_argument("--corpus", required=True, help="Path to corpus_extract.json")
    p.add_argument("--evidence", required=True, help="Path to evidence_pool.json")
    p.add_argument("--profile", required=True, help="Path to profile_analysis.json")
    p.add_argument("--telemetry", default=None, help="Optional path to telemetry.json for cross-artifact sync verification")
    p.add_argument("--non-strict", action="store_true", help="Relax strict full-mode counter-evidence threshold")
    args = p.parse_args(argv)

    corpus = json.loads(Path(args.corpus).read_text(encoding="utf-8"))
    evidence = json.loads(Path(args.evidence).read_text(encoding="utf-8"))
    profile = json.loads(Path(args.profile).read_text(encoding="utf-8"))
    telemetry = json.loads(Path(args.telemetry).read_text(encoding="utf-8")) if args.telemetry else None

    res = validate_artifacts(corpus, evidence, profile, strict=not args.non_strict, telemetry=telemetry)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
