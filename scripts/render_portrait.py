#!/usr/bin/env python3
"""
Self-contained offline Atelier Hand-Drawn HTML Portrait Page + Markdown Report + COLLAB-PROFILE.md renderer.
Zero external CDN dependencies, Python 3.9+ stdlib only, strict XSS & JSON-script escaping.
Inlines local MIT-licensed Rough.js, Rough Notation, and Perfect Freehand bundles from assets/.
"""

from __future__ import annotations

import argparse
import html
import json
import math
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"

HEXACO_ORDER = [
    ("honesty_humility", "H · 诚实-谦逊", "Honesty-Humility", "H"),
    ("emotionality", "E · 情绪性", "Emotionality", "E"),
    ("extraversion", "X · 外向性", "eXtraversion", "X"),
    ("agreeableness", "A · 宜人性", "Agreeableness", "A"),
    ("conscientiousness", "C · 尽责性", "Conscientiousness", "C"),
    ("openness", "O · 开放性", "Openness", "O"),
]

OCEAN_ORDER = [
    ("openness", "O · 开放性 (Openness)"),
    ("conscientiousness", "C · 尽责性 (Conscientiousness)"),
    ("extraversion", "E · 外向性 (Extraversion)"),
    ("agreeableness", "A · 宜人性 (Agreeableness)"),
    ("neuroticism", "N · 神经质 (Neuroticism)"),
]

REGISTER_LABELS = {
    "meta_reflection": "元反思 / 哲学心理 (1.5×)",
    "life_planning": "生活决策 / 风险规划 (1.2×)",
    "collaborative_negotiation": "协作博弈 / 反馈边界 (1.2×)",
    "creative_ideation": "创意审美 / 叙事构建 (1.0×)",
    "research_learning": "深度调研 / 第一性原理 (0.8×)",
    "architecture_debug": "架构排障 / 验证逻辑 (0.5×)",
    "pure_coding": "纯编码指令 / 报错粘贴 (0.2×)",
}

COLLAB_LABELS = {
    "communication_style": "沟通风格",
    "decision_speed": "决策节奏",
    "explanation_depth": "解释深度",
    "debugging_approach": "排障方式",
    "aesthetic_ux_standard": "审美与 UX 标准",
    "tool_vendor_philosophy": "工具与技术选型观",
    "frustration_triggers": "核心摩擦触发器",
    "learning_style": "学习与探索方式",
}

PLATFORM_LABELS = {
    "claude_code": "Claude Code",
    "codex": "Codex",
    "antigravity": "Antigravity",
    "chatgpt_export": "ChatGPT Export",
    "claude_web_export": "Claude.ai Export",
    "export": "External Export",
}


def esc(val: Any) -> str:
    return html.escape(str(val if val is not None else ""), quote=True)


def _to_float(val: Any, default: float = 0.0) -> float:
    if val is None or isinstance(val, bool):
        return default
    try:
        out = float(val)
        return out if math.isfinite(out) else default
    except (TypeError, ValueError):
        return default


def _to_int(val: Any, default: int = 0) -> int:
    return int(round(_to_float(val, float(default))))


def _safe_hourly(hourly: Any) -> List[int]:
    if not isinstance(hourly, (list, tuple)) or len(hourly) != 24:
        return [0] * 24
    return [max(0, _to_int(x, 0)) for x in hourly]


# Crisp hand-inked inline SVG icons (zero OS emoji inconsistency, zero remote URLs)
ICON_LOCK = '<svg class="ui-icon" viewBox="0 0 20 20" aria-hidden="true"><rect x="4" y="9" width="12" height="8.5" rx="2" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"/><path d="M6.8 9V6.6a3.2 3.2 0 0 1 6.4 0V9" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/><circle cx="10" cy="13.2" r="1.2" fill="currentColor"/></svg>'
ICON_PEN = '<svg class="ui-icon" viewBox="0 0 20 20" aria-hidden="true"><path d="M14.8 3.2l2 2-9.5 9.5-3.3.9.9-3.3 9.9-9.1z" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linejoin="round"/><path d="M12.7 5.3l2 2" fill="none" stroke="currentColor" stroke-width="1.5"/></svg>'
ICON_AUDIO = '<svg class="ui-icon" viewBox="0 0 20 20" aria-hidden="true"><path d="M4 8.2h3.2L11.5 4.8v10.4L7.2 11.8H4z" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linejoin="round"/><path d="M14.2 7.5a3.8 3.8 0 0 1 0 5M16.2 5.4a6.8 6.8 0 0 1 0 9.2" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>'
ICON_PRINT = '<svg class="ui-icon" viewBox="0 0 20 20" aria-hidden="true"><path d="M6 7V3.5h8V7M5.5 14H4a1.5 1.5 0 0 1-1.5-1.5V9A1.5 1.5 0 0 1 4 7.5h12A1.5 1.5 0 0 1 17.5 9v3.5A1.5 1.5 0 0 1 16 14h-1.5" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/><rect x="6" y="11.5" width="8" height="5" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/></svg>'
ICON_RESEED = '<svg class="ui-icon" viewBox="0 0 20 20" aria-hidden="true"><path d="M15.8 7.5A6.2 6.2 0 0 0 4.5 6.4M4.2 12.5a6.2 6.2 0 0 0 11.3 1.1" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round"/><path d="M15.8 4.2v3.6h-3.6M4.2 15.8v-3.6h3.6" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round"/></svg>'
ICON_HATCH = '<svg class="ui-icon" viewBox="0 0 20 20" aria-hidden="true"><rect x="3.5" y="3.5" width="13" height="13" rx="2" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M4.5 9.5l5-5M4.5 14.5l10-10M9.5 15.5l6-6" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/></svg>'
ICON_SCISSORS = '<svg class="ui-icon" viewBox="0 0 20 20" aria-hidden="true"><circle cx="6" cy="6.2" r="2.2" fill="none" stroke="currentColor" stroke-width="1.6"/><circle cx="6" cy="13.8" r="2.2" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M7.9 7.5l8.3 5.2M7.9 12.5l8.3-5.2" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg>'
ICON_KNOT = '<svg class="ui-icon" viewBox="0 0 20 20" aria-hidden="true"><circle cx="10" cy="7" r="3.6" fill="none" stroke="currentColor" stroke-width="1.5"/><circle cx="7.4" cy="12.2" r="3.6" fill="none" stroke="currentColor" stroke-width="1.5"/><circle cx="12.6" cy="12.2" r="3.6" fill="none" stroke="currentColor" stroke-width="1.5"/></svg>'
ICON_ROTATE = '<svg class="ui-icon" viewBox="0 0 20 20" aria-hidden="true"><path d="M15.6 10a5.6 5.6 0 1 1-1.6-4" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/><path d="M14.2 3.4l.2 3.2-3.2-.2" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/></svg>'
ICON_COPY = '<svg class="ui-icon" viewBox="0 0 20 20" aria-hidden="true"><rect x="7" y="6" width="9" height="10.5" rx="1.5" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M13 6V4.5A1.5 1.5 0 0 0 11.5 3h-6A1.5 1.5 0 0 0 4 4.5v8A1.5 1.5 0 0 0 5.5 14H7" fill="none" stroke="currentColor" stroke-width="1.6"/></svg>'
ICON_DOWNLOAD = '<svg class="ui-icon" viewBox="0 0 20 20" aria-hidden="true"><path d="M10 3.5v9.2M6.5 9.5L10 13l3.5-3.5M4 15.8h12" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/></svg>'


def safe_json_for_script(obj: Any) -> str:
    """Safely serialize JSON for embedding inside <script type='application/json'> without XSS breakouts."""
    raw = json.dumps(obj, ensure_ascii=False)
    return (
        raw.replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


@lru_cache(maxsize=16)
def _load_asset(rel_path: str) -> str:
    path = ASSETS_DIR / rel_path
    return path.read_text(encoding="utf-8")


def build_hexaco_radar_svg(hexaco: Dict[str, Any]) -> str:
    """Server-rendered fallback HEXACO-6 radar SVG; enhanced live with Rough.js hachure + raw overlay."""
    cx, cy, r_max = 230.0, 178.0, 108.0
    angles = [-math.pi / 2 + i * (math.pi / 3) for i in range(6)]

    grid_parts: List[str] = []
    for level in (1, 2, 3, 4, 5):
        frac = level / 5.0
        pts = [
            f"{cx + r_max * frac * math.cos(a):.1f},{cy + r_max * frac * math.sin(a):.1f}"
            for a in angles
        ]
        stroke = "var(--accent-ochre)" if level == 3 else "var(--rule)"
        dash = 'stroke-dasharray="4 3"' if level == 3 else ""
        sw = "1.5" if level == 3 else "1"
        grid_parts.append(
            f'<polygon points="{" ".join(pts)}" fill="none" stroke="{stroke}" stroke-width="{sw}" {dash} opacity="0.85"/>'
        )

    spoke_parts: List[str] = []
    data_pts: List[str] = []
    dots: List[str] = []
    for i, (key, zh_label, _en, _code) in enumerate(HEXACO_ORDER):
        a = angles[i]
        x_end = cx + r_max * math.cos(a)
        y_end = cy + r_max * math.sin(a)
        spoke_parts.append(
            f'<line x1="{cx:.1f}" y1="{cy:.1f}" x2="{x_end:.1f}" y2="{y_end:.1f}" stroke="var(--rule)" stroke-width="1"/>'
        )
        d = hexaco.get(key, {}) if isinstance(hexaco.get(key), dict) else {}
        sc = _to_float(d.get("score"), 3.0)
        conf = str(d.get("confidence") or "LOW")
        frac = max(0.0, min(1.0, sc / 5.0))
        dx = cx + r_max * frac * math.cos(a)
        dy = cy + r_max * frac * math.sin(a)
        data_pts.append(f"{dx:.1f},{dy:.1f}")
        dot_fill = "var(--accent-green)" if conf == "HIGH" else ("var(--accent-ochre)" if conf == "MEDIUM" else "var(--muted)")
        dots.append(
            f'<circle cx="{dx:.1f}" cy="{dy:.1f}" r="5.5" fill="{dot_fill}" stroke="var(--paper-elev)" stroke-width="2">'
            f"<title>{esc(zh_label)}: {sc:.1f} / 5.0 ({esc(conf)})</title></circle>"
        )
        cos_a, sin_a = math.cos(a), math.sin(a)
        lx = cx + (r_max + 20) * cos_a
        ly = cy + (r_max + 20) * sin_a
        anchor = "middle"
        if cos_a > 0.25:
            anchor = "start"
            ly -= 6.0
        elif cos_a < -0.25:
            anchor = "end"
            ly -= 6.0
        elif sin_a < -0.5:
            ly -= 16.0
        else:
            ly += 4.0
        spoke_parts.append(
            f'<text x="{lx:.1f}" y="{ly:.1f}" text-anchor="{anchor}" dominant-baseline="middle" '
            f'fill="var(--ink)" font-size="11.5" font-weight="600">{esc(zh_label)}</text>'
            f'<text x="{lx:.1f}" y="{ly + 14:.1f}" text-anchor="{anchor}" dominant-baseline="middle" '
            f'fill="var(--muted)" font-size="10.2" font-family="var(--font-mono)">{sc:.1f} · {esc(conf)}</text>'
        )

    legend = (
        '<g class="radar-legend">'
        '<line x1="16" y1="346" x2="36" y2="346" stroke="var(--accent-ochre)" stroke-width="1.6" stroke-dasharray="4 3"/>'
        '<text x="42" y="346" dominant-baseline="middle" fill="var(--accent-ochre)" font-size="10" font-family="var(--font-mono)">3.0 中性锚点</text>'
        "</g>"
    )

    return (
        '<svg viewBox="0 0 460 364" class="radar-svg" role="img" aria-label="HEXACO-6 Radar Chart">'
        + "".join(grid_parts)
        + "".join(spoke_parts)
        + f'<polygon points="{" ".join(data_pts)}" fill="var(--accent-blue-soft)" stroke="var(--accent-blue)" stroke-width="2.2"/>'
        + "".join(dots)
        + legend
        + "</svg>"
    )


def build_circadian_svg(hourly: Sequence[Any]) -> str:
    """Server-rendered fallback 24h circadian chart; enhanced live with Rough.js Bars + Polar Rose."""
    hrs = _safe_hourly(hourly)
    mx = max(hrs) if max(hrs) > 0 else 1
    w, h = 640, 232
    pad_l, pad_r, pad_t, pad_b = 28, 14, 24, 34
    plot_w = w - pad_l - pad_r
    plot_h = h - pad_t - pad_b
    bar_w = plot_w / 24.0

    night_w = bar_w * 5
    parts = [
        f'<rect x="{pad_l:.1f}" y="{pad_t}" width="{night_w:.1f}" height="{plot_h}" fill="var(--accent-red-soft)" rx="4"/>',
        f'<text x="{pad_l + night_w / 2:.1f}" y="{pad_t + 14}" text-anchor="middle" fill="var(--accent-red)" font-size="10.5" font-weight="600">☾ 深夜 00–05h</text>',
    ]
    for hr, cnt in enumerate(hrs):
        bh = (cnt / mx) * (plot_h - 22)
        x = pad_l + hr * bar_w + 3
        y = pad_t + plot_h - bh
        fill = "var(--accent-red)" if hr < 5 else ("var(--accent-ochre)" if hr >= 22 else "var(--accent-blue)")
        parts.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{max(bar_w - 6, 4):.1f}" height="{max(bh, 2):.1f}" rx="3" fill="{fill}" opacity="0.88">'
            f"<title>{hr:02d}:00–{hr:02d}:59 · {cnt} 条消息</title></rect>"
        )
        if hr % 3 == 0:
            parts.append(
                f'<text x="{x + (bar_w - 6) / 2:.1f}" y="{h - 10}" text-anchor="middle" fill="var(--muted)" font-size="10" font-family="var(--font-mono)">{hr:02d}h</text>'
            )
    return f'<svg viewBox="0 0 {w} {h}" class="circadian-svg" role="img" aria-label="24-Hour Activity Heatmap">{"".join(parts)}</svg>'


