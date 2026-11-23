/**
 * Core bilingual i18n, Bidi-safe formatters, precision SVG icon library,
 * unified page/table primitives, API client, accessible modal & toast helpers.
 */

export const state = {
	lang: document.body.dataset.initialLang || "ar",
	dir: (document.body.dataset.initialLang || "ar") === "ar" ? "rtl" : "ltr",
	user: null,
	allowed_routes: [],
	settings: {},
	demo_roles: [],
	public_doctors: [],
	model_meta: {},
	route: "dashboard",
	sidebarCollapsed: false,
	mobileMenuOpen: false,
};

export function t(en, ar) {
	return state.lang === "ar" ? ar : en;
}

const HTML_ENTITIES = {
	"&": "&amp;",
	"<": "&lt;",
	">": "&gt;",
	'"': "&quot;",
	"'": "&#39;",
};

export function esc(val) {
	if (val === null || val === undefined) return "";
	return String(val).replace(/[&<>"']/g, (ch) => HTML_ENTITIES[ch]);
}

/** Inline monospace LTR isolate (IDs, timestamps, phones, codes) */
export function ltr(val) {
	return `<span class="ltr-num" dir="ltr">${esc(val)}</span>`;
}

/** Inline proportional display numeral isolate (KPI values, percentages, AUC) */
export function numDisplay(val) {
	return `<span class="num-display" dir="ltr">${esc(val)}</span>`;
}

/** Bidi-safe LTR range (e.g. "09:00 – 17:00") so start/end never swap in RTL */
export function ltrRange(start, end) {
	return `<span class="ltr-num" dir="ltr">${esc(start)} – ${esc(end)}</span>`;
}

/** Bidi-safe LTR score fraction (e.g. "80/100") so numerator/denominator never swap in RTL */
export function ltrScore(score, max = 100) {
	return `<span class="ltr-num" dir="ltr">${esc(score)}/${esc(max)}</span>`;
}

/** Parses backend "Reason (+35) • Reason (+25)" strings into clean Bidi-safe chips without middots */
export function formatReasonChips(raw) {
	if (!raw) return "";
	const parts = String(raw)
		.split(/\s*•\s*/)
		.map((s) => s.trim())
		.filter(Boolean);
	if (!parts.length) return "";
	return `<div class="reason-list">${parts
		.map((part) => {
			const m = part.match(/^(.*?)\s*\(([+-]?\d+[^)]*)\)\s*$/);
			if (m) {
				return `<span class="reason-chip"><span>${esc(m[1].trim())}</span> <strong class="ltr-num" dir="ltr">${esc(m[2])}</strong></span>`;
			}
			return `<span class="reason-chip">${esc(part)}</span>`;
		})
		.join("")}</div>`;
}

/** Computes clean 2-letter avatar initials (strips honorifics & parenthetical titles) */
export function computeInitials(rawName) {
	const cleaned = String(rawName || "U")
		.replace(/\(.*?\)/g, " ")
		.replace(/^(dr\.?|prof\.?|mr\.?|ms\.?|mrs\.?|د\.?)\s+/i, "")
		.trim();
	const parts = cleaned.split(/\s+/).filter(Boolean);
	if (parts.length >= 2) {
		return `${parts[0][0] || ""}${parts[parts.length - 1][0] || ""}`.toUpperCase();
	}
	return (parts[0]?.slice(0, 2) || "U").toUpperCase();
}

export function todayIso(offsetDays = 0) {
	const d = new Date();
	d.setDate(d.getDate() + offsetDays);
	const y = d.getFullYear();
	const m = String(d.getMonth() + 1).padStart(2, "0");
	const day = String(d.getDate()).padStart(2, "0");
	return `${y}-${m}-${day}`;
}

export const SPECIALTIES = [
	{ key: "Cardiology", en: "Cardiology", ar: "طب القلب والأوعية" },
	{ key: "Internal Medicine", en: "Internal Medicine", ar: "الطب الباطني" },
	{ key: "Pediatrics", en: "Pediatrics", ar: "طب الأطفال" },
	{ key: "Dermatology", en: "Dermatology", ar: "الأمراض الجلدية" },
	{ key: "Orthopedics", en: "Orthopedics", ar: "جراحة العظام" },
	{ key: "Neurology", en: "Neurology", ar: "طب الأعصاب" },
	{ key: "General Practice", en: "General Practice", ar: "الطب العام" },
];

export const DAYS_LIST = [
	{ key: "Monday", en: "Mon", ar: "الإثنين" },
	{ key: "Tuesday", en: "Tue", ar: "الثلاثاء" },
	{ key: "Wednesday", en: "Wed", ar: "الأربعاء" },
	{ key: "Thursday", en: "Thu", ar: "الخميس" },
	{ key: "Friday", en: "Fri", ar: "الجمعة" },
	{ key: "Saturday", en: "Sat", ar: "السبت" },
	{ key: "Sunday", en: "Sun", ar: "الأحد" },
];

export function statusLabel(key) {
	const map = {
		scheduled: { en: "Scheduled", ar: "مجدول" },
		confirmed: { en: "Confirmed", ar: "مؤكد" },
		completed: { en: "Completed", ar: "مكتمل" },
		cancelled: { en: "Cancelled", ar: "ملغي" },
		"no-show": { en: "No-Show", ar: "لم يحضر" },
		waiting: { en: "Waiting", ar: "قيد الانتظار" },
		seated: { en: "Allocated", ar: "تم التسكين" },
	};
	const item = map[String(key || "").toLowerCase()];
	return item ? t(item.en, item.ar) : String(key || "");
}

export function riskLabel(key) {
	const map = {
		Low: { en: "Low Risk", ar: "منخفض" },
		Medium: { en: "Medium Risk", ar: "متوسط" },
		High: { en: "High Risk", ar: "مرتفع" },
	};
	const item = map[key];
	return item ? t(item.en, item.ar) : String(key || "");
}

export function roleLabel(key) {
	const map = {
		admin: { en: "Medical Director (Admin)", ar: "مدير النظام" },
		doctor: { en: "Attending Physician", ar: "طبيب معالج" },
		receptionist: { en: "Front Desk Reception", ar: "موظف استقبال" },
		patient: { en: "Patient Account", ar: "حساب مريض" },
	};
	const item = map[String(key || "").toLowerCase()];
	return item ? t(item.en, item.ar) : String(key || "");
}

export function auditActionLabel(key) {
	const map = {
		LOGIN: { en: "Sign In", ar: "تسجيل دخول" },
		DEMO_LOGIN: { en: "Demo Session", ar: "دخول تجريبي" },
		SELF_SIGNUP: { en: "Patient Signup", ar: "تسجيل مريض جديد" },
		BOOK_APPT: { en: "Book Visit", ar: "حجز موعد" },
		PATIENT_BOOK: { en: "Self-Booking", ar: "حجز ذاتي" },
		STATUS_CHANGE: { en: "Status Update", ar: "تحديث حالة موعد" },
		TRIGGER_SMS: { en: "SMS Reminder", ar: "تذكير SMS" },
		UPDATE_DELAY: { en: "Delay Update", ar: "تحديث تأخير طبيب" },
		UPDATE_SETTINGS: { en: "Policy Update", ar: "تحديث السياسات" },
		CREATE_USER: { en: "Create Account", ar: "إنشاء حساب" },
		UPDATE_USER: { en: "Update Account", ar: "تحديث حساب" },
		RESET_PASSWORD: { en: "Password Reset", ar: "إعادة كلمة المرور" },
		DELETE_USER: { en: "Delete Account", ar: "حذف حساب" },
	};
	const item = map[String(key || "").toUpperCase()];
	return item ? t(item.en, item.ar) : String(key || "");
}

export const ICONS = {
	brandPulse: `<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 12h4l2.5-7 4.5 14 2.5-7H21"/></svg>`,
	dashboard: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="3" width="7" height="9" rx="1.5"/><rect x="14" y="3" width="7" height="5" rx="1.5"/><rect x="14" y="12" width="7" height="9" rx="1.5"/><rect x="3" y="16" width="7" height="5" rx="1.5"/></svg>`,
	patients: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>`,
	doctors: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4.8 2.3A.3.3 0 1 0 5 2H4a2 2 0 0 0-2 2v5a6 6 0 0 0 6 6v0a6 6 0 0 0 6-6V4a2 2 0 0 0-2-2h-1a.2.2 0 1 0 .3.3"/><path d="M8 15v1a6 6 0 0 0 6 6v0a6 6 0 0 0 6-6v-4"/><circle cx="20" cy="10" r="2"/></svg>`,
	appointments: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="4" width="18" height="18" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/><path d="m9 16 2 2 4-4"/></svg>`,
	prediction: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 3v18h18"/><path d="m7 15 4-4 3 3 5-6"/></svg>`,
	waiting: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><polyline points="12 7 12 12 15.5 14"/></svg>`,
	optimizer: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/></svg>`,
	admin_audit: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10"/><path d="m9 12 2 2 4-4"/></svg>`,
	patient_portal: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/></svg>`,
	globe: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" width="16" height="16" aria-hidden="true"><circle cx="12" cy="12" r="9.5"/><path d="M2.5 12h19M12 2.5a14.5 14.5 0 0 1 3.8 9.5 14.5 14.5 0 0 1-3.8 9.5 14.5 14.5 0 0 1-3.8-9.5A14.5 14.5 0 0 1 12 2.5z"/></svg>`,
	menu: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" width="18" height="18" stroke-linecap="round" aria-hidden="true"><line x1="4" y1="6" x2="20" y2="6"/><line x1="4" y1="12" x2="20" y2="12"/><line x1="4" y1="18" x2="20" y2="18"/></svg>`,
	logout: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" width="16" height="16" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><polyline points="16 17 21 12 16 7"/><line x1="21" y1="12" x2="9" y2="12"/></svg>`,
	download: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" width="15" height="15" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>`,
	plus: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" width="15" height="15" stroke-linecap="round" aria-hidden="true"><path d="M12 5v14M5 12h14"/></svg>`,
	search: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" width="15" height="15" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7.5"/><path d="m20 20-3.5-3.5"/></svg>`,
	trash: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" width="15" height="15" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 6h18"/><path d="M8 6V4a1 1 0 0 1 1-1h6a1 1 0 0 1 1 1v2"/><path d="M19 6v13a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6"/></svg>`,
	close: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" width="15" height="15" stroke-linecap="round" aria-hidden="true"><path d="M18 6 6 18M6 6l12 12"/></svg>`,
	chevronDown: `<svg class="faq-chevron" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="6 9 12 15 18 9"/></svg>`,
	chevronCollapse: `<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="15 18 9 12 15 6"/></svg>`,
	ticket: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" width="15" height="15" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2 9a3 3 0 0 1 0 6v2a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-2a3 3 0 0 1 0-6V7a2 2 0 0 0-2-2H4a2 2 0 0 0-2 2Z"/><path d="M13 5v2M13 17v2M13 11v2"/></svg>`,
	inbox: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" width="20" height="20" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="22 12 16 12 14 15 10 15 8 12 2 12"/><path d="M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z"/></svg>`,
};

/** Deterministic crisp 7x7 verification matrix SVG for clinical passes */
export function renderQrSvg(seed = 1) {
	const n = Number(seed || 1);
	const cells = [];
	for (let r = 0; r < 7; r++) {
		for (let c = 0; c < 7; c++) {
			const corner =
				(r < 2 && c < 2) || (r < 2 && c > 4) || (r > 4 && c < 2);
			const active = corner || ((r * 7 + c + n * 5) * 13) % 3 === 0;
			if (active) {
				cells.push(
					`<rect x="${c * 8 + 4}" y="${r * 8 + 4}" width="6" height="6" rx="1.2" fill="currentColor"/>`,
				);
			}
		}
	}
	return `<svg viewBox="0 0 64 64" width="56" height="56" aria-hidden="true">${cells.join("")}</svg>`;
}

export function routeMeta(key) {
	const map = {
		dashboard: {
			en: "Executive Operations",
			ar: "غرفة العمليات التنفيذية",
			group: "core",
			groupEn: "Clinical Desk",
			groupAr: "العمليات اليومية",
		},
		patients: {
			en: "Patients Registry",
			ar: "سجل المرضى",
			group: "core",
			groupEn: "Clinical Desk",
			groupAr: "العمليات اليومية",
		},
		doctors: {
			en: "Doctors & Schedules",
			ar: "الأطباء وجداول العمل",
			group: "core",
			groupEn: "Clinical Desk",
			groupAr: "العمليات اليومية",
		},
		appointments: {
			en: "Appointments & Schedule",
			ar: "المواعيد والجدول الزمني",
			group: "core",
			groupEn: "Clinical Desk",
			groupAr: "العمليات اليومية",
		},
		prediction: {
			en: "AI Attendance Risk",
			ar: "التنبؤ بالغياب (AI)",
			group: "ai",
			groupEn: "AI & Optimization",
			groupAr: "الذكاء والتحسين",
		},
		waiting: {
			en: "Queue & Wait Time",
			ar: "أوقات الانتظار والطابور",
			group: "ai",
			groupEn: "AI & Optimization",
			groupAr: "الذكاء والتحسين",
		},
		optimizer: {
			en: "Slot Optimizer & Backfill",
			ar: "مُحسِّن المواعيد والتعويض",
			group: "ai",
			groupEn: "AI & Optimization",
			groupAr: "الذكاء والتحسين",
		},
		admin_audit: {
			en: "Governance & Policy",
			ar: "الحوكمة والسياسات",
			group: "gov",
			groupEn: "Administration",
			groupAr: "الحوكمة والإدارة",
		},
		patient_portal: {
			en: "Patient Health Portal",
			ar: "بوابة المريض الذكية",
			group: "core",
			groupEn: "Patient Services",
			groupAr: "خدمات المريض",
		},
	};
	const item = map[key] || {
		en: key,
		ar: key,
		group: "core",
		groupEn: "Workspace",
		groupAr: "مساحة العمل",
	};
	return {
		...item,
		label: t(item.en, item.ar),
		groupLabel: t(item.groupEn, item.groupAr),
		icon: ICONS[key] || ICONS.dashboard,
	};
}

export function statusPill(status, label) {
	const clsMap = {
		scheduled: "pill-info",
		confirmed: "pill-info",
		completed: "pill-success",
		cancelled: "pill-neutral",
		"no-show": "pill-danger",
		waiting: "pill-warning",
		seated: "pill-success",
	};
	const text = label || statusLabel(status);
	return `<span class="pill-badge ${clsMap[status] || "pill-neutral"}"><span class="pill-dot" aria-hidden="true"></span>${esc(text)}</span>`;
}

export function riskPill(risk, label, extra = "") {
	const clsMap = {
		Low: "pill-success",
		Medium: "pill-warning",
		High: "pill-danger",
	};
	const suffix =
		extra !== "" && extra !== null && extra !== undefined
			? ` <span class="ltr-num" dir="ltr">${esc(String(extra).includes("%") ? extra : `${extra}%`)}</span>`
			: "";
	const text = label || riskLabel(risk || "Low");
	return `<span class="pill-badge ${clsMap[risk] || "pill-neutral"}"><span class="pill-dot" aria-hidden="true"></span>${esc(text)}${suffix}</span>`;
}

export function showToast(message, tone = "info") {
	const stack = document.getElementById("toast-stack");
	if (!stack) return;
	const dlg = document.getElementById("app-modal");
	// Avoid background toast behind an active modal dialog
	if (dlg?.open) return;

	const el = document.createElement("div");
	el.className = `toast-item t-${tone}`;

	const content = document.createElement("div");
	content.className = "toast-content";
	const dot = document.createElement("span");
	dot.className = "toast-dot";
	dot.setAttribute("aria-hidden", "true");
	const span = document.createElement("span");
	span.textContent = message;
	content.append(dot, span);

	const closeBtn = document.createElement("button");
	closeBtn.type = "button";
	closeBtn.className = "toast-close";
	closeBtn.setAttribute(
		"aria-label",
		t("Dismiss notification", "إغلاق الإشعار"),
	);
	closeBtn.innerHTML = ICONS.close;

	const removeToast = () => {
		el.style.opacity = "0";
		el.style.transform = "translateY(0.375rem)";
		window.setTimeout(() => el.remove(), 160);
	};
	closeBtn.addEventListener("click", removeToast);

	el.append(content, closeBtn);
	stack.appendChild(el);

	let timer = window.setTimeout(removeToast, 4000);
	el.addEventListener("mouseenter", () => window.clearTimeout(timer));
	el.addEventListener("focusin", () => window.clearTimeout(timer));
	el.addEventListener("mouseleave", () => {
		timer = window.setTimeout(removeToast, 2200);
	});
}

export async function api(url, options = {}) {
	const opts = {
		headers: { "Content-Type": "application/json", ...(options.headers || {}) },
		credentials: "same-origin",
		...options,
	};
	if (opts.body && typeof opts.body !== "string") {
		opts.body = JSON.stringify(opts.body);
	}
	const res = await fetch(url, opts);
	let data = {};
	try {
		data = await res.json();
	} catch {
		data = { ok: res.ok };
	}
	if (!res.ok || data.ok === false) {
		const errMsg =
			data.error ||
			t(`Request failed (${res.status})`, `تعذر إتمام الطلب (${res.status})`);
		showToast(errMsg, "error");
		const err = new Error(errMsg);
		err.status = res.status;
		err.payload = data;
		throw err;
	}
	return data;
}

/** Clean, single-title page header directly on the canvas (replaces bloated boxed banner) */
export function renderPageHeader({
	title,
	desc = "",
	badge = "",
	actionsHtml = "",
}) {
	return `
    <header class="page-header animate-in">
      <div class="page-header-copy">
        <div class="page-header-title-row">
          <h1>${esc(title)}</h1>
          ${badge ? `<span class="pill-badge pill-neutral">${esc(badge)}</span>` : ""}
        </div>
        ${desc ? `<p class="page-sub">${esc(desc)}</p>` : ""}
      </div>
      ${actionsHtml ? `<div class="page-header-actions">${actionsHtml}</div>` : ""}
    </header>
  `;
}

/** Alias kept for compatibility */
export function renderHero(opts) {
	return renderPageHeader(opts);
}

/** Semantic responsive table with clean empty state (no double-boxed border when inside table-card) */
export function renderTable({ columns, rows, emptyText, emptyActionHtml = "" }) {
	if (!rows || rows.length === 0) {
		return `
      <div class="empty-state">
        <div class="empty-state-icon">${ICONS.inbox}</div>
        <strong>${esc(emptyText || t("No matching records found", "لا توجد سجلات مطابقة حالياً"))}</strong>
        ${emptyActionHtml ? `<div style="margin-top:0.375rem;">${emptyActionHtml}</div>` : ""}
      </div>
    `;
	}
	const headHtml = columns
		.map((c) => `<th scope="col">${esc(c.label)}</th>`)
		.join("");
	const bodyHtml = rows
		.map((row) => {
			const tds = columns
				.map((c) => {
					const val = c.render ? c.render(row) : esc(row[c.key] ?? "—");
					return `<td data-label="${esc(c.label || "")}">${val}</td>`;
				})
				.join("");
			return `<tr>${tds}</tr>`;
		})
		.join("");
	return `
    <div class="saas-table-wrap">
      <table class="saas-table">
        <thead><tr>${headHtml}</tr></thead>
        <tbody>${bodyHtml}</tbody>
      </table>
    </div>
  `;
}

let lastModalTrigger = null;

export function openModal({
	eyebrow = "",
	subtitle = "",
	title = "",
	bodyHtml = "",
	footerHtml = "",
	onMount = null,
}) {
	const dlg = document.getElementById("app-modal");
	if (!dlg) return;
	lastModalTrigger =
		document.activeElement instanceof HTMLElement
			? document.activeElement
			: null;

	const titleEl = document.getElementById("app-modal-title");
	const subEl = document.getElementById("app-modal-subtitle");
	if (titleEl) titleEl.textContent = title;
	const subText = subtitle || eyebrow;
	if (subEl) {
		subEl.textContent = subText;
		subEl.hidden = !subText;
	}
	document.getElementById("app-modal-body").innerHTML = bodyHtml;
	document.getElementById("app-modal-footer").innerHTML = footerHtml;
	if (!dlg.open) dlg.showModal();
	if (typeof onMount === "function") {
		onMount(dlg);
	}
}

export function closeModal() {
	const dlg = document.getElementById("app-modal");
	if (dlg?.open) dlg.close();
}

export function initModalChrome() {
	const dlg = document.getElementById("app-modal");
	const closeBtn = document.getElementById("app-modal-close");
	if (closeBtn) closeBtn.addEventListener("click", closeModal);
	if (dlg) {
		dlg.addEventListener("close", () => {
			if (lastModalTrigger && document.contains(lastModalTrigger)) {
				lastModalTrigger.focus();
			}
			lastModalTrigger = null;
		});
		// Pointer-bounds outside click dismissal (prevents accidental drag-out dismiss)
		let pressedOutside = false;
		const isOutside = (e) => {
			const r = dlg.getBoundingClientRect();
			return (
				e.clientX < r.left ||
				e.clientX > r.right ||
				e.clientY < r.top ||
				e.clientY > r.bottom
			);
		};
		dlg.addEventListener("pointerdown", (e) => {
			pressedOutside = isOutside(e);
		});
		dlg.addEventListener("pointerup", (e) => {
			if (pressedOutside && isOutside(e)) closeModal();
			pressedOutside = false;
		});
	}
}

/**
 * Prevents double-submissions by disabling button and showing spinner during async operations
 */
export async function withButtonLock(btn, asyncFn) {
	if (!btn || btn.disabled) return;
	btn.disabled = true;
	const origHtml = btn.innerHTML;
	btn.innerHTML = `<span class="spinner" aria-hidden="true"></span> <span>${t("Processing...", "جاري المعالجة...")}</span>`;
	try {
		return await asyncFn();
	} finally {
		btn.disabled = false;
		btn.innerHTML = origHtml;
	}
}
