/**
 * Bespoke HiDPI inline SVG charts with pointer + keyboard tooltips,
 * localized captions, smooth spline curves, and zero double-border nesting.
 */
import { esc, ltr, t } from "./i18n.js?v=3.2";

let tooltipEl = null;

function ensureTooltip() {
	if (!tooltipEl) {
		tooltipEl = document.createElement("div");
		tooltipEl.className = "chart-tooltip";
		tooltipEl.setAttribute("role", "status");
		document.body.appendChild(tooltipEl);
	}
	return tooltipEl;
}

function positionTooltip(tip, x, y) {
	const clampedX = Math.max(12, Math.min(window.innerWidth - 200, x + 12));
	const clampedY = Math.max(12, y - 36);
	tip.style.left = `${clampedX}px`;
	tip.style.top = `${clampedY}px`;
}

export function bindChartTooltips(root = document) {
	const tip = ensureTooltip();
	root.querySelectorAll("[data-tip]").forEach((node) => {
		const showAt = (x, y) => {
			tip.textContent = node.getAttribute("data-tip") || "";
			tip.style.opacity = "1";
			positionTooltip(tip, x, y);
		};
		node.addEventListener("mouseenter", (e) => showAt(e.clientX, e.clientY));
		node.addEventListener("mousemove", (e) =>
			positionTooltip(tip, e.clientX, e.clientY),
		);
		node.addEventListener("mouseleave", () => {
			tip.style.opacity = "0";
		});
		node.addEventListener("focus", () => {
			const rect = node.getBoundingClientRect();
			showAt(rect.left + rect.width / 2, rect.top);
		});
		node.addEventListener("blur", () => {
			tip.style.opacity = "0";
		});
	});
}

/** Donut ring chart with localized center label & aligned side legend */
export function renderDonutChart(items, emptyText = "") {
	const total = (items || []).reduce(
		(acc, it) => acc + Number(it.value || 0),
		0,
	);
	if (!items || items.length === 0 || total === 0) {
		return `<div class="muted-small" style="padding:1.5rem 0;text-align:center;">${esc(emptyText || t("No data available", "لا توجد بيانات"))}</div>`;
	}
	const cx = 82;
	const cy = 82;
	const r = 58;
	const circumference = 2 * Math.PI * r;
	const gap = items.filter((i) => Number(i.value || 0) > 0).length > 1 ? 2.5 : 0;
	let offset = 0;

	const rings = items
		.map((it) => {
			const val = Number(it.value || 0);
			if (val <= 0) return "";
			const frac = val / total;
			const rawDash = frac * circumference;
			const dash = Math.max(1, rawDash - gap);
			const pct = ((val / total) * 100).toFixed(0);
			const circle = `<circle cx="${cx}" cy="${cy}" r="${r}" fill="none" stroke="${esc(it.color || "#0369a1")}" stroke-width="18" stroke-dasharray="${dash} ${circumference}" stroke-dashoffset="${-offset}" transform="rotate(-90 ${cx} ${cy})" role="img" tabindex="0" data-tip="${esc(it.label)}: ${val} (${pct}%)" aria-label="${esc(it.label)}: ${val} (${pct}%)" style="cursor:pointer;"/>`;
			offset += rawDash;
			return circle;
		})
		.join("");

	const legend = items
		.map((it) => {
			const val = Number(it.value || 0);
			const pct = ((val / total) * 100).toFixed(0);
			return `
        <div class="donut-legend-row">
          <span class="donut-swatch-label">
            <span class="donut-swatch" style="background:${esc(it.color || "#0369a1")};"></span>
            <span>${esc(it.label)}</span>
          </span>
          <strong class="ltr-num" dir="ltr">${val} <span style="color:var(--text-muted);font-weight:500;">(${pct}%)</span></strong>
        </div>
      `;
		})
		.join("");

	return `
    <div class="chart-frame donut-layout">
      <svg viewBox="0 0 164 164" width="156" height="156" role="img" aria-label="${t("Distribution chart", "مخطط التوزيع")}">
        <circle cx="${cx}" cy="${cy}" r="${r}" fill="none" stroke="#eef2f6" stroke-width="18"/>
        ${rings}
        <text x="${cx}" y="${cy - 1}" text-anchor="middle" fill="#0f172a" font-size="22" font-weight="700" font-family="var(--font-en)">${total}</text>
        <text x="${cx}" y="${cy + 16}" text-anchor="middle" fill="#64748b" font-size="11" font-weight="500">${esc(t("Total", "الإجمالي"))}</text>
      </svg>
      <div class="donut-legend">${legend}</div>
    </div>
  `;
}