def build_borromean_svg(salience: Dict[str, Any]) -> str:
    """Interactive topological Borromean Knot SVG with watercolor washes + ink-bleed hand-drawn strokes + 4th Sinthome ring."""
    s_pct = _to_int(salience.get("symbolic"), 34)
    i_pct = _to_int(salience.get("imaginary"), 33)
    r_pct = _to_int(salience.get("real"), 33)
    return f"""
<svg viewBox="0 0 460 368" class="borromean-svg" role="img" aria-label="Lacanian Borromean Knot RSI">
  <defs>
    <filter id="softGlow" x="-20%" y="-20%" width="140%" height="140%">
      <feGaussianBlur stdDeviation="3.5" result="blur"/>
      <feMerge><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
  </defs>
  <!-- Symbolic (top) -->
  <g class="rsi-ring active" data-rsi="symbolic" tabindex="0" role="button" aria-label="象征界 Symbolic">
    <circle cx="230" cy="118" r="92" fill="var(--accent-blue-soft)" stroke="none" style="mix-blend-mode:var(--blend-wash)"/>
    <circle class="borro-ink-ring" cx="230" cy="118" r="92" fill="none" stroke="var(--accent-blue)" stroke-width="3.2" filter="url(#ink-bleed)"/>
    <text x="230" y="62" text-anchor="middle" fill="var(--accent-blue)" font-size="15.5" font-family="var(--font-display)" font-weight="800">象征界 · S</text>
    <text x="230" y="82" text-anchor="middle" fill="var(--ink-soft)" font-size="11" font-family="var(--font-mono)" font-weight="600">Symbolic · {s_pct}%</text>
  </g>
  <!-- Imaginary (bottom-left) -->
  <g class="rsi-ring" data-rsi="imaginary" tabindex="0" role="button" aria-label="想象界 Imaginary">
    <circle cx="164" cy="224" r="92" fill="var(--accent-ochre-soft)" stroke="none" style="mix-blend-mode:var(--blend-wash)"/>
    <circle class="borro-ink-ring" cx="164" cy="224" r="92" fill="none" stroke="var(--accent-ochre)" stroke-width="3.2" filter="url(#ink-bleed)"/>
    <text x="134" y="246" text-anchor="middle" fill="var(--accent-ochre)" font-size="15.5" font-family="var(--font-display)" font-weight="800">想象界 · I</text>
    <text x="134" y="266" text-anchor="middle" fill="var(--ink-soft)" font-size="10.8" font-family="var(--font-mono)" font-weight="600">Imaginary · {i_pct}%</text>
  </g>
  <!-- Real (bottom-right) -->
  <g class="rsi-ring" data-rsi="real" tabindex="0" role="button" aria-label="实在界 Real">
    <circle cx="296" cy="224" r="92" fill="var(--accent-red-soft)" stroke="none" style="mix-blend-mode:var(--blend-wash)"/>
    <circle class="borro-ink-ring" cx="296" cy="224" r="92" fill="none" stroke="var(--accent-red)" stroke-width="3.2" filter="url(#ink-bleed)"/>
    <text x="326" y="246" text-anchor="middle" fill="var(--accent-red)" font-size="15.5" font-family="var(--font-display)" font-weight="800">实在界 · R</text>
    <text x="326" y="266" text-anchor="middle" fill="var(--ink-soft)" font-size="10.8" font-family="var(--font-mono)" font-weight="600">Real · {r_pct}%</text>
  </g>
  <!-- Mathematically exact 6-crossing alternating Borromean over-under weave (ink-bleed aligned) -->
  <g class="borro-weave" pointer-events="none">
    <!-- S over I (outer) -->
    <path d="M 147.9 159.5 A 92 92 0 0 1 138.4 109.7" fill="none" stroke="var(--paper-elev)" stroke-width="10" stroke-linecap="round"/>
    <path d="M 147.9 159.5 A 92 92 0 0 1 138.4 109.7" fill="none" stroke="var(--accent-blue)" stroke-width="3.4" stroke-linecap="round" filter="url(#ink-bleed)"/>
    <!-- I over S (inner) -->
    <path d="M 246.1 182.5 A 92 92 0 0 1 255.6 232.3" fill="none" stroke="var(--paper-elev)" stroke-width="10" stroke-linecap="round"/>
    <path d="M 246.1 182.5 A 92 92 0 0 1 255.6 232.3" fill="none" stroke="var(--accent-ochre)" stroke-width="3.4" stroke-linecap="round" filter="url(#ink-bleed)"/>
    <!-- I over R (outer) -->
    <path d="M 245.1 267.4 A 92 92 0 0 1 209.8 303.8" fill="none" stroke="var(--paper-elev)" stroke-width="10" stroke-linecap="round"/>
    <path d="M 245.1 267.4 A 92 92 0 0 1 209.8 303.8" fill="none" stroke="var(--accent-ochre)" stroke-width="3.4" stroke-linecap="round" filter="url(#ink-bleed)"/>
    <!-- R over I (inner) -->
    <path d="M 214.9 180.6 A 92 92 0 0 1 250.2 144.2" fill="none" stroke="var(--paper-elev)" stroke-width="10" stroke-linecap="round"/>
    <path d="M 214.9 180.6 A 92 92 0 0 1 250.2 144.2" fill="none" stroke="var(--accent-red)" stroke-width="3.4" stroke-linecap="round" filter="url(#ink-bleed)"/>
    <!-- R over S (outer) -->
    <path d="M 295.0 132.0 A 92 92 0 0 1 343.9 145.4" fill="none" stroke="var(--paper-elev)" stroke-width="10" stroke-linecap="round"/>
    <path d="M 295.0 132.0 A 92 92 0 0 1 343.9 145.4" fill="none" stroke="var(--accent-red)" stroke-width="3.4" stroke-linecap="round" filter="url(#ink-bleed)"/>
    <!-- S over R (inner) -->
    <path d="M 231.0 210.0 A 92 92 0 0 1 182.1 196.6" fill="none" stroke="var(--paper-elev)" stroke-width="10" stroke-linecap="round"/>
    <path d="M 231.0 210.0 A 92 92 0 0 1 182.1 196.6" fill="none" stroke="var(--accent-blue)" stroke-width="3.4" stroke-linecap="round" filter="url(#ink-bleed)"/>
  </g>
  <!-- 4th Sinthome Ring (revealed on interactive Sinthome weave demo) -->
  <g class="sinthome-fourth-ring"></g>
  <!-- Center: Objet petit a / Sinthome -->
  <g class="rsi-ring" data-rsi="sinthome" tabindex="0" role="button" aria-label="对象 a 与圣状">
    <circle cx="230" cy="186" r="32" fill="var(--paper-elev)" stroke="var(--ink)" stroke-width="2.4" filter="url(#softGlow)"/>
    <text x="230" y="182" text-anchor="middle" fill="var(--ink)" font-size="19" font-family="var(--font-display)" font-weight="800" font-style="italic">a</text>
    <text x="230" y="200" text-anchor="middle" fill="var(--accent-red)" font-size="10.5" font-family="var(--font-hand)" font-weight="700">圣状</text>
  </g>
</svg>
"""


def build_vermilion_seal_svg(score: int) -> str:
    """Traditional distressed vermilion seal stamp SVG (朱文篆印)."""
    return f"""
<svg viewBox="0 0 92 92" class="seal-chop" aria-hidden="true">
  <path d="M12,15 Q46,9 80,14 Q86,46 80,79 Q46,85 13,79 Q7,46 12,15 Z"
        fill="var(--accent-red-soft)" stroke="var(--accent-red)" stroke-width="3.2" stroke-linejoin="round"/>
  <path d="M18,21 Q46,16 74,20 Q79,46 74,73 Q46,78 19,73 Q14,46 18,21 Z"
        fill="none" stroke="var(--accent-red)" stroke-width="1.3" stroke-dasharray="6 2"/>
  <text x="46" y="39" text-anchor="middle" fill="var(--accent-red)" font-family="var(--font-display)" font-size="15" font-weight="800" letter-spacing="2">实证</text>
  <line x1="25" y1="47" x2="67" y2="47" stroke="var(--accent-red)" stroke-width="1.3" opacity="0.7"/>
  <text x="46" y="65" text-anchor="middle" fill="var(--accent-red)" font-family="var(--font-mono)" font-size="16" font-weight="800">{score}%</text>
</svg>
"""


