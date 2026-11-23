/**
 * Governance, RBAC Lifecycle, Security Audit Trail, Clinic Policy & ROI Simulator,
 * plus the Patient Self-Service Health Portal.
 */
import {
	api,
	auditActionLabel,
	closeModal,
	esc,
	formatReasonChips,
	ICONS,
	ltr,
	ltrRange,
	ltrScore,
	numDisplay,
	openModal,
	renderPageHeader,
	renderQrSvg,
	renderTable,
	riskPill,
	roleLabel,
	showToast,
	SPECIALTIES,
	state,
	statusPill,
	t,
	todayIso,
	withButtonLock,
} from "./i18n.js?v=3.2";

/* ======================== 1. GOVERNANCE & POLICY CENTER ======================== */
export async function renderAdminAuditView(container) {
	let tab = "users";
	let actionFilter = "";
	let logQuery = "";

	function openCreateUserModal(doctors) {
		openModal({
			title: t("Create Account", "إنشاء حساب مستخدم جديد"),
			subtitle: t(
				"Provision a staff or patient account with role-based permissions.",
				"إعداد حساب موظف أو مريض وتحديد صلاحيات الوصول.",
			),
			bodyHtml: `
        <form id="create-user-form" class="form-grid">
          <div class="field span-full">
            <label for="cu-name">${t("Full Name", "الاسم الكامل")}</label>
            <input class="input" id="cu-name" name="full_name" required/>
          </div>
          <div class="field">
            <label for="cu-user">${t("Username", "اسم المستخدم")}</label>
            <input class="input input-ltr" id="cu-user" name="username" required/>
          </div>
          <div class="field">
            <label for="cu-pass">${t("Password (4+ chars)", "كلمة المرور (4+ أحرف)")}</label>
            <input class="input" id="cu-pass" type="password" name="password" minlength="4" required/>
          </div>
          <div class="field">
            <label for="cu-role">${t("Assigned Role", "الدور الوظيفي")}</label>
            <select class="select" id="cu-role" name="role">
              <option value="receptionist">${esc(roleLabel("receptionist"))}</option>
              <option value="doctor">${esc(roleLabel("doctor"))}</option>
              <option value="admin">${esc(roleLabel("admin"))}</option>
              <option value="patient">${esc(roleLabel("patient"))}</option>
            </select>
          </div>
          <div class="field">
            <label for="cu-doc">${t("Linked Physician (optional)", "ربط بطبيب (اختياري)")}</label>
            <select class="select" id="cu-doc" name="doctor_id">
              <option value="">—</option>
              ${doctors.map((d) => `<option value="${d.id}">${esc(d.name)}</option>`).join("")}
            </select>
          </div>
          <div class="field span-full">
            <label for="cu-phone">${t("Phone Number", "رقم الهاتف")}</label>
            <input class="input input-ltr" id="cu-phone" name="phone"/>
          </div>
        </form>
      `,
			footerHtml: `
        <button type="button" class="btn btn-secondary" id="cu-cancel">${t("Cancel", "إلغاء")}</button>
        <button type="submit" form="create-user-form" class="btn btn-primary" id="cu-submit">${t("Create Account", "إنشاء الحساب")}</button>
      `,
			onMount: (dlg) => {
				dlg.querySelector("#cu-cancel")?.addEventListener("click", closeModal);
				dlg
					.querySelector("#create-user-form")
					?.addEventListener("submit", async (e) => {
						e.preventDefault();
						const submitBtn = dlg.querySelector("#cu-submit") || e.submitter;
						await withButtonLock(submitBtn, async () => {
							const fd = new FormData(e.currentTarget);
							await api("/api/admin/users", {
								method: "POST",
								body: {
									full_name: fd.get("full_name"),
									username: fd.get("username"),
									password: fd.get("password"),
									role: fd.get("role"),
									doctor_id: fd.get("doctor_id")
										? Number(fd.get("doctor_id"))
										: null,
									phone: fd.get("phone"),
								},
							});
							closeModal();
							tab = "users";
							showToast(
								t("Account created.", "تم إنشاء الحساب بنجاح."),
								"success",
							);
							await draw();
						});
					});
			},
		});
	}

	function openResetPasswordModal(u) {
		openModal({
			title: u.full_name,
			subtitle: `${t("Reset password for", "إعادة تعيين كلمة المرور لحساب")} @${u.username}`,
			bodyHtml: `
        <form id="reset-pw-form" class="stack-sm">
          <div class="field">
            <label for="rp-pw">${t("New Password (4+ characters)", "كلمة المرور الجديدة (4 أحرف فأكثر)")}</label>
            <input class="input" id="rp-pw" type="password" name="new_password" minlength="4" required placeholder="••••••••"/>
          </div>
        </form>
      `,
			footerHtml: `
        <button type="button" class="btn btn-secondary" id="rp-cancel">${t("Cancel", "إلغاء")}</button>
        <button type="submit" form="reset-pw-form" class="btn btn-primary" id="rp-submit">${t("Update Password", "تحديث كلمة المرور")}</button>
      `,
			onMount: (dlg) => {
				dlg.querySelector("#rp-cancel")?.addEventListener("click", closeModal);
				dlg
					.querySelector("#reset-pw-form")
					?.addEventListener("submit", async (e) => {
						e.preventDefault();
						const submitBtn = dlg.querySelector("#rp-submit") || e.submitter;
						await withButtonLock(submitBtn, async () => {
							const fd = new FormData(e.currentTarget);
							await api(`/api/admin/users/${u.id}/reset-password`, {
								method: "POST",
								body: { new_password: fd.get("new_password") },
							});
							closeModal();
							showToast(
								t("Password updated.", "تم تحديث كلمة المرور بنجاح."),
								"success",
							);
						});
					});
			},
		});
	}

	async function draw() {
		const [usersRes, logsRes, docsRes] = await Promise.all([
			api("/api/admin/users"),
			api(
				`/api/admin/audit-logs?action=${encodeURIComponent(actionFilter)}&q=${encodeURIComponent(logQuery)}`,
			),
			api("/api/doctors"),
		]);
		const users = usersRes.users || [];
		const logs = logsRes.logs || [];
		const doctors = docsRes.doctors || [];
		const s = state.settings || {};

		const actionsHtml = `
      <a class="btn btn-secondary btn-sm" href="/api/admin/backup.db" download>${ICONS.download} <span>${t("Backup DB", "نسخة احتياطية")}</span></a>
      <button type="button" class="btn btn-primary btn-sm" id="gov-new-user-btn">${ICONS.plus} <span>${t("Create Account", "إنشاء حساب")}</span></button>
    `;

		container.innerHTML = `
      ${renderPageHeader({
				title: t("Governance & Policy", "الحوكمة والسياسات"),
				desc: t(
					"Manage staff and patient roles, review immutable audit logs, configure clinic settings, and simulate ROI.",
					"إدارة حسابات المستخدمين والصلاحيات، ومراجعة سجل التدقيق، وضبط سياسات العيادة والعائد المالي.",
				),
				actionsHtml,
			})}

      <div class="tabs-bar" role="tablist" aria-label="${t("Governance sections", "أقسام الحوكمة")}">
        <button type="button" role="tab" aria-selected="${tab === "users"}" class="tab-btn ${tab === "users" ? "is-active" : ""}" data-gtab="users">
          ${t("Accounts & Access", "الحسابات والصلاحيات")}<span class="tab-count">${users.length}</span>
        </button>
        <button type="button" role="tab" aria-selected="${tab === "audit"}" class="tab-btn ${tab === "audit" ? "is-active" : ""}" data-gtab="audit">
          ${t("Security Audit Trail", "سجل التدقيق الأمني")}<span class="tab-count">${logs.length}</span>
        </button>
        <button type="button" role="tab" aria-selected="${tab === "policy"}" class="tab-btn ${tab === "policy" ? "is-active" : ""}" data-gtab="policy">
          ${t("Clinic Policy & SEO", "سياسات العيادة")}
        </button>
        <button type="button" role="tab" aria-selected="${tab === "roi"}" class="tab-btn ${tab === "roi" ? "is-active" : ""}" data-gtab="roi">
          ${t("ROI & Maintenance", "العائد والنسخ الاحتياطي")}
        </button>
      </div>

      ${
				tab === "users"
					? `
        <section class="table-card animate-in">
          <div class="table-toolbar">
            <div>
              <h2>${t("Registered System Accounts", "الحسابات المسجلة وإدارة الصلاحيات")}</h2>
              <span class="card-header-sub">${t("Assign role permissions, reset credentials, or suspend access", "تعديل الأدوار الوظيفية أو إعادة تعيين كلمات المرور أو إيقاف الحسابات")}</span>
            </div>
          </div>
          ${renderTable({
						columns: [
							{
								key: "full_name",
								label: t("Account", "المستخدم"),
								render: (u) => `
                  <div class="cell-primary">${esc(u.full_name)}</div>
                  <div class="cell-sub">${ltr(`@${u.username}`)}</div>
                `,
							},
							{
								key: "role",
								label: t("Role", "الدور الوظيفي"),
								render: (u) => `
                  <select class="select" aria-label="${t("Role for", "الدور الوظيفي لـ")} ${esc(u.full_name)}" style="max-width:13.5rem;min-height:2.125rem;padding-block:0.3125rem;" data-user-role="${u.id}" ${u.id === state.user?.id ? "disabled" : ""}>
                    ${["admin", "doctor", "receptionist", "patient"]
											.map(
												(rk) =>
													`<option value="${rk}" ${u.role === rk ? "selected" : ""}>${esc(roleLabel(rk))}</option>`,
											)
											.join("")}
                  </select>
                `,
							},
							{
								key: "is_active",
								label: t("Status", "الحالة"),
								render: (u) =>
									u.is_active
										? `<span class="pill-badge pill-success"><span class="pill-dot" aria-hidden="true"></span>${t("Active", "نشط")}</span>`
										: `<span class="pill-badge pill-danger"><span class="pill-dot" aria-hidden="true"></span>${t("Suspended", "موقوف")}</span>`,
							},
							{
								key: "actions",
								label: t("Actions", "الإجراءات"),
								render: (u) => `
                  <div class="btn-row">
                    <button type="button" class="btn btn-secondary btn-sm" data-reset-pw="${u.id}">${t("Reset Password", "كلمة المرور")}</button>
                    ${
											u.id !== state.user?.id
												? `<button type="button" class="btn ${u.is_active ? "btn-soft-warning" : "btn-soft-success"} btn-sm" data-toggle-active="${u.id}" data-next-active="${u.is_active ? "0" : "1"}">${u.is_active ? t("Suspend", "إيقاف") : t("Activate", "تفعيل")}</button>
                           <button type="button" class="icon-btn icon-btn-danger" data-del-user="${u.id}" aria-label="${t("Delete account", "حذف الحساب")} ${esc(u.full_name)}" title="${t("Delete", "حذف")}">${ICONS.trash}</button>`
												: `<span class="muted-small">${t("Current session", "الجلسة الحالية")}</span>`
										}
                  </div>
                `,
							},
						],
						rows: users,
					})}
        </section>
      `
					: tab === "audit"
						? `
        <section class="table-card animate-in">
          <div class="table-toolbar">
            <div class="filter-bar">
              <div class="filter-controls">
                <div class="search-field-wrap">
                  ${ICONS.search}
                  <input class="input" id="audit-q" aria-label="${t("Search audit logs", "البحث في سجل التدقيق")}" value="${esc(logQuery)}" placeholder="${t("Search actor or details...", "ابحث باسم المنفّذ أو التفاصيل...")}"/>
                </div>
                <select class="select filter-select" id="audit-action" aria-label="${t("Filter by action", "تصفية حسب نوع الإجراء")}">
                  <option value="">${t("All Events", "كل الإجراءات")}</option>
                  ${[
										"LOGIN",
										"DEMO_LOGIN",
										"SELF_SIGNUP",
										"BOOK_APPT",
										"PATIENT_BOOK",
										"STATUS_CHANGE",
										"TRIGGER_SMS",
										"UPDATE_SETTINGS",
										"CREATE_USER",
										"UPDATE_USER",
										"RESET_PASSWORD",
										"DELETE_USER",
									]
										.map(
											(act) =>
												`<option value="${act}" ${actionFilter === act ? "selected" : ""}>${esc(auditActionLabel(act))}</option>`,
										)
										.join("")}
                </select>
                <button type="button" class="btn btn-secondary btn-sm" id="audit-filter-btn">${t("Filter", "تصفية")}</button>
                ${actionFilter || logQuery ? `<button type="button" class="btn btn-ghost btn-sm" id="audit-reset-btn">${t("Reset", "مسح")}</button>` : ""}
              </div>
            </div>
          </div>
          ${renderTable({
						columns: [
							{
								key: "created_at",
								label: t("Timestamp", "التوقيت"),
								render: (l) =>
									ltr(
										String(l.created_at || "")
											.slice(0, 19)
											.replace("T", " "),
									),
							},
							{
								key: "username",
								label: t("Actor", "المنفّذ"),
								render: (l) => ltr(`@${l.username}`),
							},
							{
								key: "action_label",
								label: t("Event", "الإجراء"),
								render: (l) =>
									`<span class="pill-badge pill-neutral">${esc(l.action_label)}</span>`,
							},
							{ key: "details", label: t("Details", "التفاصيل") },
						],
						rows: logs,
						emptyText: t(
							"No audit events match your filter.",
							"لا توجد أحداث مطابقة للتصفية.",
						),
					})}
        </section>
      `
						: tab === "policy"
							? `
        <section class="card-surface animate-in" style="max-width:56rem;">
          <div class="card-header">
            <div>
              <h2>${t("Clinic Identity, Billing & Risk Policy", "إعدادات الهوية والرسوم وعتبات المخاطر")}</h2>
              <span class="card-header-sub">${t("Applied immediately across public SSR metadata, passes, and risk alerts", "تُطبّق فوراً على واجهة النظام وتذاكر المواعيد وحسابات العائد")}</span>
            </div>
          </div>
          <form id="policy-form" class="form-grid">
            <div class="field"><label for="pol-ne">${t("Clinic Name (English)", "اسم العيادة (إنجليزي)")}</label><input class="input" id="pol-ne" name="clinic_name" value="${esc(s.clinic_name || "")}"/></div>
            <div class="field"><label for="pol-na">${t("Clinic Name (Arabic)", "اسم العيادة (عربي)")}</label><input class="input" id="pol-na" name="clinic_name_ar" value="${esc(s.clinic_name_ar || "")}"/></div>
            <div class="field"><label for="pol-te">${t("Tagline (English)", "الوصف المختصر (إنجليزي)")}</label><input class="input" id="pol-te" name="clinic_tagline" value="${esc(s.clinic_tagline || "")}"/></div>
            <div class="field"><label for="pol-ta">${t("Tagline (Arabic)", "الوصف المختصر (عربي)")}</label><input class="input" id="pol-ta" name="clinic_tagline_ar" value="${esc(s.clinic_tagline_ar || "")}"/></div>
            <div class="field"><label for="pol-ph">${t("Clinic Phone", "هاتف العيادة")}</label><input class="input input-ltr" id="pol-ph" name="clinic_phone" value="${esc(s.clinic_phone || "")}"/></div>
            <div class="field"><label for="pol-ad">${t("Clinic Address", "العنوان")}</label><input class="input" id="pol-ad" name="clinic_address" value="${esc(s.clinic_address || "")}"/></div>
            <div class="field"><label for="pol-cu">${t("Currency", "العملة")}</label>
              <select class="select" id="pol-cu" name="currency">
                ${["USD", "EGP", "SAR", "AED", "EUR"].map((c) => `<option value="${c}" ${s.currency === c ? "selected" : ""}>${c}</option>`).join("")}
              </select>
            </div>
            <div class="field"><label for="pol-fe">${t("Consultation Fee", "رسوم الكشف")}</label><input class="input input-ltr" id="pol-fe" type="number" step="1" min="0" name="consultation_fee" value="${esc(s.consultation_fee || "85")}"/></div>
            <div class="field"><label for="pol-th">${t("High-Risk Threshold (0.10–0.95)", "عتبة الخطورة العالية (0.10–0.95)")}</label><input class="input input-ltr" id="pol-th" type="number" step="0.05" min="0.1" max="0.95" name="high_risk_threshold" value="${esc(s.high_risk_threshold || "0.55")}"/></div>
            <div class="field"><label for="pol-sm">${t("Automatic SMS Reminders", "تذكيرات SMS التلقائية")}</label>
              <select class="select" id="pol-sm" name="auto_sms_enabled">
                <option value="1" ${String(s.auto_sms_enabled) !== "0" ? "selected" : ""}>${t("Enabled", "مفعل")}</option>
                <option value="0" ${String(s.auto_sms_enabled) === "0" ? "selected" : ""}>${t("Disabled", "معطل")}</option>
              </select>
            </div>
            <div class="field span-full"><label for="pol-kw">${t("SEO Meta Keywords", "الكلمات المفتاحية لمحركات البحث")}</label><textarea class="textarea" id="pol-kw" name="seo_keywords">${esc(s.seo_keywords || "")}</textarea></div>
            <div class="field span-full"><button type="submit" class="btn btn-primary">${t("Save Policy Settings", "حفظ الإعدادات")}</button></div>
          </form>
        </section>
      `
							: `
        <div class="grid-2 animate-in">
          <section class="card-surface stack-md">
            <div class="card-header" style="margin-bottom:0;">
              <div>
                <h2>${t("No-Show Prevention ROI Simulator", "محاكي العائد المالي من تقليل الغياب")}</h2>
                <span class="card-header-sub">${t("Estimate monthly consultations and revenue recovered via SMS & backfill", "تقدير الزيارات المستردة والعائد الشهري المحفوظ")}</span>
              </div>
            </div>
            <div class="form-grid">
              <div class="field"><label for="roi-vol">${t("Monthly Visits", "المواعيد الشهرية")}</label><input class="input input-ltr" type="number" id="roi-vol" value="900" min="10"/></div>
              <div class="field"><label for="roi-base">${t("Baseline No-Show %", "نسبة الغياب الحالية %")}</label><input class="input input-ltr" type="number" id="roi-base" value="20" min="1" max="90"/></div>
              <div class="field span-full"><label for="roi-red">${t("Expected Reduction %", "نسبة التحسن المتوقعة %")}</label><input class="input input-ltr" type="number" id="roi-red" value="38" min="1" max="100"/></div>
            </div>
            <div id="roi-output" class="card-subtle" style="background:var(--brand-soft);"></div>
          </section>

          <section class="card-surface stack-md">
            <div class="card-header" style="margin-bottom:0;">
              <div>
                <h2>${t("Database Backup & Demo Reset", "النسخ الاحتياطي واستعادة بيانات العرض")}</h2>
                <span class="card-header-sub">${t("Export a full SQLite snapshot or restore clean baseline demo schedules", "تنزيل نسخة SQLite كاملة أو إعادة تهيئة مواعيد العرض التجريبي")}</span>
              </div>
            </div>
            <p class="muted-small">${t("Resetting demo records refreshes doctors, patients, active schedules, and waitlist entries anchored to today's date while keeping user accounts intact.", "تعمل إعادة الضبط على تحديث تواريخ المواعيد التجريبية وقوائم الانتظار لتتوافق مع تاريخ اليوم مع الحفاظ على حسابات المستخدمين.")}</p>
            <div class="btn-row" style="margin-top:auto;">
              <a class="btn btn-primary" href="/api/admin/backup.db" download>${ICONS.download} <span>${t("Download SQLite Backup", "تنزيل قاعدة البيانات")}</span></a>
              <button type="button" class="btn btn-soft-danger" id="reset-demo-btn">${t("Reset Demo Dataset", "إعادة ضبط بيانات العرض")}</button>
            </div>
          </section>
        </div>
      `
			}
    `;

		container
			.querySelector("#gov-new-user-btn")
			?.addEventListener("click", () => openCreateUserModal(doctors));

		container.querySelectorAll("[data-gtab]").forEach((btn) => {
			btn.addEventListener("click", () => {
				tab = btn.getAttribute("data-gtab");
				draw();
			});
		});

		container.querySelectorAll("[data-user-role]").forEach((sel) => {
			sel.addEventListener("change", async () => {
				const uid = sel.getAttribute("data-user-role");
				await api(`/api/admin/users/${uid}`, {
					method: "PATCH",
					body: { role: sel.value },
				});
				showToast(t("Role updated.", "تم تحديث الدور الوظيفي."), "success");
				await draw();
			});
		});

		container.querySelectorAll("[data-toggle-active]").forEach((btn) => {
			btn.addEventListener("click", async () => {
				const uid = btn.getAttribute("data-toggle-active");
				const nextActive = btn.getAttribute("data-next-active") === "1";
				await api(`/api/admin/users/${uid}`, {
					method: "PATCH",
					body: { is_active: nextActive },
				});
				showToast(
					t("Account status updated.", "تم تحديث حالة الحساب."),
					"success",
				);
				await draw();
			});
		});

		container.querySelectorAll("[data-reset-pw]").forEach((btn) => {
			btn.addEventListener("click", () => {
				const uid = Number(btn.getAttribute("data-reset-pw"));
				const u = users.find((x) => x.id === uid);
				if (u) openResetPasswordModal(u);
			});
		});

		container.querySelectorAll("[data-del-user]").forEach((btn) => {
			btn.addEventListener("click", async () => {
				await api(`/api/admin/users/${btn.getAttribute("data-del-user")}`, {
					method: "DELETE",
				});
				showToast(t("Account deleted.", "تم حذف الحساب."), "success");
				await draw();
			});
		});

		const runAuditFilter = () => {
			logQuery = container.querySelector("#audit-q")?.value || "";
			actionFilter = container.querySelector("#audit-action")?.value || "";
			draw();
		};
		container
			.querySelector("#audit-filter-btn")
			?.addEventListener("click", runAuditFilter);
		container.querySelector("#audit-q")?.addEventListener("keydown", (e) => {
			if (e.key === "Enter") runAuditFilter();
		});
		container
			.querySelector("#audit-reset-btn")
			?.addEventListener("click", () => {
				logQuery = "";
				actionFilter = "";
				draw();
			});

		container
			.querySelector("#policy-form")
			?.addEventListener("submit", async (e) => {
				e.preventDefault();
				const fd = new FormData(e.currentTarget);
				const body = Object.fromEntries(fd.entries());
				const res = await api("/api/admin/settings", { method: "PUT", body });
				state.settings = res.settings || state.settings;
				showToast(
					t("Policy settings saved.", "تم حفظ سياسات العيادة بنجاح."),
					"success",
				);
				await draw();
			});

		const updateRoi = () => {
			const box = container.querySelector("#roi-output");
			if (!box) return;
			const vol = Number(container.querySelector("#roi-vol")?.value || 900);
			const base =
				Number(container.querySelector("#roi-base")?.value || 20) / 100;
			const red =
				Number(container.querySelector("#roi-red")?.value || 38) / 100;
			const fee = Number(s.consultation_fee || 85);
			const savedVisits = Math.round(vol * base * red);
			const savedRev = Math.round(savedVisits * fee);
			const cur = s.currency || "USD";
			box.innerHTML = `
        <div class="grid-2">
          <div>
            <div class="muted-small">${t("Recovered Visits / Month", "الزيارات المستردة شهرياً")}</div>
            <div style="font-size:1.5rem;font-weight:800;color:var(--success-text);margin-top:0.125rem;">${numDisplay(savedVisits)}</div>
          </div>
          <div>
            <div class="muted-small">${t("Protected Monthly Value", "العائد المالي المحفوظ شهرياً")}</div>
            <div style="font-size:1.5rem;font-weight:800;color:var(--brand-primary);margin-top:0.125rem;">${numDisplay(`${savedRev.toLocaleString()} ${cur}`)}</div>
          </div>
        </div>
      `;
		};
		["#roi-vol", "#roi-base", "#roi-red"].forEach((id) => {
			container.querySelector(id)?.addEventListener("input", updateRoi);
		});
		updateRoi();

		container
			.querySelector("#reset-demo-btn")
			?.addEventListener("click", () => {
				openModal({
					title: t(
						"Restore Baseline Demo Dataset?",
						"استعادة بيانات العرض الافتراضية؟",
					),
					subtitle: t(
						"Refreshes sample schedules anchored to today while keeping accounts active.",
						"يعيد تهيئة المواعيد والمرضى التجريبيين بتاريخ اليوم مع الحفاظ على الحسابات.",
					),
					bodyHtml: `<p class="muted-small">${t("Any custom test appointments created during this session will be replaced with clean demonstration records.", "سيتم استبدال أي مواعيد تجريبية مضافة خلال الجلسة بالبيانات الأساسية المنظمة.")}</p>`,
					footerHtml: `
            <button type="button" class="btn btn-secondary" id="rd-cancel">${t("Keep Current Data", "إلغاء")}</button>
            <button type="button" class="btn btn-danger" id="rd-confirm">${t("Confirm Reset", "تأكيد الاستعادة")}</button>
          `,
					onMount: (dlg) => {
						dlg
							.querySelector("#rd-cancel")
							?.addEventListener("click", closeModal);
						dlg
							.querySelector("#rd-confirm")
							?.addEventListener("click", async () => {
								await api("/api/admin/reset-demo", { method: "POST" });
								closeModal();
								showToast(
									t(
										"Demo dataset restored.",
										"تمت استعادة البيانات الافتراضية بنجاح.",
									),
									"success",
								);
								await draw();
							});
					},
				});
			});
	}

	await draw();
}

