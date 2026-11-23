/**
 * Core Operational Views:
 * 1. Executive Operations Dashboard
 * 2. Patients Registry (with modal intake, edit & visit history)
 * 3. Doctors, Shifts & Blocked Windows (with modal provisioning & Bidi-safe times)
 */
import {
	bindChartTooltips,
	renderAreaLineChart,
	renderDonutChart,
	renderGroupedWaitBars,
	renderHorizontalBars,
} from "./charts.js?v=3.2";
import {
	api,
	closeModal,
	DAYS_LIST,
	esc,
	ICONS,
	ltr,
	ltrRange,
	numDisplay,
	openModal,
	renderPageHeader,
	renderTable,
	riskPill,
	showToast,
	SPECIALTIES,
	state,
	statusPill,
	t,
	todayIso,
	withButtonLock,
} from "./i18n.js?v=3.2";

/* ======================== 1. EXECUTIVE DASHBOARD ======================== */
export async function renderDashboardView(container, navigate) {
	const data = await api("/api/dashboard");
	const { kpis, alerts, charts } = data;
	const canEdit = ["admin", "doctor", "receptionist"].includes(
		state.user?.role,
	);

	const delayMarkup =
		alerts.delayed_docs && alerts.delayed_docs.length > 0
			? `<div class="delay-chip-list">${alerts.delayed_docs
					.map(
						(d) =>
							`<span class="delay-chip"><span>${esc(d.name)}</span> <strong>${ltr(`+${d.delay}m`)}</strong></span>`,
					)
					.join("")}</div>`
			: `<p>${t("All physician tracks are running on schedule.", "جميع العيادات تعمل في موعدها المحدد دون تأخير.")}</p>`;

	const headerActions = `
    <a class="btn btn-secondary btn-sm" href="/api/appointments/export.csv" download>${ICONS.download} <span>${t("Export CSV", "تصدير CSV")}</span></a>
    ${
			state.allowed_routes.includes("appointments")
				? `<button type="button" class="btn btn-primary btn-sm" id="dash-go-appointments">${ICONS.appointments} <span>${t("View Schedule", "جدول المواعيد")}</span></button>`
				: ""
		}
  `;

	container.innerHTML = `
    ${renderPageHeader({
			title: t("Executive Operations", "غرفة العمليات التنفيذية"),
			desc: t(
				"Live outpatient capacity, attendance risk interventions, queue telemetry, and cancellation backfill status.",
				"متابعة حية لسعة العيادات، وتنبيهات التنبؤ بالغياب، وأوقات الانتظار، وتعويض الإلغاءات.",
			),
			actionsHtml: headerActions,
		})}

    <section class="kpi-grid animate-in" aria-label="${t("Key clinic metrics", "المؤشرات الرئيسية")}">
      <div class="kpi-card">
        <div class="kpi-top">
          <span>${t("Registered Patients", "إجمالي المرضى")}</span>
          <span class="kpi-icon tone-brand" aria-hidden="true">${ICONS.patients}</span>
        </div>
        <div class="kpi-value">${numDisplay(kpis.total_patients)}</div>
        <div class="kpi-sub">${t("Active patient profiles", "ملف طبي نشط")}</div>
      </div>

      <div class="kpi-card">
        <div class="kpi-top">
          <span>${t("Today's Visits", "مواعيد اليوم")}</span>
          <span class="kpi-icon tone-brand" aria-hidden="true">${ICONS.appointments}</span>
        </div>
        <div class="kpi-value">${numDisplay(kpis.today_total)}</div>
        <div class="kpi-sub">${esc(kpis.active_visits_label)}</div>
      </div>

      <div class="kpi-card">
        <div class="kpi-top">
          <span>${t("Clinic Utilization", "نسبة الإشغال")}</span>
          <span class="kpi-icon tone-success" aria-hidden="true">${ICONS.doctors}</span>
        </div>
        <div class="kpi-value">${numDisplay(`${kpis.utilization_pct}%`)}</div>
        <div class="kpi-sub">${numDisplay(kpis.total_doctors)} ${t("active physicians", "أطباء بالخدمة")}</div>
      </div>

      <div class="kpi-card">
        <div class="kpi-top">
          <span>${t("Avg. Queue Wait", "متوسط الانتظار")}</span>
          <span class="kpi-icon tone-warning" aria-hidden="true">${ICONS.waiting}</span>
        </div>
        <div class="kpi-value">${esc(kpis.avg_wait_label)}</div>
        <div class="kpi-sub">${numDisplay(kpis.waitlist_count)} ${t("on priority waitlist", "بقائمة الانتظار")}</div>
      </div>

      <div class="kpi-card">
        <div class="kpi-top">
          <span>${t("No-Show Rate", "معدل الغياب")}</span>
          <span class="kpi-icon tone-danger" aria-hidden="true">${ICONS.prediction}</span>
        </div>
        <div class="kpi-value">${numDisplay(`${kpis.noshow_rate}%`)}</div>
        <div class="kpi-sub">${t("Protected value:", "عائد محفوظ:")} <strong>${ltr(kpis.estimated_saved)}</strong></div>
      </div>
    </section>

    <section class="alerts-grid animate-in" aria-label="${t("Operational triage signals", "تنبيهات التشغيل الفورية")}">
      <article class="alert-panel">
        <div>
          <div class="alert-head">
            <strong>${t("Cancellation Backfill", "تعويض المواعيد الملغاة")}</strong>
            <span class="pill-badge ${alerts.open_cancelled_count > 0 ? "pill-warning" : "pill-success"}">
              <span class="pill-dot" aria-hidden="true"></span>
              ${
								alerts.open_cancelled_count > 0
									? `${alerts.open_cancelled_count} ${t("Open", "شاغر")}`
									: t("Clear", "مكتمل")
							}
            </span>
          </div>
          ${
						alerts.open_cancelled_count > 0 && alerts.first_open
							? `<p>${t("Next open window:", "أقرب فترة شاغرة:")}</p><div class="delay-chip-list"><span class="delay-chip"><span>${esc(alerts.first_open.doctor_name)}</span> <strong>${ltr(`${alerts.first_open.date} · ${alerts.first_open.time}`)}</strong></span></div>`
							: `<p>${t("No unallocated cancelled windows waiting for backfill.", "لا توجد مواعيد ملغاة شاغرة بانتظار التسكين حالياً.")}</p>`
					}
        </div>
        <div class="alert-footer">
          ${
						state.allowed_routes.includes("optimizer")
							? `<button type="button" class="btn btn-secondary btn-sm" id="dash-go-optimizer">${t("Open Slot Optimizer", "فتح مُحسِّن التعويض")}</button>`
							: ""
					}
        </div>
      </article>

      <article class="alert-panel">
        <div>
          <div class="alert-head">
            <strong>${t("High-Risk Attendance", "مراقبة مخاطر التغيّب")}</strong>
            <span class="pill-badge ${alerts.unnotified_high_risk_count > 0 ? "pill-danger" : "pill-success"}">
              <span class="pill-dot" aria-hidden="true"></span>
              ${
								alerts.unnotified_high_risk_count > 0
									? `${alerts.unnotified_high_risk_count} ${t("Pending SMS", "بانتظار تأكيد")}`
									: t("Confirmed", "مؤكد")
							}
            </span>
          </div>
          <p>
            ${
							alerts.unnotified_high_risk_count > 0
								? `${alerts.unnotified_high_risk_count} ${t("upcoming high-risk visit(s) still require SMS confirmation.", "زيارة عالية الخطورة لم يُرسل لها تذكير SMS بعد.")}`
								: t(
										"Every upcoming high-risk visit has received SMS confirmation.",
										"جميع الزيارات عالية الخطورة تم إرسال تذكير SMS لها.",
									)
						}
          </p>
        </div>
        <div class="alert-footer">
          ${
						canEdit && alerts.unnotified_high_risk_count > 0
							? `<button type="button" class="btn btn-primary btn-sm" id="dash-bulk-sms">${t("Send Bulk SMS & Re-Score", "إرسال SMS وإعادة التقييم")}</button>`
							: state.allowed_routes.includes("prediction")
								? `<button type="button" class="btn btn-secondary btn-sm" id="dash-go-prediction">${t("Inspect Risk Audit", "مراجعة تدقيق الغياب")}</button>`
								: ""
					}
        </div>
      </article>

      <article class="alert-panel">
        <div>
          <div class="alert-head">
            <strong>${t("Live Clinic Delays", "تأخير العيادات اللحظي")}</strong>
            <span class="pill-badge ${alerts.delayed_docs?.length ? "pill-warning" : "pill-success"}">
              <span class="pill-dot" aria-hidden="true"></span>
              ${
								alerts.delayed_docs?.length
									? `${alerts.delayed_docs.length} ${t("Delayed", "تأخير")}`
									: t("On Time", "منتظم")
							}
            </span>
          </div>
          ${delayMarkup}
        </div>
        <div class="alert-footer">
          ${
						state.allowed_routes.includes("waiting")
							? `<button type="button" class="btn btn-secondary btn-sm" id="dash-go-waiting">${t("Manage Live Queue", "إدارة الطابور")}</button>`
							: ""
					}
        </div>
      </article>
    </section>

    <div class="grid-2 section-gap animate-in">
      <section class="card-surface">
        <div class="card-header">
          <div>
            <h2>${t("Appointment Status Mix", "توزيع حالات المواعيد")}</h2>
            <span class="card-header-sub">${t("Breakdown across all recorded consultations", "نسب المواعيد المجدولة والمؤكدة والمكتملة")}</span>
          </div>
        </div>
        ${renderDonutChart(charts.status_chart, t("No appointments yet", "لا توجد مواعيد"))}
      </section>

      <section class="card-surface">
        <div class="card-header">
          <div>
            <h2>${t("Attendance Risk Tiers", "مستويات خطورة التغيّب")}</h2>
            <span class="card-header-sub">${t("Stratified by HistGradientBoosting probability", "تصنيف الذكاء الاصطناعي لاحتمالية عدم الحضور")}</span>
          </div>
        </div>
        ${renderDonutChart(charts.risk_chart, t("No risk data", "لا توجد بيانات"))}
      </section>
    </div>

    <div class="grid-2 section-gap animate-in">
      <section class="card-surface">
        <div class="card-header">
          <div>
            <h2>${t("Daily Appointment Volume", "حجم المواعيد اليومي")}</h2>
            <span class="card-header-sub">${t("Scheduled visits per consultation date", "عدد الزيارات الموزعة زمنياً")}</span>
          </div>
        </div>
        ${renderAreaLineChart(charts.daily_volume, { color: "#0369a1" })}
      </section>

      <section class="card-surface">
        <div class="card-header">
          <div>
            <h2>${t("Physician Consultation Load", "توزيع أحمال الأطباء")}</h2>
            <span class="card-header-sub">${t("Total visits assigned per clinician", "إجمالي المواعيد المسندة لكل طبيب")}</span>
          </div>
        </div>
        ${renderHorizontalBars(charts.doctor_workload, "#0369a1")}
      </section>
    </div>

    <section class="card-surface animate-in">
      <div class="card-header">
        <div>
          <h2>${t("Physician Delay vs. Projected Queue Wait", "مقارنة تأخير الطبيب ومتوسط الانتظار المتوقع")}</h2>
          <span class="card-header-sub">${t("Live clinician offset compared against total patient wait minutes", "أثر تأخير العيادة المباشر على زمن انتظار المريض")}</span>
        </div>
      </div>
      ${renderGroupedWaitBars(charts.doctor_wait_profile, t("Doctor Delay", "تأخير الطبيب"), t("Projected Wait", "الانتظار المتوقع"))}
    </section>
  `;

	bindChartTooltips(container);

	container
		.querySelector("#dash-go-appointments")
		?.addEventListener("click", () => navigate("appointments"));
	container
		.querySelector("#dash-go-optimizer")
		?.addEventListener("click", () => navigate("optimizer"));
	container
		.querySelector("#dash-go-prediction")
		?.addEventListener("click", () => navigate("prediction"));
	container
		.querySelector("#dash-go-waiting")
		?.addEventListener("click", () => navigate("waiting"));

	container
		.querySelector("#dash-bulk-sms")
		?.addEventListener("click", async (e) => {
			const btn = e.currentTarget;
			btn.disabled = true;
			try {
				const res = await api("/api/dashboard/bulk-sms", { method: "POST" });
				showToast(
					t(
						`Sent SMS & re-scored ${res.updated} visit(s).`,
						`تم إرسال الرسائل وإعادة تقييم ${res.updated} موعد.`,
					),
					"success",
				);
				await renderDashboardView(container, navigate);
			} finally {
				btn.disabled = false;
			}
		});
}