def render_evidence_chips(eids: Sequence[str], ev_map: Dict[str, Dict[str, Any]], polarity_hint: str = "") -> str:
    if not eids:
        return '<div class="muted-note">暂无匹配条目</div>'
    blocks: List[str] = []
    for eid in eids:
        item = ev_map.get(eid)
        if not item:
            continue
        pol = polarity_hint or item.get("polarity", "supporting")
        badge_cls = "badge-counter" if pol == "counter" else "badge-support"
        badge_txt = "反证 ✗" if pol == "counter" else "佐证 ✓"
        plat = PLATFORM_LABELS.get(str(item.get("platform", "")), str(item.get("platform", "")))
        proj = str(item.get("project", "general"))
        reg = REGISTER_LABELS.get(str(item.get("register", "")), str(item.get("register", "")))
        quote = str(item.get("quote", ""))
        note = str(item.get("signal_note", ""))
        blocks.append(
            f'<div class="ev-mini {badge_cls}">'
            f'<div class="ev-mini-head"><span class="pill {badge_cls}">{badge_txt}</span>'
            f'<span class="mono">{esc(eid)} · {esc(item.get("msg_id", ""))}</span>'
            f'<span class="pill pill-muted">{esc(plat)}</span>'
            f'<span class="pill pill-muted privacy-mask" data-masked="项目已隐藏">{esc(proj)}</span>'
            f'<span class="pill pill-muted">{esc(reg.split(" ")[0])}</span></div>'
            f'<blockquote class="ev-quote privacy-quote" data-masked="[隐私分享模式：已隐藏原话，仅保留行为信号解读]">“{esc(quote)}”</blockquote>'
            f'<div class="ev-note">{esc(note)}</div>'
            f"</div>"
        )
    return "".join(blocks)


def render_collab_markdown(profile: Dict[str, Any]) -> str:
    lines = [
        "# COLLAB-PROFILE — Personal Agent Collaboration Directives",
        "",
        f"> Generated by `agent-portrait` · {profile.get('generated_at', '')}",
        f"> Archetype: **{profile.get('headline', {}).get('archetype_title', '')}** · Credibility: **{profile.get('credibility', {}).get('overall_score', 0)}/100**",
        "",
        "Paste the section below into `CLAUDE.md`, `AGENTS.md`, or your Agent's system preferences:",
        "",
        "## Collaboration Directives",
        "",
    ]
    collab = profile.get("collaboration_style", {})
    for key, label in COLLAB_LABELS.items():
        c = collab.get(key, {})
        if not isinstance(c, dict):
            continue
        rating = c.get("rating", "")
        directive = c.get("agent_directive", "")
        split = c.get("context_split", "")
        lines.append(f"- **{label} (`{rating}`)**: {directive}")
        if split:
            lines.append(f"  - *Context split*: {split}")

    lines.extend(["", "## Anti-Sycophancy & Friction Guardrails", ""])
    for s in profile.get("headline", {}).get("blind_spots_and_shadows", []):
        lines.append(f"- Watch for blind spot / friction: {s}")
    lines.append("")
    return "\n".join(lines)


def render_markdown_report(
    telemetry: Dict[str, Any],
    evidence_pool: Dict[str, Any],
    profile: Dict[str, Any],
) -> str:
    ev_map = {it["evidence_id"]: it for it in evidence_pool.get("items", []) if isinstance(it, dict) and it.get("evidence_id")}
    hl = profile.get("headline", {})
    cred = profile.get("credibility", {})
    audit = profile.get("anti_bias_audit", {})
    mbti = profile.get("mbti", {})
    lacan = profile.get("lacanian_analysis")
    lacan_on = isinstance(lacan, dict) and lacan.get("enabled") is True

    lines: List[str] = [
        f"# 个人多端 Agent 画像报告：{hl.get('archetype_title', 'Personal Portrait')}",
        "",
        f"> **{hl.get('archetype_subtitle', '')}**",
        f"> 生成时间：{profile.get('generated_at', '')} ｜ 综合置信度：**{cred.get('overall_score', 0)}/100** ｜ 真实消息总量：**{telemetry.get('total_genuine_messages', 0)}** 条（跨越 **{telemetry.get('date_range', {}).get('span_days', 0)}** 天）",
        "",
        "---",
        "",
        "## 1. 核心综合画像（反谄媚平衡版）",
        "",
        hl.get("executive_summary", ""),
        "",
        "### 核心优势",
    ]
    for s in hl.get("strengths", []):
        lines.append(f"- {s}")
    lines.extend(["", "### 盲区、摩擦环路与代价（Shadows & Friction）"])
    for b in hl.get("blind_spots_and_shadows", []):
        lines.append(f"- {b}")

    lines.extend([
        "",
        "---",
        "",
        "## 2. 数据底座、语域分布与脱敏审计",
        "",
        f"- **扫描平台**：{', '.join(telemetry.get('sources_scanned', []))} → 平台消息分布：`{json.dumps(telemetry.get('platform_counts', {}), ensure_ascii=False)}`",
        f"- **编程语域占比**：`{round(_to_float(telemetry.get('coding_register_ratio'), 0.0) * 100, 1)}%`（偏置风险：**{audit.get('coding_bias_risk', 'MEDIUM')}**）",
        f"- **深夜活跃比（00:00–05:00）**：`{round(_to_float(telemetry.get('late_night_ratio'), 0.0) * 100, 1)}%`",
        f"- **脱敏拦截统计**：`{json.dumps(telemetry.get('sensitive_excluded', {}), ensure_ascii=False)}`",
        f"- **收缩调整维度**：`{', '.join(audit.get('shrinkage_applied_dimensions', [])) or '无'}`",
        "",
        "### 认识论边界提示",
    ])
    for cav in cred.get("epistemic_caveats", []):
        lines.append(f"- {cav}")

    lines.extend(["", "---", "", "## 3. HEXACO-6 与 Big Five (OCEAN) 双框架心理测量", ""])
    lines.append("| HEXACO 因子 | 分数 (1–5) | 置信度 | 非编程加权信号 | 关键分面与张力 |")
    lines.append("|---|---:|---|---:|---|")
    hexaco = profile.get("hexaco", {})
    for key, zh_lbl, _en, _code in HEXACO_ORDER:
        d = hexaco.get(key, {})
        lines.append(
            f"| {zh_lbl} | **{d.get('score', 3.0)}** | `{d.get('confidence', 'LOW')}` | {d.get('non_coding_weighted_signals', 0)} | {d.get('facets_note', '')} |"
        )
    lines.append("")
    for key, zh_lbl, _en, _code in HEXACO_ORDER:
        d = hexaco.get(key, {})
        lines.append(f"### {zh_lbl}：{d.get('score', 3.0)} / 5.0（{d.get('confidence', '')}）")
        lines.append(d.get("summary", ""))
        for eid in d.get("supporting_evidence_ids", []):
            it = ev_map.get(eid)
            if it:
                lines.append(f"- **佐证 [{eid}/{it['msg_id']}]**：`“{it['quote']}”` — {it['signal_note']}")
        for eid in d.get("counter_evidence_ids", []):
            it = ev_map.get(eid)
            if it:
                lines.append(f"- **反证 [{eid}/{it['msg_id']}]**：`“{it['quote']}”` — {it['signal_note']}")
        if d.get("counter_evidence_note"):
            lines.append(f"- *反证权衡*：{d['counter_evidence_note']}")
        lines.append("")

    lines.append("### Big Five (OCEAN) 映射对照")
    ocean = profile.get("big_five_ocean", {})
    for key, lbl in OCEAN_ORDER:
        d = ocean.get(key, {})
        lines.append(f"- **{lbl}**：`{d.get('score', 3.0)} / 5.0`（{d.get('confidence', '')}）— {d.get('mapping_note', '')}")

    lines.extend([
        "",
        "---",
        "",
        f"## 4. MBTI 与荣格认知功能一致性校验：{mbti.get('display_type', mbti.get('primary_type', ''))}",
        "",
        f"- **主推定类型**：`{mbti.get('primary_type', '')}` ｜ **邻近竞争类型 (Runner-Up)**：`{mbti.get('runner_up_type', '')}` ｜ **第三候选**：`{mbti.get('third_candidate', '')}`",
        "",
    ])
    for ax_key, ax_name in (("ei", "E / I"), ("ns", "N / S"), ("tf", "T / F"), ("jp", "J / P")):
        a = mbti.get("axes", {}).get(ax_key, {})
        lines.append(
            f"- **{ax_name}**：倾向 `{a.get('pole', '')}`（首字母分值 `{a.get('score_toward_first_letter', 50)}%`，置信度 `{a.get('confidence', '')}`）— {a.get('summary', '')}"
        )
    jung = mbti.get("jungian_functions", {})
    lines.extend([
        "",
        f"### 荣格四功能栈校验（{jung.get('consistency_verdict', '')}）",
        jung.get("consistency_explanation", ""),
        "",
    ])
    for fn in jung.get("stack", []):
        lines.append(f"- **{fn.get('slot', '')} · {fn.get('function', '')}**（强度 {fn.get('strength', 0)}/100）：{fn.get('summary', '')}")

    pvr = jung.get("primary_vs_runner_up", {})
    if pvr:
        lines.extend(["", f"### `{mbti.get('primary_type', '')}` vs `{mbti.get('runner_up_type', '')}` 辨析"])
        for x in pvr.get("favors_primary", []):
            lines.append(f"- 支持 `{mbti.get('primary_type', '')}`：{x}")
        for x in pvr.get("favors_runner_up", []):
            lines.append(f"- 支持 `{mbti.get('runner_up_type', '')}`：{x}")
        if pvr.get("discriminating_question"):
            lines.append(f"- **关键鉴别追问**：{pvr['discriminating_question']}")

    if lacan_on:
        rsi = lacan.get("three_orders_rsi", {})
        sal = rsi.get("salience_pct", {})
        lines.extend([
            "",
            "---",
            "",
            "## 5. 拉康精神分析视角：话语与移情结构阅读",
            "",
            f"> **认识论与非临床声明**：{lacan.get('epistemic_disclaimer', '')}",
            "",
            f"### 5.1 三界拓扑（博罗米结 R–S–I · 语篇显著度 S:{sal.get('symbolic', 0)}% / I:{sal.get('imaginary', 0)}% / R:{sal.get('real', 0)}%）",
            "",
        ])
        for order_key in ("symbolic", "imaginary", "real"):
            o = rsi.get(order_key, {})
            lines.append(f"#### {o.get('title', order_key)}")
            lines.append(o.get("analysis", ""))
            lines.append("")
        lines.append(f"**扭结张力**：{rsi.get('borromean_tension', '')}")
        sinth = rsi.get("sinthome_hypothesis", {})
        if sinth:
            lines.append(f"**圣状 (*Sinthome*) 假说 — {sinth.get('name', '')}**：{sinth.get('explanation', '')}")

        lines.extend(["", "### 5.2 主能指链 ($S_1 \\to S_2$) 与切分/打断 (*Scansion*)", ""])
        for sig in lacan.get("master_signifiers", {}).get("signifiers", []):
            lines.append(
                f"- **主能指 `{sig.get('signifier', '')}`**：调动的知识链 ($S_2$) → {sig.get('mobilized_s2', '')}；缝合的匮乏 → {sig.get('sutured_lack', '')}"
            )
        sc = lacan.get("master_signifiers", {}).get("scansion_patterns", {})
        if sc.get("summary"):
            lines.extend(["", f"**切分与中断模式**：{sc['summary']}"])

        bot = lacan.get("big_other_and_transference", {})
        lines.extend([
            "",
            "### 5.3 大他者 ($A \\to \\not{A}$) 与人机移情",
            f"- **AI 作为“被预设知晓的主体”**：{bot.get('ai_position', '')}",
            f"- **要求 (*Demande*) 与欲望 (*Désir*) 的裂隙**：{bot.get('demand_vs_desire', '')}",
            f"- **划杠大他者 ($\\not{{A}}$) 显现时刻**：{bot.get('barring_the_other_moments', '')}",
        ])

        oa = lacan.get("objet_a_and_jouissance", {})
        lines.extend([
            "",
            "### 5.4 对象 $a$ (*Objet petit a*) 与享乐经济 (*Jouissance*)",
            f"- **对象 $a$（欲望之因）假说**：{oa.get('objet_a_hypothesis', '')}",
            f"- **享乐与剩余享乐 (*Plus-de-jouir*)**：{oa.get('jouissance_economy', '')}",
        ])
        for lp in oa.get("surplus_jouissance_loops", []):
            lines.append(f"  - {lp}")

        fd = lacan.get("four_discourses", {})
        dist = fd.get("distribution_pct", {})
        lines.extend([
            "",
            f"### 5.5 四话语位置迁移（主人 {dist.get('master', 0)}% / 大学 {dist.get('university', 0)}% / 歇斯底里 {dist.get('hysteric', 0)}% / 分析家 {dist.get('analyst', 0)}%）",
            f"- **主导话语**：`{fd.get('dominant_discourse', '')}` ｜ **压力迁移**：{fd.get('stress_shift', '')}",
            f"- {fd.get('analysis', '')}",
            "",
            "### 5.6 非精神分析反证解读（Counter-Readings）",
        ])
        for cr in lacan.get("non_psychoanalytic_counter_readings", []):
            lines.append(f"- {cr}")
        lines.extend(["", "### 5.7 留给主体的开放式分析提问"])
        for q in lacan.get("open_analytic_questions", []):
            lines.append(f"- {q}")

    lines.extend(["", "---", "", "## 6. 8 维 AI 协作行为画像", ""])
    collab = profile.get("collaboration_style", {})
    for key, lbl in COLLAB_LABELS.items():
        c = collab.get(key, {})
        lines.append(f"- **{lbl}** (`{c.get('rating', '')}`, `{c.get('confidence', '')}`)：{c.get('summary', '')}")
        if c.get("context_split"):
            lines.append(f"  - *跨语境分化*：{c['context_split']}")
        lines.append(f"  - *协作指令*：{c.get('agent_directive', '')}")

    lines.append("")
    return "\n".join(lines)


