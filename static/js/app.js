/**
 * MediOptima AI — Pure HTML5 / CSS3 / Modular ES6 SPA Router & Workspace Shell.
 */
import {
	api,
	computeInitials,
	esc,
	ICONS,
	initModalChrome,
	ltr,
	roleLabel,
	routeMeta,
	showToast,
	state,
	t,
	todayIso,
} from "./i18n.js?v=3.2";
import {
	renderAdminAuditView,
	renderPatientPortalView,
} from "./views_admin.js?v=3.2";
import {
	renderAppointmentsView,
	renderOptimizerView,
	renderPredictionView,
	renderWaitingView,
} from "./views_clinical.js?v=3.2";
import {
	renderDashboardView,
	renderDoctorsView,
	renderPatientsView,
} from "./views_ops.js?v=3.2";
import { renderPublicLanding } from "./views_public.js?v=3.2";

const VIEW_HANDLERS = {
	dashboard: renderDashboardView,
	patients: renderPatientsView,
	doctors: renderDoctorsView,
	appointments: renderAppointmentsView,
	prediction: renderPredictionView,
	waiting: renderWaitingView,
	optimizer: renderOptimizerView,
	admin_audit: renderAdminAuditView,
	patient_portal: renderPatientPortalView,
};

const appRoot = document.getElementById("app");

function applyDocumentDirection() {
	document.documentElement.lang = state.lang;
	document.documentElement.dir = state.dir;
	document.body.dataset.initialLang = state.lang;
	const closeBtn = document.getElementById("app-modal-close");
	if (closeBtn) {
		closeBtn.setAttribute(
			"aria-label",
			state.lang === "ar" ? "إغلاق النافذة" : "Close dialog",
		);
	}
}

async function switchLanguage(nextLang) {
	await api("/api/lang", { method: "POST", body: { lang: nextLang } });
	await bootstrapAndRender(false);
	showToast(
		nextLang === "ar" ? "تم التبديل إلى العربية" : "Switched to English",
		"info",
	);
}

