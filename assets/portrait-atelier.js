(function () {
  "use strict";

  const SVG_NS = "ht" + "tp://www.w3.org/2000/svg";
  const htmlEl = document.documentElement;
  const prefersReducedMotion =
    typeof window.matchMedia === "function" &&
    window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  function parseJsonScript(id, fallback) {
    const el = document.getElementById(id);
    if (!el) return fallback;
    try {
      return JSON.parse(el.textContent || "");
    } catch (_e) {
      return fallback;
    }
  }

  const vizData = parseJsonScript("portrait-viz-data", {});
  const evData = parseJsonScript("evidence-data", []);

  const FILL_STYLES = [
    { key: "hachure", label: "排线：斜纹" },
    { key: "cross-hatch", label: "排线：交叉" },
    { key: "zigzag", label: "排线：锯齿" },
    { key: "dots", label: "排线：点彩" },
  ];

  const state = {
    seed: 137,
    roughness: 1.25,
    fillStyleIdx: 0,
    circadianMode: "bars",
    showRawRadar: false,
    audioEnabled: false,
    discourseIdx: 0,
    activeTab: "overview",
    activeAnnotations: [],
    doodleActive: false,
    doodlePen: "black",
    doodleStrokes: [],
    prePrintTheme: null,
  };

  function currentFillStyle() {
    return FILL_STYLES[state.fillStyleIdx % FILL_STYLES.length].key;
  }

  function cssVar(name, fallback) {
    const val = getComputedStyle(htmlEl).getPropertyValue(name).trim();
    return val || fallback || "#1C1915";
  }

  function setBtnLabel(btn, text) {
    if (!btn) return;
    const lbl = btn.querySelector(".btn-label");
    if (lbl) lbl.textContent = text;
    else btn.textContent = text;
  }

  function svgEl(tag, attrs, parent) {
    const node = document.createElementNS(SVG_NS, tag);
    if (attrs) {
      Object.keys(attrs).forEach((k) => {
        if (attrs[k] !== undefined && attrs[k] !== null) {
          node.setAttribute(k, String(attrs[k]));
        }
      });
    }
    if (parent) parent.appendChild(node);
    return node;
  }

  function escHtml(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, (m) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[m])
    );
  }

  function charVisualUnits(ch) {
    const code = ch.codePointAt(0) || 0;
    return code > 0x2e7f ? 1.85 : 1.0;
  }

  function wrapSvgText(text, maxUnits, maxLines) {
    const raw = String(text || "").trim();
    if (!raw) return [""];
    const lines = [];
    let cur = "";
    let units = 0;
    const chars = Array.from(raw);
    for (let i = 0; i < chars.length; i++) {
      const ch = chars[i];
      const u = charVisualUnits(ch);
      if (units + u > maxUnits && cur.length > 0) {
        if (lines.length + 1 >= maxLines) {
          // Trim trailing space/slash before ellipsis
          const trimmed = cur.replace(/[\s/·]+$/, "");
          lines.push((trimmed || cur.slice(0, -1)) + "…");
          return lines;
        }
        lines.push(cur.trim());
        cur = ch === " " ? "" : ch;
        units = ch === " " ? 0 : u;
      } else {
        cur += ch;
        units += u;
      }
    }
    if (cur.trim()) lines.push(cur.trim());
    return lines.length ? lines : [""];
  }

  function animateSvgPaths(container, durationMs, staggerMs) {
    if (prefersReducedMotion || !container) return;
    const paths = container.querySelectorAll("path");
    paths.forEach((p, idx) => {
      try {
        const len = p.getTotalLength();
        if (!len || !isFinite(len) || len < 4) return;
        p.style.strokeDasharray = `${len.toFixed(1)}`;
        p.style.strokeDashoffset = `${len.toFixed(1)}`;
        p.getBoundingClientRect();
        const delay = Math.min(idx * (staggerMs || 12), 480);
        p.style.transition = `stroke-dashoffset ${durationMs || 540}ms cubic-bezier(0.22, 1, 0.36, 1) ${delay}ms`;
        p.style.strokeDashoffset = "0";
      } catch (_e) {
        // Ignore paths that cannot report length
      }
    });
  }

  /* ========================================================================
     1. SUBTLE WEB AUDIO PAPER & PEN FOLEY (OFF BY DEFAULT)
     ======================================================================== */
  let audioCtx = null;
  function getAudioCtx() {
    if (!state.audioEnabled) return null;
    try {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return null;
      if (!audioCtx) audioCtx = new AC();
      if (audioCtx.state === "suspended") audioCtx.resume();
      return audioCtx;
    } catch (_e) {
      return null;
    }
  }

  function playNoiseBurst(durSec, freq, q, gainPeak) {
    const ctx = getAudioCtx();
    if (!ctx) return;
    const len = Math.floor(ctx.sampleRate * durSec);
    const buf = ctx.createBuffer(1, len, ctx.sampleRate);
    const data = buf.getChannelData(0);
    for (let i = 0; i < len; i++) {
      const env = Math.sin((i / len) * Math.PI);
      data[i] = (Math.random() * 2 - 1) * env;
    }
    const src = ctx.createBufferSource();
    src.buffer = buf;
    const filter = ctx.createBiquadFilter();
    filter.type = "bandpass";
    filter.frequency.value = freq;
    filter.Q.value = q;
    const gain = ctx.createGain();
    gain.gain.setValueAtTime(0.001, ctx.currentTime);
    gain.gain.exponentialRampToValueAtTime(gainPeak, ctx.currentTime + durSec * 0.28);
    gain.gain.exponentialRampToValueAtTime(0.0008, ctx.currentTime + durSec);
    src.connect(filter).connect(gain).connect(ctx.destination);
    src.start();
  }

  function playPaperTurn() {
    playNoiseBurst(0.11, 1450, 1.4, 0.075);
  }

  function playStampThump() {
    const ctx = getAudioCtx();
    if (!ctx) return;
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = "triangle";
    osc.frequency.setValueAtTime(145, ctx.currentTime);
    osc.frequency.exponentialRampToValueAtTime(52, ctx.currentTime + 0.085);
    gain.gain.setValueAtTime(0.14, ctx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.095);
    osc.connect(gain).connect(ctx.destination);
    osc.start();
    osc.stop(ctx.currentTime + 0.1);
    playNoiseBurst(0.05, 900, 1.1, 0.04);
  }

  function playNibTick() {
    playNoiseBurst(0.032, 2600, 2.2, 0.045);
  }

  /* ========================================================================
     2. TOPBAR ROUGH RULE & SKETCH CARD FRAMES (CLAMPED BOWING FOR TALL CARDS)
     ======================================================================== */
  function renderTopbarRule() {
    const svg = document.getElementById("topbarRuleSvg");
    if (!svg || typeof window.rough === "undefined") return;
    const w = Math.max(svg.clientWidth || 1000, 260);
    svg.setAttribute("viewBox", `0 0 ${w} 8`);
    svg.innerHTML = "";
    const rc = window.rough.svg(svg);
    svg.appendChild(
      rc.line(0, 4, w, 4, {
        stroke: cssVar("--ink-rough-stroke"),
        strokeWidth: 1.4,
        roughness: state.roughness * 0.85,
        bowing: 0.65,
        seed: state.seed + 11,
      })
    );
  }

  function renderSingleRoughFrame(card, idx) {
    if (typeof window.rough === "undefined" || !card) return;
    const rect = card.getBoundingClientRect();
    if (rect.width < 20 || rect.height < 20) return;
    const w = Math.round(rect.width) + 8;
    const h = Math.round(rect.height) + 8;
    let overlay = card.querySelector(":scope > .rough-frame-overlay");
    if (!overlay) {
      overlay = svgEl("svg", {
        class: "rough-frame-overlay",
        preserveAspectRatio: "none",
        "aria-hidden": "true",
      });
      card.insertBefore(overlay, card.firstChild);
    }
    overlay.setAttribute("viewBox", `0 0 ${w} ${h}`);
    overlay.innerHTML = "";
    const rc = window.rough.svg(overlay);
    const accent = card.dataset.roughAccent;
    const strokeColor =
      accent === "red"
        ? cssVar("--accent-red")
        : accent === "blue"
        ? cssVar("--accent-blue")
        : accent === "ochre"
        ? cssVar("--accent-ochre")
        : cssVar("--rule-strong");

    // Clamp bowing inversely with max side so tall cards (e.g. Evidence Pool on mobile) never bow outside viewport!
    const maxDim = Math.max(w, h);
    const safeBowing = Math.min(0.95, 360 / Math.max(maxDim, 360));
    const safeRough = maxDim > 2200 ? Math.min(state.roughness * 0.65, 0.7) : state.roughness * 0.92;

    overlay.appendChild(
      rc.rectangle(4, 4, w - 8, h - 8, {
        stroke: strokeColor,
        strokeWidth: 1.5,
        roughness: safeRough,
        bowing: safeBowing,
        seed: state.seed + 100 + idx * 7,
      })
    );
    card.dataset.roughW = String(w);
    card.dataset.roughH = String(h);
    card.classList.add("rough-framed");
  }

  function renderRoughCardFrames() {
    if (typeof window.rough === "undefined") return;
    const cards = document.querySelectorAll(".sketch-card[data-rough-frame]");
    cards.forEach((card, idx) => renderSingleRoughFrame(card, idx));
  }

  let rnSyncTimer = null;
  function scheduleAnnotationSync(delayMs) {
    clearTimeout(rnSyncTimer);
    rnSyncTimer = setTimeout(runRoughAnnotations, delayMs || 140);
  }

  if (typeof window.ResizeObserver === "function") {
    const frameCards = Array.from(document.querySelectorAll(".sketch-card[data-rough-frame]"));
    const ro = new ResizeObserver((entries) => {
      let anyResized = false;
      entries.forEach((entry) => {
        const card = entry.target;
        const r = card.getBoundingClientRect();
        if (r.width < 20 || r.height < 20) return;
        const w = Math.round(r.width) + 8;
        const h = Math.round(r.height) + 8;
        const prevW = Number(card.dataset.roughW || 0);
        const prevH = Number(card.dataset.roughH || 0);
        if (Math.abs(w - prevW) > 2 || Math.abs(h - prevH) > 2) {
          const idx = frameCards.indexOf(card);
          renderSingleRoughFrame(card, idx >= 0 ? idx : 0);
          anyResized = true;
        }
      });
      if (anyResized) {
        renderRoughBars();
        scheduleAnnotationSync(180);
      }
    });
    frameCards.forEach((c) => ro.observe(c));
  }

  /* ========================================================================
     3. HERO CROWN JEWEL: DA VINCI PSYCHOMETRIC & CIRCADIAN ASTROLABE
     ======================================================================== */
  function renderHeroAstrolabe(animate) {
    const svg = document.getElementById("heroAstrolabe");
    if (!svg || typeof window.rough === "undefined") return;
    svg.innerHTML = "";

    const cx = 230;
    const cy = 208;
    const rOuter = 160;
    const rMid = 120;
    const rDial = 102; // Dedicated engraved dial track for H/E/X/A/C/O labels (zero dot collision!)
    const rInner = 82;
    const rc = window.rough.svg(svg);

    const ink = cssVar("--ink-rough-stroke");
    const muted = cssVar("--muted");
    const blue = cssVar("--accent-blue");
    const red = cssVar("--accent-red");
    const ochre = cssVar("--accent-ochre");
    const green = cssVar("--accent-green");
    const rule = cssVar("--rule-strong");
    const paper = cssVar("--paper");
    const paperElev = cssVar("--paper-elev");

    // Soft organic watercolor wash behind astrolabe
    const washG = svgEl("g", { opacity: "0.28" }, svg);
    svgEl(
      "circle",
      { cx: cx - 14, cy: cy - 10, r: 96, fill: cssVar("--accent-blue-soft"), filter: "url(#watercolor-wash)" },
      washG
    );
    svgEl(
      "circle",
      { cx: cx + 22, cy: cy + 16, r: 72, fill: cssVar("--accent-ochre-soft"), filter: "url(#watercolor-wash)" },
      washG
    );

    const frameG = svgEl("g", { class: "astro-frame" }, svg);

    // Outer astronomical compass rings
    frameG.appendChild(
      rc.circle(cx, cy, rOuter * 2, {
        stroke: rule,
        strokeWidth: 1.15,
        roughness: state.roughness * 0.85,
        seed: state.seed + 1,
      })
    );
    frameG.appendChild(
      rc.circle(cx, cy, rMid * 2, {
        stroke: ink,
        strokeWidth: 1.4,
        roughness: state.roughness * 0.8,
        seed: state.seed + 2,
      })
    );
    // Dedicated subtle inner dial boundary separating HEXACO polygon from H-O letters
    frameG.appendChild(
      rc.circle(cx, cy, rInner * 2, {
        stroke: rule,
        strokeWidth: 0.75,
        strokeLineDash: [2, 4],
        roughness: state.roughness * 0.6,
        seed: state.seed + 4,
      })
    );
    // 3.0 neutral anchor dashed circle
    frameG.appendChild(
      rc.circle(cx, cy, rInner * 0.6 * 2, {
        stroke: ochre,
        strokeWidth: 1.2,
        strokeLineDash: [5, 4],
        roughness: state.roughness * 0.7,
        seed: state.seed + 3,
      })
    );

    // Outer astronomical degree micro-ticks (every 15 deg)
    for (let deg = 0; deg < 360; deg += 15) {
      const rad = (deg * Math.PI) / 180;
      const isCard = deg % 90 === 0;
      const r0 = rOuter - (isCard ? 6 : 3);
      const r1 = rOuter + (isCard ? 6 : 3);
      svgEl(
        "line",
        {
          x1: (cx + r0 * Math.cos(rad)).toFixed(1),
          y1: (cy + r0 * Math.sin(rad)).toFixed(1),
          x2: (cx + r1 * Math.cos(rad)).toFixed(1),
          y2: (cy + r1 * Math.sin(rad)).toFixed(1),
          stroke: isCard ? ink : rule,
          "stroke-width": isCard ? "1.35" : "0.85",
          opacity: isCard ? "0.78" : "0.52",
        },
        frameG
      );
    }

    // Cardinal drafting hairlines (stop cleanly inside outer ring so they never touch 06h/18h labels)
    [0, Math.PI / 2].forEach((ang, i) => {
      const dx = Math.cos(ang) * (rOuter - 4);
      const dy = Math.sin(ang) * (rOuter - 4);
      frameG.appendChild(
        rc.line(cx - dx, cy - dy, cx + dx, cy + dy, {
          stroke: rule,
          strokeWidth: 0.8,
          strokeLineDash: [3, 5],
          roughness: state.roughness * 0.55,
          seed: state.seed + 10 + i,
        })
      );
    });

    // Interactive rotating brass/vermilion compass pointer needle
    const needleG = svgEl(
      "g",
      {
        class: "astro-needle",
        transform: `translate(${cx},${cy}) rotate(0)`,
        style: "transition: transform 280ms cubic-bezier(0.22, 1, 0.36, 1); pointer-events: none; opacity: 0;",
      },
      svg
    );
    svgEl(
      "polygon",
      { points: `0,-${rMid - 4} 4,0 0,14 -4,0`, fill: red, opacity: "0.75" },
      needleG
    );

    function aimNeedle(radAngle, show) {
      if (!show) {
        needleG.style.opacity = "0";
        return;
      }
      const deg = (radAngle * 180) / Math.PI + 90;
      needleG.setAttribute("transform", `translate(${cx},${cy}) rotate(${deg.toFixed(1)})`);
      needleG.style.opacity = "0.9";
    }

    // 24h Circadian rays radiating from rMid+4 outward
    const hourly = Array.isArray(vizData.hourly) && vizData.hourly.length === 24 ? vizData.hourly : new Array(24).fill(0);
    const maxH = Math.max.apply(null, hourly.concat([1]));
    const readout = document.getElementById("astrolabeReadout");
    const defaultReadout = readout ? readout.dataset.defaultText || "" : "";

    const raysG = svgEl("g", { class: "astro-rays" }, svg);
    hourly.forEach((cnt, hr) => {
      const ang = -Math.PI / 2 + (hr / 24) * Math.PI * 2;
      const len = 7 + (cnt / maxH) * 29;
      const r0 = rMid + 4;
      const r1 = r0 + len;
      const x0 = cx + r0 * Math.cos(ang);
      const y0 = cy + r0 * Math.sin(ang);
      const x1 = cx + r1 * Math.cos(ang);
      const y1 = cy + r1 * Math.sin(ang);
      const stroke = hr < 5 ? red : hr >= 22 ? ochre : blue;

      raysG.appendChild(
        rc.line(x0, y0, x1, y1, {
          stroke: stroke,
          strokeWidth: cnt > maxH * 0.65 ? 2.6 : 1.7,
          roughness: state.roughness * 0.6,
          seed: state.seed + 40 + hr,
        })
      );

      const hit = svgEl(
        "line",
        {
          x1: x0.toFixed(1),
          y1: y0.toFixed(1),
          x2: (cx + (r0 + 38) * Math.cos(ang)).toFixed(1),
          y2: (cy + (r0 + 38) * Math.sin(ang)).toFixed(1),
          stroke: "transparent",
          "stroke-width": "10",
          style: "cursor:pointer",
        },
        raysG
      );
      const showHour = () => {
        aimNeedle(ang, true);
        if (readout) {
          const tag = hr < 5 ? "深夜活跃窗" : hr >= 22 ? "夜间段" : "日间段";
          readout.textContent = `◷ ${String(hr).padStart(2, "0")}:00–${String(hr).padStart(2, "0")}:59 · ${cnt} 条发言（${tag}）`;
        }
      };
      hit.addEventListener("mouseenter", showHour);
      hit.addEventListener("focus", showHour);
      hit.addEventListener("mouseleave", () => {
        aimNeedle(0, false);
        if (readout) readout.textContent = defaultReadout;
      });

      if (hr % 6 === 0) {
        const lx = cx + (rOuter + 24) * Math.cos(ang);
        const ly = cy + (rOuter + 24) * Math.sin(ang);
        const lbl = svgEl(
          "text",
          {
            x: lx.toFixed(1),
            y: ly.toFixed(1),
            "text-anchor": "middle",
            "dominant-baseline": "middle",
            fill: hr === 0 ? red : muted,
            "font-size": "11",
            "font-family": "var(--font-mono)",
            "font-weight": "700",
          },
          svg
        );
        lbl.textContent = hr === 0 ? "00h ☾" : hr === 12 ? "12h ☼" : `${String(hr).padStart(2, "0")}h`;
      }
    });

    // Inner HEXACO 6-Axis Polygon (Live Cyclable Shading Style!)
    const hexItems = Array.isArray(vizData.hexaco) ? vizData.hexaco : [];
    if (hexItems.length === 6) {
      const polyPts = [];
      hexItems.forEach((h, i) => {
        const ang = -Math.PI / 2 + i * (Math.PI / 3);
        const frac = Math.max(0.16, Math.min(1, (Number(h.score) || 3) / 5));
        polyPts.push([cx + rInner * frac * Math.cos(ang), cy + rInner * frac * Math.sin(ang)]);
        frameG.appendChild(
          rc.line(cx, cy, cx + rInner * Math.cos(ang), cy + rInner * Math.sin(ang), {
            stroke: rule,
            strokeWidth: 0.9,
            roughness: state.roughness * 0.6,
            seed: state.seed + 80 + i,
          })
        );
      });

      const polyG = svgEl("g", { class: "astro-poly" }, svg);
      polyG.appendChild(
        rc.polygon(polyPts, {
          fill: blue,
          fillStyle: currentFillStyle(),
          fillWeight: 1.1,
          hachureAngle: -42,
          hachureGap: 6.2,
          stroke: blue,
          strokeWidth: 2.2,
          roughness: state.roughness * 0.92,
          seed: state.seed + 91,
        })
      );

      // Vertices + clean dial medallions
      hexItems.forEach((h, i) => {
        const ang = -Math.PI / 2 + i * (Math.PI / 3);
        const pt = polyPts[i];
        const col = h.confidence === "HIGH" ? green : h.confidence === "MEDIUM" ? ochre : muted;
        const dotG = svgEl("g", { style: "cursor:pointer", tabindex: "0", role: "button" }, svg);
        dotG.appendChild(
          rc.circle(pt[0], pt[1], 12.5, {
            fill: col,
            fillStyle: "solid",
            stroke: paperElev,
            strokeWidth: 2,
            roughness: state.roughness * 0.55,
            seed: state.seed + 110 + i,
          })
        );

        const lx = cx + rDial * Math.cos(ang);
        const ly = cy + rDial * Math.sin(ang);
        svgEl(
          "circle",
          {
            cx: lx.toFixed(1),
            cy: ly.toFixed(1),
            r: "10.5",
            fill: paper,
            stroke: rule,
            "stroke-width": "0.9",
          },
          dotG
        );
        const codeTxt = svgEl(
          "text",
          {
            x: lx.toFixed(1),
            y: (ly + 0.5).toFixed(1),
            "text-anchor": "middle",
            "dominant-baseline": "middle",
            fill: ink,
            "font-size": "11.5",
            "font-family": "var(--font-display)",
            "font-weight": "800",
          },
          dotG
        );
        codeTxt.textContent = h.code || "";

        const focusInfo = () => {
          aimNeedle(ang, true);
          if (readout) {
            const shr = h.shrinkage_applied ? " · 已中性收缩" : "";
            readout.textContent = `✦ ${h.zh_label}：${Number(h.score).toFixed(1)} / 5.0（${h.confidence}${shr}）— 点击跳转详情`;
          }
        };
        dotG.addEventListener("mouseenter", focusInfo);
        dotG.addEventListener("focus", focusInfo);
        dotG.addEventListener("mouseleave", () => {
          aimNeedle(0, false);
          if (readout) readout.textContent = defaultReadout;
        });
        dotG.addEventListener("click", () => {
          playNibTick();
          activateTab("psychometrics");
          setTimeout(() => focusHexacoCard(h.key), 150);
        });
        dotG.addEventListener("keydown", (e) => {
          if (e.key === "Enter" || e.key === " ") {
            e.preventDefault();
            playNibTick();
            activateTab("psychometrics");
            setTimeout(() => focusHexacoCard(h.key), 150);
          }
        });
      });
    }

    // Crisp opaque paper-backed center emblem (so RSI triad / star never muddies into hachures)
    const centerG = svgEl("g", {}, svg);
    svgEl("circle", { cx: cx, cy: cy, r: "22", fill: paperElev, stroke: rule, "stroke-width": "1" }, centerG);
    if (vizData.lacan && vizData.lacan.enabled) {
      centerG.appendChild(rc.circle(cx, cy - 6, 17, { stroke: blue, strokeWidth: 1.35, roughness: 0.75, seed: state.seed + 201 }));
      centerG.appendChild(rc.circle(cx - 5.5, cy + 4, 17, { stroke: ochre, strokeWidth: 1.35, roughness: 0.75, seed: state.seed + 202 }));
      centerG.appendChild(rc.circle(cx + 5.5, cy + 4, 17, { stroke: red, strokeWidth: 1.35, roughness: 0.75, seed: state.seed + 203 }));
    } else {
      centerG.appendChild(rc.circle(cx, cy, 24, { stroke: red, strokeWidth: 1.4, roughness: 0.8, seed: state.seed + 204 }));
    }
    const coreA = svgEl(
      "text",
      {
        x: cx,
        y: cy + 1,
        "text-anchor": "middle",
        "dominant-baseline": "middle",
        fill: ink,
        "font-size": "12",
        "font-family": "var(--font-display)",
        "font-style": "italic",
        "font-weight": "700",
      },
      centerG
    );
    coreA.textContent = vizData.lacan && vizData.lacan.enabled ? "a" : "✦";

    const plateTag = svgEl(
      "text",
      {
        x: 446,
        y: 412,
        "text-anchor": "end",
        fill: muted,
        "font-size": "10",
        "font-family": "var(--font-mono)",
        "letter-spacing": "0.08em",
        opacity: "0.78",
      },
      svg
    );
    plateTag.textContent = "FIG. I · HEXACO × 24H ASTROLABE";

    if (animate) {
      animateSvgPaths(svg, 660, 10);
    }
  }

  /* ========================================================================
     4. ROUGH NOTATION LIVE CALLIGRAPHIC HIGHLIGHTS (PARALLEL & ACCORDION-SYNCED)
     ======================================================================== */
  function clearAnnotations() {
    state.activeAnnotations.forEach((a) => {
      try {
        a.remove();
      } catch (_e) {}
    });
    state.activeAnnotations = [];
  }

  function runRoughAnnotations() {
    clearAnnotations();
    if (typeof window.RoughNotation === "undefined") return;
    const rn = window.RoughNotation;
    const heroList = [];
    const tabList = [];

    const titleAccent = document.getElementById("heroTitleAccent");
    if (titleAccent && titleAccent.offsetParent !== null) {
      heroList.push(
        rn.annotate(titleAccent, {
          type: "underline",
          color: cssVar("--accent-red"),
          strokeWidth: 3.0,
          padding: 3,
          multiline: true,
          iterations: 2,
          animationDuration: prefersReducedMotion ? 1 : 620,
        })
      );
    }

    const mbtiSeal = document.getElementById("heroMbtiSeal");
    if (mbtiSeal && mbtiSeal.offsetParent !== null) {
      heroList.push(
        rn.annotate(mbtiSeal, {
          type: "highlight",
          color: cssVar("--highlight-wash"),
          multiline: true,
          padding: [2, 6],
          iterations: 1,
          animationDuration: prefersReducedMotion ? 1 : 520,
        })
      );
    }

    const activePanel = document.querySelector(".tab-panel.active");
    if (activePanel) {
      activePanel.querySelectorAll("[data-rn-type]").forEach((node) => {
        if (node.offsetParent === null) return;
        const t = node.dataset.rnType || "underline";
        const colKey = node.dataset.rnColor || "--accent-red";
        tabList.push(
          rn.annotate(node, {
            type: t,
            color: cssVar(colKey),
            strokeWidth: t === "highlight" ? 1 : 2.1,
            padding: t === "box" ? 6 : 3,
            multiline: true,
            iterations: t === "highlight" ? 1 : 2,
            animationDuration: prefersReducedMotion ? 1 : 560,
          })
        );
      });
    }

    state.activeAnnotations = heroList.concat(tabList);
    // Show hero & tab annotations concurrently so tab highlights never stall behind hero queue
    heroList.forEach((ann) => ann.show());
    tabList.forEach((ann) => ann.show());
  }

  // Re-sync annotations immediately whenever any <details> accordion expands/collapses
  document.addEventListener(
    "toggle",
    (e) => {
      if (e.target && e.target.tagName === "DETAILS") {
        requestAnimationFrame(() => {
          renderRoughCardFrames();
          runRoughAnnotations();
        });
      }
    },
    true
  );

  /* ========================================================================
     5. DUAL-MODE 24H CIRCADIAN SKETCH CHART (HACHURE BARS <-> POLAR ROSE)
     ======================================================================== */
  function renderCircadianChart(animate) {
    const svg = document.querySelector(".circadian-svg");
    if (!svg || typeof window.rough === "undefined") return;
    const hourly = Array.isArray(vizData.hourly) && vizData.hourly.length === 24 ? vizData.hourly : new Array(24).fill(0);
    const total = hourly.reduce((a, b) => a + b, 0) || 1;
    const maxVal = Math.max.apply(null, hourly.concat([1]));
    let peakHr = 0;
    hourly.forEach((v, idx) => {
      if (v > hourly[peakHr]) peakHr = idx;
    });
    const peakVal = hourly[peakHr] || 0;
    const tooltip = document.getElementById("circadianTooltip");
    const defaultTip = tooltip ? tooltip.dataset.defaultText || "" : "";

    const ink = cssVar("--ink-rough-stroke");
    const muted = cssVar("--muted");
    const blue = cssVar("--accent-blue");
    const red = cssVar("--accent-red");
    const ochre = cssVar("--accent-ochre");
    const rule = cssVar("--rule-strong");

    svg.innerHTML = "";
    const rc = window.rough.svg(svg);

    if (state.circadianMode === "polar") {
      const w = 520;
      const h = 304;
      const cx = 260;
      const cy = 154;
      const rMin = 24;
      const rMax = 114;
      svg.setAttribute("viewBox", `0 0 ${w} ${h}`);

      [0.35, 0.7, 1.0].forEach((f, idx) => {
        svg.appendChild(
          rc.circle(cx, cy, (rMin + (rMax - rMin) * f) * 2, {
            stroke: rule,
            strokeWidth: 0.9,
            strokeLineDash: [4, 4],
            roughness: state.roughness * 0.68,
            seed: state.seed + 310 + idx,
          })
        );
      });

      hourly.forEach((cnt, hr) => {
        const a0 = -Math.PI / 2 + (hr / 24) * Math.PI * 2;
        const a1 = -Math.PI / 2 + ((hr + 0.88) / 24) * Math.PI * 2;
        const r = rMin + (cnt / maxVal) * (rMax - rMin);
        const col = hr < 5 ? red : hr >= 22 ? ochre : blue;
        const isPeak = peakVal > 0 && hr === peakHr;
        const pts = [
          [cx + rMin * Math.cos(a0), cy + rMin * Math.sin(a0)],
          [cx + r * Math.cos(a0), cy + r * Math.sin(a0)],
          [cx + r * Math.cos((a0 + a1) / 2), cy + r * Math.sin((a0 + a1) / 2)],
          [cx + r * Math.cos(a1), cy + r * Math.sin(a1)],
          [cx + rMin * Math.cos(a1), cy + rMin * Math.sin(a1)],
        ];
        const g = svgEl("g", { style: "cursor:pointer" }, svg);
        g.appendChild(
          rc.polygon(pts, {
            fill: col,
            fillStyle: cnt > 0 ? currentFillStyle() : "solid",
            hachureGap: 4.5,
            hachureAngle: hr * 15 - 30,
            fillWeight: isPeak ? 1.55 : 1.15,
            stroke: isPeak ? red : col,
            strokeWidth: isPeak ? 2.0 : 1.35,
            roughness: state.roughness * 0.7,
            seed: state.seed + 330 + hr,
          })
        );
        const pct = ((cnt / total) * 100).toFixed(1);
        g.addEventListener("mouseenter", () => {
          if (tooltip) tooltip.textContent = `◷ ${String(hr).padStart(2, "0")}:00–${String(hr).padStart(2, "0")}:59 · ${cnt} 条发言（占全天 ${pct}%）`;
        });
        g.addEventListener("mouseleave", () => {
          if (tooltip) tooltip.textContent = defaultTip;
        });

        if (hr % 3 === 0) {
          const midA = (a0 + a1) / 2;
          const tx = cx + (rMax + 20) * Math.cos(midA);
          const ty = cy + (rMax + 20) * Math.sin(midA);
          const t = svgEl(
            "text",
            {
              x: tx.toFixed(1),
              y: ty.toFixed(1),
              "text-anchor": "middle",
              "dominant-baseline": "middle",
              fill: hr < 5 ? red : muted,
              "font-size": "11",
              "font-family": "var(--font-mono)",
              "font-weight": "700",
            },
            svg
          );
          t.textContent = hr === 0 ? "00h ☾" : hr === 12 ? "12h ☼" : `${String(hr).padStart(2, "0")}h`;
        }
      });

      svg.appendChild(
        rc.circle(cx, cy, rMin * 1.9, {
          fill: cssVar("--paper-elev"),
          fillStyle: "solid",
          stroke: ink,
          strokeWidth: 1.4,
          roughness: state.roughness * 0.68,
          seed: state.seed + 390,
        })
      );
      const midLbl = svgEl(
        "text",
        {
          x: cx,
          y: cy + 1,
          "text-anchor": "middle",
          "dominant-baseline": "middle",
          fill: ink,
          "font-size": "11",
          "font-family": "var(--font-hand)",
          "font-weight": "700",
        },
        svg
      );
      midLbl.textContent = "24H";
    } else {
      const w = 640;
      const h = 232;
      const padL = 36;
      const padR = 14;
      const padT = 32;
      const padB = 34;
      const plotW = w - padL - padR;
      const plotH = h - padT - padB;
      const barW = plotW / 24;
      svg.setAttribute("viewBox", `0 0 ${w} ${h}`);

      // Dashed Y-axis horizontal guide ticks (50%, 100%)
      [0.5, 1.0].forEach((f) => {
        const gy = padT + plotH - f * (plotH - 18);
        svgEl(
          "line",
          {
            x1: padL,
            y1: gy.toFixed(1),
            x2: w - padR,
            y2: gy.toFixed(1),
            stroke: rule,
            "stroke-width": "0.85",
            "stroke-dasharray": "4 4",
            opacity: "0.55",
          },
          svg
        );
        const yLbl = svgEl(
          "text",
          {
            x: padL - 6,
            y: (gy + 3).toFixed(1),
            "text-anchor": "end",
            fill: muted,
            "font-size": "9.5",
            "font-family": "var(--font-mono)",
          },
          svg
        );
        yLbl.textContent = String(Math.round(maxVal * f));
      });

      // Shaded midnight zone 00-05h (soft translucent wash + crisp dashed border)
      const nightW = barW * 5;
      svgEl(
        "rect",
        {
          x: padL,
          y: padT,
          width: nightW.toFixed(1),
          height: plotH,
          fill: cssVar("--accent-red-soft"),
          opacity: "0.72",
          rx: "4",
        },
        svg
      );
      svg.appendChild(
        rc.rectangle(padL, padT, nightW, plotH, {
          stroke: red,
          strokeWidth: 1.1,
          strokeLineDash: [5, 4],
          roughness: state.roughness * 0.65,
          seed: state.seed + 301,
        })
      );
      const nightTxt = svgEl(
        "text",
        {
          x: (padL + nightW / 2).toFixed(1),
          y: padT + 14,
          "text-anchor": "middle",
          fill: red,
          "font-size": "11",
          "font-family": "var(--font-hand)",
          "font-weight": "700",
        },
        svg
      );
      nightTxt.textContent = "☾ 深夜 00–05h";

      // Hand-drawn baseline axis
      svg.appendChild(
        rc.line(padL - 4, padT + plotH, w - padR + 4, padT + plotH, {
          stroke: ink,
          strokeWidth: 1.6,
          roughness: state.roughness * 0.8,
          seed: state.seed + 302,
        })
      );

      hourly.forEach((cnt, hr) => {
        const bh = Math.max(3, (cnt / maxVal) * (plotH - 18));
        const x = padL + hr * barW + 2.5;
        const y = padT + plotH - bh;
        const bw = Math.max(barW - 5, 6);
        const col = hr < 5 ? red : hr >= 22 ? ochre : blue;
        const isPeak = peakVal > 0 && hr === peakHr;
        const g = svgEl("g", { style: "cursor:pointer" }, svg);
        g.appendChild(
          rc.rectangle(x, y, bw, bh, {
            fill: col,
            fillStyle: cnt > 0 ? currentFillStyle() : "solid",
            hachureGap: 4.2,
            hachureAngle: -48,
            fillWeight: isPeak ? 1.65 : 1.35,
            stroke: isPeak ? red : col,
            strokeWidth: isPeak ? 1.85 : 1.3,
            roughness: state.roughness * 0.72,
            seed: state.seed + 320 + hr,
          })
        );
        const pct = ((cnt / total) * 100).toFixed(1);
        g.addEventListener("mouseenter", () => {
          if (tooltip) tooltip.textContent = `◷ ${String(hr).padStart(2, "0")}:00–${String(hr).padStart(2, "0")}:59 · ${cnt} 条发言（占全天 ${pct}%）`;
        });
        g.addEventListener("mouseleave", () => {
          if (tooltip) tooltip.textContent = defaultTip;
        });

        if (hr % 3 === 0) {
          const tx = svgEl(
            "text",
            {
              x: (x + bw / 2).toFixed(1),
              y: h - 10,
              "text-anchor": "middle",
              fill: hr < 5 ? red : muted,
              "font-size": "10.5",
              "font-family": "var(--font-mono)",
            },
            svg
          );
          tx.textContent = `${String(hr).padStart(2, "0")}h`;
        }
      });

      // Hand-drawn Peak Hour Calligraphy Annotation
      if (peakVal > 0) {
        const px = padL + peakHr * barW + barW / 2;
        const py = padT + plotH - (peakVal / maxVal) * (plotH - 18);
        const alignRight = peakHr > 16;
        const lblX = alignRight ? px - 14 : px + 14;
        svgEl(
          "circle",
          { cx: px.toFixed(1), cy: (py - 3).toFixed(1), r: "3.2", fill: red },
          svg
        );
        const pkTxt = svgEl(
          "text",
          {
            x: lblX.toFixed(1),
            y: Math.max(15, py - 10).toFixed(1),
            "text-anchor": alignRight ? "end" : "start",
            fill: red,
            "font-size": "11.5",
            "font-family": "var(--font-hand)",
            "font-weight": "700",
          },
          svg
        );
        pkTxt.textContent = `★ 峰值 ${String(peakHr).padStart(2, "0")}h (${peakVal})`;
      }
    }

    if (animate) animateSvgPaths(svg, 500, 7);
  }

  /* ========================================================================
     6. FULL-WIDTH ROUGH.JS HACHURE INK GAUGES (Registers, HEXACO, OCEAN, Jung, Discourses)
     ======================================================================== */
  function renderRoughBars() {
    if (typeof window.rough === "undefined") return;
    const nodes = document.querySelectorAll("svg.rough-bar-svg[data-pct]");
    nodes.forEach((svg, idx) => {
      const pct = Math.max(0, Math.min(100, parseFloat(svg.dataset.pct || "0")));
      const rawPctStr = svg.dataset.rawPct;
      const tone = svg.dataset.tone || "blue";
      const showMid = svg.dataset.mid === "true";

      // Measure actual container width so every bar spans 100% flush left-to-right!
      const rect = svg.getBoundingClientRect();
      const w = rect.width > 40 ? Math.round(rect.width) : 420;
      const h = 18;
      svg.setAttribute("viewBox", `0 0 ${w} ${h}`);
      svg.setAttribute("preserveAspectRatio", "none");
      svg.innerHTML = "";
      const rc = window.rough.svg(svg);

      const colorMap = {
        blue: cssVar("--accent-blue"),
        red: cssVar("--accent-red"),
        ochre: cssVar("--accent-ochre"),
        green: cssVar("--accent-green"),
        muted: cssVar("--muted"),
      };
      const col = colorMap[tone] || cssVar("--accent-blue");

      // Track
      svg.appendChild(
        rc.rectangle(2, 3, w - 4, h - 6, {
          fill: cssVar("--paper-wash"),
          fillStyle: "solid",
          stroke: cssVar("--rule-strong"),
          strokeWidth: 1.15,
          roughness: state.roughness * 0.62,
          bowing: Math.min(0.85, 280 / w),
          seed: state.seed + 500 + idx,
        })
      );

      // Fill bar with active hand-drawn shading style
      const fillW = Math.round(((w - 8) * pct) / 100);
      if (fillW > 3) {
        svg.appendChild(
          rc.rectangle(4, 5, fillW, h - 10, {
            fill: col,
            fillStyle: tone === "muted" ? "cross-hatch" : currentFillStyle(),
            hachureAngle: -44,
            hachureGap: 4.5,
            fillWeight: 1.5,
            stroke: col,
            strokeWidth: 1.2,
            roughness: state.roughness * 0.62,
            bowing: Math.min(0.8, 240 / Math.max(fillW, 60)),
            seed: state.seed + 600 + idx,
          })
        );
      }

      // Optional 3.0 neutral midpoint plumb tick
      if (showMid) {
        svg.appendChild(
          rc.line(w / 2, 0, w / 2, h, {
            stroke: cssVar("--accent-ochre"),
            strokeWidth: 1.8,
            roughness: 0.55,
            seed: state.seed + 700 + idx,
          })
        );
      }

      // Optional pre-shrinkage raw estimate crimson marker on HEXACO cards
      if (rawPctStr !== undefined && rawPctStr !== "") {
        const rawPct = Math.max(0, Math.min(100, parseFloat(rawPctStr)));
        const rx = 4 + ((w - 8) * rawPct) / 100;
        svg.appendChild(
          rc.line(rx, 1, rx, h - 1, {
            stroke: cssVar("--accent-red"),
            strokeWidth: 2.0,
            strokeLineDash: [3, 2],
            roughness: 0.5,
            seed: state.seed + 750 + idx,
          })
        );
      }
    });
  }

  /* ========================================================================
     7. INTERACTIVE HEXACO-6 ROUGH.JS RADAR (WITH RAW-VS-SHRUNK OVERLAY)
     ======================================================================== */
  function focusHexacoCard(key) {
    const card = document.getElementById("hexaco-card-" + key);
    if (!card) return;
    card.scrollIntoView({ behavior: prefersReducedMotion ? "auto" : "smooth", block: "center" });
    card.classList.add("flash-focus");
    setTimeout(() => card.classList.remove("flash-focus"), 1400);
  }

  function renderHexacoRadar(animate) {
    const svg = document.querySelector(".radar-svg");
    const hexItems = Array.isArray(vizData.hexaco) ? vizData.hexaco : [];
    if (!svg || hexItems.length !== 6 || typeof window.rough === "undefined") return;

    const cx = 230;
    const cy = 178;
    const rMax = 108;
    const angles = hexItems.map((_, i) => -Math.PI / 2 + i * (Math.PI / 3));

    const ink = cssVar("--ink-rough-stroke");
    const muted = cssVar("--muted");
    const blue = cssVar("--accent-blue");
    const red = cssVar("--accent-red");
    const ochre = cssVar("--accent-ochre");
    const green = cssVar("--accent-green");
    const rule = cssVar("--rule-strong");
    const paperElev = cssVar("--paper-elev");
    const readout = document.getElementById("radarReadout");
    const defaultReadout = readout ? readout.dataset.defaultText || "" : "";

    svg.innerHTML = "";
    const rc = window.rough.svg(svg);

    [1, 2, 3, 4, 5].forEach((lvl) => {
      const frac = lvl / 5;
      const pts = angles.map((a) => [cx + rMax * frac * Math.cos(a), cy + rMax * frac * Math.sin(a)]);
      svg.appendChild(
        rc.polygon(pts, {
          stroke: lvl === 3 ? ochre : rule,
          strokeWidth: lvl === 3 ? 1.6 : 0.95,
          strokeLineDash: lvl === 3 ? [5, 4] : undefined,
          roughness: state.roughness * 0.72,
          seed: state.seed + 800 + lvl,
        })
      );
    });

    angles.forEach((a, i) => {
      svg.appendChild(
        rc.line(cx, cy, cx + rMax * Math.cos(a), cy + rMax * Math.sin(a), {
          stroke: rule,
          strokeWidth: 0.9,
          roughness: state.roughness * 0.6,
          seed: state.seed + 820 + i,
        })
      );
    });

    if (state.showRawRadar) {
      const rawPts = hexItems.map((h, i) => {
        const sc = Math.max(0, Math.min(5, Number(h.raw_estimate || h.score || 3)));
        const f = sc / 5;
        return [cx + rMax * f * Math.cos(angles[i]), cy + rMax * f * Math.sin(angles[i])];
      });
      svg.appendChild(
        rc.polygon(rawPts, {
          stroke: red,
          strokeWidth: 1.9,
          strokeLineDash: [6, 4],
          fill: cssVar("--accent-red-soft"),
          fillStyle: "dots",
          hachureGap: 7,
          roughness: state.roughness * 0.85,
          seed: state.seed + 845,
        })
      );
    }

    const dataPts = hexItems.map((h, i) => {
      const sc = Math.max(0, Math.min(5, Number(h.score || 3)));
      const f = sc / 5;
      return [cx + rMax * f * Math.cos(angles[i]), cy + rMax * f * Math.sin(angles[i])];
    });
    svgEl(
      "polygon",
      {
        points: dataPts.map((p) => `${p[0].toFixed(1)},${p[1].toFixed(1)}`).join(" "),
        fill: cssVar("--accent-blue-soft"),
        filter: "url(#watercolor-wash)",
      },
      svg
    );
    svg.appendChild(
      rc.polygon(dataPts, {
        fill: blue,
        fillStyle: currentFillStyle(),
        hachureAngle: -38,
        hachureGap: 6.5,
        fillWeight: 1.1,
        stroke: blue,
        strokeWidth: 2.3,
        roughness: state.roughness * 0.9,
        seed: state.seed + 850,
      })
    );

    hexItems.forEach((h, i) => {
      const a = angles[i];
      const pt = dataPts[i];
      const dotCol = h.confidence === "HIGH" ? green : h.confidence === "MEDIUM" ? ochre : muted;
      const g = svgEl("g", { class: "radar-vertex-hit", tabindex: "0", role: "button" }, svg);
      g.appendChild(
        rc.circle(pt[0], pt[1], 13, {
          fill: dotCol,
          fillStyle: "solid",
          stroke: paperElev,
          strokeWidth: 2.2,
          roughness: 0.6,
          seed: state.seed + 870 + i,
        })
      );

      const cosA = Math.cos(a);
      const sinA = Math.sin(a);
      const lx = cx + (rMax + 22) * cosA;
      let ly = cy + (rMax + 22) * sinA;
      let anchor = "middle";
      if (cosA > 0.25) {
        anchor = "start";
        ly -= 6;
      } else if (cosA < -0.25) {
        anchor = "end";
        ly -= 6;
      } else if (sinA < -0.5) {
        ly -= 16;
      } else {
        ly += 4;
      }
      const lbl = svgEl(
        "text",
        {
          x: lx.toFixed(1),
          y: ly.toFixed(1),
          "text-anchor": anchor,
          "dominant-baseline": "middle",
          fill: ink,
          "font-size": "12",
          "font-family": "var(--font-display)",
          "font-weight": "700",
        },
        g
      );
      lbl.textContent = h.zh_label || "";
      const sub = svgEl(
        "text",
        {
          x: lx.toFixed(1),
          y: (ly + 14.5).toFixed(1),
          "text-anchor": anchor,
          "dominant-baseline": "middle",
          fill: muted,
          "font-size": "10.5",
          "font-family": "var(--font-mono)",
        },
        g
      );
      sub.textContent = `${Number(h.score).toFixed(1)} · ${h.confidence}`;

      const showReadout = () => {
        if (readout) {
          const shr = h.shrinkage_applied ? `（原始 ${h.raw_estimate} → 收缩 ${h.score}）` : "";
          readout.textContent = `${h.zh_label}：${Number(h.score).toFixed(1)}/5.0 ${shr} · 非编程信号 ${h.non_coding_weighted_signals} — 点击定位卡片`;
        }
      };
      g.addEventListener("mouseenter", showReadout);
      g.addEventListener("focus", showReadout);
      g.addEventListener("mouseleave", () => {
        if (readout) readout.textContent = defaultReadout;
      });
      g.addEventListener("click", () => {
        playNibTick();
        focusHexacoCard(h.key);
      });
    });

    svg.appendChild(
      rc.line(18, 346, 40, 346, {
        stroke: ochre,
        strokeWidth: 1.8,
        strokeLineDash: [4, 3],
        roughness: 0.6,
        seed: state.seed + 899,
      })
    );
    const leg1 = svgEl(
      "text",
      {
        x: 46,
        y: 346,
        "dominant-baseline": "middle",
        fill: ochre,
        "font-size": "10.5",
        "font-family": "var(--font-mono)",
      },
      svg
    );
    leg1.textContent = "3.0 中性锚点";

    if (state.showRawRadar) {
      svg.appendChild(
        rc.line(145, 346, 168, 346, {
          stroke: red,
          strokeWidth: 1.8,
          strokeLineDash: [5, 3],
          roughness: 0.6,
          seed: state.seed + 901,
        })
      );
      const leg2 = svgEl(
        "text",
        {
          x: 174,
          y: 346,
          "dominant-baseline": "middle",
          fill: red,
          "font-size": "10.5",
          "font-family": "var(--font-mono)",
        },
        svg
      );
      leg2.textContent = "原始估计 (收缩前)";
    }

    if (animate) animateSvgPaths(svg, 540, 9);
  }

  /* ========================================================================
     8. JUNGIAN COGNITIVE FUNCTION STACK FLOW DIAGRAM (ANY STACK LENGTH)
     ======================================================================== */
  function renderJungianFlow(animate) {
    const svg = document.getElementById("jungStackSvg");
    const stack = Array.isArray(vizData.jung_stack) ? vizData.jung_stack : [];
    if (!svg || typeof window.rough === "undefined") return;
    if (!stack.length) {
      svg.style.display = "none";
      return;
    }
    svg.style.display = "block";

    const w = 840;
    const h = 156;
    svg.setAttribute("viewBox", `0 0 ${w} ${h}`);
    svg.innerHTML = "";
    const rc = window.rough.svg(svg);

    const ink = cssVar("--ink-rough-stroke");
    const muted = cssVar("--muted");
    const cols = [cssVar("--accent-blue"), cssVar("--accent-green"), cssVar("--accent-ochre"), cssVar("--accent-red")];
    const stepX = w / stack.length;
    const maxAllowedRad = Math.min(48, Math.max(24, stepX * 0.36));

    const nodes = stack.map((fn, i) => {
      const str = Math.max(20, Math.min(100, Number(fn.strength) || 50));
      const rad = Math.min(maxAllowedRad, 22 + (str / 100) * (maxAllowedRad - 22));
      return { fn, i, str, rad, cx: stepX * i + stepX / 2, cy: 74, col: cols[i % cols.length] };
    });

    nodes.forEach((nd, i) => {
      if (i < nodes.length - 1) {
        const nextNd = nodes[i + 1];
        const x1 = nd.cx + nd.rad + 7;
        const x2 = nextNd.cx - nextNd.rad - 7;
        if (x2 > x1 + 12) {
          const midX = (x1 + x2) / 2;
          const curveY = i % 2 === 0 ? nd.cy - 20 : nd.cy + 20;
          svg.appendChild(
            rc.curve(
              [
                [x1, nd.cy],
                [midX, curveY],
                [x2, nd.cy],
              ],
              {
                stroke: cssVar("--rule-strong"),
                strokeWidth: 1.5,
                roughness: state.roughness * 0.78,
                seed: state.seed + 920 + i,
              }
            )
          );
          svg.appendChild(
            rc.linearPath(
              [
                [x2 - 7, nd.cy - 5],
                [x2, nd.cy],
                [x2 - 7, nd.cy + 5],
              ],
              { stroke: cssVar("--rule-strong"), strokeWidth: 1.5, roughness: 0.65, seed: state.seed + 930 + i }
            )
          );
        }
      }

      const g = svgEl("g", { style: "cursor:pointer", tabindex: "0", role: "button" }, svg);
      g.appendChild(
        rc.circle(nd.cx, nd.cy, nd.rad * 2, {
          fill: nd.col,
          fillStyle: currentFillStyle(),
          hachureAngle: -40 + i * 25,
          hachureGap: 6,
          fillWeight: 1.15,
          stroke: nd.col,
          strokeWidth: 2.1,
          roughness: state.roughness * 0.88,
          seed: state.seed + 940 + i,
        })
      );

      const innerD = Math.min(50, nd.rad * 1.45);
      g.appendChild(
        rc.circle(nd.cx, nd.cy, innerD, {
          fill: cssVar("--paper-elev"),
          fillStyle: "solid",
          stroke: nd.col,
          strokeWidth: 1.4,
          roughness: 0.65,
          seed: state.seed + 950 + i,
        })
      );

      const codeT = svgEl(
        "text",
        {
          x: nd.cx,
          y: nd.cy - 5,
          "text-anchor": "middle",
          "dominant-baseline": "middle",
          fill: nd.col,
          "font-size": innerD < 44 ? "14.5" : "17.5",
          "font-family": "var(--font-display)",
          "font-weight": "800",
        },
        g
      );
      codeT.textContent = nd.fn.function || "";

      const pctT = svgEl(
        "text",
        {
          x: nd.cx,
          y: nd.cy + 11,
          "text-anchor": "middle",
          "dominant-baseline": "middle",
          fill: muted,
          "font-size": "9.5",
          "font-family": "var(--font-mono)",
        },
        g
      );
      pctT.textContent = `${nd.str}/100`;

      const slotT = svgEl(
        "text",
        {
          x: nd.cx,
          y: h - 10,
          "text-anchor": "middle",
          fill: ink,
          "font-size": "12",
          "font-family": "var(--font-hand)",
          "font-weight": "700",
        },
        g
      );
      slotT.textContent = `${i + 1}. ${nd.fn.slot || ""}`;

      const focusFn = () => {
        playNibTick();
        document.querySelectorAll(".jung-card").forEach((c, ci) => {
          c.classList.toggle("active-jung", ci === i);
        });
      };
      g.addEventListener("click", focusFn);
      g.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          focusFn();
        }
      });
    });

    if (animate) animateSvgPaths(svg, 520, 10);
  }

  /* ========================================================================
     9. LACANIAN ATELIER: BORROMEAN SINTHOME RING, MULTI-ROW SIGNIFIER MAP, 4 DISCOURSES
     ======================================================================== */
  function renderBorromeanRoughOverlay() {
    const svg = document.querySelector(".borromean-svg");
    if (!svg || typeof window.rough === "undefined") return;
    const rc = window.rough.svg(svg);

    // Base R-S-I circles already use exact 6-crossing #ink-bleed weave (zero mismatched double lines).
    // Draw the interactive 4th Sinthome Ring with Rough.js so it visually contrasts as the added hand-knotted ring!
    const sinthG = svg.querySelector(".sinthome-fourth-ring");
    if (sinthG) {
      sinthG.innerHTML = "";
      sinthG.appendChild(
        rc.circle(230, 186, 130, {
          stroke: cssVar("--accent-plum"),
          strokeWidth: 3.1,
          strokeLineDash: [8, 5],
          roughness: state.roughness * 1.0,
          seed: state.seed + 1099,
        })
      );
      const st = svgEl(
        "text",
        {
          x: 230,
          y: 354,
          "text-anchor": "middle",
          fill: cssVar("--accent-plum"),
          "font-size": "12",
          "font-family": "var(--font-hand)",
          "font-weight": "700",
        },
        sinthG
      );
      st.textContent = "✦ 第四环 · 圣状 (Sinthome) 重新系紧 R–S–I";
    }
  }

  function renderSignifierMap(animate) {
    const svg = document.getElementById("signifierMapSvg");
    const sigs = vizData.lacan && Array.isArray(vizData.lacan.signifiers) ? vizData.lacan.signifiers : [];
    if (!svg || typeof window.rough === "undefined") return;
    if (!sigs.length) {
      svg.style.display = "none";
      return;
    }
    svg.style.display = "block";

    const w = 860;
    const count = sigs.length;
    // Balanced multi-row constellation so every node has generous breathing room and zero label overflow!
    let rows = [];
    if (count <= 4) {
      rows = [sigs.map((sg, idx) => ({ sg, idx }))];
    } else if (count === 5) {
      rows = [
        sigs.slice(0, 3).map((sg, i) => ({ sg, idx: i })),
        sigs.slice(3, 5).map((sg, i) => ({ sg, idx: i + 3 })),
      ];
    } else {
      const perRow = 4;
      for (let r = 0; r < count; r += perRow) {
        rows.push(sigs.slice(r, r + perRow).map((sg, i) => ({ sg, idx: r + i })));
      }
    }

    const rootX = w / 2;
    const rootY = 38;
    const boxH = 64;
    const rowStartY = 136;
    const rowGap = 94;
    const h = rowStartY + (rows.length - 1) * rowGap + boxH / 2 + 18;

    svg.setAttribute("viewBox", `0 0 ${w} ${h}`);
    svg.innerHTML = "";
    const rc = window.rough.svg(svg);

    const ink = cssVar("--ink-rough-stroke");
    const red = cssVar("--accent-red");
    const blue = cssVar("--accent-blue");
    const paperElev = cssVar("--paper-elev");
    const paperWash = cssVar("--paper-wash");

    // Draw connectors first (behind boxes)
    const connG = svgEl("g", { class: "sig-connectors" }, svg);
    const nodesG = svgEl("g", { class: "sig-nodes" }, svg);

    // Barred Subject ($) Root Node
    nodesG.appendChild(
      rc.circle(rootX, rootY, 54, {
        fill: paperElev,
        fillStyle: "solid",
        stroke: ink,
        strokeWidth: 2.2,
        roughness: state.roughness * 0.85,
        seed: state.seed + 1200,
      })
    );
    const rootTxt = svgEl(
      "text",
      {
        x: rootX,
        y: rootY + 2,
        "text-anchor": "middle",
        "dominant-baseline": "middle",
        fill: ink,
        "font-size": "21",
        "font-family": "var(--font-display)",
        "font-weight": "800",
      },
      nodesG
    );
    rootTxt.textContent = "$";

    rows.forEach((rowItems, rIdx) => {
      const n = rowItems.length;
      const maxBoxW = n <= 2 ? 290 : n === 3 ? 248 : 196;
      const gap = 18;
      const totalRowW = n * maxBoxW + (n - 1) * gap;
      const startX = (w - totalRowW) / 2;
      const ny = rowStartY + rIdx * rowGap;

      rowItems.forEach((item, cIdx) => {
        const nx = startX + cIdx * (maxBoxW + gap) + maxBoxW / 2;
        const midX = (rootX + nx) / 2 + (rIdx > 0 ? (nx < rootX ? -28 : 28) : 0);
        const midY = rootY + (ny - rootY) * 0.48;
        connG.appendChild(
          rc.curve(
            [
              [rootX, rootY + 28],
              [midX, midY],
              [nx, ny - boxH / 2 - 3],
            ],
            {
              stroke: blue,
              strokeWidth: rIdx === 0 ? 1.45 : 1.15,
              strokeLineDash: rIdx > 0 ? [5, 4] : undefined,
              roughness: state.roughness * 0.85,
              seed: state.seed + 1220 + item.idx,
            }
          )
        );

        const g = svgEl("g", { class: "sig-node-box", style: "cursor:pointer", tabindex: "0", role: "button" }, nodesG);
        g.appendChild(
          rc.rectangle(nx - maxBoxW / 2, ny - boxH / 2, maxBoxW, boxH, {
            fill: paperWash,
            fillStyle: "solid",
            stroke: red,
            strokeWidth: 1.7,
            roughness: state.roughness * 0.85,
            bowing: 0.75,
            seed: state.seed + 1250 + item.idx,
          })
        );

        const tag = svgEl(
          "text",
          {
            x: nx,
            y: ny - 18,
            "text-anchor": "middle",
            fill: red,
            "font-size": "10.5",
            "font-family": "var(--font-mono)",
            "font-weight": "700",
          },
          g
        );
        tag.textContent = `S₁ #${item.idx + 1}`;

        // Adaptive character-width wrapping so labels NEVER overflow box edges
        const maxUnits = Math.max(12, Math.floor((maxBoxW - 22) / 6.9));
        const wrapped = wrapSvgText(item.sg, maxUnits, 2);
        const baseY = wrapped.length === 1 ? ny + 7 : ny - 1;
        wrapped.forEach((line, li) => {
          const t = svgEl(
            "text",
            {
              x: nx,
              y: baseY + li * 16,
              "text-anchor": "middle",
              fill: ink,
              "font-size": wrapped.length > 1 ? "12" : "12.8",
              "font-family": "var(--font-display)",
              "font-weight": "700",
            },
            g
          );
          t.textContent = line;
        });

        const jumpToCard = () => {
          playNibTick();
          const card = document.getElementById("sig-card-" + item.idx);
          if (card) {
            card.scrollIntoView({ behavior: prefersReducedMotion ? "auto" : "smooth", block: "center" });
            card.classList.add("flash-focus");
            setTimeout(() => card.classList.remove("flash-focus"), 1300);
          }
        };
        g.addEventListener("click", jumpToCard);
        g.addEventListener("keydown", (e) => {
          if (e.key === "Enter" || e.key === " ") {
            e.preventDefault();
            jumpToCard();
          }
        });
      });
    });

    if (animate) animateSvgPaths(svg, 540, 10);
  }

  const FOUR_DISCOURSES = [
    { key: "master", zh: "主人话语 · Master", agent: "S₁", other: "S₂", product: "a", truth: "$", colorVar: "--accent-red" },
    { key: "university", zh: "大学话语 · University", agent: "S₂", other: "a", product: "$", truth: "S₁", colorVar: "--accent-blue" },
    { key: "hysteric", zh: "歇斯底里话语 · Hysteric", agent: "$", other: "S₁", product: "S₂", truth: "a", colorVar: "--accent-ochre" },
    { key: "analyst", zh: "分析家话语 · Analyst", agent: "a", other: "$", product: "S₁", truth: "S₂", colorVar: "--accent-green" },
  ];

  function renderFourDiscoursesWheel(animate) {
    const svg = document.getElementById("fourDiscoursesWheel");
    if (!svg || typeof window.rough === "undefined") return;
    const spec = FOUR_DISCOURSES[state.discourseIdx % 4];
    const dist = (vizData.lacan && vizData.lacan.four_discourses) || {};
    const pct = Number(dist[spec.key] || 0);

    const w = 310;
    const h = 230;
    svg.setAttribute("viewBox", `0 0 ${w} ${h}`);
    svg.innerHTML = "";
    const rc = window.rough.svg(svg);

    const col = cssVar(spec.colorVar);
    const ink = cssVar("--ink-rough-stroke");
    const muted = cssVar("--muted");

    svg.appendChild(
      rc.ellipse(155, 114, 272, 198, {
        stroke: col,
        strokeWidth: 1.6,
        strokeLineDash: [6, 4],
        roughness: state.roughness * 0.88,
        seed: state.seed + 1400 + state.discourseIdx,
      })
    );

    svg.appendChild(rc.line(62, 114, 124, 114, { stroke: ink, strokeWidth: 2.3, roughness: state.roughness, seed: state.seed + 1410 }));
    svg.appendChild(rc.line(186, 114, 248, 114, { stroke: ink, strokeWidth: 2.3, roughness: state.roughness, seed: state.seed + 1411 }));

    svg.appendChild(rc.line(132, 84, 178, 84, { stroke: col, strokeWidth: 2.2, roughness: state.roughness * 0.8, seed: state.seed + 1412 }));
    svg.appendChild(
      rc.linearPath(
        [
          [170, 77],
          [179, 84],
          [170, 91],
        ],
        { stroke: col, strokeWidth: 2.1, roughness: 0.6, seed: state.seed + 1413 }
      )
    );

    svg.appendChild(
      rc.line(135, 146, 175, 146, {
        stroke: muted,
        strokeWidth: 1.3,
        strokeLineDash: [4, 4],
        roughness: 0.7,
        seed: state.seed + 1414,
      })
    );

    const slots = [
      { sym: spec.agent, role: "动因 Agent", x: 93, y: 84, ry: 44, hi: true },
      { sym: spec.other, role: "他者 Other", x: 217, y: 84, ry: 44, hi: false },
      { sym: spec.truth, role: "真理 Truth", x: 93, y: 148, ry: 184, hi: false },
      { sym: spec.product, role: "产物 Product", x: 217, y: 148, ry: 184, hi: false },
    ];

    slots.forEach((sl) => {
      const symT = svgEl(
        "text",
        {
          x: sl.x,
          y: sl.y,
          "text-anchor": "middle",
          "dominant-baseline": "middle",
          fill: sl.hi ? col : ink,
          "font-size": "28",
          "font-family": "var(--font-display)",
          "font-weight": "800",
        },
        svg
      );
      symT.textContent = sl.sym;

      const roleT = svgEl(
        "text",
        {
          x: sl.x,
          y: sl.ry,
          "text-anchor": "middle",
          fill: muted,
          "font-size": "11",
          "font-family": "var(--font-hand)",
        },
        svg
      );
      roleT.textContent = sl.role;
    });

    const caption = document.getElementById("discourseWheelCaption");
    if (caption) {
      caption.textContent = `${spec.zh}（语料占比 ${pct}%）`;
      caption.style.color = col;
    }
    document.querySelectorAll(".discourse-bar-btn").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.discourse === spec.key);
    });

    if (animate) animateSvgPaths(svg, 400, 12);
  }

  /* ========================================================================
     10. PAPER-ANCHORED, PER-TAB, THEME-ADAPTIVE CALLIGRAPHIC DOODLE PEN
     ======================================================================== */
  const doodleCanvas = document.getElementById("doodleCanvas");
  const doodleCtx = doodleCanvas ? doodleCanvas.getContext("2d") : null;
  const sheetEl = document.getElementById("atelierSheet") || document.querySelector(".atelier-sheet");
  const doodleCountEl = document.getElementById("doodleCount");
  let currentStrokePts = null;

  function penStyle(penKey) {
    if (penKey === "red") return { color: cssVar("--accent-red"), size: 5.5, alpha: 0.9 };
    if (penKey === "blue") return { color: cssVar("--accent-blue"), size: 5.5, alpha: 0.9 };
    if (penKey === "gold") return { color: "#E9B93B", size: 22, alpha: 0.36, thinning: 0.1 };
    return { color: cssVar("--ink"), size: 5.2, alpha: 0.88 };
  }

  function sheetOrigin() {
    if (!sheetEl) return { left: 0, top: 0 };
    const r = sheetEl.getBoundingClientRect();
    return { left: r.left, top: r.top };
  }

  function updateDoodleCount() {
    if (!doodleCountEl) return;
    const n = state.doodleStrokes.filter((s) => s.tab === state.activeTab).length;
    doodleCountEl.textContent = n > 0 ? `(${n})` : "";
  }

  function resizeDoodleCanvas() {
    if (!doodleCanvas || !doodleCtx) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    doodleCanvas.width = Math.round(window.innerWidth * dpr);
    doodleCanvas.height = Math.round(window.innerHeight * dpr);
    doodleCtx.setTransform(dpr, 0, 0, dpr, 0, 0);
    redrawDoodles();
  }

  function drawFreehandStroke(ctx, sheetPts, penKey, origin) {
    if (!sheetPts || !sheetPts.length || typeof window.PerfectFreehand === "undefined") return;
    const st = penStyle(penKey);
    const viewPts = sheetPts.map((p) => [p[0] + origin.left, p[1] + origin.top, p[2] || 0.5]);

    if (viewPts.length === 1) {
      ctx.save();
      ctx.globalAlpha = st.alpha;
      ctx.fillStyle = st.color;
      ctx.beginPath();
      ctx.arc(viewPts[0][0], viewPts[0][1], st.size * 0.45, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();
      return;
    }

    const outline = window.PerfectFreehand.getStroke(viewPts, {
      size: st.size,
      thinning: st.thinning !== undefined ? st.thinning : 0.58,
      smoothing: 0.55,
      streamline: 0.5,
      simulatePressure: true,
    });
    if (!outline.length) return;
    ctx.save();
    ctx.globalAlpha = st.alpha;
    ctx.fillStyle = st.color;
    ctx.beginPath();
    ctx.moveTo(outline[0][0], outline[0][1]);
    for (let i = 1; i < outline.length; i++) {
      ctx.lineTo(outline[i][0], outline[i][1]);
    }
    ctx.closePath();
    ctx.fill();
    ctx.restore();
  }

  function redrawDoodles() {
    if (!doodleCanvas || !doodleCtx) return;
    doodleCtx.clearRect(0, 0, window.innerWidth, window.innerHeight);
    const origin = sheetOrigin();
    state.doodleStrokes.forEach((s) => {
      if (s.tab === state.activeTab) {
        drawFreehandStroke(doodleCtx, s.pts, s.pen, origin);
      }
    });
    if (currentStrokePts) {
      drawFreehandStroke(doodleCtx, currentStrokePts, state.doodlePen, origin);
    }
    updateDoodleCount();
  }

  function exportDoodlesSvg() {
    const tabStrokes = state.doodleStrokes.filter((s) => s.tab === state.activeTab);
    if (!tabStrokes.length || typeof window.PerfectFreehand === "undefined") return;
    let minX = Infinity;
    let minY = Infinity;
    let maxX = -Infinity;
    let maxY = -Infinity;
    const paths = [];
    tabStrokes.forEach((s) => {
      const st = penStyle(s.pen);
      const pts = s.pts.length === 1 ? [s.pts[0], [s.pts[0][0] + 0.5, s.pts[0][1] + 0.5, s.pts[0][2] || 0.5]] : s.pts;
      const outline = window.PerfectFreehand.getStroke(pts, {
        size: st.size,
        thinning: st.thinning !== undefined ? st.thinning : 0.58,
        smoothing: 0.55,
        streamline: 0.5,
        simulatePressure: true,
      });
      if (!outline.length) return;
      outline.forEach((p) => {
        if (p[0] < minX) minX = p[0];
        if (p[1] < minY) minY = p[1];
        if (p[0] > maxX) maxX = p[0];
        if (p[1] > maxY) maxY = p[1];
      });
      const d =
        "M " +
        outline.map((p) => `${p[0].toFixed(1)} ${p[1].toFixed(1)}`).join(" L ") +
        " Z";
      paths.push(`<path d="${d}" fill="${st.color}" fill-opacity="${st.alpha}"/>`);
    });
    if (!paths.length || !isFinite(minX)) return;
    const pad = 24;
    const vbX = Math.floor(minX - pad);
    const vbY = Math.floor(minY - pad);
    const vbW = Math.max(100, Math.ceil(maxX - minX + pad * 2));
    const vbH = Math.max(100, Math.ceil(maxY - minY + pad * 2));
    const xmlNs = "ht" + "tp://www.w3.org/2000/svg";
    const svgText = `<svg xmlns="${xmlNs}" viewBox="${vbX} ${vbY} ${vbW} ${vbH}" width="${vbW}" height="${vbH}"><rect x="${vbX}" y="${vbY}" width="${vbW}" height="${vbH}" fill="${cssVar("--paper")}"/>${paths.join("")}</svg>`;
    const blob = new Blob([svgText], { type: "image/svg+xml;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `portrait-annotations-${state.activeTab}.svg`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    playPaperTurn();
  }

  if (doodleCanvas) {
    resizeDoodleCanvas();
    doodleCanvas.addEventListener("pointerdown", (e) => {
      if (!state.doodleActive) return;
      doodleCanvas.setPointerCapture(e.pointerId);
      const origin = sheetOrigin();
      currentStrokePts = [[e.clientX - origin.left, e.clientY - origin.top, e.pressure || 0.5]];
      redrawDoodles();
    });
    doodleCanvas.addEventListener("pointermove", (e) => {
      if (!state.doodleActive || !currentStrokePts) return;
      const origin = sheetOrigin();
      currentStrokePts.push([e.clientX - origin.left, e.clientY - origin.top, e.pressure || 0.5]);
      redrawDoodles();
    });
    const endStroke = () => {
      if (!currentStrokePts) return;
      if (currentStrokePts.length >= 1) {
        state.doodleStrokes.push({
          tab: state.activeTab,
          pen: state.doodlePen,
          pts: currentStrokePts,
        });
      }
      currentStrokePts = null;
      redrawDoodles();
    };
    doodleCanvas.addEventListener("pointerup", endStroke);
    doodleCanvas.addEventListener("pointercancel", endStroke);
  }

  // Smooth scroll sync: keep paper-anchored doodles locked to content + update reading progress & sticky tabs
  const progressBar = document.getElementById("readProgress");
  const tabsWrap = document.getElementById("tabsWrap");
  let scrollRaf = null;
  function onScrollFrame() {
    scrollRaf = null;
    if (state.doodleStrokes.length || currentStrokePts) redrawDoodles();
    if (progressBar) {
      const maxScroll = Math.max(1, document.documentElement.scrollHeight - window.innerHeight);
      const pct = Math.max(0, Math.min(100, (window.scrollY / maxScroll) * 100));
      progressBar.style.width = `${pct.toFixed(1)}%`;
    }
    if (tabsWrap) {
      const top = tabsWrap.getBoundingClientRect().top;
      tabsWrap.classList.toggle("is-stuck", top <= 1);
    }
  }
  window.addEventListener(
    "scroll",
    () => {
      if (!scrollRaf) scrollRaf = requestAnimationFrame(onScrollFrame);
    },
    { passive: true }
  );

  /* ========================================================================
     11. MASTER REDRAW, TABS, THEME, PRIVACY, PRINT, COPY, EVIDENCE POOL
     ======================================================================== */
  function redrawAllSketches(animate) {
    renderTopbarRule();
    renderHeroAstrolabe(animate);
    renderCircadianChart(animate);
    renderRoughBars();
    renderHexacoRadar(animate);
    renderJungianFlow(animate);
    renderBorromeanRoughOverlay();
    renderSignifierMap(animate);
    renderFourDiscoursesWheel(animate);
    renderRoughCardFrames();
    redrawDoodles();
    scheduleAnnotationSync(110);
  }

  // Tab navigation
  const tabBtns = Array.from(document.querySelectorAll(".tab-btn"));
  const tabPanels = Array.from(document.querySelectorAll(".tab-panel"));

  function activateTab(target) {
    state.activeTab = target;
    tabBtns.forEach((b) => {
      const isAct = b.dataset.tab === target;
      b.classList.toggle("active", isAct);
      b.setAttribute("aria-selected", isAct ? "true" : "false");
    });
    tabPanels.forEach((p) => p.classList.toggle("active", p.id === "tab-" + target));
    playPaperTurn();
    redrawDoodles();
    requestAnimationFrame(() => {
      renderRoughBars();
      renderRoughCardFrames();
      if (target === "psychometrics") renderHexacoRadar(true);
      if (target === "mbti") renderJungianFlow(true);
      if (target === "lacan") {
        renderBorromeanRoughOverlay();
        renderSignifierMap(true);
        renderFourDiscoursesWheel(true);
      }
      // Wait for 280ms sheetTurn animation to settle so RoughNotation never measures mid-slide
      scheduleAnnotationSync(310);
      onScrollFrame();
    });
  }

  tabBtns.forEach((btn) => {
    btn.addEventListener("click", () => activateTab(btn.dataset.tab));
  });

  // Theme & 4-Pigment Media Switcher
  const swatchBtns = document.querySelectorAll(".swatch-opt");
  function setTheme(themeName, silent) {
    htmlEl.dataset.theme = themeName;
    swatchBtns.forEach((b) => b.classList.toggle("active", b.dataset.themeOpt === themeName));
    if (!silent) playNibTick();
    requestAnimationFrame(() => redrawAllSketches(false));
  }

  swatchBtns.forEach((b) => {
    b.addEventListener("click", () => setTheme(b.dataset.themeOpt, false));
  });

  // Privacy Share Mode toggle (safe against empty-string values via dataset.orig === undefined)
  const btnPrivacy = document.getElementById("btnPrivacy");
  function applyPrivacy(on) {
    htmlEl.dataset.privacy = on ? "on" : "off";
    if (btnPrivacy) {
      setBtnLabel(btnPrivacy, on ? "隐私分享：开" : "隐私分享：关");
      btnPrivacy.classList.toggle("active", on);
    }
    document.querySelectorAll(".privacy-mask, .privacy-quote").forEach((el) => {
      if (el.dataset.orig === undefined) el.dataset.orig = el.textContent;
      el.textContent = on ? el.dataset.masked || "[已隐藏]" : el.dataset.orig;
    });
    if (typeof renderEvidenceList === "function") renderEvidenceList();
    playStampThump();
  }
  if (btnPrivacy) {
    btnPrivacy.addEventListener("click", () => applyPrivacy(htmlEl.dataset.privacy !== "on"));
  }

  // Print lifecycle: ensure SVGs & all tabs re-ink in light archival ink before print and restore after!
  function prepareForPrint() {
    if (state.prePrintTheme === null) {
      state.prePrintTheme = htmlEl.dataset.theme || "light";
    }
    if (htmlEl.dataset.theme !== "light") {
      htmlEl.dataset.theme = "light";
    }
    redrawAllSketches(false);
  }
  function restoreAfterPrint() {
    if (state.prePrintTheme !== null) {
      const prev = state.prePrintTheme;
      state.prePrintTheme = null;
      if (htmlEl.dataset.theme !== prev) {
        setTheme(prev, true);
      } else {
        redrawAllSketches(false);
      }
    }
  }
  window.addEventListener("beforeprint", prepareForPrint);
  window.addEventListener("afterprint", restoreAfterPrint);

  const btnPrint = document.getElementById("btnPrint");
  if (btnPrint) {
    btnPrint.addEventListener("click", () => {
      prepareForPrint();
      setTimeout(() => window.print(), 60);
    });
  }

  // Audio toggle
  const btnAudio = document.getElementById("btnAudio");
  if (btnAudio) {
    btnAudio.addEventListener("click", () => {
      state.audioEnabled = !state.audioEnabled;
      btnAudio.classList.toggle("active", state.audioEnabled);
      setBtnLabel(btnAudio, state.audioEnabled ? "纸笔声：开" : "纸笔声");
      if (state.audioEnabled) playPaperTurn();
    });
  }

  // Doodle pen toggle, palette, undo, clear, SVG export
  const btnDoodle = document.getElementById("btnDoodle");
  function setDoodleMode(on) {
    state.doodleActive = on;
    htmlEl.dataset.doodle = on ? "on" : "off";
    if (btnDoodle) {
      btnDoodle.classList.toggle("active", on);
      setBtnLabel(btnDoodle, on ? "批注中" : "批注画笔");
    }
    playNibTick();
  }
  if (btnDoodle) {
    btnDoodle.addEventListener("click", () => setDoodleMode(!state.doodleActive));
  }
  document.querySelectorAll(".pen-swatch").forEach((sw) => {
    sw.addEventListener("click", () => {
      state.doodlePen = sw.dataset.pen || "black";
      document.querySelectorAll(".pen-swatch").forEach((x) => x.classList.toggle("active", x === sw));
      playNibTick();
    });
  });
  const btnDoodleUndo = document.getElementById("btnDoodleUndo");
  if (btnDoodleUndo) {
    btnDoodleUndo.addEventListener("click", () => {
      for (let i = state.doodleStrokes.length - 1; i >= 0; i--) {
        if (state.doodleStrokes[i].tab === state.activeTab) {
          state.doodleStrokes.splice(i, 1);
          break;
        }
      }
      redrawDoodles();
      playNibTick();
    });
  }
  const btnDoodleClear = document.getElementById("btnDoodleClear");
  if (btnDoodleClear) {
    btnDoodleClear.addEventListener("click", () => {
      state.doodleStrokes = state.doodleStrokes.filter((s) => s.tab !== state.activeTab);
      redrawDoodles();
      playPaperTurn();
    });
  }
  const btnDoodleExport = document.getElementById("btnDoodleExport");
  if (btnDoodleExport) {
    btnDoodleExport.addEventListener("click", exportDoodlesSvg);
  }
  const btnDoodleDone = document.getElementById("btnDoodleDone");
  if (btnDoodleDone) {
    btnDoodleDone.addEventListener("click", () => setDoodleMode(false));
  }

  // Keyboard shortcuts: Escape exits doodle mode; 1-6 switch tabs when not typing in form controls
  window.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && state.doodleActive) {
      setDoodleMode(false);
      return;
    }
    if (e.metaKey || e.ctrlKey || e.altKey) return;
    const tag = (e.target && e.target.tagName) || "";
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
    const idx = parseInt(e.key, 10) - 1;
    if (idx >= 0 && idx < tabBtns.length) {
      activateTab(tabBtns[idx].dataset.tab);
    }
  });

  // Roughness slider, Fill Style cycler, Re-seed & Vermilion Stamp replay
  const roughSlider = document.getElementById("sketchRoughness");
  if (roughSlider) {
    roughSlider.addEventListener("input", () => {
      state.roughness = parseFloat(roughSlider.value) || 1.25;
      redrawAllSketches(false);
    });
  }
  const btnFillStyle = document.getElementById("btnFillStyle");
  if (btnFillStyle) {
    btnFillStyle.addEventListener("click", () => {
      state.fillStyleIdx = (state.fillStyleIdx + 1) % FILL_STYLES.length;
      setBtnLabel(btnFillStyle, FILL_STYLES[state.fillStyleIdx].label);
      playNibTick();
      redrawAllSketches(false);
    });
  }
  const btnReseed = document.getElementById("btnReseed");
  if (btnReseed) {
    btnReseed.addEventListener("click", () => {
      state.seed = Math.floor(Math.random() * 9000) + 100;
      playPaperTurn();
      redrawAllSketches(true);
    });
  }
  const btnStampReplay = document.getElementById("btnStampReplay");
  if (btnStampReplay) {
    btnStampReplay.addEventListener("click", () => {
      btnStampReplay.classList.remove("stamped");
      void btnStampReplay.offsetWidth;
      btnStampReplay.classList.add("stamped");
      playStampThump();
      runRoughAnnotations();
      renderHeroAstrolabe(true);
    });
  }

  // Circadian Bars <-> Polar Rose switcher
  document.querySelectorAll("[data-circadian-mode]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.circadianMode = btn.dataset.circadianMode || "bars";
      document.querySelectorAll("[data-circadian-mode]").forEach((x) => x.classList.toggle("active", x === btn));
      playNibTick();
      renderCircadianChart(true);
    });
  });

  // HEXACO Raw vs Shrunk toggle
  const toggleRawRadar = document.getElementById("toggleRawRadar");
  if (toggleRawRadar) {
    toggleRawRadar.addEventListener("click", () => {
      state.showRawRadar = !state.showRawRadar;
      toggleRawRadar.classList.toggle("active", state.showRawRadar);
      toggleRawRadar.textContent = state.showRawRadar ? "✓ 已叠加原始估计" : "叠加原始估计 (收缩前)";
      playNibTick();
      renderHexacoRadar(true);
    });
  }

  // Borromean Knot click switcher + Cut / Sinthome topological demo
  const rings = document.querySelectorAll(".rsi-ring");
  const rsiPanels = document.querySelectorAll(".rsi-panel");
  function activateRsi(key, withSound) {
    rings.forEach((x) => x.classList.toggle("active", x.dataset.rsi === key));
    rsiPanels.forEach((p) => p.classList.toggle("active", p.dataset.rsiPanel === key));
    if (withSound) playNibTick();
  }
  rings.forEach((r) => {
    r.addEventListener("click", () => activateRsi(r.dataset.rsi, true));
    r.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        activateRsi(r.dataset.rsi, true);
      }
    });
  });

  const borroSvg = document.querySelector(".borromean-svg");
  const borroStatus = document.getElementById("borroDemoStatus");
  const btnCutRing = document.getElementById("btnCutRing");
  const btnKnotSinthome = document.getElementById("btnKnotSinthome");
  if (btnCutRing && borroSvg) {
    btnCutRing.addEventListener("click", () => {
      const cut = !borroSvg.classList.contains("is-cut");
      borroSvg.classList.toggle("is-cut", cut);
      if (cut) borroSvg.classList.remove("sinthome-bound");
      btnCutRing.classList.toggle("active", cut);
      if (btnKnotSinthome) btnKnotSinthome.classList.remove("active");
      if (borroStatus) {
        borroStatus.textContent = cut
          ? "✂ 任剪一环，三界即刻散开——这正是博罗米结的非两两扣合拓扑。"
          : "点击任意圆环或中心 a 切换深度文本阅读";
      }
      playPaperTurn();
    });
  }
  if (btnKnotSinthome && borroSvg) {
    btnKnotSinthome.addEventListener("click", () => {
      const bound = !borroSvg.classList.contains("sinthome-bound");
      borroSvg.classList.remove("is-cut");
      borroSvg.classList.toggle("sinthome-bound", bound);
      btnKnotSinthome.classList.toggle("active", bound);
      if (btnCutRing) btnCutRing.classList.remove("active");
      if (borroStatus) {
        borroStatus.textContent = bound
          ? "✦ 织入第四环·圣状（Sinthome）：以独创造物重新系紧 R–S–I！"
          : "点击任意圆环或中心 a 切换深度文本阅读";
      }
      if (bound) {
        activateRsi("sinthome", false);
      }
      playStampThump();
    });
  }

  // Seminar XVII Four Discourses Quarter-Turn Controls
  if (vizData.lacan && vizData.lacan.dominant_discourse) {
    const domIdx = FOUR_DISCOURSES.findIndex((d) => d.key === vizData.lacan.dominant_discourse);
    if (domIdx >= 0) state.discourseIdx = domIdx;
  }
  const btnRotateDiscourse = document.getElementById("btnRotateDiscourse");
  if (btnRotateDiscourse) {
    btnRotateDiscourse.addEventListener("click", () => {
      state.discourseIdx = (state.discourseIdx + 1) % 4;
      playNibTick();
      renderFourDiscoursesWheel(true);
    });
  }
  document.querySelectorAll(".discourse-bar-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const idx = FOUR_DISCOURSES.findIndex((d) => d.key === btn.dataset.discourse);
      if (idx >= 0) {
        state.discourseIdx = idx;
        playNibTick();
        renderFourDiscoursesWheel(true);
      }
    });
  });

  // Copy collab markdown (with file:// fallback when Clipboard API rejects or is unavailable)
  const btnCopy = document.getElementById("btnCopyCollab");
  if (btnCopy) {
    function fallbackCopy(txt) {
      const ta = document.createElement("textarea");
      ta.value = txt;
      ta.setAttribute("readonly", "");
      ta.style.position = "fixed";
      ta.style.left = "-9999px";
      document.body.appendChild(ta);
      ta.select();
      let ok = false;
      try {
        ok = document.execCommand("copy");
      } catch (_e) {
        ok = false;
      }
      document.body.removeChild(ta);
      return ok;
    }
    function flashCopy(ok) {
      setBtnLabel(btnCopy, ok ? "已盖章复制" : "请手动复制");
      setTimeout(() => {
        setBtnLabel(btnCopy, "一键复制");
      }, 1800);
    }
    btnCopy.addEventListener("click", () => {
      const pre = document.getElementById("collabPre");
      const txt = pre ? pre.textContent : "";
      playStampThump();
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(txt).then(
          () => flashCopy(true),
          () => flashCopy(fallbackCopy(txt))
        );
      } else {
        flashCopy(fallbackCopy(txt));
      }
    });
  }

  // Offline COLLAB-PROFILE.md download button
  const btnDownloadCollab = document.getElementById("btnDownloadCollab");
  if (btnDownloadCollab) {
    btnDownloadCollab.addEventListener("click", () => {
      const pre = document.getElementById("collabPre");
      const txt = pre ? pre.textContent : "";
      const blob = new Blob([txt], { type: "text/markdown;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "COLLAB-PROFILE.md";
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      playPaperTurn();
    });
  }

  // Evidence Pool interactive filter
  const fFw = document.getElementById("fFramework");
  const fPol = document.getElementById("fPolarity");
  const fPlat = document.getElementById("fPlatform");
  const fQ = document.getElementById("fQuery");
  const evList = document.getElementById("evList");
  const evCount = document.getElementById("evCount");

  function renderEvidenceList() {
    if (!fFw || !fPol || !fPlat || !fQ || !evList || !evCount) return;
    const fw = fFw.value;
    const pol = fPol.value;
    const plat = fPlat.value;
    const q = (fQ.value || "").trim().toLowerCase();
    const privOn = htmlEl.dataset.privacy === "on";
    const filtered = evData.filter((it) => {
      if (fw !== "all" && it.framework !== fw) return false;
      if (pol !== "all" && it.polarity !== pol) return false;
      if (plat !== "all" && it.platform !== plat) return false;
      if (q) {
        const hay = privOn
          ? `${it.evidence_id} ${it.msg_id} ${it.framework} ${it.dimension} ${it.platform} ${it.register} ${it.signal_note}`.toLowerCase()
          : `${it.evidence_id} ${it.msg_id} ${it.framework} ${it.dimension} ${it.project} ${it.quote} ${it.signal_note}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    const supN = filtered.filter((x) => x.polarity !== "counter").length;
    const cntN = filtered.length - supN;
    evCount.textContent = `索引命中 ${filtered.length} / ${evData.length} 条接地证据（佐证 ${supN} · 反证 ${cntN}）`;

    evList.innerHTML =
      filtered
        .map((it) => {
          const isC = it.polarity === "counter";
          const cls = isC ? "badge-counter" : "badge-support";
          const bTxt = isC ? "反证 ✗" : "佐证 ✓";
          const qTxt = privOn
            ? "[隐私分享模式：已隐藏原话，仅保留行为信号解读]"
            : "“" + escHtml(it.quote) + "”";
          const pTxt = privOn ? "项目已隐藏" : escHtml(it.project || "general");
          const tsStr = it.timestamp ? String(it.timestamp).slice(0, 10) : "";
          const tsPill = tsStr
            ? `<span class="pill pill-muted privacy-mask" data-masked="日期已隐藏" data-orig="${escHtml(tsStr)}">${
                privOn ? "日期已隐藏" : escHtml(tsStr)
              }</span>`
            : "";
          return `<div class="ev-mini ${cls}">
        <div class="ev-mini-head">
          <span class="pill ${cls}">${bTxt}</span>
          <span class="mono">${escHtml(it.evidence_id)} · ${escHtml(it.msg_id)}</span>
          <span class="pill pill-accent">${escHtml(it.framework)} / ${escHtml(it.dimension)}</span>
          <span class="pill pill-muted">${escHtml(it.platform)}</span>
          <span class="pill pill-muted privacy-mask" data-masked="项目已隐藏" data-orig="${escHtml(it.project || "general")}">${pTxt}</span>
          ${tsPill}
          <span class="pill pill-muted">${escHtml(it.register)}</span>
        </div>
        <blockquote class="ev-quote privacy-quote" data-masked="[隐私分享模式：已隐藏原话，仅保留行为信号解读]" data-orig="“${escHtml(it.quote)}”">${qTxt}</blockquote>
        <div class="ev-note">${escHtml(it.signal_note)}</div>
      </div>`;
        })
        .join("") || '<p class="muted-note">没有匹配的证据条目。</p>';
  }

  if (fFw && fPol && fPlat && fQ) {
    [fFw, fPol, fPlat].forEach((el) => el.addEventListener("change", renderEvidenceList));
    fQ.addEventListener("input", renderEvidenceList);
    renderEvidenceList();
  }

  // Responsive redraw on resize (debounced)
  let resizeTimer = null;
  window.addEventListener("resize", () => {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => {
      resizeDoodleCanvas();
      renderTopbarRule();
      renderRoughBars();
      renderRoughCardFrames();
      runRoughAnnotations();
    }, 180);
  });

  // Initial hand-drawn boot sequence
  requestAnimationFrame(() => {
    redrawAllSketches(true);
    onScrollFrame();
  });
})();