def _build_viz_payload(
    telemetry: Dict[str, Any],
    profile: Dict[str, Any],
    lacan_on: bool,
) -> Dict[str, Any]:
    hexaco = profile.get("hexaco", {}) if isinstance(profile.get("hexaco"), dict) else {}
    hex_list = []
    for key, zh_lbl, en_lbl, code in HEXACO_ORDER:
        d = hexaco.get(key, {}) if isinstance(hexaco.get(key), dict) else {}
        sc = _to_float(d.get("score"), 3.0)
        raw_sc = _to_float(d.get("raw_estimate"), sc)
        hex_list.append(
            {
                "key": key,
                "code": code,
                "zh_label": zh_lbl,
                "en_label": en_lbl,
                "score": sc,
                "raw_estimate": raw_sc,
                "shrinkage_applied": bool(d.get("shrinkage_applied", False)),
                "confidence": str(d.get("confidence") or "LOW"),
                "non_coding_weighted_signals": _to_float(d.get("non_coding_weighted_signals"), 0.0),
            }
        )

    mbti_obj = profile.get("mbti", {}) if isinstance(profile.get("mbti"), dict) else {}
    jung = mbti_obj.get("jungian_functions", {}) if isinstance(mbti_obj.get("jungian_functions"), dict) else {}
    jung_stack = [
        {
            "slot": str(fn.get("slot") or ""),
            "function": str(fn.get("function") or ""),
            "strength": _to_int(fn.get("strength"), 0),
        }
        for fn in (jung.get("stack", []) if isinstance(jung.get("stack"), list) else [])
        if isinstance(fn, dict)
    ]

    lacan_viz: Dict[str, Any] = {"enabled": False}
    if lacan_on:
        lac = profile.get("lacanian_analysis", {}) if isinstance(profile.get("lacanian_analysis"), dict) else {}
        fd = lac.get("four_discourses", {}) if isinstance(lac.get("four_discourses"), dict) else {}
        ms = lac.get("master_signifiers", {}) if isinstance(lac.get("master_signifiers"), dict) else {}
        rsi_obj = lac.get("three_orders_rsi", {}) if isinstance(lac.get("three_orders_rsi"), dict) else {}
        lacan_viz = {
            "enabled": True,
            "salience": rsi_obj.get("salience_pct", {}) if isinstance(rsi_obj.get("salience_pct"), dict) else {},
            "signifiers": [
                str(sg.get("signifier") or "")
                for sg in (ms.get("signifiers", []) if isinstance(ms.get("signifiers"), list) else [])
                if isinstance(sg, dict)
            ],
            "dominant_discourse": str(fd.get("dominant_discourse") or "hysteric"),
            "four_discourses": fd.get("distribution_pct", {}) if isinstance(fd.get("distribution_pct"), dict) else {},
        }

    hourly = _safe_hourly(telemetry.get("hourly_activity"))

    return {
        "hourly": hourly,
        "hexaco": hex_list,
        "jung_stack": jung_stack,
        "lacan": lacan_viz,
    }


