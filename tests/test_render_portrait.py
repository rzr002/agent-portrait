"""End-to-end tests for scripts/render_portrait.py (offline HTML, XSS safety, optional Lacan)."""

from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.render_portrait import render_collab_markdown, render_evidence_chips, render_html, render_markdown_report
from tests.test_validate_profile import build_valid_fixture


def _sample_telemetry() -> dict:
    return {
        "sources_scanned": ["claude_code", "codex", "antigravity"],
        "total_genuine_messages": 420,
        "total_sessions": 38,
        "date_range": {"start": "2026-10-01T00:00:00Z", "end": "2026-12-24T08:00:00Z", "span_days": 84.3},
        "platform_counts": {"claude_code": 90, "codex": 180, "antigravity": 150},
        "register_counts": {
            "meta_reflection": 32,
            "life_planning": 45,
            "collaborative_negotiation": 98,
            "creative_ideation": 62,
            "research_learning": 51,
            "architecture_debug": 70,
            "pure_coding": 62,
        },
        "coding_register_ratio": 0.3143,
        "hourly_activity": [18, 14, 9, 4, 1, 0, 2, 5, 10, 22, 30, 28, 19, 25, 31, 34, 29, 24, 20, 22, 26, 21, 16, 10],
        "late_night_ratio": 0.1095,
        "message_length_stats": {"mean": 48.2, "median": 31, "p90": 140},
        "interaction_dynamics": {"question_ratio": 0.35, "correction_ratio": 0.18, "interruption_events": 12, "multi_turn_avg_depth": 11.05},
        "top_projects": [{"project": "philosophy-notes", "messages": 40, "dominant_register": "meta_reflection"}],
        "sensitive_excluded": {"api_key": 2, "home_path": 14},
    }


def test_render_html_offline_and_complete() -> None:
    _corpus, evidence, profile = build_valid_fixture()
    telemetry = _sample_telemetry()

    html_doc = render_html(telemetry, evidence, profile)

    # Zero external CDN or remote asset references
    assert "https://" not in html_doc
    assert "http://" not in html_doc

    # Core interactive & visual elements present
    assert "borromean-svg" in html_doc
    assert 'viewBox="0 0 460 364" class="radar-svg"' in html_doc
    assert "circadian-svg" in html_doc
    assert 'id="tab-lacan"' in html_doc
    assert 'id="btnPrivacy"' in html_doc
    assert 'id="evidence-data"' in html_doc
    assert "fallbackCopy" in html_doc

    # MBTI slider direction regression check: N=78% (left pole) MUST map to marker_left=22.0% (LEFT side, NOT 78%!)
    assert 'data-first-score="78" data-marker-left="22.0"' in html_doc
    # P=58% (jp score_toward_first_letter=42) MUST map to marker_left=58.0% (RIGHT side toward P!)
    assert 'data-first-score="42" data-marker-left="58.0"' in html_doc

    # Markdown & Collab deliverables
    md = render_markdown_report(telemetry, evidence, profile)
    assert "拉康精神分析视角" in md
    assert "HEXACO-6" in md

    collab = render_collab_markdown(profile)
    assert "COLLAB-PROFILE" in collab
    assert "Lead with verified facts" in collab


def test_render_html_xss_escaping() -> None:
    _corpus, evidence, profile = build_valid_fixture()
    telemetry = _sample_telemetry()

    xss = '</script><img src=x onerror="alert(1)">'
    evidence["items"][0]["quote"] = f"测试 {xss} 文本"
    profile["headline"]["archetype_title"] = f"Title {xss}"
    telemetry["top_projects"][0]["project"] = f"proj-{xss}"

    html_doc = render_html(telemetry, evidence, profile)
    # Raw unescaped XSS tags must NEVER appear in the document
    assert '<img src=x onerror=' not in html_doc
    # Inside JSON script tag, </script> must be escaped as \u003c/script\u003e
    m = re.search(r'<script id="evidence-data" type="application/json">(.*?)</script>', html_doc, re.S)
    assert m is not None
    assert "</script>" not in m.group(1)
    assert "\\u003c/script\\u003e" in m.group(1)


def test_render_html_gracefully_omits_lacan_when_disabled() -> None:
    _corpus, evidence, profile = build_valid_fixture()
    profile["lacanian_analysis"] = {"enabled": False}
    telemetry = _sample_telemetry()

    html_doc = render_html(telemetry, evidence, profile)
    assert 'id="tab-lacan"' not in html_doc
    assert 'class="borromean-svg"' not in html_doc
    assert '<option value="lacan">' not in html_doc
    assert 'class="radar-svg"' in html_doc


def test_render_evidence_chips_respects_column_polarity_hint() -> None:
    _corpus, evidence, _profile = build_valid_fixture()
    ev_map = {it["evidence_id"]: it for it in evidence["items"]}
    # E001 has polarity="supporting" in evidence_pool, but when cited in a counter column must render badge-counter
    cnt_html = render_evidence_chips(["E001"], ev_map, polarity_hint="counter")
    assert "badge-counter" in cnt_html
    assert "反证 ✗" in cnt_html
    assert "badge-support" not in cnt_html
    # E002 has polarity="counter" in evidence_pool, but when cited in a supporting column must render badge-support
    supp_html = render_evidence_chips(["E002"], ev_map, polarity_hint="supporting")
    assert "badge-support" in supp_html
    assert "佐证 ✓" in supp_html
    assert "badge-counter" not in supp_html


