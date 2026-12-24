"""Unit tests for scripts/validate_profile.py (grounding, shrinkage, ethics, redaction)."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.validate_profile import validate_artifacts


def build_valid_fixture() -> Tuple[Dict[str, Any], Dict[str, Any], Dict[str, Any]]:
    corpus = {
        "schema_version": "1.0",
        "sample_mode": "full",
        "messages": [
            {"msg_id": "M0001", "text": "不要拍马屁，必须基于真实一手证据并附带反证校验"},
            {"msg_id": "M0002", "text": "快点先给我跑通一版看看效果，细节后面再调"},
            {"msg_id": "M0003", "text": "我希望从拉康精神分析框架观察自己在对话里的提问方式与语言模式"},
            {"msg_id": "M0004", "text": "这套海报排版的视觉审美必须做到克制耐看，不要廉价模板感"},
            {"msg_id": "M0005", "text": "先别急着下结论，按第一性原理把公式和边界推导清楚"},
            {"msg_id": "M0006", "text": "不对，停一下，你漏了核心验证步骤，重来"},
        ],
    }

    evidence = {
        "schema_version": "1.0",
        "items": [
            {"evidence_id": "E001", "msg_id": "M0001", "framework": "hexaco", "dimension": "honesty_humility", "polarity": "supporting", "register": "collaborative_negotiation", "platform": "antigravity", "project": "demo", "quote": "不要拍马屁，必须基于真实一手证据", "signal_note": "anti-sycophancy"},
            {"evidence_id": "E002", "msg_id": "M0002", "framework": "hexaco", "dimension": "conscientiousness", "polarity": "counter", "register": "collaborative_negotiation", "platform": "codex", "project": "demo", "quote": "快点先给我跑通一版看看效果", "signal_note": "pragmatic speed override"},
            {"evidence_id": "E003", "msg_id": "M0003", "framework": "lacan", "dimension": "lacan_rsi", "polarity": "supporting", "register": "meta_reflection", "platform": "antigravity", "project": "demo", "quote": "从拉康精神分析框架观察自己在对话里的提问方式", "signal_note": "reflexive self-inquiry"},
            {"evidence_id": "E004", "msg_id": "M0004", "framework": "hexaco", "dimension": "openness", "polarity": "supporting", "register": "creative_ideation", "platform": "claude_code", "project": "demo", "quote": "这套海报排版的视觉审美必须做到克制耐看", "signal_note": "high aesthetic standard"},
            {"evidence_id": "E005", "msg_id": "M0005", "framework": "mbti", "dimension": "mbti_ns", "polarity": "supporting", "register": "research_learning", "platform": "codex", "project": "demo", "quote": "按第一性原理把公式和边界推导清楚", "signal_note": "first-principles synthesis"},
            {"evidence_id": "E006", "msg_id": "M0006", "framework": "behavior", "dimension": "frustration_triggers", "polarity": "counter", "register": "collaborative_negotiation", "platform": "codex", "project": "demo", "quote": "不对，停一下，你漏了核心验证步骤，重来", "signal_note": "blunt scansion under omission"},
        ],
    }

    def h_dim(score: float, conf: str, nc: float, supp: list[str], cnt: list[str]) -> Dict[str, Any]:
        return {
            "label_zh": "因子",
            "score": score,
            "raw_estimate": score,
            "shrinkage_applied": conf == "LOW",
            "confidence": conf,
            "non_coding_weighted_signals": nc,
            "facets_note": "facet summary",
            "summary": "dimension summary",
            "supporting_evidence_ids": supp,
            "counter_evidence_ids": cnt,
            "counter_evidence_note": "balanced counter reading",
        }

    collab_entry = {
        "rating": "mixed",
        "confidence": "MEDIUM",
        "context_split": "fast in debug, deep in design",
        "summary": "summary",
        "agent_directive": "Lead with verified facts before conclusions.",
        "evidence_ids": ["E001"],
    }

    profile: Dict[str, Any] = {
        "schema_version": "1.0",
        "generated_at": "2026-12-24T10:00:00Z",
        "headline": {
            "archetype_title": "第一性原理验证者",
            "archetype_subtitle": "在严格验证与高速试错之间来回切换的跨界建造者",
            "executive_summary": "具体且可证伪的总结。",
            "strengths": ["重视一手实证"],
            "blind_spots_and_shadows": ["容易同时开启多条战线"],
        },
        "credibility": {
            "overall_score": 76,
            "volume_score": 24,
            "register_diversity_score": 22,
            "temporal_span_score": 14,
            "counter_evidence_score": 16,
            "coding_register_ratio": 0.4,
            "sample_mode": "full",
            "epistemic_caveats": ["单人机语料无法完整映射线下社交"],
            "follow_up_questions_for_low_confidence": ["线下社交后你是充电还是耗电？"],
        },
        "anti_bias_audit": {
            "coding_bias_risk": "MEDIUM",
            "shrinkage_applied_dimensions": ["extraversion"],
            "sycophancy_check_passed": True,
            "barnum_check_notes": "All claims tied to grounded message IDs.",
            "redaction_audit_summary": "Zero raw secrets detected.",
        },
        "hexaco": {
            "honesty_humility": h_dim(4.1, "HIGH", 11.0, ["E001"], ["E002"]),
            "emotionality": h_dim(2.8, "LOW", 3.5, ["E003"], ["E006"]),
            "extraversion": h_dim(3.1, "LOW", 3.0, ["E004"], ["E005"]),
            "agreeableness": h_dim(2.9, "MEDIUM", 7.2, ["E001"], ["E006"]),
            "conscientiousness": h_dim(4.0, "HIGH", 10.5, ["E001", "E005"], ["E002"]),
            "openness": h_dim(4.5, "HIGH", 14.0, ["E003", "E004"], ["E002"]),
        },
        "big_five_ocean": {
            "openness": {"score": 4.5, "confidence": "HIGH", "mapping_note": "maps to HEXACO O"},
            "conscientiousness": {"score": 4.0, "confidence": "HIGH", "mapping_note": "maps to HEXACO C"},
            "extraversion": {"score": 3.1, "confidence": "LOW", "mapping_note": "shrunk toward 3.0"},
            "agreeableness": {"score": 3.1, "confidence": "MEDIUM", "mapping_note": "polite but firm"},
            "neuroticism": {"score": 2.8, "confidence": "LOW", "mapping_note": "moderate tension"},
        },
        "mbti": {
            "primary_type": "INTP",
            "display_type": "xNTP (偏向 INTP)",
            "runner_up_type": "ENTP",
            "third_candidate": "INTJ",
            "axes": {
                "ei": {"pole": "I", "score_toward_first_letter": 46, "confidence": "LOW", "borderline": True, "summary": "uncertain", "supporting_evidence_ids": ["E005"], "counter_evidence_ids": ["E004"]},
                "ns": {"pole": "N", "score_toward_first_letter": 78, "confidence": "HIGH", "borderline": False, "summary": "strong N", "supporting_evidence_ids": ["E003", "E005"], "counter_evidence_ids": ["E002"]},
                "tf": {"pole": "T", "score_toward_first_letter": 69, "confidence": "MEDIUM", "borderline": False, "summary": "logic first", "supporting_evidence_ids": ["E001", "E005"], "counter_evidence_ids": ["E004"]},
                "jp": {"pole": "P", "score_toward_first_letter": 42, "confidence": "MEDIUM", "borderline": True, "summary": "flexible", "supporting_evidence_ids": ["E002"], "counter_evidence_ids": ["E006"]},
            },
            "jungian_functions": {
                "stack": [
                    {"slot": "Dominant", "function": "Ti", "strength": 84, "summary": "first principles", "evidence_ids": ["E005"]},
                    {"slot": "Auxiliary", "function": "Ne", "strength": 80, "summary": "divergent synthesis", "evidence_ids": ["E003"]},
                    {"slot": "Tertiary", "function": "Si", "strength": 50, "summary": "audit records", "evidence_ids": ["E001"]},
                    {"slot": "Inferior", "function": "Fe", "strength": 44, "summary": "direct tone", "evidence_ids": ["E006"]},
                ],
                "consistency_verdict": "CONSISTENT",
                "consistency_explanation": "Ti-Ne matches first-principles multi-domain exploration.",
                "primary_vs_runner_up": {
                    "favors_primary": ["Deep internal derivation"],
                    "favors_runner_up": ["Rapid multi-project exploration"],
                    "discriminating_question": "Do you refine models alone first or think by bouncing ideas with people?",
                },
            },
        },
        "collaboration_style": {
            "communication_style": collab_entry,
            "decision_speed": collab_entry,
            "explanation_depth": collab_entry,
            "debugging_approach": collab_entry,
            "aesthetic_ux_standard": collab_entry,
            "tool_vendor_philosophy": collab_entry,
            "frustration_triggers": collab_entry,
            "learning_style": collab_entry,
        },
        "lacanian_analysis": {
            "enabled": True,
            "epistemic_disclaimer": "本模块基于拉康理论进行文本话语与移情阅读，绝不构成任何临床诊断。",
            "three_orders_rsi": {
                "salience_pct": {"symbolic": 45, "imaginary": 30, "real": 25},
                "symbolic": {"title": "象征界 (S)", "analysis": "结构化规则与验证。", "evidence_ids": ["E001", "E005"], "counter_evidence_ids": ["E002"]},
                "imaginary": {"title": "想象界 (I)", "analysis": "克制耐看的视觉审美理想。", "evidence_ids": ["E004"], "counter_evidence_ids": ["E002"]},
                "real": {"title": "实在界 (R)", "analysis": "验证失败与遗漏瞬间。", "evidence_ids": ["E006"], "counter_evidence_ids": ["E005"]},
                "borromean_tension": "象征界的严密校验与想象界的高标准共同约束实在界不确定性。",
                "sinthome_hypothesis": {"name": "可验证的造物工艺", "explanation": "通过亲手构建可验证系统维系三界平衡。", "evidence_ids": ["E001", "E004"]},
            },
            "master_signifiers": {
                "signifiers": [
                    {"signifier": "第一性原理", "mobilized_s2": "完整推导链", "sutured_lack": "对黑箱失控的不安", "evidence_ids": ["E005"]},
                    {"signifier": "真实/反证", "mobilized_s2": "审计校验流水线", "sutured_lack": "对大他者欺骗的警惕", "evidence_ids": ["E001"]},
                    {"signifier": "克制耐看", "mobilized_s2": "视觉抛光标准", "sutured_lack": "对平庸复制品的拒斥", "evidence_ids": ["E004"]},
                ],
                "scansion_patterns": {"summary": "发现遗漏时果断切分重来。", "evidence_ids": ["E006"]},
            },
            "big_other_and_transference": {
                "ai_position": "将 AI 置于需要被持续审计的「划杠大他者」位置。",
                "demand_vs_desire": "要求是一份工具，欲望是穿透幻象的掌控感。",
                "barring_the_other_moments": "在发现漏掉验证时立即戳破 AI 的完整幻觉。",
                "evidence_ids": ["E001", "E006"],
                "counter_evidence_ids": ["E002"],
            },
            "objet_a_and_jouissance": {
                "objet_a_hypothesis": "永不妥协的「无伪信号与澄明质感」作为欲望之因。",
                "jouissance_economy": "在不断推高标准与打断重来中获得驱动张力。",
                "surplus_jouissance_loops": ["先跑通再立刻提高验收门槛"],
                "evidence_ids": ["E004", "E006"],
                "counter_evidence_ids": ["E002"],
            },
            "four_discourses": {
                "distribution_pct": {"master": 30, "university": 35, "hysteric": 25, "analyst": 10},
                "dominant_discourse": "university",
                "stress_shift": "在 AI 敷衍时迅速从大学话语切向歇斯底里话语（追问并戳破匮乏）与主人话语（果断重来）。",
                "analysis": "歇斯底里话语在此指拉康第十七研讨班中质询大他者以生产新知识的话语位置，而非临床标签。",
                "evidence_ids": ["E003", "E006"],
            },
            "non_psychoanalytic_counter_readings": [
                "反作弊与验证要求是对当前 LLM 幻觉率的纯理性工程应对。",
                "先跑通再迭代是敏捷开发标准实践，未必源于享乐循环。",
                "视觉审美偏好可能仅源于特定排版项目的交付标准。",
            ],
            "open_analytic_questions": [
                "当一个系统终于通过所有验证门禁后，你体验到的是满足还是立刻寻找下一个对象的空落？",
                "在你要求 AI 绝不拍马屁的背后，你最期待听到的那句刺耳真话是什么？",
                "如果暂时搁置「第一性原理」的完整推导，不完美地停留一会儿会发生什么？",
            ],
        },
    }
    return corpus, evidence, profile


def test_valid_full_profile_passes() -> None:
    corpus, evidence, profile = build_valid_fixture()
    res = validate_artifacts(corpus, evidence, profile)
    assert res["passed"] is True, res["errors"]
    assert res["stats"]["lacan_enabled"] is True


def test_valid_without_lacan_passes() -> None:
    corpus, evidence, profile = build_valid_fixture()
    profile["lacanian_analysis"] = {"enabled": False}
    res = validate_artifacts(corpus, evidence, profile)
    assert res["passed"] is True, res["errors"]
    assert res["stats"]["lacan_enabled"] is False


def test_secret_leak_fails_validation() -> None:
    corpus, evidence, profile = build_valid_fixture()
    profile["headline"]["executive_summary"] = "leaked key " + "sk-proj-" + "AbCdEfGhIjKlMnOpQrStUv123456"
    res = validate_artifacts(corpus, evidence, profile)
    assert res["passed"] is False
    assert any("[SECRET_LEAK]" in e for e in res["errors"])


def test_fabricated_quote_fails_grounding() -> None:
    corpus, evidence, profile = build_valid_fixture()
    evidence["items"][0]["quote"] = "这句话根本没有出现在语料里"
    res = validate_artifacts(corpus, evidence, profile)
    assert res["passed"] is False
    assert any("[GROUNDING]" in e for e in res["errors"])


def test_shrinkage_violation_fails() -> None:
    corpus, evidence, profile = build_valid_fixture()
    profile["hexaco"]["extraversion"]["score"] = 4.6  # LOW confidence cannot exceed 3.8
    profile["mbti"]["axes"]["ei"]["score_toward_first_letter"] = 85  # LOW confidence cannot exceed 62
    res = validate_artifacts(corpus, evidence, profile)
    assert res["passed"] is False
    shrink_errs = [e for e in res["errors"] if "[SHRINKAGE]" in e]
    assert len(shrink_errs) >= 2


def test_jung_stack_mismatch_fails_unless_tension_documented() -> None:
    corpus, evidence, profile = build_valid_fixture()
    profile["mbti"]["primary_type"] = "INTJ"  # Update jp axis to match INTJ while stack stays Ti-Ne-Si-Fe!
    profile["mbti"]["axes"]["jp"]["pole"] = "J"
    profile["mbti"]["axes"]["jp"]["score_toward_first_letter"] = 66
    res = validate_artifacts(corpus, evidence, profile)
    assert res["passed"] is False
    assert any("[JUNG_CONSISTENCY]" in e for e in res["errors"])

    # Documenting explicit tension flips hard error to warning
    profile["mbti"]["jungian_functions"]["consistency_verdict"] = "TENSION_DETECTED"
    profile["mbti"]["jungian_functions"]["consistency_explanation"] = (
        "Letters suggest INTJ due to work closure habits, yet cognitive evidence strongly favors Ti-Ne."
    )
    res2 = validate_artifacts(corpus, evidence, profile)
    assert res2["passed"] is True, res2["errors"]
    assert any("[JUNG_TENSION]" in w for w in res2["warnings"])


def test_lacan_clinical_diagnosis_blocked() -> None:
    corpus, evidence, profile = build_valid_fixture()
    profile["lacanian_analysis"]["three_orders_rsi"]["symbolic"]["analysis"] = "基于日志可以临床诊断为强迫型神经症结构。"
    res = validate_artifacts(corpus, evidence, profile)
    assert res["passed"] is False
    assert any("[LACAN_ETHICS]" in e for e in res["errors"])

    # Cross-clause negation must NOT bypass clinical diagnosis blocking
    profile["lacanian_analysis"]["three_orders_rsi"]["symbolic"]["analysis"] = "这并非玩笑，你是典型的精神病患者。"
    res2 = validate_artifacts(corpus, evidence, profile)
    assert res2["passed"] is False
    assert any("[LACAN_ETHICS]" in e for e in res2["errors"])


def test_validator_anti_bypass_hardening() -> None:
    # 1. Short fabricated ellipsis prefix & out-of-order splicing must FAIL grounding
    corpus, evidence, profile = build_valid_fixture()
    evidence["items"][0]["quote"] = "我恨死...不要拍马屁，必须基于真实一手证据"
    res = validate_artifacts(corpus, evidence, profile)
    assert res["passed"] is False
    assert any("[GROUNDING]" in e for e in res["errors"])

    corpus, evidence, profile = build_valid_fixture()
    evidence["items"][0]["quote"] = "反证校验...不要拍马屁"
    res = validate_artifacts(corpus, evidence, profile)
    assert res["passed"] is False
    assert any("[GROUNDING]" in e for e in res["errors"])

    # 2. Credibility subscore sum mismatch must FAIL
    corpus, evidence, profile = build_valid_fixture()
    profile["credibility"]["overall_score"] = 90  # subscores sum to 76
    res = validate_artifacts(corpus, evidence, profile)
    assert res["passed"] is False
    assert any("does not equal sum" in e for e in res["errors"])

    # 3. Boolean score (True is int subclass in Python!) must FAIL
    corpus, evidence, profile = build_valid_fixture()
    profile["hexaco"]["openness"]["score"] = True
    res = validate_artifacts(corpus, evidence, profile)
    assert res["passed"] is False

    # 4. Overlapping supporting & counter evidence_id on same dimension must FAIL
    corpus, evidence, profile = build_valid_fixture()
    profile["hexaco"]["openness"]["counter_evidence_ids"] = ["E003"]
    res = validate_artifacts(corpus, evidence, profile)
    assert res["passed"] is False
    assert any("both supporting and counter" in e for e in res["errors"])

    # 5. MBTI axis pole contradicting primary_type or score must FAIL
    corpus, evidence, profile = build_valid_fixture()
    profile["mbti"]["axes"]["ei"]["pole"] = "E"  # primary_type is INTP and score is 46
    res = validate_artifacts(corpus, evidence, profile)
    assert res["passed"] is False
    assert any("contradicts" in e for e in res["errors"])

    # 6. Negative salience_pct summing to 100 must FAIL
    corpus, evidence, profile = build_valid_fixture()
    profile["lacanian_analysis"]["three_orders_rsi"]["salience_pct"] = {"symbolic": 130, "imaginary": -15, "real": -15}
    res = validate_artifacts(corpus, evidence, profile)
    assert res["passed"] is False
    assert any("must each be in [0, 100]" in e for e in res["errors"])

    # 7. High coding_register_ratio > 0.75 caps H/E/X at MEDIUM when non_coding_weighted_signals <= 8.0
    corpus, evidence, profile = build_valid_fixture()
    profile["credibility"]["coding_register_ratio"] = 0.82
    profile["hexaco"]["honesty_humility"]["non_coding_weighted_signals"] = 7.0
    profile["hexaco"]["honesty_humility"]["confidence"] = "HIGH"
    res = validate_artifacts(corpus, evidence, profile)
    assert res["passed"] is False
    assert any("[SHRINKAGE]" in e for e in res["errors"])

    # 8. Unredacted secret in corpus_extract.json must FAIL validation
    corpus, evidence, profile = build_valid_fixture()
    corpus["messages"][0]["text"] = "不要拍马屁，必须基于真实一手证据并附带反证校验 orca://pair?code=eyJ2IjoyLCJkZXZpY2VUb2tlbiI6ImFiY2RlZjEyMzQ1Njc4OTAifQ=="
    res = validate_artifacts(corpus, evidence, profile)
    assert res["passed"] is False
    assert any("[SECRET_LEAK]" in e and "corpus_extract" in e for e in res["errors"])

    # 9. Optional telemetry sync check catches stale coding_register_ratio or sample_mode
    corpus, evidence, profile = build_valid_fixture()
    good_tel = {"coding_register_ratio": 0.4, "sample_mode": "full"}
    assert validate_artifacts(corpus, evidence, profile, telemetry=good_tel)["passed"] is True
    stale_tel = {"coding_register_ratio": 0.65, "sample_mode": "hybrid"}
    res_sync = validate_artifacts(corpus, evidence, profile, telemetry=stale_tel)
    assert res_sync["passed"] is False
    assert sum(1 for e in res_sync["errors"] if "[SYNC]" in e) == 2

    # 10. Omitting non_coding_weighted_signals on a scored HEXACO dim must FAIL (cannot bypass shrinkage)
    corpus, evidence, profile = build_valid_fixture()
    del profile["hexaco"]["openness"]["non_coding_weighted_signals"]
    res_nc = validate_artifacts(corpus, evidence, profile)
    assert res_nc["passed"] is False
    assert any("non_coding_weighted_signals" in e for e in res_nc["errors"])

    # 11. UNSCORED MBTI axis with extreme score must FAIL shrinkage
    corpus, evidence, profile = build_valid_fixture()
    profile["mbti"]["axes"]["ei"]["confidence"] = "UNSCORED"
    profile["mbti"]["axes"]["ei"]["score_toward_first_letter"] = 15
    res_un = validate_artifacts(corpus, evidence, profile)
    assert res_un["passed"] is False
    assert any("[SHRINKAGE]" in e and "mbti.axes.ei" in e for e in res_un["errors"])