def render_html(
    telemetry: Dict[str, Any],
    evidence_pool: Dict[str, Any],
    profile: Dict[str, Any],
) -> str:
    ev_items = evidence_pool.get("items", [])
    ev_map = {it["evidence_id"]: it for it in ev_items if isinstance(it, dict) and it.get("evidence_id")}
    hl = profile.get("headline", {})
    cred = profile.get("credibility", {})
    audit = profile.get("anti_bias_audit", {})
    hexaco = profile.get("hexaco", {})
    ocean = profile.get("big_five_ocean", {})
    mbti = profile.get("mbti", {})
    collab = profile.get("collaboration_style", {})
    lacan = profile.get("lacanian_analysis")
    lacan_on = isinstance(lacan, dict) and lacan.get("enabled") is True

    collab_md = render_collab_markdown(profile)
    total_msgs = _to_int(telemetry.get("total_genuine_messages"), 0)
    date_range = telemetry.get("date_range") if isinstance(telemetry.get("date_range"), dict) else {}
    span_days = _to_float(date_range.get("span_days"), 0.0)
    span_days_str = f"{span_days:.1f}" if span_days % 1 else str(int(span_days))
    cred_score = _to_int(cred.get("overall_score"), 0)
    coding_pct = round(_to_float(telemetry.get("coding_register_ratio"), 0.0) * 100, 1)
    safe_hourly = _safe_hourly(telemetry.get("hourly_activity"))
    hourly_sum = max(sum(safe_hourly), 1)
    diurnal_quads = [
        ("☾ 深夜", "00–05h", sum(safe_hourly[0:6]), "red"),
        ("☀ 晨间", "06–11h", sum(safe_hourly[6:12]), "ochre"),
        ("☼ 午后", "12–17h", sum(safe_hourly[12:18]), "blue"),
        ("✦ 晚间", "18–23h", sum(safe_hourly[18:24]), "green"),
    ]
    peak_hr = max(range(24), key=lambda hr_i: safe_hourly[hr_i])
    peak_cnt = safe_hourly[peak_hr]
    diurnal_ribbon_html = "".join(
        f'<div class="diurnal-cell diurnal-{tone}">'
        f'<div class="diurnal-lbl">{lbl} <span class="mono">{rng}</span></div>'
        f'<div class="diurnal-val">{cnt} <small>({cnt / hourly_sum * 100:.0f}%)</small></div>'
        f"</div>"
        for lbl, rng, cnt, tone in diurnal_quads
    )

    # Platform ledger inline summary (clean typography, zero pill soup)
    plat_counts = telemetry.get("platform_counts") if isinstance(telemetry.get("platform_counts"), dict) else {}
    plat_parts = [
        f'{esc(PLATFORM_LABELS.get(k, k))} <strong>{_to_int(v, 0)}</strong>'
        for k, v in plat_counts.items()
    ]
    plat_ledger_html = '<span class="ledger-sep">·</span>'.join(plat_parts) or "本地多端归档"

    # Register bars (upgraded with Rough.js hachure SVG hooks)
    total_g = max(total_msgs, 1)
    reg_counts = telemetry.get("register_counts") if isinstance(telemetry.get("register_counts"), dict) else {}
    reg_bars = []
    for rkey, rlabel in REGISTER_LABELS.items():
        cnt = _to_int(reg_counts.get(rkey), 0)
        pct = cnt / total_g * 100.0
        tone = "muted" if rkey in ("pure_coding", "architecture_debug") else "blue"
        reg_bars.append(
            f'<div class="bar-row">'
            f'<div class="bar-meta"><span>{esc(rlabel)}</span><span class="mono">{cnt} ({pct:.1f}%)</span></div>'
            f'<svg class="rough-bar-svg" data-pct="{min(pct, 100):.1f}" data-tone="{tone}" aria-hidden="true"></svg>'
            f"</div>"
        )
    reg_bars_html = "".join(reg_bars)

    # Top projects archival ledger (nowrap count + register badge — zero ragged wraps!)
    top_projs_raw = telemetry.get("top_projects") if isinstance(telemetry.get("top_projects"), list) else []
    top_projs = [p for p in top_projs_raw[:12] if isinstance(p, dict)]
    max_proj_msg = max([_to_int(p.get("messages"), 1) for p in top_projs] + [1])
    proj_rows = "".join(
        f'<tr><td class="proj-name-cell privacy-mask" data-masked="项目 #{i + 1}">{esc(p.get("project", ""))}</td>'
        f'<td class="proj-msg-cell mono"><span class="proj-msg-num">{_to_int(p.get("messages"), 0)}</span>'
        f'<span class="proj-bar-mini" style="width:{max(6, int(_to_int(p.get("messages"), 0) / max_proj_msg * 58))}px"></span></td>'
        f'<td class="proj-reg-cell"><span class="pill pill-muted pill-nowrap">{esc(REGISTER_LABELS.get(p.get("dominant_register", ""), p.get("dominant_register", "")).split(" ")[0])}</span></td></tr>'
        for i, p in enumerate(top_projs)
    ) or '<tr><td colspan="3" class="muted-note">暂无项目分布记录</td></tr>'

    # 8-Dim Collaboration Specimen Cards (with archival specimen indices № 01–08)
    collab_cards = []
    for idx_c, (ckey, clbl) in enumerate(COLLAB_LABELS.items(), start=1):
        c = collab.get(ckey, {}) if isinstance(collab.get(ckey), dict) else {}
        split_html = f'<div class="split-note">✎ 语境分化：{esc(c.get("context_split", ""))}</div>' if c.get("context_split") else ""
        collab_cards.append(
            f'<div class="sketch-card collab-card" data-rough-frame="1">'
            f'<div class="card-head"><h4><span class="specimen-idx">№ {idx_c:02d}</span> {esc(clbl)}</h4><span class="pill pill-accent">{esc(c.get("rating", ""))}</span></div>'
            f'<p>{esc(c.get("summary", ""))}</p>{split_html}'
            f'<div class="directive-box"><strong>Agent 协作指令：</strong>{esc(c.get("agent_directive", ""))}</div>'
            f"</div>"
        )
    collab_grid_html = "".join(collab_cards)

    # HEXACO Specimen Cards (with Rough.js hachure gauges + optional raw-vs-shrunk red marker)
    hexaco_cards = []
    for key, zh_lbl, en_lbl, _code in HEXACO_ORDER:
        d = hexaco.get(key, {}) if isinstance(hexaco.get(key), dict) else {}
        sc = _to_float(d.get("score"), 3.0)
        raw_sc = _to_float(d.get("raw_estimate"), sc)
        conf = str(d.get("confidence") or "LOW")
        pct = max(2.0, min((sc - 1.0) / 4.0 * 100.0, 100.0))
        raw_pct = max(2.0, min((raw_sc - 1.0) / 4.0 * 100.0, 100.0))
        raw_attr = f' data-raw-pct="{raw_pct:.1f}"' if d.get("shrinkage_applied") and abs(raw_sc - sc) >= 0.05 else ""
        shrink_badge = '<span class="pill pill-warn">已向 3.0 中性收缩</span>' if d.get("shrinkage_applied") else ""
        supp_ids = d.get("supporting_evidence_ids", []) if isinstance(d.get("supporting_evidence_ids"), list) else []
        cnt_ids = d.get("counter_evidence_ids", []) if isinstance(d.get("counter_evidence_ids"), list) else []
        supp_html = render_evidence_chips(supp_ids, ev_map, "supporting")
        cnt_html = render_evidence_chips(cnt_ids, ev_map, "counter")
        cnt_note = f'<div class="muted-note">反证权衡：{esc(d.get("counter_evidence_note", ""))}</div>' if d.get("counter_evidence_note") else ""
        nc_sig = esc(d.get("non_coding_weighted_signals", 0))
        raw_disp = esc(f"{raw_sc:.1f}")
        hexaco_cards.append(
            f'<div class="sketch-card dim-card" id="hexaco-card-{esc(key)}" data-rough-frame="1">'
            f'<div class="card-head"><div><h4>{esc(zh_lbl)} <span class="en-sub">{esc(en_lbl)}</span></h4>'
            f'<div class="facet-line">{esc(d.get("facets_note", ""))}</div></div>'
            f'<div class="score-cluster"><span class="big-score">{sc:.1f}</span><span class="pill conf-{esc(conf.lower())}">{esc(conf)}</span>{shrink_badge}</div></div>'
            f'<div class="hexaco-gauge-wrap">'
            f'<svg class="rough-bar-svg" data-pct="{pct:.1f}" data-tone="blue" data-mid="true"{raw_attr} aria-hidden="true"></svg>'
            f'<div class="gauge-axis-labels"><span>1.0</span><span class="gauge-mid-lbl">3.0 中性</span><span>5.0</span></div>'
            f'</div>'
            f'<p>{esc(d.get("summary", ""))}</p>'
            f'<div class="meta-strip"><span>非编程加权信号：<strong class="mono">{nc_sig}</strong></span>'
            f'<span>原始估计：<strong class="mono">{raw_disp}</strong></span></div>'
            f'<details class="ev-details"><summary>展开佐证 ({len(supp_ids)}) 与反证 ({len(cnt_ids)})</summary>'
            f'<div class="ev-split"><div><h5>支持证据</h5>{supp_html}</div><div><h5>反证 / 边界</h5>{cnt_html}{cnt_note}</div></div>'
            f"</details></div>"
        )
    hexaco_cards_html = "".join(hexaco_cards)

    # Big Five OCEAN Rough.js Hachure Rulers
    ocean_bars = []
    for key, lbl in OCEAN_ORDER:
        d = ocean.get(key, {}) if isinstance(ocean.get(key), dict) else {}
        sc = _to_float(d.get("score"), 3.0)
        pct = (sc - 1.0) / 4.0 * 100.0
        ocean_bars.append(
            f'<div class="bar-row">'
            f'<div class="bar-meta"><span><strong>{esc(lbl)}</strong></span><span class="mono">{sc:.1f} / 5.0 · {esc(d.get("confidence", ""))}</span></div>'
            f'<svg class="rough-bar-svg" data-pct="{max(2, min(pct, 100)):.1f}" data-tone="blue" data-mid="true" aria-hidden="true"></svg>'
            f'<div class="muted-note">{esc(d.get("mapping_note", ""))}</div>'
            f"</div>"
        )
    ocean_bars_html = "".join(ocean_bars)

    # MBTI Monogram tiles & 4-axis sliders (exact data-first-score / data-marker-left contract!)
    primary_type = str(mbti.get("primary_type") or "xNTP")
    axes_dict = mbti.get("axes", {}) if isinstance(mbti.get("axes"), dict) else {}
    mbti_tiles_html = ""
    for ch, ax_k in zip(primary_type[:4], ("ei", "ns", "tf", "jp")):
        is_b = bool(axes_dict.get(ax_k, {}).get("borderline")) if isinstance(axes_dict.get(ax_k), dict) else False
        cls = "mbti-glyph glyph-borderline" if is_b else "mbti-glyph"
        mbti_tiles_html += f'<span class="{cls}" title="{"临界模糊轴" if is_b else "清晰倾向轴"}">{esc(ch)}</span>'

    axis_meta = [
        ("ei", "E 外向", "I 内向"),
        ("ns", "N 直觉", "S 实感"),
        ("tf", "T 思考", "F 情感"),
        ("jp", "J 判断", "P 感知"),
    ]
    mbti_axes_html = []
    for ax_key, left_lbl, right_lbl in axis_meta:
        a = axes_dict.get(ax_key, {}) if isinstance(axes_dict.get(ax_key), dict) else {}
        sc = _to_float(a.get("score_toward_first_letter"), 50.0)
        conf = str(a.get("confidence") or "LOW")
        b_tag = '<span class="pill pill-warn">临界模糊</span>' if a.get("borderline") else ""
        supp_html = render_evidence_chips(a.get("supporting_evidence_ids", []), ev_map, "supporting")
        cnt_html = render_evidence_chips(a.get("counter_evidence_ids", []), ev_map, "counter")
        # Left = first letter (E/N/T/J), Right = second letter (I/S/F/P).
        # Higher score_toward_first_letter pulls marker TOWARD THE LEFT (100.0 - sc).
        marker_left = max(3.0, min(97.0, 100.0 - sc))
        fill_left = min(marker_left, 50.0)
        fill_width = abs(50.0 - marker_left)
        mbti_axes_html.append(
            f'<div class="sketch-card axis-card" data-rough-frame="1">'
            f'<div class="axis-labels"><span><strong>{esc(left_lbl)}</strong> ({sc:.0f}%)</span>'
            f'<span><span class="pill conf-{esc(conf.lower())}">{esc(conf)}</span> {b_tag}</span>'
            f'<span>({100 - sc:.0f}%) <strong>{esc(right_lbl)}</strong></span></div>'
            f'<div class="axis-track" data-first-score="{sc:.0f}" data-marker-left="{marker_left:.1f}">'
            f'<div class="axis-ticks" aria-hidden="true"><span></span><span></span><span></span></div>'
            f'<div class="axis-fill" style="left:{fill_left:.1f}%;width:{fill_width:.1f}%"></div>'
            f'<div class="axis-center"></div>'
            f'<div class="axis-marker" style="left:{marker_left:.1f}%"></div></div>'
            f'<p>{esc(a.get("summary", ""))}</p>'
            f'<details class="ev-details"><summary>展开轴向佐证与反证</summary>'
            f'<div class="ev-split"><div><h5>支持</h5>{supp_html}</div><div><h5>反证</h5>{cnt_html}</div></div></details>'
            f"</div>"
        )
    mbti_axes_str = "".join(mbti_axes_html)

    # Jungian stack cards
    jung = mbti.get("jungian_functions", {}) if isinstance(mbti.get("jungian_functions"), dict) else {}
    jung_tones = ("blue", "green", "ochre", "red")
    jung_stack_list = jung.get("stack", []) if isinstance(jung.get("stack"), list) else []
    jung_cards = "".join(
        f'<div class="sketch-card jung-card" data-rough-frame="1">'
        f'<div class="card-head"><span class="pill pill-accent">{esc(fn.get("slot", ""))}</span>'
        f'<strong class="jung-code">{esc(fn.get("function", ""))}</strong>'
        f'<span class="mono">{_to_int(fn.get("strength"), 0)}/100</span></div>'
        f'<svg class="rough-bar-svg" data-pct="{min(max(_to_int(fn.get("strength"), 0), 0), 100)}" data-tone="{jung_tones[i % 4]}" aria-hidden="true"></svg>'
        f'<p style="margin-top:8px">{esc(fn.get("summary", ""))}</p>'
        f"</div>"
        for i, fn in enumerate(jung_stack_list)
        if isinstance(fn, dict)
    )
    pvr = jung.get("primary_vs_runner_up", {}) if isinstance(jung.get("primary_vs_runner_up"), dict) else {}
    fav_p = "".join(f"<li>{esc(x)}</li>" for x in pvr.get("favors_primary", []))
    fav_r = "".join(f"<li>{esc(x)}</li>" for x in pvr.get("favors_runner_up", []))

    # Lacanian Tab HTML (conditional)
    lacan_tab_btn = '<button class="tab-btn" data-tab="lacan" role="tab" aria-selected="false"><span class="tab-idx">iv.</span>拉康精神分析</button>' if lacan_on else ""
    lacan_section_html = ""
    if lacan_on:
        rsi = lacan.get("three_orders_rsi", {})
        sal = rsi.get("salience_pct", {})
        borromean_svg = build_borromean_svg(sal)
        sinth = rsi.get("sinthome_hypothesis", {})

        rsi_panels = []
        for idx_o, okey in enumerate(("symbolic", "imaginary", "real")):
            o = rsi.get(okey, {})
            active_cls = "active" if idx_o == 0 else ""
            rsi_panels.append(
                f'<div class="rsi-panel {active_cls}" data-rsi-panel="{okey}">'
                f'<h4>{esc(o.get("title", okey))}</h4>'
                f'<p>{esc(o.get("analysis", ""))}</p>'
                f'<div class="ev-split"><div><h5>话语佐证</h5>{render_evidence_chips(o.get("evidence_ids", []), ev_map, "supporting")}</div>'
                f'<div><h5>反证与张力</h5>{render_evidence_chips(o.get("counter_evidence_ids", []), ev_map, "counter")}</div></div>'
                f"</div>"
            )
        rsi_panels.append(
            f'<div class="rsi-panel" data-rsi-panel="sinthome">'
            f'<h4>博罗米结张力与圣状 (Sinthome)：{esc(sinth.get("name", ""))}</h4>'
            f'<p><strong>扭结张力：</strong>{esc(rsi.get("borromean_tension", ""))}</p>'
            f'<p><strong>圣状假说：</strong>{esc(sinth.get("explanation", ""))}</p>'
            f'{render_evidence_chips(sinth.get("evidence_ids", []), ev_map, "supporting")}'
            f"</div>"
        )

        sig_cards = "".join(
            f'<div class="sketch-card sig-card" id="sig-card-{idx_s}" data-rough-frame="1" data-rough-accent="red">'
            f'<div class="sig-word">S₁ · 「{esc(sg.get("signifier", ""))}」</div>'
            f'<p><strong>调动的知识链 (S₂)：</strong>{esc(sg.get("mobilized_s2", ""))}</p>'
            f'<p><strong>缝合的匮乏：</strong>{esc(sg.get("sutured_lack", ""))}</p>'
            f'<details class="ev-details"><summary>查看原话锚点 ({len(sg.get("evidence_ids", []))})</summary>'
            f'{render_evidence_chips(sg.get("evidence_ids", []), ev_map, "supporting")}</details>'
            f"</div>"
            for idx_s, sg in enumerate(lacan.get("master_signifiers", {}).get("signifiers", []))
        )
        scansion = lacan.get("master_signifiers", {}).get("scansion_patterns", {})

        bot = lacan.get("big_other_and_transference", {})
        oa = lacan.get("objet_a_and_jouissance", {})
        fd = lacan.get("four_discourses", {})
        fdist = fd.get("distribution_pct", {})
        disc_meta = [
            ("master", "主人话语 · Master", "S₁ → S₂", "red"),
            ("university", "大学话语 · University", "S₂ → a", "blue"),
            ("hysteric", "歇斯底里话语 · Hysteric", "$ → S₁", "ochre"),
            ("analyst", "分析家话语 · Analyst", "a → $", "green"),
        ]
        disc_bars = "".join(
            f'<button type="button" class="discourse-bar-btn" data-discourse="{k}">'
            f'<div class="bar-meta"><span><strong>{lbl}</strong> <code class="matheme">{math_str}</code></span><span class="mono">{_to_int(fdist.get(k), 0)}%</span></div>'
            f'<svg class="rough-bar-svg" data-pct="{min(max(_to_int(fdist.get(k), 0), 0), 100)}" data-tone="{tone}" aria-hidden="true"></svg>'
            f"</button>"
            for k, lbl, math_str, tone in disc_meta
        )
        loops_li = "".join(f"<li>{esc(x)}</li>" for x in oa.get("surplus_jouissance_loops", []))
        counter_li = "".join(f"<li>{esc(x)}</li>" for x in lacan.get("non_psychoanalytic_counter_readings", []))
        open_q_li = "".join(f"<li>{esc(x)}</li>" for x in lacan.get("open_analytic_questions", []))

        lacan_section_html = f"""
<section class="tab-panel" id="tab-lacan" data-print-title="IV · 拉康精神分析与拓扑结构">
  <div class="ethics-banner">
    <strong>认识论与非临床边界声明：</strong>{esc(lacan.get("epistemic_disclaimer", ""))}
  </div>

  <div class="sketch-card" data-rough-frame="1">
    <div class="section-head">
      <h3>三界拓扑 · Borromean Knot (R–S–I)</h3>
      <span class="hand-note" id="borroDemoStatus">点击任意圆环或中心 a 切换深度文本阅读</span>
    </div>
    <div class="rsi-layout">
      <div class="rsi-viz-box">
        {borromean_svg}
        <div class="rsi-demo-controls">
          <button class="ctrl-btn" id="btnCutRing" type="button">{ICON_SCISSORS}<span>剪断一环演示</span></button>
          <button class="ctrl-btn" id="btnKnotSinthome" type="button">{ICON_KNOT}<span>织入第四环·圣状</span></button>
        </div>
      </div>
      <div class="rsi-detail-wrap">{"".join(rsi_panels)}</div>
    </div>
  </div>

  <div class="sketch-card" data-rough-frame="1">
    <div class="section-head">
      <h3>主能指链 (S₁ → S₂) 与切分/打断 (Scansion)</h3>
      <span class="hand-note">点击星图节点定位对应主能指档案</span>
    </div>
    <svg id="signifierMapSvg" class="signifier-map-svg" role="img" aria-label="Master Signifiers Constellation"></svg>
    <div class="grid-2 sig-grid">{sig_cards}</div>
    <div class="sub-box">
      <h4>切分与中断模式 (Scansion)</h4>
      <p>{esc(scansion.get("summary", ""))}</p>
      {render_evidence_chips(scansion.get("evidence_ids", []), ev_map, "supporting")}
    </div>
  </div>

  <div class="grid-2">
    <div class="sketch-card" data-rough-frame="1">
      <h3>大他者 (A → Ⱥ) 与人机移情</h3>
      <p><strong>AI 作为「被预设知晓的主体」：</strong>{esc(bot.get("ai_position", ""))}</p>
      <p><strong>要求 (Demande) 与欲望 (Désir) 之裂隙：</strong>{esc(bot.get("demand_vs_desire", ""))}</p>
      <p><strong>大他者划杠时刻 (Ⱥ)：</strong>{esc(bot.get("barring_the_other_moments", ""))}</p>
      <details class="ev-details"><summary>展开移情证据与反证</summary>
        <div class="ev-split">
          <div><h5>佐证</h5>{render_evidence_chips(bot.get("evidence_ids", []), ev_map, "supporting")}</div>
          <div><h5>反证</h5>{render_evidence_chips(bot.get("counter_evidence_ids", []), ev_map, "counter")}</div>
        </div>
      </details>
    </div>

    <div class="sketch-card" data-rough-frame="1">
      <h3>对象 a (Objet petit a) 与享乐经济 (Jouissance)</h3>
      <p><strong>对象 a（欲望之因）假说：</strong>{esc(oa.get("objet_a_hypothesis", ""))}</p>
      <p><strong>享乐与剩余享乐：</strong>{esc(oa.get("jouissance_economy", ""))}</p>
      <ul class="clean-list">{loops_li}</ul>
      <details class="ev-details"><summary>展开享乐证据与反证</summary>
        <div class="ev-split">
          <div><h5>佐证</h5>{render_evidence_chips(oa.get("evidence_ids", []), ev_map, "supporting")}</div>
          <div><h5>反证</h5>{render_evidence_chips(oa.get("counter_evidence_ids", []), ev_map, "counter")}</div>
        </div>
      </details>
    </div>
  </div>

  <div class="sketch-card" data-rough-frame="1">
    <div class="section-head">
      <h3>拉康四话语旋转矩阵 (Seminar XVII)</h3>
      <span class="pill pill-accent">主导话语：{esc(fd.get("dominant_discourse", ""))}</span>
    </div>
    <div class="discourse-layout">
      <div class="discourse-wheel-box">
        <svg id="fourDiscoursesWheel" class="discourse-wheel-svg" role="img" aria-label="Lacanian Four Discourses Quarter-Turn Wheel"></svg>
        <div id="discourseWheelCaption" class="hand-note" style="font-weight:700">点击旋转或点击右侧话语切换代数位置</div>
        <button class="ctrl-btn" id="btnRotateDiscourse" type="button">{ICON_ROTATE}<span>旋转四分之一圈 (90°)</span></button>
      </div>
      <div>
        {disc_bars}
        <div class="directive-box" style="margin-top:14px">
          <p style="margin:0 0 8px"><strong>压力迁移路径：</strong>{esc(fd.get("stress_shift", ""))}</p>
          <p style="margin:0">{esc(fd.get("analysis", ""))}</p>
        </div>
        <details class="ev-details"><summary>查看四话语证据锚点</summary>{render_evidence_chips(fd.get("evidence_ids", []), ev_map, "supporting")}</details>
      </div>
    </div>
  </div>

  <div class="grid-2">
    <div class="sketch-card counter-card" data-rough-frame="1" data-rough-accent="red">
      <h3>非精神分析反证解读 (Counter-Readings)</h3>
      <p class="hand-note">防止把务实工程习惯或日程约束过度精神分析化：</p>
      <ul class="clean-list">{counter_li}</ul>
    </div>
    <div class="sketch-card question-card" data-rough-frame="1" data-rough-accent="blue">
      <h3>留给主体的开放式分析提问</h3>
      <p class="hand-note">真正的拉康式阅读不给封闭定论，只指向值得自我凝视的裂缝：</p>
      <ul class="clean-list">{open_q_li}</ul>
      <textarea class="reflection-pad" placeholder="✎ 随手批注区：写下看到这些裂缝时最先浮现的念头（仅留存于当前浏览页，绝不上传）..."></textarea>
    </div>
  </div>
</section>
"""

    # Redaction audit stamps
    red_items = telemetry.get("sensitive_excluded") if isinstance(telemetry.get("sensitive_excluded"), dict) else {}
    red_html = (
        "".join(f'<span class="stamp-tag">{esc(k)} · {_to_int(v, 0)} 已截断</span>' for k, v in red_items.items())
        if red_items
        else '<span class="stamp-tag">扫描完成 · 零明文密钥泄露</span>'
    )

    strengths_li = "".join(f"<li>{esc(x)}</li>" for x in hl.get("strengths", []))
    shadows_li = "".join(f"<li>{esc(x)}</li>" for x in hl.get("blind_spots_and_shadows", []))
    caveats_li = "".join(f"<li>{esc(x)}</li>" for x in cred.get("epistemic_caveats", []))
    followups_li = "".join(f"<li>{esc(x)}</li>" for x in cred.get("follow_up_questions_for_low_confidence", []))

    radar_svg = build_hexaco_radar_svg(hexaco)
    circadian_svg = build_circadian_svg(safe_hourly)
    seal_svg = build_vermilion_seal_svg(cred_score)
    viz_json = safe_json_for_script(_build_viz_payload(telemetry, profile, lacan_on))
    ev_json = safe_json_for_script(ev_items)

    # Inline local assets (100% offline, MIT licensed)
    atelier_css = _load_asset("portrait-atelier.css")
    rough_js = _load_asset("vendor/rough.min.js")
    rn_js = _load_asset("vendor/rough-notation.iife.min.js")
    pf_js = _load_asset("vendor/perfect-freehand.iife.min.js")
    atelier_js = _load_asset("portrait-atelier.js")

    lacan_option = '<option value="lacan">拉康精神分析</option>' if lacan_on else ""
    ev_tab_idx = "v." if lacan_on else "iv."
    collab_tab_idx = "vi." if lacan_on else "v."

    dyn = telemetry.get("interaction_dynamics") if isinstance(telemetry.get("interaction_dynamics"), dict) else {}
    msg_stats = telemetry.get("message_length_stats") if isinstance(telemetry.get("message_length_stats"), dict) else {}
    avg_depth_str = esc(f"{_to_float(dyn.get('multi_turn_avg_depth'), 0.0):.2f}".rstrip("0").rstrip("."))
    interrupt_cnt = _to_int(dyn.get("interruption_events"), 0)
    circadian_default_tip = f"峰值 {peak_hr:02d}:00 ({peak_cnt} 条) · 平均单会话 {avg_depth_str} 轮 · 中断 {interrupt_cnt} 次"

    return f"""<!DOCTYPE html>
<html lang="zh-CN" data-theme="light" data-privacy="off" data-doodle="off">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{esc(hl.get("archetype_title", "Agent Portrait"))} — 手绘博物志个人画像</title>
<style>
{atelier_css}
</style>
</head>
<body>
<!-- Top Reading Progress Ink Ribbon -->
<div class="read-progress-track" aria-hidden="true"><div class="read-progress-bar" id="readProgress"></div></div>

<!-- Shared Inline SVG Filters (Zero external URLs / XMLNS) -->
<svg class="atelier-svg-defs" aria-hidden="true">
  <defs>
    <filter id="paper-grain" x="0%" y="0%" width="100%" height="100%">
      <feTurbulence type="fractalNoise" baseFrequency="0.72" numOctaves="3" stitchTiles="stitch" result="noise"/>
      <feColorMatrix type="saturate" values="0"/>
    </filter>
    <filter id="watercolor-wash" x="-20%" y="-20%" width="140%" height="140%">
      <feTurbulence type="fractalNoise" baseFrequency="0.025" numOctaves="3" result="wn"/>
      <feDisplacementMap in="SourceGraphic" in2="wn" scale="12" xChannelSelector="R" yChannelSelector="G"/>
      <feGaussianBlur stdDeviation="5"/>
    </filter>
    <filter id="ink-bleed" x="-8%" y="-8%" width="116%" height="116%">
      <feTurbulence type="fractalNoise" baseFrequency="0.055" numOctaves="3" seed="7" result="inNoise"/>
      <feDisplacementMap in="SourceGraphic" in2="inNoise" scale="2.6" xChannelSelector="R" yChannelSelector="G" result="disp"/>
      <feGaussianBlur in="disp" stdDeviation="0.35"/>
    </filter>
  </defs>
</svg>
<svg class="paper-grain-layer" width="100%" height="100%" aria-hidden="true">
  <rect width="100%" height="100%" filter="url(#paper-grain)"/>
</svg>
<canvas id="doodleCanvas" aria-hidden="true"></canvas>

<div class="atelier-sheet" id="atelierSheet">
  <div class="sheet-binding" aria-hidden="true"></div>
  <!-- Archival Draftsman Registration Corner Marks -->
  <svg class="corner-mark corner-tr" viewBox="0 0 42 42" aria-hidden="true">
    <path d="M6 12 H30 V36 M14 6 H36 V28" fill="none" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"/>
    <circle cx="30" cy="12" r="2" fill="currentColor"/>
  </svg>
  <svg class="corner-mark corner-br" viewBox="0 0 42 42" aria-hidden="true">
    <path d="M6 30 H30 V6 M14 36 H36 V14" fill="none" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"/>
    <circle cx="30" cy="30" r="2" fill="currentColor"/>
  </svg>

  <!-- TOP ATELIER DRAFTING RAIL -->
  <div class="topbar">
    <div class="brand-group">
      <svg class="brand-nib" viewBox="0 0 32 32" aria-hidden="true">
        <path d="M16 3 L24 15 L19 28 L13 28 L8 15 Z" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/>
        <line x1="16" y1="3" x2="16" y2="17" stroke="currentColor" stroke-width="1.8"/>
        <circle cx="16" cy="18.5" r="2.2" fill="currentColor"/>
      </svg>
      <div>
        <div class="brand">AGENT · PORTRAIT ATELIER</div>
        <span class="brand-folio">手绘实证档案 · FOLIO № {total_msgs} · {esc(span_days_str)} DAYS · OFFLINE</span>
      </div>
    </div>

    <div class="controls">
      <div class="media-switcher" role="group" aria-label="手绘画材切换">
        <button class="swatch-opt active" type="button" data-theme-opt="light"><span class="swatch-dot dot-light"></span>宣纸</button>
        <button class="swatch-opt" type="button" data-theme-opt="dark"><span class="swatch-dot dot-dark"></span>碳笔</button>
        <button class="swatch-opt" type="button" data-theme-opt="blueprint"><span class="swatch-dot dot-blueprint"></span>蓝晒</button>
        <button class="swatch-opt" type="button" data-theme-opt="folio"><span class="swatch-dot dot-folio"></span>古籍</button>
      </div>
      <button class="ctrl-btn" id="btnPrivacy" type="button">{ICON_LOCK}<span class="btn-label">隐私分享：关</span></button>
      <button class="ctrl-btn" id="btnDoodle" type="button">{ICON_PEN}<span class="btn-label">批注画笔</span></button>
      <button class="ctrl-btn" id="btnAudio" type="button">{ICON_AUDIO}<span class="btn-label">纸笔声</span></button>
      <button class="ctrl-btn" id="btnPrint" type="button">{ICON_PRINT}<span class="btn-label">印本</span></button>
    </div>
    <svg id="topbarRuleSvg" class="topbar-rule" aria-hidden="true"></svg>
  </div>

  <!-- MONUMENTAL ASYMMETRIC HERO SPREAD -->
  <header class="hero-spread">
    <div class="hero-editorial">
      <span class="margin-whisper">№ 01 · 实证手绘人格标本（反谄媚校验版）</span>
      <h1 class="hero-title"><span id="heroTitleAccent" class="ink-accent">{esc(hl.get("archetype_title", "Personal Portrait"))}</span></h1>
      <p class="hero-sub">{esc(hl.get("archetype_subtitle", ""))}</p>

      <div class="hero-ledger">
        <span class="ledger-k">荣格推型</span>
        <span class="ledger-v"><span id="heroMbtiSeal"><strong>{esc(mbti.get("display_type", mbti.get("primary_type", "")))}</strong></span><span class="ledger-sep">·</span>邻近竞争：{esc(mbti.get("runner_up_type", ""))}</span>
        <span class="ledger-k">跨端底座</span>
        <span class="ledger-v">{plat_ledger_html}</span>
        <span class="ledger-k">偏置审计</span>
        <span class="ledger-v">编程语域占比 <strong>{coding_pct}%</strong><span class="ledger-sep">·</span>跨越 <strong>{esc(span_days_str)}</strong> 天 / <strong>{total_msgs}</strong> 条真实发言</span>
      </div>

      <div class="hero-actions-row">
        <button type="button" class="vermilion-seal" id="btnStampReplay" title="点击盖印重播手绘笔迹动画">
          {seal_svg}
          <span class="seal-meta">
            <span class="seal-score">{cred_score}<small>/100</small></span>
            <span class="seal-caption">综合实证置信度</span>
            <span class="seal-hint">✎ 点击印章重播手绘笔迹</span>
          </span>
        </button>
      </div>
    </div>

    <!-- CROWN JEWEL: LIVE DA VINCI PSYCHOMETRIC ASTROLABE -->
    <div class="astrolabe-stage">
      <div class="astrolabe-frame">
        <svg id="heroAstrolabe" viewBox="0 0 460 420" class="astrolabe-svg" role="img" aria-label="Hand-Drawn Psychometric & Circadian Astrolabe"></svg>
      </div>
      <div id="astrolabeReadout" class="astrolabe-readout" data-default-text="✎ 悬停星盘射线或六维节点查数，点击六维直达详情">✎ 悬停星盘射线或六维节点查数，点击六维直达详情</div>
      <div class="astrolabe-toolbar">
        <label class="sketch-slider-label" for="sketchRoughness">
          <span>工笔</span>
          <input id="sketchRoughness" class="sketch-range" type="range" min="0.5" max="2.2" step="0.1" value="1.25">
          <span>狂草</span>
        </label>
        <span class="toolbar-sep" aria-hidden="true"></span>
        <button type="button" class="micro-link-btn" id="btnFillStyle" title="切换全站手绘阴影排线技法">{ICON_HATCH}<span class="btn-label">排线：斜纹</span></button>
        <span class="toolbar-sep" aria-hidden="true"></span>
        <button type="button" class="micro-link-btn" id="btnReseed" title="随机重绘全站手绘笔迹种子">{ICON_RESEED}<span>重绘墨迹</span></button>
      </div>
    </div>
  </header>

  <!-- PHYSICAL SKETCHBOOK BINDER TABS -->
  <div class="tabs-wrap" id="tabsWrap">
    <nav class="tabs" role="tablist">
      <button class="tab-btn active" data-tab="overview" role="tab" aria-selected="true"><span class="tab-idx">i.</span>总览与遥测</button>
      <button class="tab-btn" data-tab="psychometrics" role="tab" aria-selected="false"><span class="tab-idx">ii.</span>HEXACO &amp; 大五</button>
      <button class="tab-btn" data-tab="mbti" role="tab" aria-selected="false"><span class="tab-idx">iii.</span>MBTI &amp; 荣格</button>
      {lacan_tab_btn}
      <button class="tab-btn" data-tab="evidence" role="tab" aria-selected="false"><span class="tab-idx">{ev_tab_idx}</span>证据池审计 ({len(ev_items)})</button>
      <button class="tab-btn" data-tab="collab" role="tab" aria-selected="false"><span class="tab-idx">{collab_tab_idx}</span>协作指令</button>
    </nav>
  </div>

  <!-- TAB 1: OVERVIEW -->
  <section class="tab-panel active" id="tab-overview" data-print-title="I · 综合轮廓与行为遥测">
    <div class="kpi-ledger">
      <div class="kpi-cell"><div class="kpi-glyph">✎ 语料</div><div class="kpi-val">{total_msgs}</div><div class="kpi-lbl">去重后真实发言</div></div>
      <div class="kpi-cell"><div class="kpi-glyph">◈ 会话</div><div class="kpi-val">{_to_int(telemetry.get("total_sessions"), 0)}</div><div class="kpi-lbl">跨端独立会话</div></div>
      <div class="kpi-cell"><div class="kpi-glyph">☾ 夜枭</div><div class="kpi-val">{round(_to_float(telemetry.get("late_night_ratio"), 0.0) * 100, 1)}%</div><div class="kpi-lbl">深夜活跃 (00–05h)</div></div>
      <div class="kpi-cell"><div class="kpi-glyph">✂ 切分</div><div class="kpi-val">{round(_to_float(dyn.get("correction_ratio"), 0.0) * 100, 1)}%</div><div class="kpi-lbl">纠偏/切分信号比</div></div>
      <div class="kpi-cell"><div class="kpi-glyph">≡ 篇幅</div><div class="kpi-val">{_to_int(msg_stats.get("median"), 0)} 字</div><div class="kpi-lbl">消息中位长度</div></div>
    </div>

    <div class="sketch-card" data-rough-frame="1">
      <div class="section-head">
        <h2>综合轮廓（反谄媚平衡叙事）</h2>
        <span class="hand-note">一笔写优势，一笔写代价</span>
      </div>
      <p class="editorial-prose">{esc(hl.get("executive_summary", ""))}</p>
      <div class="dual-slip-grid">
        <div class="paper-slip slip-strength">
          <div class="washi-tape" aria-hidden="true"></div>
          <h4>核心优势与高频杠杆</h4>
          <ul class="clean-list">{strengths_li}</ul>
        </div>
        <div class="paper-slip slip-shadow">
          <div class="washi-tape tape-right" aria-hidden="true"></div>
          <h4>盲区、摩擦环路与代价</h4>
          <ul class="clean-list">{shadows_li}</ul>
        </div>
      </div>
    </div>

    <div class="grid-2">
      <div class="sketch-card circadian-card" data-rough-frame="1">
        <div class="section-head">
          <h3>24 小时节律手绘图</h3>
          <div class="seg-switch" role="group" aria-label="24小时视图切换">
            <button type="button" class="seg-opt active" data-circadian-mode="bars">排线柱图</button>
            <button type="button" class="seg-opt" data-circadian-mode="polar">星盘玫瑰</button>
          </div>
        </div>
        <div class="circadian-wrap">{circadian_svg}</div>
        <div class="circadian-tooltip" id="circadianTooltip" data-default-text="{esc(circadian_default_tip)}">
          {esc(circadian_default_tip)}
        </div>
        <div class="diurnal-ribbon" aria-label="四时段活跃汇总">{diurnal_ribbon_html}</div>
      </div>

      <div class="sketch-card" data-rough-frame="1">
        <div class="section-head">
          <h3>7 语域分布与防编程偏置权重</h3>
          <span class="hand-note">蓝斜线=高权重非编码 · 灰交叉=降权编码</span>
        </div>
        {reg_bars_html}
      </div>
    </div>

    <div class="grid-2">
      <div class="sketch-card" data-rough-frame="1">
        <h3>高频工作域 / 项目账簿</h3>
        <table class="data-table"><thead><tr><th>项目 / 语境</th><th>消息量</th><th>主语域</th></tr></thead><tbody>{proj_rows}</tbody></table>
      </div>
      <div class="sketch-card" data-rough-frame="1">
        <h3>认识论边界与低置信度追问</h3>
        <h4>关键观测局限</h4>
        <ul class="clean-list">{caveats_li}</ul>
        <h4 style="margin-top:16px">若要进一步校准低置信度维度，可补充：</h4>
        <ul class="clean-list">{followups_li}</ul>
      </div>
    </div>

    <div class="section-head" style="margin-top:10px">
      <h2 style="font-family:var(--font-display);margin:0">8 维工程与协作风格标本卡</h2>
      <span class="hand-note">每张卡片皆附可直接复用的 Agent 协作准则</span>
    </div>
    <div class="grid-2">{collab_grid_html}</div>
  </section>

  <!-- TAB 2: PSYCHOMETRICS -->
  <section class="tab-panel" id="tab-psychometrics" data-print-title="II · HEXACO-6 与 Big Five 心理测量">
    <div class="grid-2">
      <div class="sketch-card" data-rough-frame="1">
        <div class="section-head">
          <h3>HEXACO-6 六因子手绘雷达</h3>
          <button type="button" class="ctrl-btn" id="toggleRawRadar">叠加原始估计 (收缩前)</button>
        </div>
        {radar_svg}
        <div id="radarReadout" class="radar-readout" data-default-text="✎ 悬停或点击雷达顶点查看详情并定位卡片">✎ 悬停或点击雷达顶点查看详情并定位卡片</div>
      </div>
      <div class="sketch-card" data-rough-frame="1">
        <div class="section-head">
          <h3>Big Five (OCEAN) 标尺映射</h3>
          <span class="hand-note">赭石竖线 = 3.0 中性基线</span>
        </div>
        {ocean_bars_html}
      </div>
    </div>
    <div class="grid-2">{hexaco_cards_html}</div>
  </section>

  <!-- TAB 3: MBTI & JUNG -->
  <section class="tab-panel" id="tab-mbti" data-print-title="III · MBTI 四轴连续谱与荣格功能栈">
    <div class="sketch-card" data-rough-frame="1">
      <div class="mbti-banner">
        <div>
          <h2 style="margin-bottom:6px">MBTI 四轴连续谱与荣格校验</h2>
          <p class="muted-note" style="margin:0">{esc(mbti.get("display_type", mbti.get("primary_type", "")))} · <span class="pill pill-accent">荣格校验：{esc(jung.get("consistency_verdict", ""))}</span></p>
        </div>
        <div class="mbti-letters">{mbti_tiles_html}</div>
      </div>
      <p style="margin-top:14px;margin-bottom:0">{esc(jung.get("consistency_explanation", ""))}</p>
    </div>

    <div class="grid-2">{mbti_axes_str}</div>

    <div class="sketch-card" data-rough-frame="1">
      <div class="section-head">
        <h3>荣格四功能栈动力学</h3>
        <span class="hand-note">点击上方圆徽聚焦对应认知功能卡片</span>
      </div>
      <svg id="jungStackSvg" class="jung-flow-svg" role="img" aria-label="Jungian Cognitive Function Stack"></svg>
      <div class="grid-4">{jung_cards}</div>
    </div>

    <div class="sketch-card" data-rough-frame="1">
      <h3>主推定型 ({esc(mbti.get("primary_type", ""))}) vs 邻近竞争型 ({esc(mbti.get("runner_up_type", ""))}) 辩论稿纸</h3>
      <div class="vs-debate-grid">
        <div class="paper-slip slip-strength">
          <h4>支持 {esc(mbti.get("primary_type", ""))} 的关键证据</h4>
          <ul class="clean-list">{fav_p}</ul>
        </div>
        <div class="vs-emblem" aria-hidden="true">VS</div>
        <div class="paper-slip slip-shadow">
          <h4>支持 {esc(mbti.get("runner_up_type", ""))} 的反证/证据</h4>
          <ul class="clean-list">{fav_r}</ul>
        </div>
      </div>
      <div class="directive-box rn-host" style="margin-top:18px">
        <strong>核心鉴别追问：</strong><span class="rn-target" data-rn-type="highlight" data-rn-color="--highlight-wash">{esc(pvr.get("discriminating_question", ""))}</span>
      </div>
    </div>
  </section>

  <!-- TAB 4: LACAN (OPTIONAL) -->
  {lacan_section_html}

  <!-- TAB 5: EVIDENCE POOL & AUDIT -->
  <section class="tab-panel" id="tab-evidence" data-print-title="V · 两层证据池与脱敏审计">
    <div class="sketch-card" data-rough-frame="1">
      <h3>防偏置与三层脱敏审计印记</h3>
      <div class="redaction-stamps">{red_html}</div>
      <p class="muted-note" style="margin-bottom:6px"><strong>脱敏审计：</strong>{esc(audit.get("redaction_audit_summary", ""))}</p>
      <p class="muted-note" style="margin:0"><strong>巴纳姆效应检查：</strong>{esc(audit.get("barnum_check_notes", ""))}</p>
    </div>

    <div class="sketch-card" data-rough-frame="1">
      <div class="section-head">
        <h3>两层证据池检索柜</h3>
        <span class="hand-note">每条原话均经 corpus_extract.json 机械核验</span>
      </div>
      <div class="filter-bar">
        <select id="fFramework"><option value="all">全部框架</option><option value="hexaco">HEXACO / 大五</option><option value="mbti">MBTI / 荣格</option><option value="behavior">协作行为</option>{lacan_option}</select>
        <select id="fPolarity"><option value="all">佐证 + 反证</option><option value="supporting">仅佐证 ✓</option><option value="counter">仅反证 ✗</option></select>
        <select id="fPlatform"><option value="all">全部平台</option><option value="claude_code">Claude Code</option><option value="codex">Codex</option><option value="antigravity">Antigravity</option><option value="chatgpt_export">ChatGPT</option><option value="claude_web_export">Claude.ai</option><option value="export">External Export</option></select>
        <input id="fQuery" type="search" placeholder="搜索原话、维度、项目或行为信号解读..."/>
      </div>
      <div id="evCount" class="hand-note" style="margin-bottom:12px"></div>
      <div id="evList"></div>
    </div>
  </section>

  <!-- TAB 6: COLLAB PROFILE -->
  <section class="tab-panel" id="tab-collab" data-print-title="VI · 可复用 Agent 协作蓝图">
    <div class="sketch-card" data-rough-frame="1" data-rough-accent="blue">
      <div class="section-head">
        <div>
          <h3>可复用 Agent 协作蓝图（粘贴至 CLAUDE.md / AGENTS.md）</h3>
          <span class="hand-note">直接复制或导出为 Markdown 规范表</span>
        </div>
        <div class="controls">
          <button class="ctrl-btn" id="btnCopyCollab" type="button">{ICON_COPY}<span class="btn-label">一键复制</span></button>
          <button class="ctrl-btn" id="btnDownloadCollab" type="button">{ICON_DOWNLOAD}<span>导出 .md</span></button>
        </div>
      </div>
      <pre class="code-block" id="collabPre">{esc(collab_md)}</pre>
    </div>
  </section>

  <footer class="sheet-footer">
    <span>✦ AGENT-PORTRAIT ATELIER · ROUGH.JS + ROUGH NOTATION + PERFECT FREEHAND · 100% OFFLINE</span>
    <span class="footer-shortcuts">快捷键 1–6 切页 · 生成时间：{esc(profile.get("generated_at", ""))}</span>
  </footer>
</div>

<!-- FLOATING CALLIGRAPHIC DOODLE INK DOCK (Visible when 批注画笔 is active) -->
<div class="doodle-dock" role="toolbar" aria-label="批注画笔工具条">
  <span class="hand-note" style="font-weight:700;color:var(--ink)">笔墨<span id="doodleCount" class="doodle-count"></span>：</span>
  <button type="button" class="pen-swatch pen-ink-black active" data-pen="black" title="墨黑钢笔（随主题自适应反色）"></button>
  <button type="button" class="pen-swatch pen-ink-red" data-pen="red" title="朱砂批注"></button>
  <button type="button" class="pen-swatch pen-ink-blue" data-pen="blue" title="普鲁士蓝"></button>
  <button type="button" class="pen-swatch pen-ink-gold" data-pen="gold" title="赭黄荧光笔"></button>
  <button type="button" class="ctrl-btn" id="btnDoodleUndo">↶ 撤销</button>
  <button type="button" class="ctrl-btn" id="btnDoodleClear">清空</button>
  <button type="button" class="ctrl-btn" id="btnDoodleExport" title="将本页批注笔迹导出为矢量 SVG">⬇ SVG</button>
  <button type="button" class="ctrl-btn active" id="btnDoodleDone">完成</button>
</div>

<script id="portrait-viz-data" type="application/json">{viz_json}</script>
<script id="evidence-data" type="application/json">{ev_json}</script>
<script>{rough_js}</script>
<script>{rn_js}</script>
<script>{pf_js}</script>
<script>
{atelier_js}
</script>
</body>
</html>
"""


