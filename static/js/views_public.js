/**
 * Public Landing Portal, Authentication (Sign In / Patient Self-Signup / 1-Click RBAC Demo),
 * Live Clinical Telemetry Preview, Physician Schedule Directory, FAQ, and Branded Footer.
 */
import {
	api,
	esc,
	ICONS,
	ltr,
	numDisplay,
	renderTable,
	roleLabel,
	showToast,
	state,
	t,
} from "./i18n.js?v=3.2";

const ROLE_ICON_MAP = {
	admin: "admin_audit",
	doctor: "doctors",
	receptionist: "appointments",
	patient: "patient_portal",
};

export function renderPublicLanding(
	container,
	{ onAuthenticated, onLangChange },
) {
	const metrics = state.model_meta?.test_metrics || {};
	const rocAuc = Number(
		metrics.roc_auc || state.model_meta?.roc_auc || 0.733,
	).toFixed(3);
	const recallPct = Math.round(Number(metrics.recall || 0.838) * 100);

	let authTab = "login";

	function draw() {
		const isAr = state.lang === "ar";
		const clinicName =
			(isAr ? state.settings.clinic_name_ar : state.settings.clinic_name) ||
			"MediOptima AI";
		const tagline =
			(isAr
				? state.settings.clinic_tagline_ar
				: state.settings.clinic_tagline) || "";
		const clinicPhone = state.settings.clinic_phone || "+1-555-0100";
		const clinicAddr =
			state.settings.clinic_address || "1200 Medical Innovation Blvd";
		const previewDocs = (state.public_doctors || []).slice(0, 3);

		container.innerHTML = `
      <div class="public-shell">
        <header class="public-topbar">
          <div class="container-xl public-topbar-inner">
            <div class="brand-lockup">
              <span class="brand-mark" aria-hidden="true">${ICONS.brandPulse}</span>
              <div class="brand-copy">
                <strong style="color:var(--text-primary);">${esc(clinicName)}</strong>
                <span class="muted-small">${esc(tagline)}</span>
              </div>
            </div>
            <nav class="btn-row" aria-label="${t("Public sections", "روابط الصفحة")}">
              <a class="btn btn-ghost btn-sm" href="#physicians">${t("Physicians", "الأطباء")}</a>
              <a class="btn btn-ghost btn-sm" href="#faq">${t("FAQ", "الأسئلة الشائعة")}</a>
              <button type="button" class="btn btn-secondary btn-sm" id="pub-lang-btn" aria-label="${isAr ? "Switch to English" : "التبديل إلى العربية"}">
                ${ICONS.globe}
                <span>${isAr ? "English" : "العربية"}</span>
              </button>
            </nav>
          </div>
        </header>

        <main id="main-content" class="container-xl" style="flex:1;width:100%;">
          <section class="hero-showcase animate-in">
            <div class="hero-showcase-copy">
              <div class="stack-sm">
                <h1>
                  ${t(
										"Keep every clinic room full, on time, and conflict-free",
										"جدولة طبية دقيقة بلا تعارض وتقليل فعلي لتغيّب المرضى",
									)}
                </h1>
                <p>
                  ${t(
										"Built for outpatient clinics and medical centers: explainable ML attendance risk scoring, live queue wait-time tracking, and one-click cancellation backfill.",
										"منظومة متكاملة للعيادات والمراكز الطبية تجمع التنبؤ المسبق بالغياب، وحساب وقت الانتظار اللحظي، وتعويض المواعيد الملغاة من قائمة الانتظار.",
									)}
                </p>
              </div>

              <div class="hero-metrics-strip">
                <div class="hero-metric-box">
                  <div class="hero-metric-val">${numDisplay(rocAuc)}</div>
                  <span class="hero-metric-lbl">${t("Holdout ROC-AUC", "دقة التمييز ROC-AUC")}</span>
                </div>
                <div class="hero-metric-box">
                  <div class="hero-metric-val">${numDisplay(`${recallPct}%`)}</div>
                  <span class="hero-metric-lbl">${t("No-Show Recall", "اكتشاف حالات الغياب")}</span>
                </div>
                <div class="hero-metric-box">
                  <div class="hero-metric-val">${numDisplay("0")}</div>
                  <span class="hero-metric-lbl">${t("Schedule Overlaps", "تداخل بالمواعيد")}</span>
                </div>
              </div>

              <div class="hero-telemetry-preview" aria-label="${t("Live clinic roster snapshot", "لمحة حية من جدول العيادات")}">
                <div class="hero-telemetry-head">
                  <span>${t("Live Outpatient Tracks", "المسارات الطبية المتاحة الآن")}</span>
                  <span style="color:#34d399;font-weight:600;">● ${t("Zero-conflict guard active", "حماية التعارض مفعّلة")}</span>
                </div>
                ${previewDocs
									.map(
										(d) => `
                  <div class="hero-telemetry-row">
                    <div>
                      <strong style="color:#ffffff;font-weight:600;">${esc(d.name)}</strong>
                      <span style="color:#94a3b8;margin-inline-start:0.5rem;">${esc(d.specialization_label)}</span>
                    </div>
                    <span class="ltr-num" dir="ltr" style="color:#bae6fd;font-size:0.75rem;">${esc(d.hours)}</span>
                  </div>
                `,
									)
									.join("")}
              </div>
            </div>

            <div class="auth-glass-card">
              <div>
                <div class="tabs-bar tabs-segmented" role="tablist" aria-label="${t("Account access", "الدخول أو التسجيل")}">
                  <button type="button" role="tab" aria-selected="${authTab === "login"}" class="tab-btn ${authTab === "login" ? "is-active" : ""}" data-auth-tab="login">
                    ${t("Sign In", "تسجيل الدخول")}
                  </button>
                  <button type="button" role="tab" aria-selected="${authTab === "signup"}" class="tab-btn ${authTab === "signup" ? "is-active" : ""}" data-auth-tab="signup">
                    ${t("Patient Self-Signup", "تسجيل مريض جديد")}
                  </button>
                </div>

                ${
									authTab === "login"
										? `
                  <form id="login-form" class="stack-sm">
                    <div class="field">
                      <label for="login-username">${t("Username", "اسم المستخدم")}</label>
                      <input class="input" id="login-username" name="username" required autocomplete="username" placeholder="admin / dr.sarah / receptionist / patient"/>
                    </div>
                    <div class="field">
                      <label for="login-password">${t("Password", "كلمة المرور")}</label>
                      <input class="input" id="login-password" name="password" type="password" required autocomplete="current-password" placeholder="••••••••"/>
                    </div>
                    <button type="submit" class="btn btn-primary" style="width:100%;margin-top:0.25rem;">
                      ${t("Sign In to Workspace", "الدخول إلى المنظومة")}
                    </button>
                  </form>
                `
										: `
                  <form id="signup-form" class="form-grid">
                    <div class="field span-full">
                      <label for="su-name">${t("Full Name", "الاسم الكامل")}</label>
                      <input class="input" id="su-name" name="full_name" required autocomplete="name" placeholder="${t("Layla Al-Mansour", "ليلى المنصور")}"/>
                    </div>
                    <div class="field">
                      <label for="su-user">${t("Username", "اسم المستخدم")}</label>
                      <input class="input" id="su-user" name="username" required autocomplete="username"/>
                    </div>
                    <div class="field">
                      <label for="su-pass">${t("Password (4+ chars)", "كلمة المرور (4+ أحرف)")}</label>
                      <input class="input" id="su-pass" name="password" type="password" minlength="4" required autocomplete="new-password"/>
                    </div>
                    <div class="field">
                      <label for="su-phone">${t("Phone Number", "رقم الهاتف")}</label>
                      <input class="input input-ltr" id="su-phone" name="phone" required autocomplete="tel" placeholder="+20-100-555-0199"/>
                    </div>
                    <div class="field">
                      <label for="su-age">${t("Age", "العمر")}</label>
                      <input class="input input-ltr" id="su-age" name="age" type="number" min="1" max="115" value="29"/>
                    </div>
                    <div class="field">
                      <label for="su-gender">${t("Gender", "النوع")}</label>
                      <select class="select" id="su-gender" name="gender">
                        <option value="F">${t("Female", "أنثى")}</option>
                        <option value="M">${t("Male", "ذكر")}</option>
                      </select>
                    </div>
                    <div class="field">
                      <label for="su-email">${t("Email (optional)", "البريد الإلكتروني")}</label>
                      <input class="input" id="su-email" name="email" type="email" autocomplete="email"/>
                    </div>
                    <div class="field span-full">
                      <button type="submit" class="btn btn-primary" style="width:100%;">
                        ${t("Create Patient Account", "إنشاء حساب المريض والدخول")}
                      </button>
                    </div>
                  </form>
                `
								}
              </div>

              <div class="demo-sandbox-section">
                <div class="muted-small" style="font-weight:600;margin-bottom:0.625rem;">
                  ${t("Instant Role Evaluation (1-Click Demo)", "تجربة فورية حسب الدور الوظيفي")}
                </div>
                <div class="demo-role-grid">
                  ${(state.demo_roles || [])
										.map((r) => {
											const iconSvg =
												ICONS[ROLE_ICON_MAP[r.role]] || ICONS.dashboard;
											return `
                      <button type="button" class="demo-chip-btn" data-demo-user="${esc(r.username)}">
                        <span class="demo-chip-icon" aria-hidden="true">${iconSvg}</span>
                        <span class="demo-chip-copy">
                          <strong>${esc(roleLabel(r.role))}</strong>
                          <small>${ltr(`@${r.username}`)}</small>
                        </span>
                      </button>
                    `;
										})
										.join("")}
                </div>
              </div>
            </div>
          </section>

          <section id="physicians" class="table-card section-gap">
            <div class="table-toolbar">
              <div>
                <h2>${t("Clinic Specialties & Physician Schedule", "دليل الأطباء ومواعيد العيادات")}</h2>
                <span class="card-header-sub">${t("Synced with live consultation shifts and room assignments", "متزامن مباشرة مع جداول الدوام والغرف الطبية")}</span>
              </div>
              <span class="pill-badge pill-success"><span class="pill-dot" aria-hidden="true"></span>${(state.public_doctors || []).length} ${t("Active Physicians", "أطباء متاحون")}</span>
            </div>
            ${renderTable({
							columns: [
								{
									key: "name",
									label: t("Physician", "الطبيب"),
									render: (d) => `<div class="cell-primary">${esc(d.name)}</div>`,
								},
								{
									key: "specialization_label",
									label: t("Specialty", "التخصص"),
								},
								{ key: "days_label", label: t("Working Days", "أيام العمل") },
								{
									key: "hours",
									label: t("Clinic Hours", "ساعات الدوام"),
									render: (d) => ltr(String(d.hours || "").replace("-", "–")),
								},
								{
									key: "room",
									label: t("Room", "الغرفة"),
									render: (d) => ltr(d.room),
								},
							],
							rows: state.public_doctors || [],
						})}
          </section>

          <section id="faq" class="section-gap" style="margin-bottom:2.5rem;">
            <div style="margin-bottom:1rem;">
              <h2 style="font-size:1.125rem;font-weight:700;">${t("Frequently Asked Questions", "الأسئلة الشائعة")}</h2>
            </div>
            <div class="grid-3">
              <details class="faq-item" open>
                <summary>
                  <span>${t("How does No-Show Prediction reduce missed visits?", "كيف يقلل التنبؤ الذكي من تغيّب المرضى؟")}</span>
                  ${ICONS.chevronDown}
                </summary>
                <p>${t("Trained on 110,527 outpatient records (HistGradientBoosting), it scores attendance risk at booking time and prioritizes SMS outreach and waitlist readiness.", "يعتمد النموذج على 110,527 سجلاً سريرياً لتقييم احتمالية التغيّب فور الحجز وتوجيه رسائل التأكيد وتجهيز بدلاء قائمة الانتظار.")}</p>
              </details>
              <details class="faq-item">
                <summary>
                  <span>${t("How are clinic waiting times calculated?", "كيف يتم حساب وقت الانتظار بدقة؟")}</span>
                  ${ICONS.chevronDown}
                </summary>
                <p>${t("A transparent queuing formula combines active patients ahead in the track, consultation variance buffer, and live physician delay updates.", "معادلة طوابير شفافة تجمع عدد المرضى السابقين في المسار، وهامش تباين الكشف، وتحديثات تأخير الطبيب اللحظية.")}</p>
              </details>
              <details class="faq-item">
                <summary>
                  <span>${t("Can patients book visits & download passes online?", "هل يمكن للمريض الحجز وتنزيل تذكرة الموعد؟")}</span>
                  ${ICONS.chevronDown}
                </summary>
                <p>${t("Yes. Registered patients browse ranked conflict-free slots, download printable digital passes, and add .ics calendar invites in one click.", "نعم، تتيح بوابة المريض استعراض الفترات المتاحة دون تعارض، وتنزيل تذكرة الزيارة الرقمية وملف التقويم بنقرة واحدة.")}</p>
              </details>
            </div>
          </section>
        </main>

        <footer class="public-footer">
          <div class="container-xl public-footer-inner">
            <div class="brand-lockup">
              <span class="brand-mark auth-brand-mark" aria-hidden="true">${ICONS.brandPulse}</span>
              <div class="brand-copy">
                <strong style="color:var(--text-primary);">${esc(clinicName)}</strong>
                <span class="muted-small">${esc(clinicAddr)} · ${ltr(clinicPhone)}</span>
              </div>
            </div>
            <div class="public-footer-links">
              <a href="#physicians">${t("Physicians Directory", "دليل الأطباء")}</a>
              <a href="#faq">${t("Clinical FAQ", "الأسئلة الشائعة")}</a>
              <span class="muted-small">${t("HIPAA-conscious zero-PII clinical demo", "بيئة عرض طبية محمية الصلاحيات")}</span>
            </div>
          </div>
        </footer>
      </div>
    `;

		container
			.querySelector("#pub-lang-btn")
			?.addEventListener("click", () => onLangChange(isAr ? "en" : "ar"));
		container.querySelectorAll("[data-auth-tab]").forEach((btn) => {
			btn.addEventListener("click", () => {
				authTab = btn.getAttribute("data-auth-tab") || "login";
				draw();
			});
		});

		container
			.querySelector("#login-form")
			?.addEventListener("submit", async (e) => {
				e.preventDefault();
				const fd = new FormData(e.currentTarget);
				await api("/api/auth/login", {
					method: "POST",
					body: { username: fd.get("username"), password: fd.get("password") },
				});
				await onAuthenticated();
				showToast(
					t("Signed in successfully", "تم تسجيل الدخول بنجاح"),
					"success",
				);
			});

		container
			.querySelector("#signup-form")
			?.addEventListener("submit", async (e) => {
				e.preventDefault();
				const fd = new FormData(e.currentTarget);
				await api("/api/auth/signup", {
					method: "POST",
					body: {
						full_name: fd.get("full_name"),
						username: fd.get("username"),
						password: fd.get("password"),
						phone: fd.get("phone"),
						email: fd.get("email"),
						age: Number(fd.get("age") || 30),
						gender: fd.get("gender"),
					},
				});
				await onAuthenticated();
				showToast(
					t(
						"Account created and signed in",
						"تم إنشاء حساب المريض وتسجيل الدخول",
					),
					"success",
				);
			});

		container.querySelectorAll("[data-demo-user]").forEach((btn) => {
			btn.addEventListener("click", async () => {
				const username = btn.getAttribute("data-demo-user");
				await api("/api/auth/demo-login", {
					method: "POST",
					body: { username },
				});
				await onAuthenticated();
				showToast(
					t("Demo workspace ready", "تم تفعيل جلسة العرض"),
					"success",
				);
			});
		});
	}

	draw();
}