function renderWorkspaceShell() {
	const isAr = state.lang === "ar";
	const clinicName =
		(isAr ? state.settings.clinic_name_ar : state.settings.clinic_name) ||
		"MediOptima AI";
	const allowed = state.allowed_routes || [];

	if (!allowed.includes(state.route)) {
		state.route = allowed[0] || "patient_portal";
	}

	const activeMeta = routeMeta(state.route);
	const coreKeys = allowed.filter((k) => routeMeta(k).group === "core");
	const aiKeys = allowed.filter((k) => routeMeta(k).group === "ai");
	const govKeys = allowed.filter((k) => routeMeta(k).group === "gov");

	const navGroup = (title, keys) => {
		if (!keys.length) return "";
		return `
      <div class="sidebar-group">
        <div class="sidebar-section-label">${esc(title)}</div>
        ${keys
					.map((k) => {
						const meta = routeMeta(k);
						const active = state.route === k ? "is-active" : "";
						const currentAttr = state.route === k ? 'aria-current="page"' : "";
						return `
              <button type="button" class="nav-btn ${active}" data-nav="${esc(k)}" ${currentAttr} title="${esc(meta.label)}">
                ${meta.icon}
                <span class="nav-label">${esc(meta.label)}</span>
              </button>
            `;
					})
					.join("")}
      </div>
    `;
	};

	const displayName = state.user?.full_name || state.user?.username || "User";
	const initials = computeInitials(displayName);
	const cleanRole = roleLabel(state.user?.role);

	appRoot.innerHTML = `
    <div class="workspace-shell ${state.sidebarCollapsed ? "is-collapsed" : ""} ${state.mobileMenuOpen ? "is-mobile-open" : ""}" id="workspace-shell">
      <div class="sidebar-backdrop" id="sidebar-backdrop" aria-hidden="true"></div>

      <aside class="sidebar" aria-label="${t("Primary Navigation", "القائمة الرئيسية")}">
        <div class="sidebar-brand">
          <div class="brand-lockup">
            <span class="brand-mark" aria-hidden="true">${ICONS.brandPulse}</span>
            <div class="brand-copy">
              <strong>${esc(clinicName)}</strong>
              <span>${t("Clinical Operations", "منظومة إدارة العيادات")}</span>
            </div>
          </div>
          <button type="button" class="icon-btn icon-btn-dark collapse-desktop-btn" id="collapse-sidebar-btn" aria-label="${t("Toggle sidebar width", "طي أو توسيع القائمة")}" title="${t("Toggle sidebar", "طي أو توسيع القائمة")}">
            ${ICONS.chevronCollapse}
          </button>
        </div>

        <nav class="sidebar-nav" aria-label="${t("Workspace Modules", "وحدات النظام")}">
          ${navGroup(t("Clinical Desk", "العمليات اليومية"), coreKeys)}
          ${navGroup(t("AI & Optimization", "الذكاء والتحسين"), aiKeys)}
          ${navGroup(t("Administration", "الحوكمة والإدارة"), govKeys)}
        </nav>

        <div class="sidebar-footer">
          <div class="sidebar-account">
            <div class="sidebar-account-info">
              <div class="avatar-dot" aria-hidden="true">${esc(initials)}</div>
              <div class="user-card-text">
                <div class="u-name" title="${esc(displayName)}">${esc(displayName)}</div>
                <div class="u-role">${esc(cleanRole)}</div>
              </div>
            </div>
            <button type="button" class="icon-btn icon-btn-dark" id="side-logout-btn" aria-label="${t("Sign out", "تسجيل الخروج")}" title="${t("Sign out", "تسجيل الخروج")}">
              ${ICONS.logout}
            </button>
          </div>
        </div>
      </aside>

      <div class="workspace-main">
        <header class="topbar">
          <div class="topbar-start">
            <button type="button" class="icon-btn mobile-menu-btn" id="mobile-menu-btn" aria-label="${t("Open navigation menu", "فتح القائمة الرئيسية")}">
              ${ICONS.menu}
            </button>
            <div class="topbar-breadcrumb" aria-label="${t("Current section", "القسم الحالي")}">
              <span>${esc(clinicName)}</span>
              <span class="topbar-breadcrumb-sep" aria-hidden="true">/</span>
              <strong>${esc(activeMeta.groupLabel)}</strong>
            </div>
          </div>
          <div class="topbar-end">
            <span class="muted-small" style="display:inline-flex;align-items:center;gap:0.375rem;">
              ${ltr(todayIso(0))}
            </span>
            <span class="live-indicator"><span class="live-dot" aria-hidden="true"></span> ${t("Synced", "متصل")}</span>
            <button type="button" class="btn btn-secondary btn-sm" id="top-lang-btn" aria-label="${isAr ? "Switch language to English" : "التبديل إلى اللغة العربية"}">
              ${ICONS.globe}
              <span>${isAr ? "English" : "العربية"}</span>
            </button>
          </div>
        </header>

        <main id="main-content" class="page-content"></main>
      </div>
    </div>
  `;

	const shell = document.getElementById("workspace-shell");
	const mobileMenuBtn = document.getElementById("mobile-menu-btn");

	document
		.getElementById("collapse-sidebar-btn")
		?.addEventListener("click", () => {
			state.sidebarCollapsed = !state.sidebarCollapsed;
			shell?.classList.toggle("is-collapsed", state.sidebarCollapsed);
		});

	const closeMobileDrawer = () => {
		if (!state.mobileMenuOpen) return;
		state.mobileMenuOpen = false;
		shell?.classList.remove("is-mobile-open");
		mobileMenuBtn?.focus();
	};

	mobileMenuBtn?.addEventListener("click", () => {
		state.mobileMenuOpen = true;
		shell?.classList.add("is-mobile-open");
		shell?.querySelector(".nav-btn.is-active")?.focus();
	});

	document
		.getElementById("sidebar-backdrop")
		?.addEventListener("click", closeMobileDrawer);

	document.querySelectorAll("[data-nav]").forEach((btn) => {
		btn.addEventListener("click", () => {
			const target = btn.getAttribute("data-nav");
			state.mobileMenuOpen = false;
			navigateTo(target);
		});
	});

	document
		.getElementById("top-lang-btn")
		?.addEventListener("click", () => switchLanguage(isAr ? "en" : "ar"));

	document
		.getElementById("side-logout-btn")
		?.addEventListener("click", async () => {
			await api("/api/auth/logout", { method: "POST" });
			state.user = null;
			state.allowed_routes = [];
			await bootstrapAndRender(true);
			showToast(t("Signed out.", "تم تسجيل الخروج."), "info");
		});

	renderCurrentRoute();
}