/* ======================== 2. PATIENTS REGISTRY ======================== */
export async function renderPatientsView(container) {
	let query = "";
	let patients = [];
	const isStaffEdit = ["admin", "receptionist"].includes(state.user?.role);
	const canEditRecord = ["admin", "receptionist", "doctor"].includes(
		state.user?.role,
	);
	const canDelete = state.user?.role === "admin";

	async function loadPatients() {
		const res = await api(`/api/patients?q=${encodeURIComponent(query)}`);
		patients = res.patients || [];
	}

	function patientFormFields(p = null) {
		return `
      <div class="field">
        <label for="pf-fname">${t("First Name", "الاسم الأول")}</label>
        <input class="input" id="pf-fname" name="first_name" required value="${esc(p?.first_name || "")}"/>
      </div>
      <div class="field">
        <label for="pf-lname">${t("Last Name", "اسم العائلة")}</label>
        <input class="input" id="pf-lname" name="last_name" required value="${esc(p?.last_name || "")}"/>
      </div>
      <div class="field">
        <label for="pf-gender">${t("Gender", "النوع")}</label>
        <select class="select" id="pf-gender" name="gender">
          <option value="F" ${p?.gender === "F" ? "selected" : ""}>${t("Female", "أنثى")}</option>
          <option value="M" ${p?.gender === "M" ? "selected" : ""}>${t("Male", "ذكر")}</option>
        </select>
      </div>
      <div class="field">
        <label for="pf-age">${t("Age", "العمر")}</label>
        <input class="input input-ltr" id="pf-age" type="number" name="age" min="0" max="120" value="${p?.age ?? 35}"/>
      </div>
      <div class="field">
        <label for="pf-phone">${t("Phone Number", "رقم الهاتف")}</label>
        <input class="input input-ltr" id="pf-phone" name="phone" required placeholder="+20-100-555-0144" value="${esc(p?.phone || "")}"/>
      </div>
      <div class="field">
        <label for="pf-email">${t("Email Address", "البريد الإلكتروني")}</label>
        <input class="input" id="pf-email" name="email" type="email" value="${esc(p?.email || "")}"/>
      </div>
      <div class="field span-full">
        <label>${t("Clinical Factors & Reminders", "العوامل السريرية والتنبيهات")}</label>
        <div class="check-row">
          <label class="check-item"><input type="checkbox" name="hypertension" ${p?.hypertension ? "checked" : ""}/> ${t("Hypertension", "ضغط الدم")}</label>
          <label class="check-item"><input type="checkbox" name="diabetes" ${p?.diabetes ? "checked" : ""}/> ${t("Diabetes", "السكري")}</label>
          <label class="check-item"><input type="checkbox" name="alcoholism" ${p?.alcoholism ? "checked" : ""}/> ${t("Alcoholism", "الكحول")}</label>
          <label class="check-item"><input type="checkbox" name="disability" ${p?.disability ? "checked" : ""}/> ${t("Disability", "إعاقة")}</label>
          <label class="check-item"><input type="checkbox" name="scholarship" ${p?.scholarship ? "checked" : ""}/> ${t("Social Aid", "دعم اجتماعي")}</label>
          <label class="check-item"><input type="checkbox" name="sms_reminder" ${p === null || p?.sms_reminder ? "checked" : ""}/> ${t("SMS Opt-In", "تفعيل رسائل SMS")}</label>
        </div>
      </div>
      <div class="field span-full">
        <label for="pf-notes">${t("Clinical Notes", "ملاحظات سريرية")}</label>
        <textarea class="textarea" id="pf-notes" name="notes">${esc(p?.notes || "")}</textarea>
      </div>
    `;
	}

	function extractPatientPayload(fd) {
		return {
			first_name: fd.get("first_name"),
			last_name: fd.get("last_name"),
			gender: fd.get("gender"),
			age: Number(fd.get("age") || 35),
			phone: fd.get("phone"),
			email: fd.get("email"),
			hypertension: fd.get("hypertension") === "on",
			diabetes: fd.get("diabetes") === "on",
			alcoholism: fd.get("alcoholism") === "on",
			disability: fd.get("disability") === "on",
			scholarship: fd.get("scholarship") === "on",
			sms_reminder: fd.get("sms_reminder") === "on",
			notes: fd.get("notes"),
		};
	}

	function openCreatePatientModal() {
		openModal({
			title: t("Register New Patient", "تسجيل مريض جديد"),
			subtitle: t(
				"Create an outpatient profile with demographic and attendance risk indicators.",
				"إنشاء ملف طبي جديد للمريض مع عوامل التقييم السريري.",
			),
			bodyHtml: `<form id="create-patient-form" class="form-grid">${patientFormFields(null)}</form>`,
			footerHtml: `
        <button type="button" class="btn btn-secondary" id="cp-cancel">${t("Cancel", "إلغاء")}</button>
        <button type="submit" form="create-patient-form" class="btn btn-primary" id="cp-submit">${t("Register Patient", "حفظ ملف المريض")}</button>
      `,
			onMount: (dlg) => {
				dlg.querySelector("#cp-cancel")?.addEventListener("click", closeModal);
				dlg
					.querySelector("#create-patient-form")
					?.addEventListener("submit", async (e) => {
						e.preventDefault();
						const submitBtn = dlg.querySelector("#cp-submit") || e.submitter;
						await withButtonLock(submitBtn, async () => {
							const fd = new FormData(e.currentTarget);
							await api("/api/patients", {
								method: "POST",
								body: extractPatientPayload(fd),
							});
							closeModal();
							showToast(
								t("Patient registered.", "تم تسجيل المريض بنجاح."),
								"success",
							);
							await draw();
						});
					});
			},
		});
	}

	function openEditPatientModal(p) {
		openModal({
			title: p.full_name,
			subtitle: t("Update clinical record", "تحديث بيانات الملف الطبي"),
			bodyHtml: `<form id="edit-patient-form" class="form-grid">${patientFormFields(p)}</form>`,
			footerHtml: `
        <button type="button" class="btn btn-secondary" id="ep-cancel">${t("Cancel", "إلغاء")}</button>
        <button type="submit" form="edit-patient-form" class="btn btn-primary" id="ep-submit">${t("Save Changes", "حفظ التعديلات")}</button>
      `,
			onMount: (dlg) => {
				dlg.querySelector("#ep-cancel")?.addEventListener("click", closeModal);
				dlg
					.querySelector("#edit-patient-form")
					?.addEventListener("submit", async (e) => {
						e.preventDefault();
						const submitBtn = dlg.querySelector("#ep-submit") || e.submitter;
						await withButtonLock(submitBtn, async () => {
							const fd = new FormData(e.currentTarget);
							await api(`/api/patients/${p.id}`, {
								method: "PUT",
								body: extractPatientPayload(fd),
							});
							closeModal();
							showToast(
								t("Patient record updated.", "تم تحديث بيانات المريض."),
								"success",
							);
							await draw();
						});
					});
			},
		});
	}

	async function openHistory(patId) {
		const res = await api(`/api/patients/${patId}/history`);
		const p = res.patient || {};
		openModal({
			title: `${p.first_name || ""} ${p.last_name || ""}`,
			subtitle: t("Recorded visit history", "سجل الزيارات والمواعيد"),
			bodyHtml: `
        <div class="table-card">
          ${renderTable({
						columns: [
							{
								key: "date",
								label: t("Date", "التاريخ"),
								render: (r) => ltr(r.date),
							},
							{
								key: "time",
								label: t("Time", "الوقت"),
								render: (r) => ltr(String(r.time || "").replace("-", "–")),
							},
							{ key: "doctor_name", label: t("Physician", "الطبيب") },
							{
								key: "status_label",
								label: t("Status", "الحالة"),
								render: (r) => statusPill(r.status, r.status_label),
							},
							{
								key: "risk_label",
								label: t("Risk", "الخطورة"),
								render: (r) => riskPill(r.risk_category, r.risk_label),
							},
						],
						rows: res.appointments || [],
						emptyText: t(
							"No visits recorded for this patient.",
							"لا توجد زيارات مسجلة لهذا المريض.",
						),
					})}
        </div>
      `,
			footerHtml: `<button type="button" class="btn btn-secondary" data-modal-close>${t("Close", "إغلاق")}</button>`,
			onMount: (dlg) =>
				dlg
					.querySelector("[data-modal-close]")
					?.addEventListener("click", closeModal),
		});
	}

	async function draw() {
		await loadPatients();
		const actionsHtml = `
      <a class="btn btn-secondary btn-sm" href="/api/patients/export.csv" download>${ICONS.download} <span>${t("Export CSV", "تصدير CSV")}</span></a>
      ${isStaffEdit ? `<button type="button" class="btn btn-primary btn-sm" id="pat-new-btn">${ICONS.plus} <span>${t("Register Patient", "تسجيل مريض")}</span></button>` : ""}
    `;

		container.innerHTML = `
      ${renderPageHeader({
				title: t("Patients Registry", "سجل المرضى"),
				desc: t(
					"Search patient profiles, inspect visit histories, and manage clinical risk factors.",
					"البحث في ملفات المرضى، واستعراض سجل الزيارات، وإدارة البيانات السريرية.",
				),
				badge: `${patients.length} ${t("records", "سجل")}`,
				actionsHtml,
			})}

      <section class="table-card animate-in">
        <div class="table-toolbar">
          <div class="filter-bar">
            <div class="filter-controls">
              <div class="search-field-wrap">
                ${ICONS.search}
                <input class="input" id="pat-search-input" aria-label="${t("Search patients", "البحث في المرضى")}" value="${esc(query)}" placeholder="${t("Search name, phone, or email...", "ابحث بالاسم أو الهاتف أو البريد...")}"/>
              </div>
              <button type="button" class="btn btn-secondary btn-sm" id="pat-search-btn">${t("Search", "بحث")}</button>
              ${query ? `<button type="button" class="btn btn-ghost btn-sm" id="pat-clear-btn">${t("Clear", "مسح")}</button>` : ""}
            </div>
          </div>
        </div>

        ${renderTable({
					columns: [
						{ key: "id", label: "#", render: (p) => ltr(`#${p.id}`) },
						{
							key: "full_name",
							label: t("Patient", "المريض"),
							render: (p) => `
                <div class="cell-primary">${esc(p.full_name)}</div>
                ${p.email ? `<div class="cell-sub">${ltr(p.email)}</div>` : ""}
              `,
						},
						{
							key: "demographics",
							label: t("Profile", "البيانات"),
							render: (p) =>
								`<span>${esc(p.gender_label)}${state.lang === "ar" ? "، " : ", "}${ltr(`${p.age}y`)}</span>`,
						},
						{
							key: "phone",
							label: t("Phone", "الهاتف"),
							render: (p) => ltr(p.phone),
						},
						{
							key: "conditions_label",
							label: t("Clinical Flags", "الحالات المزمنة"),
							render: (p) =>
								p.hypertension ||
								p.diabetes ||
								p.alcoholism ||
								p.disability ||
								p.scholarship
									? `<span class="pill-badge pill-warning">${esc(p.conditions_label)}</span>`
									: `<span class="muted-small">${esc(p.conditions_label)}</span>`,
						},
						{
							key: "actions",
							label: t("Actions", "الإجراءات"),
							render: (p) => `
                <div class="btn-row">
                  <button type="button" class="btn btn-secondary btn-sm" data-hist-pat="${p.id}">${t("History", "السجل")}</button>
                  ${canEditRecord ? `<button type="button" class="btn btn-secondary btn-sm" data-edit-pat="${p.id}">${t("Edit", "تعديل")}</button>` : ""}
                  ${
										canDelete
											? `<button type="button" class="icon-btn icon-btn-danger" data-del-pat="${p.id}" aria-label="${t("Delete patient", "حذف المريض")} ${esc(p.full_name)}" title="${t("Delete", "حذف")}">${ICONS.trash}</button>`
											: ""
									}
                </div>
              `,
						},
					],
					rows: patients,
					emptyText: t(
						"No patients match your current search.",
						"لا توجد ملفات مرضى مطابقة للبحث.",
					),
				})}

        <div class="table-footer">
          <span>${t("Showing", "عرض")} ${ltr(patients.length)} ${t("patient record(s)", "ملف مريض")}</span>
        </div>
      </section>
    `;

		container
			.querySelector("#pat-new-btn")
			?.addEventListener("click", openCreatePatientModal);

		container
			.querySelector("#pat-search-btn")
			?.addEventListener("click", () => {
				query = container.querySelector("#pat-search-input")?.value || "";
				draw();
			});

		container.querySelector("#pat-clear-btn")?.addEventListener("click", () => {
			query = "";
			draw();
		});

		container
			.querySelector("#pat-search-input")
			?.addEventListener("keydown", (e) => {
				if (e.key === "Enter") {
					query = e.currentTarget.value || "";
					draw();
				}
			});

		container.querySelectorAll("[data-hist-pat]").forEach((btn) => {
			btn.addEventListener("click", () =>
				openHistory(Number(btn.getAttribute("data-hist-pat"))),
			);
		});

		container.querySelectorAll("[data-edit-pat]").forEach((btn) => {
			btn.addEventListener("click", () => {
				const pid = Number(btn.getAttribute("data-edit-pat"));
				const p = patients.find((x) => x.id === pid);
				if (p) openEditPatientModal(p);
			});
		});

		container.querySelectorAll("[data-del-pat]").forEach((btn) => {
			btn.addEventListener("click", async () => {
				const pid = Number(btn.getAttribute("data-del-pat"));
				await api(`/api/patients/${pid}`, { method: "DELETE" });
				showToast(t("Patient deleted.", "تم حذف ملف المريض."), "success");
				await draw();
			});
		});
	}

	await draw();
}

/* ======================== 3. DOCTORS & BLOCKED SLOTS ======================== */
export async function renderDoctorsView(container) {
	let tab = "roster";
	const isAdmin = state.user?.role === "admin";

	function openDoctorModal(d = null) {
		const isEdit = Boolean(d);
		const activeDays = new Set(
			d
				? (d.working_days || "").split(",").map((s) => s.trim())
				: ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"],
		);
		openModal({
			title: isEdit ? d.name : t("Add Physician", "إضافة طبيب جديد"),
			subtitle: isEdit
				? t(
						"Update consultation shift, break window, and room.",
						"تعديل ساعات الدوام والاستراحة والغرفة.",
					)
				: t(
						"Configure specialty, shift hours, and consultation slot length.",
						"إعداد التخصص وساعات الدوام ومدة الكشف.",
					),
			bodyHtml: `
        <form id="doc-modal-form" class="form-grid">
          <div class="field">
            <label for="dm-name">${t("Physician Name", "اسم الطبيب")}</label>
            <input class="input" id="dm-name" name="name" required placeholder="Dr. Nora Al-Rashid" value="${esc(d?.name || "")}"/>
          </div>
          <div class="field">
            <label for="dm-spec">${t("Specialty", "التخصص")}</label>
            <select class="select" id="dm-spec" name="specialization">
              ${SPECIALTIES.map((s) => `<option value="${s.key}" ${d?.specialization === s.key ? "selected" : ""}>${t(s.en, s.ar)}</option>`).join("")}
            </select>
          </div>
          <div class="field">
            <label for="dm-start">${t("Shift Start", "بداية الدوام")}</label>
            <input class="input input-ltr" id="dm-start" type="time" name="start_time" value="${esc(d?.start_time || "09:00")}" required/>
          </div>
          <div class="field">
            <label for="dm-end">${t("Shift End", "نهاية الدوام")}</label>
            <input class="input input-ltr" id="dm-end" type="time" name="end_time" value="${esc(d?.end_time || "17:00")}" required/>
          </div>
          <div class="field">
            <label for="dm-bstart">${t("Break Start", "بداية الاستراحة")}</label>
            <input class="input input-ltr" id="dm-bstart" type="time" name="break_start" value="${esc(d?.break_start || "12:30")}"/>
          </div>
          <div class="field">
            <label for="dm-bend">${t("Break End", "نهاية الاستراحة")}</label>
            <input class="input input-ltr" id="dm-bend" type="time" name="break_end" value="${esc(d?.break_end || "13:30")}"/>
          </div>
          <div class="field">
            <label for="dm-slot">${t("Slot Length (min)", "مدة الكشف (دقيقة)")}</label>
            <input class="input input-ltr" id="dm-slot" type="number" name="slot_duration_minutes" min="10" max="120" value="${d?.slot_duration_minutes || 30}"/>
          </div>
          <div class="field">
            <label for="dm-room">${t("Clinic Room", "رقم الغرفة")}</label>
            <input class="input input-ltr" id="dm-room" name="room_number" value="${esc(d?.room_number || "204")}"/>
          </div>
          <div class="field span-full">
            <label>${t("Working Days", "أيام العمل")}</label>
            <div class="check-row">
              ${DAYS_LIST.map((dy) => `<label class="check-item"><input type="checkbox" name="wd_${dy.key}" ${activeDays.has(dy.key) ? "checked" : ""}/> ${t(dy.en, dy.ar)}</label>`).join("")}
            </div>
          </div>
        </form>
      `,
			footerHtml: `
        <button type="button" class="btn btn-secondary" id="dm-cancel">${t("Cancel", "إلغاء")}</button>
        <button type="submit" form="doc-modal-form" class="btn btn-primary" id="dm-submit">${isEdit ? t("Save Changes", "حفظ التغييرات") : t("Add Physician", "إضافة الطبيب")}</button>
      `,
			onMount: (dlg) => {
				dlg.querySelector("#dm-cancel")?.addEventListener("click", closeModal);
				dlg
					.querySelector("#doc-modal-form")
					?.addEventListener("submit", async (e) => {
						e.preventDefault();
						const submitBtn = dlg.querySelector("#dm-submit") || e.submitter;
						await withButtonLock(submitBtn, async () => {
							const fd = new FormData(e.currentTarget);
							const days = DAYS_LIST.filter(
								(dy) => fd.get(`wd_${dy.key}`) === "on",
							).map((dy) => dy.key);
							const payload = {
								name: fd.get("name"),
								specialization: fd.get("specialization"),
								working_days: days.join(",") || "Monday,Tuesday,Wednesday",
								start_time: fd.get("start_time"),
								end_time: fd.get("end_time"),
								break_start: fd.get("break_start") || "12:30",
								break_end: fd.get("break_end") || "13:30",
								slot_duration_minutes: Number(
									fd.get("slot_duration_minutes") || 30,
								),
								room_number: fd.get("room_number"),
							};
							if (isEdit) {
								await api(`/api/doctors/${d.id}`, {
									method: "PUT",
									body: payload,
								});
								closeModal();
								showToast(
									t("Physician schedule updated.", "تم تحديث جدول الطبيب."),
									"success",
								);
							} else {
								await api("/api/doctors", { method: "POST", body: payload });
								closeModal();
								showToast(
									t("Physician added.", "تمت إضافة الطبيب بنجاح."),
									"success",
								);
							}
							await draw();
						});
					});
			},
		});
	}

	function openBlockWindowModal(doctors) {
		openModal({
			title: t("Block Time Window", "حظر فترة زمنية"),
			subtitle: t(
				"Reserve an unavailable interval for rounds, surgery, or leave.",
				"تحديد فترة غير متاحة للحجز بسبب جولة طبية أو إجازة.",
			),
			bodyHtml: `
        <form id="block-slot-form" class="form-grid">
          <div class="field span-full">
            <label for="bs-doc">${t("Physician", "الطبيب")}</label>
            <select class="select" id="bs-doc" name="doctor_id">
              ${doctors.map((d) => `<option value="${d.id}">${esc(d.name)} (${esc(d.specialization_label)})</option>`).join("")}
            </select>
          </div>
          <div class="field span-full">
            <label for="bs-date">${t("Date", "التاريخ")}</label>
            <input class="input input-ltr" id="bs-date" type="date" name="blocked_date" value="${todayIso(1)}" required/>
          </div>
          <div class="field">
            <label for="bs-start">${t("Start Time", "من الساعة")}</label>
            <input class="input input-ltr" id="bs-start" type="time" name="start_time" value="14:00" required/>
          </div>
          <div class="field">
            <label for="bs-end">${t("End Time", "إلى الساعة")}</label>
            <input class="input input-ltr" id="bs-end" type="time" name="end_time" value="15:30" required/>
          </div>
          <div class="field span-full">
            <label for="bs-reason">${t("Reason", "السبب")}</label>
            <input class="input" id="bs-reason" name="reason" value="${t("Surgical Rounds", "جولة طبية")}"/>
          </div>
        </form>
      `,
			footerHtml: `
        <button type="button" class="btn btn-secondary" id="bs-cancel">${t("Cancel", "إلغاء")}</button>
        <button type="submit" form="block-slot-form" class="btn btn-primary" id="bs-submit">${t("Block Window", "تأكيد الحظر")}</button>
      `,
			onMount: (dlg) => {
				dlg.querySelector("#bs-cancel")?.addEventListener("click", closeModal);
				dlg
					.querySelector("#block-slot-form")
					?.addEventListener("submit", async (e) => {
						e.preventDefault();
						const submitBtn = dlg.querySelector("#bs-submit") || e.submitter;
						await withButtonLock(submitBtn, async () => {
							const fd = new FormData(e.currentTarget);
							await api("/api/doctors/blocked-slots", {
								method: "POST",
								body: {
									doctor_id: Number(fd.get("doctor_id")),
									blocked_date: fd.get("blocked_date"),
									start_time: fd.get("start_time"),
									end_time: fd.get("end_time"),
									reason: fd.get("reason"),
								},
							});
							closeModal();
							tab = "blocked";
							showToast(t("Time window blocked.", "تم حظر الفترة."), "success");
							await draw();
						});
					});
			},
		});
	}

	async function draw() {
		const res = await api("/api/doctors");
		const { doctors, blocked_slots, summary } = res;

		const actionsHtml = `
      <button type="button" class="btn btn-secondary btn-sm" id="doc-block-btn">${ICONS.plus} <span>${t("Block Window", "حظر فترة")}</span></button>
      ${isAdmin ? `<button type="button" class="btn btn-primary btn-sm" id="doc-add-btn">${ICONS.plus} <span>${t("Add Physician", "إضافة طبيب")}</span></button>` : ""}
    `;

		container.innerHTML = `
      ${renderPageHeader({
				title: t("Doctors & Schedules", "الأطباء وجداول العمل"),
				desc: t(
					"Manage physician consultation hours, live delay offsets, and blocked intervals.",
					"إدارة ساعات دوام الأطباء، والتأخير اللحظي، والفترات المحظورة.",
				),
				actionsHtml,
			})}

      <section class="kpi-grid cols-3 animate-in">
        <div class="kpi-card">
          <div class="kpi-top">
            <span>${t("Active Physicians", "الأطباء النشطون")}</span>
            <span class="kpi-icon tone-brand" aria-hidden="true">${ICONS.doctors}</span>
          </div>
          <div class="kpi-value">${numDisplay(summary.total)}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-top">
            <span>${t("Medical Specialties", "التخصصات الطبية")}</span>
            <span class="kpi-icon tone-success" aria-hidden="true">${ICONS.dashboard}</span>
          </div>
          <div class="kpi-value">${numDisplay(summary.specialties)}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-top">
            <span>${t("Avg. Slot Length", "متوسط مدة الكشف")}</span>
            <span class="kpi-icon tone-brand" aria-hidden="true">${ICONS.waiting}</span>
          </div>
          <div class="kpi-value">${esc(summary.avg_slot_label)}</div>
        </div>
      </section>

      <div class="tabs-bar" role="tablist" aria-label="${t("Schedule views", "عروض الجداول")}">
        <button type="button" role="tab" aria-selected="${tab === "roster"}" class="tab-btn ${tab === "roster" ? "is-active" : ""}" data-dtab="roster">
          ${t("Physicians Roster", "قائمة الأطباء")}<span class="tab-count">${doctors.length}</span>
        </button>
        <button type="button" role="tab" aria-selected="${tab === "blocked"}" class="tab-btn ${tab === "blocked" ? "is-active" : ""}" data-dtab="blocked">
          ${t("Blocked Windows", "الفترات المحظورة")}<span class="tab-count">${(blocked_slots || []).length}</span>
        </button>
      </div>

      ${
				tab === "roster"
					? `
        <section class="table-card animate-in">
          ${renderTable({
						columns: [
							{
								key: "name",
								label: t("Physician", "الطبيب"),
								render: (d) => `
                  <div class="cell-primary">${esc(d.name)}</div>
                  <div class="cell-sub">${esc(d.specialization_label)}</div>
                `,
							},
							{ key: "days_label", label: t("Working Days", "أيام الدوام") },
							{
								key: "hours",
								label: t("Shift Hours", "ساعات العمل"),
								render: (d) => ltrRange(d.start_time, d.end_time),
							},
							{
								key: "slot_label",
								label: t("Slot", "مدة الكشف"),
								render: (d) => esc(d.slot_label),
							},
							{
								key: "room_number",
								label: t("Room", "الغرفة"),
								render: (d) => ltr(d.room_number),
							},
							{
								key: "current_delay_minutes",
								label: t("Live Delay", "التأخير اللحظي"),
								render: (d) => `
                  <div class="btn-row">
                    <span class="pill-badge ${d.current_delay_minutes > 0 ? "pill-warning" : "pill-success"}"><span class="pill-dot" aria-hidden="true"></span>${ltr(`+${d.current_delay_minutes}m`)}</span>
                    <button type="button" class="btn btn-secondary btn-sm" data-delay-doc="${d.id}" data-delay-val="${d.current_delay_minutes + 10}">${ltr("+10m")}</button>
                    <button type="button" class="btn btn-ghost btn-sm" data-delay-doc="${d.id}" data-delay-val="0" ${d.current_delay_minutes === 0 ? "disabled" : ""}>${t("Reset", "صفر")}</button>
                  </div>
                `,
							},
							...(isAdmin
								? [
										{
											key: "ops",
											label: t("Actions", "الإجراءات"),
											render: (d) => `
                        <div class="btn-row">
                          <button type="button" class="btn btn-secondary btn-sm" data-edit-doc="${d.id}">${t("Edit", "تعديل")}</button>
                          <button type="button" class="icon-btn icon-btn-danger" data-del-doc="${d.id}" aria-label="${t("Remove physician", "حذف الطبيب")} ${esc(d.name)}" title="${t("Delete", "حذف")}">${ICONS.trash}</button>
                        </div>
                      `,
										},
									]
								: []),
						],
						rows: doctors,
					})}
        </section>
      `
					: `
        <section class="table-card animate-in">
          ${renderTable({
						columns: [
							{
								key: "doctor_name",
								label: t("Physician", "الطبيب"),
								render: (b) => `<div class="cell-primary">${esc(b.doctor_name)}</div>`,
							},
							{
								key: "blocked_date",
								label: t("Date", "التاريخ"),
								render: (b) => ltr(b.blocked_date),
							},
							{
								key: "window",
								label: t("Blocked Window", "النطاق الزمني"),
								render: (b) => ltrRange(b.start_time, b.end_time),
							},
							{ key: "reason", label: t("Reason", "السبب") },
							{
								key: "del",
								label: t("Actions", "الإجراءات"),
								render: (b) =>
									`<button type="button" class="btn btn-soft-danger btn-sm" data-del-block="${b.id}">${t("Unblock", "إلغاء الحظر")}</button>`,
							},
						],
						rows: blocked_slots || [],
						emptyText: t(
							"No blocked windows are currently active.",
							"لا توجد فترات محظورة حالياً.",
						),
						emptyActionHtml: `<button type="button" class="btn btn-secondary btn-sm" id="empty-block-btn">${ICONS.plus} <span>${t("Block Window", "حظر فترة زمنية")}</span></button>`,
					})}
        </section>
      `
			}
    `;

		container
			.querySelector("#doc-add-btn")
			?.addEventListener("click", () => openDoctorModal(null));
		container
			.querySelector("#doc-block-btn")
			?.addEventListener("click", () => openBlockWindowModal(doctors));
		container
			.querySelector("#empty-block-btn")
			?.addEventListener("click", () => openBlockWindowModal(doctors));

		container.querySelectorAll("[data-dtab]").forEach((btn) => {
			btn.addEventListener("click", () => {
				tab = btn.getAttribute("data-dtab");
				draw();
			});
		});

		container.querySelectorAll("[data-delay-doc]").forEach((btn) => {
			btn.addEventListener("click", async () => {
				const did = btn.getAttribute("data-delay-doc");
				const val = Number(btn.getAttribute("data-delay-val"));
				await api(`/api/doctors/${did}/delay`, {
					method: "PATCH",
					body: { delay_minutes: val },
				});
				showToast(t("Live delay updated.", "تم تحديث وقت التأخير."), "success");
				await draw();
			});
		});

		container.querySelectorAll("[data-edit-doc]").forEach((btn) => {
			btn.addEventListener("click", () => {
				const did = Number(btn.getAttribute("data-edit-doc"));
				const d = doctors.find((x) => x.id === did);
				if (d) openDoctorModal(d);
			});
		});

		container.querySelectorAll("[data-del-doc]").forEach((btn) => {
			btn.addEventListener("click", async () => {
				const did = btn.getAttribute("data-del-doc");
				await api(`/api/doctors/${did}`, { method: "DELETE" });
				showToast(t("Physician removed.", "تم حذف الطبيب."), "success");
				await draw();
			});
		});

		container.querySelectorAll("[data-del-block]").forEach((btn) => {
			btn.addEventListener("click", async () => {
				const bid = btn.getAttribute("data-del-block");
				await api(`/api/doctors/blocked-slots/${bid}`, { method: "DELETE" });
				showToast(
					t("Blocked window removed.", "تم إلغاء حظر الفترة."),
					"info",
				);
				await draw();
			});
		});
	}

	await draw();
}