def test_render_html_atelier_hand_drawn_widgets_and_edge_cases() -> None:
    _corpus, evidence, profile = build_valid_fixture()
    telemetry = _sample_telemetry()

    html_doc = render_html(telemetry, evidence, profile)

    # Vendored MIT hand-drawn libraries cleanly inlined offline (zero remote URLs)
    assert "var rough=" in html_doc
    assert "var RoughNotation=" in html_doc
    assert "var PerfectFreehand=" in html_doc
    assert "http://" not in html_doc
    assert "https://" not in html_doc

    # Atelier interactive widgets & 4-pigment theme switcher
    assert 'id="heroAstrolabe"' in html_doc
    assert 'id="sketchRoughness"' in html_doc
    assert 'id="btnStampReplay"' in html_doc
    assert 'id="doodleCanvas"' in html_doc
    assert 'data-theme-opt="blueprint"' in html_doc
    assert 'data-theme-opt="folio"' in html_doc
    assert 'id="jungStackSvg"' in html_doc
    assert 'id="btnCutRing"' in html_doc
    assert 'id="btnKnotSinthome"' in html_doc
    assert 'id="signifierMapSvg"' in html_doc
    assert 'id="fourDiscoursesWheel"' in html_doc

    # XSS inside Lacanian master signifier must also be escaped in portrait-viz-data
    xss = '</script><img src=x onerror="alert(2)">'
    profile["lacanian_analysis"]["master_signifiers"]["signifiers"][0]["signifier"] = f"主能指 {xss}"
    html_xss = render_html(telemetry, evidence, profile)
    assert "<img src=x onerror=" not in html_xss
    m_viz = re.search(r'<script id="portrait-viz-data" type="application/json">(.*?)</script>', html_xss, re.S)
    assert m_viz is not None
    assert "</script>" not in m_viz.group(1)
    assert "\\u003c/script\\u003e" in m_viz.group(1)

    # When Lacan is disabled, interactive Lacan controls must be completely omitted
    profile["lacanian_analysis"] = {"enabled": False}
    html_no_lacan = render_html(telemetry, evidence, profile)
    assert 'id="btnCutRing"' not in html_no_lacan
    assert 'id="signifierMapSvg"' not in html_no_lacan
    assert 'id="fourDiscoursesWheel"' not in html_no_lacan

    # Edge case: empty evidence pool, empty top_projects, malformed hourly_activity
    sparse_tel = {
        "sources_scanned": [],
        "total_genuine_messages": 0,
        "total_sessions": 0,
        "date_range": {"span_days": 0},
        "platform_counts": {},
        "register_counts": {},
        "coding_register_ratio": 0.0,
        "hourly_activity": [],
        "late_night_ratio": 0.0,
        "message_length_stats": {},
        "interaction_dynamics": {},
        "top_projects": [],
        "sensitive_excluded": {},
    }
    html_sparse = render_html(sparse_tel, {"items": []}, profile)
    assert "<!DOCTYPE html>" in html_sparse
    assert 'id="heroAstrolabe"' in html_sparse
    assert "http://" not in html_sparse
    assert "https://" not in html_sparse


def test_render_html_null_resilience_numeric_xss_and_print_tokens() -> None:
    """Regression test for null numeric fields, numeric-field XSS escaping, 12+ signifiers, and print theme reset."""
    _corpus, evidence, profile = build_valid_fixture()
    telemetry = _sample_telemetry()

    # 1. Nulls in numeric fields & hourly_activity must never raise TypeError
    profile["hexaco"]["openness"]["raw_estimate"] = None
    profile["hexaco"]["emotionality"]["score"] = None
    profile["credibility"]["overall_score"] = None
    profile["mbti"]["jungian_functions"]["stack"][0]["strength"] = None
    telemetry["hourly_activity"] = [None] * 24
    telemetry["total_genuine_messages"] = None
    telemetry["coding_register_ratio"] = None

    # 2. XSS strings inside numeric / telemetry / dynamics fields must be strictly escaped
    xss = '"><img src=x onerror="alert(99)">'
    telemetry["interaction_dynamics"]["multi_turn_avg_depth"] = xss
    profile["hexaco"]["openness"]["non_coding_weighted_signals"] = xss
    profile["lacanian_analysis"]["master_signifiers"]["signifiers"] = [
        {
            "signifier": f"超长主能指测试条目第{i + 1}号 / Long Signifier {i + 1}",
            "mobilized_s2": "S2 chain",
            "sutured_lack": "lack",
            "evidence_ids": ["E001"],
        }
        for i in range(12)
    ]

    html_doc = render_html(telemetry, evidence, profile)
    assert '<img src=x onerror=' not in html_doc
    assert "http://" not in html_doc
    assert "https://" not in html_doc

    # 3. Upgraded Atelier controls, diurnal ribbon, SVG ink-bleed filter, and dark/blueprint print token reset
    assert 'id="btnFillStyle"' in html_doc
    assert 'id="btnDoodleExport"' in html_doc
    assert 'id="readProgress"' in html_doc
    assert 'class="diurnal-ribbon"' in html_doc
    assert 'id="ink-bleed"' in html_doc
    assert "beforeprint" in html_doc
    assert 'html[data-theme="blueprint"]' in html_doc
    assert 'data-print-title=' in html_doc