def main(argv: Optional[Sequence[str]] = None) -> int:
    p = argparse.ArgumentParser(description="Render interactive hand-drawn HTML portrait, Markdown report, and COLLAB-PROFILE.md.")
    p.add_argument("--telemetry", required=True, help="Path to telemetry.json")
    p.add_argument("--evidence", required=True, help="Path to evidence_pool.json")
    p.add_argument("--profile", required=True, help="Path to profile_analysis.json")
    p.add_argument("--output-dir", required=True, help="Directory for portrait.html, portrait-report.md, COLLAB-PROFILE.md")
    args = p.parse_args(argv)

    telemetry = json.loads(Path(args.telemetry).read_text(encoding="utf-8"))
    evidence = json.loads(Path(args.evidence).read_text(encoding="utf-8"))
    profile = json.loads(Path(args.profile).read_text(encoding="utf-8"))

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    html_out = render_html(telemetry, evidence, profile)
    md_out = render_markdown_report(telemetry, evidence, profile)
    collab_out = render_collab_markdown(profile)

    (out_dir / "portrait.html").write_text(html_out, encoding="utf-8")
    (out_dir / "portrait-report.md").write_text(md_out, encoding="utf-8")
    (out_dir / "COLLAB-PROFILE.md").write_text(collab_out, encoding="utf-8")

    print(
        json.dumps(
            {
                "html": str(out_dir / "portrait.html"),
                "markdown": str(out_dir / "portrait-report.md"),
                "collab_profile": str(out_dir / "COLLAB-PROFILE.md"),
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