/* ======================== 2. PATIENT SELF-SERVICE PORTAL ======================== */
export async function renderPatientPortalView(container) {
	let tab = "upcoming";
	let slots = [];
	let searchDocId = state.public_doctors?.[0]?.id || 1;
	let searchDate = todayIso(1);
	let searchTod = "any";
	let searchReason = "";
	let slotsInitialized = false;

	async function loadSmartSlots() {
		if (!searchDocId) return;
		try {
			const res = await api("/api/optimizer/recommend", {
				method: "POST",
				body: {
					doctor_id: searchDocId,
					preferred_date: searchDate,
					preferred_time_of_day: searchTod,
					horizon_days: 5,
				},
			});
			slots = (res.slots || []).map((s) => ({
				...s,
				_doctor_id: searchDocId,
				_reason: searchReason || t("Outpatient consultation", "استشارة طبية"),
			}));
		} catch {
			slots = [];
		}
	}

	function openJoinWaitlistModal() {
		openModal({
			title: t("Join Priority Waitlist", "طلب الانضمام لقائمة الانتظار"),
			subtitle: t(
				"We notify and match you when an earlier slot opens in your chosen specialty.",
				"سيتم إشعارك وترشيحك تلقائياً عند توفر موعد مبكر في التخصص المختار.",
			),
			bodyHtml: `
        <form id="p-wait-form" class="stack-sm">
          <div class="field">
            <label for="pw-spec">${t("Preferred Specialty", "التخصص المطلوب")}</label>
            <select class="select" id="pw-spec" name="preferred_specialization">
              <option value="">${t("Any Specialty", "أي تخصص")}</option>
              ${SPECIALTIES.map((sp) => `<option value="${sp.key}">${t(sp.en, sp.ar)}</option>`).join("")}
            </select>
          </div>
          <div class="field">
            <label for="pw-date">${t("Preferred Date", "التاريخ المفضل")}</label>
            <input class="input input-ltr" id="pw-date" type="date" name="preferred_date" value="${todayIso(1)}"/>
          </div>
          <div class="field">
            <label for="pw-notes">${t("Notes (optional)", "ملاحظات إضافية")}</label>
            <input class="input" id="pw-notes" name="notes"/>
          </div>
        </form>
      `,
			footerHtml: `
        <button type="button" class="btn btn-secondary" id="pw-cancel">${t("Cancel", "إلغاء")}</button>
        <button type="submit" form="p-wait-form" class="btn btn-primary" id="pw-submit">${t("Join Waitlist", "تأكيد الطلب")}</button>
      `,
			onMount: (dlg) => {
				dlg.querySelector("#pw-cancel")?.addEventListener("click", closeModal);
				dlg
					.querySelector("#p-wait-form")
					?.addEventListener("submit", async (e) => {
						e.preventDefault();
						const submitBtn = dlg.querySelector("#pw-submit") || e.submitter;
						await withButtonLock(submitBtn, async () => {
							const fd = new FormData(e.currentTarget);
							await api("/api/waitlist", {
								method: "POST",
								body: {
									preferred_specialization: fd.get("preferred_specialization"),
									preferred_date: fd.get("preferred_date"),
									priority: "normal",
									notes: fd.get("notes"),
								},
							});
							closeModal();
							tab = "waitlist";
							showToast(
								t("Added to priority waitlist.", "تمت إضافتك لقائمة الانتظار."),
								"success",
							);
							await draw();
						});
					});
			},
		});
	}

	async function draw() {
		if (tab === "book" && !slotsInitialized) {
			slotsInitialized = true;
			await loadSmartSlots();
		}

		const [apptsRes, waitRes] = await Promise.all([
			api("/api/appointments"),
			api("/api/waitlist"),
		]);
		const appts = apptsRes.appointments || [];
		const waitlist = waitRes.waitlist || [];
		const todayStr = todayIso(0);
		const upcoming = appts.filter(
			(a) =>
				a.appointment_date >= todayStr &&
				["scheduled", "confirmed"].includes(a.status),
		);
		const history = appts.filter((a) => !upcoming.some((u) => u.id === a.id));

		const clinicName =
			(state.lang === "ar"
				? state.settings.clinic_name_ar
				: state.settings.clinic_name) || "MediOptima AI";

		const actionsHtml = `
      <button type="button" class="btn btn-secondary btn-sm" id="ptl-join-wait-btn">${ICONS.plus} <span>${t("Join Waitlist", "قائمة الانتظار")}</span></button>
      ${tab !== "book" ? `<button type="button" class="btn btn-primary btn-sm" id="ptl-book-cta">${ICONS.plus} <span>${t("Book New Visit", "حجز موعد جديد")}</span></button>` : ""}
    `;

		container.innerHTML = `
      ${renderPageHeader({
				title: t("Patient Health Portal", "بوابة المريض الذكية"),
				desc: t(
					"View upcoming visits, download your digital appointment pass, or book a conflict-free consultation.",
					"استعرض مواعيدك القادمة، وحمّل تذكرة الموعد الرقمية، أو احجز موعداً جديداً بلا تعارض.",
				),
				actionsHtml,
			})}

      <div class="tabs-bar" role="tablist" aria-label="${t("Patient portal sections", "أقسام بوابة المريض")}">
        <button type="button" role="tab" aria-selected="${tab === "upcoming"}" class="tab-btn ${tab === "upcoming" ? "is-active" : ""}" data-ptl="upcoming">
          ${t("My Visits & Passes", "مواعيدي والتذاكر")}<span class="tab-count">${upcoming.length}</span>
        </button>
        <button type="button" role="tab" aria-selected="${tab === "book"}" class="tab-btn ${tab === "book" ? "is-active" : ""}" data-ptl="book">
          ${t("Smart Self-Booking", "حجز موعد جديد")}
        </button>
        <button type="button" role="tab" aria-selected="${tab === "waitlist"}" class="tab-btn ${tab === "waitlist" ? "is-active" : ""}" data-ptl="waitlist">
          ${t("Waitlist Requests", "طلبات الانتظار")}<span class="tab-count">${waitlist.length}</span>
        </button>
      </div>

      ${
				tab === "upcoming"
					? `
        <div class="stack-lg animate-in">
          ${
						upcoming.length === 0
							? `
            <section class="card-surface">
              <div class="empty-state">
                <div class="empty-state-icon">${ICONS.appointments}</div>
                <strong>${t("You have no upcoming scheduled visits", "لا توجد لديك مواعيد قادمة مجدولة حالياً")}</strong>
                <p>${t("Browse AI-ranked conflict-free times to book your next consultation.", "استعرض الأوقات المتاحة والمرتبة ذكياً لحجز استشارتك القادمة.")}</p>
                <div style="margin-top:0.5rem;">
                  <button type="button" class="btn btn-primary btn-sm" id="ptl-empty-book">${ICONS.plus} <span>${t("Book a Visit", "حجز موعد جديد")}</span></button>
                </div>
              </div>
            </section>
          `
							: `
            <div class="grid-2">
              ${upcoming
								.map(
									(a) => `
                <article class="digital-pass">
                  <div class="digital-pass-head">
                    <div>
                      <span class="digital-pass-id">${esc(clinicName)} · ${ltr(`PASS #OPT-${String(a.id).padStart(4, "0")}`)}</span>
                      <strong style="font-size:1.05rem;">${esc(a.doctor_name)}</strong>
                    </div>
                    ${statusPill(a.status, a.status_label)}
                  </div>
                  <div class="digital-pass-body">
                    <div class="pass-meta-grid">
                      <div class="pass-field"><small>${t("Specialty", "التخصص")}</small><strong>${esc(a.specialty_label)}</strong></div>
                      <div class="pass-field"><small>${t("Date", "التاريخ")}</small><strong>${ltr(a.appointment_date)}</strong></div>
                      <div class="pass-field"><small>${t("Time Window", "التوقيت")}</small><strong>${ltrRange(a.appointment_time, a.end_time)}</strong></div>
                      <div class="pass-field"><small>${t("Confirmation", "جاهزية الموعد")}</small>${riskPill(a.risk_category, a.risk_label)}</div>
                    </div>
                    <div class="pass-qr-box" aria-hidden="true">${renderQrSvg(a.id)}</div>
                  </div>
                  <div class="digital-pass-foot">
                    <div class="btn-row">
                      <a class="btn btn-primary btn-sm" href="/api/appointments/${a.id}/pass.html" download>${ICONS.download} <span>${t("Download Pass", "تنزيل التذكرة")}</span></a>
                      <a class="btn btn-secondary btn-sm" href="/api/appointments/${a.id}/invite.ics" download>${ICONS.download} <span>${t("Calendar", "التقويم")} ${ltr(".ics")}</span></a>
                    </div>
                    <button type="button" class="btn btn-soft-danger btn-sm" data-p-cancel="${a.id}">${t("Cancel Visit", "إلغاء الموعد")}</button>
                  </div>
                </article>
              `,
								)
								.join("")}
            </div>
          `
					}

          <section class="table-card">
            <div class="table-toolbar">
              <div>
                <h2>${t("Visit History", "سجل الزيارات السابقة")}</h2>
                <span class="card-header-sub">${t("Completed and cancelled appointments", "المواعيد المكتملة أو الملغاة سابقاً")}</span>
              </div>
            </div>
            ${renderTable({
							columns: [
								{
									key: "appointment_date",
									label: t("Date", "التاريخ"),
									render: (a) => ltr(a.appointment_date),
								},
								{
									key: "appointment_time",
									label: t("Time", "الوقت"),
									render: (a) => ltr(a.appointment_time),
								},
								{
									key: "doctor_name",
									label: t("Physician", "الطبيب"),
									render: (a) => `<div class="cell-primary">${esc(a.doctor_name)}</div>`,
								},
								{ key: "specialty_label", label: t("Specialty", "التخصص") },
								{
									key: "status_label",
									label: t("Status", "الحالة"),
									render: (a) => statusPill(a.status, a.status_label),
								},
							],
							rows: history,
							emptyText: t(
								"No past visit records yet.",
								"لا يوجد سجل زيارات سابقة بعد.",
							),
						})}
          </section>
        </div>
      `
					: tab === "book"
						? `
        <div class="grid-asymmetric animate-in">
          <section class="card-surface">
            <div class="card-header"><h2>${t("Consultation Preferences", "تفضيلات الموعد")}</h2></div>
            <form id="p-find-slots" class="stack-sm">
              <div class="field">
                <label for="pb-doc">${t("Physician", "الطبيب")}</label>
                <select class="select" id="pb-doc" name="doctor_id">
                  ${(state.public_doctors || []).map((d) => `<option value="${d.id}" ${d.id === searchDocId ? "selected" : ""}>${esc(d.name)} (${esc(d.specialization_label)})</option>`).join("")}
                </select>
              </div>
              <div class="field">
                <label for="pb-date">${t("Preferred Date", "التاريخ المفضل")}</label>
                <input class="input input-ltr" id="pb-date" type="date" name="preferred_date" value="${esc(searchDate)}"/>
              </div>
              <div class="field">
                <label for="pb-tod">${t("Preferred Period", "الفترة المفضلة")}</label>
                <select class="select" id="pb-tod" name="preferred_time_of_day">
                  <option value="any" ${searchTod === "any" ? "selected" : ""}>${t("Any Time", "أي وقت")}</option>
                  <option value="morning" ${searchTod === "morning" ? "selected" : ""}>${t("Morning", "صباحاً")}</option>
                  <option value="afternoon" ${searchTod === "afternoon" ? "selected" : ""}>${t("Afternoon", "مساءً")}</option>
                </select>
              </div>
              <div class="field">
                <label for="pb-reason">${t("Reason for Visit", "سبب الزيارة")}</label>
                <input class="input" id="pb-reason" name="reason" value="${esc(searchReason)}" placeholder="${t("Routine checkup", "فحص دوري / استشارة")}"/>
              </div>
              <button type="submit" class="btn btn-primary" style="width:100%;">${t("Update Available Slots", "تحديث الفترات المتاحة")}</button>
            </form>
          </section>

          <section class="stack-md">
            <div style="display:flex;align-items:center;justify-content:space-between;gap:0.75rem;">
              <h2 style="font-size:1rem;font-weight:700;">${t("Available Conflict-Free Times", "الفترات المتاحة للحجز الفوري")}</h2>
              <span class="muted-small">${slots.length} ${t("available", "متاح")}</span>
            </div>
            <div id="p-slots-results">
              ${
								slots.length === 0
									? `<div class="card-surface"><div class="empty-state"><div class="empty-state-icon">${ICONS.appointments}</div><strong>${t("No open slots on this date range", "لا توجد أوقات متاحة في هذا التاريخ")}</strong><p>${t("Try choosing another physician or date.", "جرّب اختيار تاريخ آخر أو طبيب آخر.")}</p></div></div>`
									: `
                <div class="op-grid">
                  ${slots
										.map(
											(s, idx) => `
                    <article class="op-card">
                      <div>
                        <div style="display:flex;align-items:center;justify-content:space-between;gap:0.5rem;">
                          <div>
                            <div class="cell-primary">${ltr(s.date)}</div>
                            <div class="cell-sub">${ltrRange(s.start_time, s.end_time)}</div>
                          </div>
                          <span class="pill-badge pill-success">${ltrScore(s.score, 100)}</span>
                        </div>
                        ${formatReasonChips(s.breakdown || s.tod_label)}
                      </div>
                      <button type="button" class="btn btn-primary btn-sm" style="width:100%;" data-p-book="${idx}">${t("Confirm Booking", "تأكيد الحجز فوراً")}</button>
                    </article>
                  `,
										)
										.join("")}
                </div>
              `
							}
            </div>
          </section>
        </div>
      `
						: `
        <section class="table-card animate-in">
          <div class="table-toolbar">
            <div>
              <h2>${t("My Priority Waitlist Requests", "طلباتي في قائمة الانتظار")}</h2>
              <span class="card-header-sub">${t("Automatic alerts when earlier slots become available", "ترشيح تلقائي عند توفر موعد مبكر")}</span>
            </div>
          </div>
          ${renderTable({
						columns: [
							{ key: "specialty_label", label: t("Specialty", "التخصص") },
							{
								key: "preferred_date",
								label: t("Target Date", "التاريخ المفضل"),
								render: (w) =>
									w.preferred_date
										? ltr(w.preferred_date)
										: `<span class="muted-small">${t("Any", "مرن")}</span>`,
							},
							{
								key: "status_label",
								label: t("Status", "الحالة"),
								render: (w) => statusPill(w.status, w.status_label),
							},
							{
								key: "del",
								label: t("Actions", "الإجراءات"),
								render: (w) =>
									`<button type="button" class="btn btn-soft-danger btn-sm" data-p-delwait="${w.id}">${t("Withdraw", "سحب الطلب")}</button>`,
							},
						],
						rows: waitlist,
						emptyText: t(
							"You have no active waitlist requests.",
							"لا توجد لديك طلبات نشطة في قائمة الانتظار.",
						),
						emptyActionHtml: `<button type="button" class="btn btn-secondary btn-sm" id="ptl-empty-wait">${ICONS.plus} <span>${t("Join Waitlist", "طلب الانضمام لقائمة الانتظار")}</span></button>`,
					})}
        </section>
      `
			}
    `;

		container
			.querySelector("#ptl-join-wait-btn")
			?.addEventListener("click", openJoinWaitlistModal);
		container
			.querySelector("#ptl-empty-wait")
			?.addEventListener("click", openJoinWaitlistModal);

		container.querySelector("#ptl-book-cta")?.addEventListener("click", () => {
			tab = "book";
			draw();
		});
		container
			.querySelector("#ptl-empty-book")
			?.addEventListener("click", () => {
				tab = "book";
				draw();
			});

		container.querySelectorAll("[data-ptl]").forEach((btn) => {
			btn.addEventListener("click", () => {
				tab = btn.getAttribute("data-ptl");
				draw();
			});
		});

		container.querySelectorAll("[data-p-cancel]").forEach((btn) => {
			btn.addEventListener("click", async () => {
				await api(
					`/api/appointments/${btn.getAttribute("data-p-cancel")}/status`,
					{
						method: "PATCH",
						body: { status: "cancelled" },
					},
				);
				showToast(t("Appointment cancelled.", "تم إلغاء الموعد."), "info");
				await draw();
			});
		});

		container
			.querySelector("#p-find-slots")
			?.addEventListener("submit", async (e) => {
				e.preventDefault();
				const fd = new FormData(e.currentTarget);
				searchDocId = Number(fd.get("doctor_id"));
				searchDate = String(fd.get("preferred_date"));
				searchTod = String(fd.get("preferred_time_of_day"));
				searchReason = String(fd.get("reason") || "");
				await loadSmartSlots();
				await draw();
			});

		container.querySelectorAll("[data-p-book]").forEach((btn) => {
			btn.addEventListener("click", async () => {
				const s = slots[Number(btn.getAttribute("data-p-book"))];
				if (!s) return;
				await withButtonLock(btn, async () => {
					await api("/api/appointments", {
						method: "POST",
						body: {
							doctor_id: s._doctor_id || searchDocId,
							appointment_date: s.date,
							appointment_time: s.start_time,
							reason_for_visit:
								s._reason || t("Outpatient consultation", "استشارة طبية"),
							sms_sent: true,
						},
					});
					slots = [];
					slotsInitialized = false;
					tab = "upcoming";
					showToast(
						t(
							"Appointment confirmed. Your digital pass is ready.",
							"تم تأكيد حجزك بنجاح وتذكرتك الرقمية جاهزة.",
						),
						"success",
					);
					await draw();
				});
			});
		});

		container.querySelectorAll("[data-p-delwait]").forEach((btn) => {
			btn.addEventListener("click", async () => {
				await api(`/api/waitlist/${btn.getAttribute("data-p-delwait")}`, {
					method: "DELETE",
				});
				showToast(t("Removed from waitlist.", "تم سحب الطلب."), "info");
				await draw();
			});
		});
	}

	await draw();
}