window.addEventListener("keydown", (e) => {
	if (e.key === "Escape" && state.mobileMenuOpen) {
		state.mobileMenuOpen = false;
		document
			.getElementById("workspace-shell")
			?.classList.remove("is-mobile-open");
		document.getElementById("mobile-menu-btn")?.focus();
	}
});

async function renderCurrentRoute() {
	const main = document.getElementById("main-content");
	if (!main) return;
	main.innerHTML = `<div class="card-surface muted-small" style="padding:2rem;text-align:center;">${t("Loading module...", "جاري تحميل البيانات...")}</div>`;
	const handler = VIEW_HANDLERS[state.route] || VIEW_HANDLERS.dashboard;
	await handler(main, navigateTo);
}

function updateWorkspaceNavigation() {
	const activeMeta = routeMeta(state.route);
	const breadcrumb = document.querySelector(".topbar-breadcrumb strong");
	if (breadcrumb) {
		breadcrumb.textContent = activeMeta.groupLabel;
	}
	document.querySelectorAll("[data-nav]").forEach((btn) => {
		const k = btn.getAttribute("data-nav");
		const isActive = k === state.route;
		btn.classList.toggle("is-active", isActive);
		if (isActive) {
			btn.setAttribute("aria-current", "page");
		} else {
			btn.removeAttribute("aria-current");
		}
	});
}

export function navigateTo(routeKey) {
	if (!(state.allowed_routes || []).includes(routeKey)) return;
	state.route = routeKey;
	if (window.location.hash.replace(/^#/, "") !== routeKey) {
		window.location.hash = routeKey;
	}
	const shell = document.getElementById("workspace-shell");
	if (shell) {
		updateWorkspaceNavigation();
		renderCurrentRoute();
	} else {
		renderWorkspaceShell();
	}
}

window.addEventListener("hashchange", () => {
	const hashRoute = window.location.hash.replace(/^#/, "");
	if (
		hashRoute &&
		hashRoute !== state.route &&
		(state.allowed_routes || []).includes(hashRoute)
	) {
		navigateTo(hashRoute);
	}
});

async function bootstrapAndRender(resetRoute = false) {
	const boot = await api("/api/bootstrap");
	state.lang = boot.lang || "ar";
	state.dir = boot.dir || (state.lang === "ar" ? "rtl" : "ltr");
	state.settings = boot.settings || {};
	state.user = boot.user || null;
	state.allowed_routes = boot.allowed_routes || [];
	state.demo_roles = boot.demo_roles || [];
	state.public_doctors = boot.public_doctors || [];
	state.model_meta = boot.model_meta || {};

	applyDocumentDirection();

	if (!state.user) {
		renderPublicLanding(appRoot, {
			onAuthenticated: () => bootstrapAndRender(false),
			onLangChange: switchLanguage,
		});
		return;
	}

	const hashRoute = window.location.hash.replace(/^#/, "");
	if (hashRoute && state.allowed_routes.includes(hashRoute) && !resetRoute) {
		state.route = hashRoute;
	} else if (resetRoute || !state.allowed_routes.includes(state.route)) {
		state.route = state.allowed_routes[0] || "patient_portal";
	}
	if (window.location.hash.replace(/^#/, "") !== state.route) {
		window.location.hash = state.route;
	}
	renderWorkspaceShell();
}

initModalChrome();
bootstrapAndRender(false).catch((err) => {
	console.error(err);
});