/** Content-sized horizontal ranked bars (zero artificial empty height) */
export function renderHorizontalBars(items, color = "#0369a1", suffix = "") {
	if (!items || items.length === 0) {
		return `<div class="muted-small" style="padding:1rem 0;">—</div>`;
	}
	const maxVal = Math.max(
		1,
		...items.map((i) => Math.abs(Number(i.value || 0))),
	);
	const rows = items
		.map((it) => {
			const rawVal = Number(it.value || 0);
			const width = Math.max(4, Math.round((Math.abs(rawVal) / maxVal) * 100));
			const barColor = it.color || color;
			const formattedVal =
				rawVal > 0 && suffix === "%" && it.signed
					? `+${rawVal}${suffix}`
					: `${rawVal}${suffix}`;
			return `
        <div style="margin-bottom:0.75rem;" tabindex="0" data-tip="${esc(it.label)}: ${formattedVal}">
          <div style="display:flex;justify-content:space-between;align-items:baseline;gap:0.75rem;font-size:0.8125rem;margin-bottom:0.3125rem;">
            <span style="font-weight:600;color:var(--text-primary);">${esc(it.label)}</span>
            <span class="ltr-num" dir="ltr" style="font-weight:600;color:var(--text-secondary);">${esc(formattedVal)}</span>
          </div>
          <div style="height:0.5rem;border-radius:999rem;background:var(--bg-muted);overflow:hidden;">
            <div style="width:${width}%;height:100%;border-radius:999rem;background:${esc(barColor)};transition:width 260ms var(--ease-out);"></div>
          </div>
        </div>
      `;
		})
		.join("");
	return `<div class="chart-frame">${rows}</div>`;
}

/** Smooth cubic area trend chart for volume & lead-days sensitivity */
export function renderAreaLineChart(
	points,
	{
		labelKey = "label",
		valueKey = "value",
		color = "#0369a1",
		unit = "",
		maxY = null,
	} = {},
) {
	if (!points || points.length === 0) {
		return `<div class="muted-small" style="padding:1.5rem 0;text-align:center;">—</div>`;
	}
	const w = 520;
	const h = 200;
	const padL = 38;
	const padR = 16;
	const padT = 16;
	const padB = 30;
	const innerW = w - padL - padR;
	const innerH = h - padT - padB;
	const vals = points.map((p) => Number(p[valueKey] || 0));
	const yMax = maxY || Math.max(4, Math.ceil(Math.max(...vals) * 1.2));

	const coords = points.map((p, idx) => {
		const x =
			points.length === 1
				? padL + innerW / 2
				: padL + (idx / (points.length - 1)) * innerW;
		const y = padT + innerH - (Number(p[valueKey] || 0) / yMax) * innerH;
		return { x, y, raw: p };
	});

	let linePath = `M${coords[0].x.toFixed(1)},${coords[0].y.toFixed(1)}`;
	for (let i = 0; i < coords.length - 1; i++) {
		const p0 = coords[i];
		const p1 = coords[i + 1];
		const midX = ((p0.x + p1.x) / 2).toFixed(1);
		linePath += ` C${midX},${p0.y.toFixed(1)} ${midX},${p1.y.toFixed(1)} ${p1.x.toFixed(1)},${p1.y.toFixed(1)}`;
	}
	const areaPath = `${linePath} L${coords[coords.length - 1].x.toFixed(1)},${padT + innerH} L${coords[0].x.toFixed(1)},${padT + innerH} Z`;

	const gridLines = [0, 0.5, 1]
		.map((f) => {
			const y = padT + innerH * (1 - f);
			const val = Math.round(yMax * f);
			return `
        <line x1="${padL}" y1="${y}" x2="${w - padR}" y2="${y}" stroke="#e5e9f0" stroke-dasharray="${f === 0 ? "0" : "3 3"}"/>
        <text x="${padL - 8}" y="${y + 3.5}" text-anchor="end" font-size="10.5" fill="#64748b" font-family="var(--font-mono)">${val}${esc(unit)}</text>
      `;
		})
		.join("");

	const dotsAndLabels = coords
		.map((c, idx) => {
			const showLbl =
				points.length <= 8 ||
				idx % Math.ceil(points.length / 6) === 0 ||
				idx === points.length - 1;
			const rawLbl = String(c.raw[labelKey] ?? "");
			const lbl = rawLbl.length > 7 ? rawLbl.slice(-5) : rawLbl;
			return `
        <circle cx="${c.x.toFixed(1)}" cy="${c.y.toFixed(1)}" r="4" fill="#ffffff" stroke="${esc(color)}" stroke-width="2.2" tabindex="0" data-tip="${esc(rawLbl)}: ${c.raw[valueKey]}${esc(unit)}" style="cursor:pointer;"/>
        ${showLbl ? `<text x="${c.x.toFixed(1)}" y="${h - 8}" text-anchor="middle" font-size="10.5" fill="#64748b" font-family="var(--font-mono)">${esc(lbl)}</text>` : ""}
      `;
		})
		.join("");

	const gradId = `grad_${Math.random().toString(36).slice(2, 8)}`;

	return `
    <div class="chart-frame" dir="ltr">
      <svg viewBox="0 0 ${w} ${h}" width="100%" height="200" preserveAspectRatio="xMidYMid meet" role="img" aria-label="${t("Trend chart", "مخطط الاتجاه الزمني")}">
        <defs>
          <linearGradient id="${gradId}" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="${esc(color)}" stop-opacity="0.2"/>
            <stop offset="100%" stop-color="${esc(color)}" stop-opacity="0.0"/>
          </linearGradient>
        </defs>
        ${gridLines}
        <path d="${areaPath}" fill="url(#${gradId})"/>
        <path d="${linePath}" fill="none" stroke="${esc(color)}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>
        ${dotsAndLabels}
      </svg>
    </div>
  `;
}

/** Dual grouped bar chart with explicit color legend & Bidi-safe values */
export function renderGroupedWaitBars(
	items,
	delayLabel = "Doctor Delay",
	waitLabel = "Est. Wait",
) {
	if (!items || items.length === 0) {
		return `<div class="muted-small" style="padding:1rem 0;">—</div>`;
	}
	const maxV = Math.max(
		10,
		...items.map((d) =>
			Math.max(Number(d.delay || 0), Number(d.est_wait || 0)),
		),
	);
	const rows = items
		.map((d) => {
			const wDelay = Math.max(2, Math.round((Number(d.delay || 0) / maxV) * 100));
			const wWait = Math.max(
				2,
				Math.round((Number(d.est_wait || 0) / maxV) * 100),
			);
			return `
        <div style="margin-bottom:0.875rem;">
          <div style="display:flex;justify-content:space-between;align-items:baseline;gap:0.75rem;font-size:0.8125rem;margin-bottom:0.375rem;flex-wrap:wrap;">
            <strong style="font-weight:600;">${esc(d.doctor)}</strong>
            <span style="display:inline-flex;gap:0.875rem;color:var(--text-muted);font-size:0.78125rem;">
              <span>${esc(delayLabel)}: <strong style="color:var(--warning-text);">${ltr(`${d.delay}m`)}</strong></span>
              <span>${esc(waitLabel)}: <strong style="color:var(--brand-primary);">${ltr(`${d.est_wait}m`)}</strong></span>
            </span>
          </div>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:0.5rem;">
            <div style="height:0.4375rem;border-radius:999rem;background:var(--bg-muted);overflow:hidden;" tabindex="0" data-tip="${esc(d.doctor)} — ${esc(delayLabel)}: ${d.delay}m">
              <div style="width:${wDelay}%;height:100%;background:var(--warning);border-radius:999rem;"></div>
            </div>
            <div style="height:0.4375rem;border-radius:999rem;background:var(--bg-muted);overflow:hidden;" tabindex="0" data-tip="${esc(d.doctor)} — ${esc(waitLabel)}: ${d.est_wait}m">
              <div style="width:${wWait}%;height:100%;background:var(--brand-primary);border-radius:999rem;"></div>
            </div>
          </div>
        </div>
      `;
		})
		.join("");
	return `
    <div class="chart-frame">
      <div class="chart-legend-inline" style="margin-bottom:0.875rem;">
        <span class="chart-legend-item"><span class="donut-swatch" style="background:var(--warning);"></span>${esc(delayLabel)}</span>
        <span class="chart-legend-item"><span class="donut-swatch" style="background:var(--brand-primary);"></span>${esc(waitLabel)}</span>
      </div>
      ${rows}
    </div>
  `;
}
