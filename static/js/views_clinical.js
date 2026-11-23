/**
 * Clinical & AI Modules:
 * 1. Appointments & Visual Schedule Grid (with modal booking, boarding pass & Bidi-safe ranges)
 * 2. AI Attendance Risk Intelligence (auto-hydrated what-if calculator, model benchmark & batch SMS audit)
 * 3. Queue & Wait-Time Tracker (auto-hydrated queuing formula & live delay controls)
 * 4. Smart Slot Optimizer, Cancellation Backfill & Priority Waitlist
 */
import {
	bindChartTooltips,
	renderAreaLineChart,
	renderHorizontalBars,
} from "./charts.js?v=3.2";
import {
	api,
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
	riskLabel,
	riskPill,
	showToast,
	SPECIALTIES,
	state,
	statusLabel,
	statusPill,
	t,
	todayIso,
	withButtonLock,
} from "./i18n.js?v=3.2";

/* ======================== 1. APPOINTMENTS & VISUAL SCHEDULE ======================== */
export async function renderAppointmentsView(container) {
	let tab = "ledger";
	let filters = { status: "", doctor_id: "", risk: "", q: "" };
	let gridDate = todayIso(0);
	const canBook = ["admin", "doctor", "receptionist"].includes(
		state.user?.role,
	);
	const canDelete = ["admin", "receptionist"].includes(state.user?.role);

	async function openDigitalPassModal(a) {
		let historyRows = [];
		try {
			const hRes = await api(`/api/appointments/${a.id}/history`);
			historyRows = hRes.history || [];
		} catch {
			historyRows = [];
		}
		const clinicName =
			(state.lang === "ar"
				? state.settings.clinic_name_ar
				: state.settings.clinic_name) || "MediOptima AI";

		openModal({
			title: `${a.patient_name}`,
			subtitle: `${t("Appointment Pass", "بطاقة الموعد الرقمية")} #${a.id}`,
			bodyHtml: `
        <div class="stack-md">
          <div class="digital-pass">
            <div class="digital-pass-head">
              <div>
                <span class="digital-pass-id">${esc(clinicName)} · ${ltr(`PASS #OPT-${String(a.id).padStart(4, "0")}`)}</span>
                <strong style="font-size:1rem;">${esc(a.doctor_name)} — ${esc(a.specialty_label)}</strong>
              </div>
              ${statusPill(a.status, a.status_label)}
            </div>
            <div class="digital-pass-body">
              <div class="pass-meta-grid">
                <div class="pass-field"><small>${t("Patient", "المريض")}</small><strong>${esc(a.patient_name)}</strong></div>
                <div class="pass-field"><small>${t("Date", "التاريخ")}</small><strong>${ltr(a.appointment_date)}</strong></div>
                <div class="pass-field"><small>${t("Time Slot", "التوقيت")}</small><strong>${ltrRange(a.appointment_time, a.end_time)}</strong></div>
                <div class="pass-field"><small>${t("Attendance Risk", "تقييم الحضور")}</small>${riskPill(a.risk_category, a.risk_label, a.prob_pct)}</div>
                <div class="pass-field" style="grid-column:1 / -1;"><small>${t("Reason for Visit", "سبب الزيارة")}</small><strong>${esc(a.reason_for_visit || "—")}</strong></div>
              </div>
              <div class="pass-qr-box" aria-hidden="true">${renderQrSvg(a.id)}</div>
            </div>
          </div>

          <div>
            <h3 style="font-size:0.875rem;font-weight:600;margin-bottom:0.5rem;">${t("Status Change Log", "سجل تغييرات الحالة")}</h3>
            <div class="table-card">
              ${renderTable({
								columns: [
									{
										key: "changed_at",
										label: t("Timestamp", "التوقيت"),
										render: (h) =>
											ltr(
												String(h.changed_at || "")
													.slice(0, 16)
													.replace("T", " "),
											),
									},
									{ key: "old_status_label", label: t("From", "من") },
									{ key: "new_status_label", label: t("To", "إلى") },
									{ key: "reason", label: t("Note", "ملاحظة") },
								],
								rows: historyRows,
								emptyText: t(
									"No status changes logged yet.",
									"لا توجد تغييرات حالة مسجلة بعد.",
								),
							})}
            </div>
          </div>
        </div>
      `,
			footerHtml: `
        <a class="btn btn-secondary btn-sm" href="/api/appointments/${a.id}/invite.ics" download>${ICONS.download} <span>${t("Calendar", "التقويم")} ${ltr(".ics")}</span></a>
        <a class="btn btn-primary btn-sm" href="/api/appointments/${a.id}/pass.html" download>${ICONS.download} <span>${t("Printable Pass", "تنزيل التذكرة")}</span></a>
        <button type="button" class="btn btn-ghost btn-sm" id="pass-close">${t("Close", "إغلاق")}</button>
      `,
			onMount: (dlg) =>
				dlg.querySelector("#pass-close")?.addEventListener("click", closeModal),
		});
	}

	function openBookModal(patients, doctors) {
		openModal({
			title: t("Book Appointment", "حجز موعد جديد"),
			subtitle: t(
				"Automatically checks physician shifts, breaks, overlaps, and scores attendance risk.",
				"يفحص تلقائياً أوقات دوام الطبيب والتعارضات ويقيّم احتمالية الحضور.",
			),
			bodyHtml: `
        <form id="book-appt-form" class="form-grid">
          <div class="field span-full">
            <label for="ba-pat">${t("Patient", "المريض")}</label>
            <select class="select" id="ba-pat" name="patient_id" required>
              ${patients.map((p) => `<option value="${p.id}">${esc(p.full_name)} (${esc(p.phone)})</option>`).join("")}
            </select>
          </div>
          <div class="field span-full">
            <label for="ba-doc">${t("Physician", "الطبيب")}</label>
            <select class="select" id="ba-doc" name="doctor_id" required>
              ${doctors.map((d) => `<option value="${d.id}">${esc(d.name)} — ${esc(d.specialization_label)}</option>`).join("")}
            </select>
          </div>
          <div class="field">
            <label for="ba-date">${t("Date", "التاريخ")}</label>
            <input class="input input-ltr" id="ba-date" type="date" name="appointment_date" value="${todayIso(1)}" required/>
          </div>
          <div class="field">
            <label for="ba-time">${t("Start Time", "وقت الموعد")}</label>
            <input class="input input-ltr" id="ba-time" type="time" name="appointment_time" value="10:00" required/>
          </div>
          <div class="field">
            <label for="ba-dur">${t("Duration (min)", "المدة (دقيقة)")}</label>
            <input class="input input-ltr" id="ba-dur" type="number" name="duration_minutes" value="30" min="10" max="120"/>
          </div>
          <div class="field">
            <label for="ba-reason">${t("Reason for Visit", "سبب الزيارة")}</label>
            <input class="input" id="ba-reason" name="reason_for_visit" placeholder="${t("Follow-up consultation", "متابعة طبية")}"/>
          </div>
          <div class="field span-full">
            <div class="check-row">
              <label class="check-item"><input type="checkbox" name="sms_sent" checked/> ${t("Send immediate SMS confirmation", "إرسال رسالة تأكيد SMS فورية")}</label>
            </div>
          </div>
        </form>
      `,
			footerHtml: `
        <button type="button" class="btn btn-secondary" id="ba-cancel">${t("Cancel", "إلغاء")}</button>
        <button type="submit" form="book-appt-form" class="btn btn-primary" id="ba-submit">${t("Confirm Booking", "تأكيد الحجز")}</button>
      `,
			onMount: (dlg) => {
				dlg.querySelector("#ba-cancel")?.addEventListener("click", closeModal);
				dlg
					.querySelector("#book-appt-form")
					?.addEventListener("submit", async (e) => {
						e.preventDefault();
						const submitBtn = dlg.querySelector("#ba-submit") || e.submitter;
						await withButtonLock(submitBtn, async () => {
							const fd = new FormData(e.currentTarget);
							const res = await api("/api/appointments", {
								method: "POST",
								body: {
									patient_id: Number(fd.get("patient_id")),
									doctor_id: Number(fd.get("doctor_id")),
									appointment_date: fd.get("appointment_date"),
									appointment_time: fd.get("appointment_time"),
									duration_minutes: Number(fd.get("duration_minutes") || 30),
									reason_for_visit: fd.get("reason_for_visit"),
									sms_sent: fd.get("sms_sent") === "on",
								},
							});
							closeModal();
							const pct = Math.round((res.prediction?.probability || 0) * 100);
							showToast(
								t(
									`Booked #${res.id} (No-Show Risk: ${pct}%)`,
									`تم حجز الموعد #${res.id} (احتمالية التغيّب: ${pct}%)`,
								),
								"success",
							);
							await draw();
						});
					});
			},
		});
	}

	function openRescheduleModal(a, doctors) {
		openModal({
			title: `${a.patient_name}`,
			subtitle: `${t("Edit or reschedule appointment", "تعديل أو إعادة جدولة الموعد")} #${a.id}`,
			bodyHtml: `
        <form id="resched-form" class="form-grid">
          <div class="field">
            <label for="rs-doc">${t("Physician", "الطبيب")}</label>
            <select class="select" id="rs-doc" name="doctor_id">
              ${doctors.map((d) => `<option value="${d.id}" ${d.id === a.doctor_id ? "selected" : ""}>${esc(d.name)}</option>`).join("")}
            </select>
          </div>
          <div class="field">
            <label for="rs-status">${t("Status", "الحالة")}</label>
            <select class="select" id="rs-status" name="status">
              ${["scheduled", "confirmed", "completed", "cancelled", "no-show"]
								.map(
									(st) =>
										`<option value="${st}" ${a.status === st ? "selected" : ""}>${esc(statusLabel(st))}</option>`,
								)
								.join("")}
            </select>
          </div>
          <div class="field">
            <label for="rs-date">${t("Date", "التاريخ")}</label>
            <input class="input input-ltr" id="rs-date" type="date" name="appointment_date" value="${esc(a.appointment_date)}" required/>
          </div>
          <div class="field">
            <label for="rs-time">${t("Start Time", "وقت البداية")}</label>
            <input class="input input-ltr" id="rs-time" type="time" name="appointment_time" value="${esc(a.appointment_time)}" required/>
          </div>
          <div class="field">
            <label for="rs-dur">${t("Duration (min)", "المدة (دقيقة)")}</label>
            <input class="input input-ltr" id="rs-dur" type="number" min="10" max="180" name="duration_minutes" value="${a.duration_minutes}"/>
          </div>
          <div class="field">
            <label for="rs-reason">${t("Reason", "سبب الزيارة")}</label>
            <input class="input" id="rs-reason" name="reason_for_visit" value="${esc(a.reason_for_visit || "")}"/>
          </div>
          <div class="field span-full">
            <div class="check-row">
              <label class="check-item"><input type="checkbox" name="sms_sent" ${a.sms_sent ? "checked" : ""}/> ${t("SMS reminder dispatched", "تم إرسال تذكير SMS")}</label>
            </div>
          </div>
        </form>
      `,
			footerHtml: `
        <button type="button" class="btn btn-secondary" id="rs-cancel">${t("Cancel", "إلغاء")}</button>
        <button type="submit" form="resched-form" class="btn btn-primary" id="rs-submit">${t("Save Changes", "حفظ التعديلات")}</button>
      `,
			onMount: (dlg) => {
				dlg.querySelector("#rs-cancel")?.addEventListener("click", closeModal);
				dlg
					.querySelector("#resched-form")
					?.addEventListener("submit", async (e) => {
						e.preventDefault();
						const submitBtn = dlg.querySelector("#rs-submit") || e.submitter;
						await withButtonLock(submitBtn, async () => {
							const fd = new FormData(e.currentTarget);
							await api(`/api/appointments/${a.id}`, {
								method: "PUT",
								body: {
									doctor_id: Number(fd.get("doctor_id")),
									status: fd.get("status"),
									appointment_date: fd.get("appointment_date"),
									appointment_time: fd.get("appointment_time"),
									duration_minutes: Number(fd.get("duration_minutes") || 30),
									reason_for_visit: fd.get("reason_for_visit"),
									sms_sent: fd.get("sms_sent") === "on",
								},
							});
							closeModal();
							showToast(
								t("Appointment updated.", "تم تحديث الموعد بنجاح."),
								"success",
							);
							await draw();
						});
					});
			},
		});
	}

	async function draw() {
		const qp = new URLSearchParams();
		if (filters.status) qp.set("status", filters.status);
		if (filters.doctor_id) qp.set("doctor_id", filters.doctor_id);
		if (filters.risk) qp.set("risk", filters.risk);
		if (filters.q) qp.set("q", filters.q);

		const [apptsRes, docsRes, patsRes] = await Promise.all([
			api(`/api/appointments?${qp.toString()}`),
			api("/api/doctors"),
			api("/api/patients"),
		]);
		const appts = apptsRes.appointments || [];
		const doctors = docsRes.doctors || [];
		const patients = patsRes.patients || [];

		let gridData = null;
		if (tab === "grid") {
			gridData = await api(
				`/api/appointments/schedule-grid?date=${encodeURIComponent(gridDate)}`,
			);
		}

		const hasActiveFilter = Boolean(
			filters.q || filters.status || filters.risk || filters.doctor_id,
		);
		const actionsHtml = `
      <a class="btn btn-secondary btn-sm" href="/api/appointments/export.csv" download>${ICONS.download} <span>${t("Export CSV", "تصدير CSV")}</span></a>
      ${canBook ? `<button type="button" class="btn btn-primary btn-sm" id="appt-new-btn">${ICONS.plus} <span>${t("Book Visit", "حجز موعد")}</span></button>` : ""}
    `;

		container.innerHTML = `
      ${renderPageHeader({
				title: t("Appointments & Schedule", "المواعيد والجدول الزمني"),
				desc: t(
					"Filter consultations, update visit statuses, issue digital passes, and inspect daily physician lanes.",
					"تصفية المواعيد، وتحديث الحالات، وإصدار تذاكر الزيارة الرقمية، واستعراض جدول الأطباء اليومي.",
				),
				badge: `${appts.length} ${t("visits", "موعد")}`,
				actionsHtml,
			})}

      <div class="tabs-bar" role="tablist" aria-label="${t("Appointment views", "عروض المواعيد")}">
        <button type="button" role="tab" aria-selected="${tab === "ledger"}" class="tab-btn ${tab === "ledger" ? "is-active" : ""}" data-atab="ledger">
          ${t("Appointments Ledger", "سجل المواعيد")}<span class="tab-count">${appts.length}</span>
        </button>
        <button type="button" role="tab" aria-selected="${tab === "grid"}" class="tab-btn ${tab === "grid" ? "is-active" : ""}" data-atab="grid">
          ${t("Daily Schedule Grid", "الجدول الزمني اليومي")}
        </button>
      </div>

      ${
				tab === "ledger"
					? `
        <section class="table-card animate-in">
          <div class="table-toolbar">
            <div class="filter-bar">
              <div class="filter-controls">
                <div class="search-field-wrap">
                  ${ICONS.search}
                  <input class="input" id="af-q" aria-label="${t("Search appointments", "البحث في المواعيد")}" value="${esc(filters.q)}" placeholder="${t("Search patient or physician...", "ابحث بالمريض أو الطبيب...")}"/>
                </div>
                <select class="select filter-select" id="af-status" aria-label="${t("Filter by status", "تصفية حسب الحالة")}">
                  <option value="">${t("All Statuses", "كل الحالات")}</option>
                  ${["scheduled", "confirmed", "completed", "cancelled", "no-show"]
										.map(
											(s) =>
												`<option value="${s}" ${filters.status === s ? "selected" : ""}>${esc(statusLabel(s))}</option>`,
										)
										.join("")}
                </select>
                <select class="select filter-select" id="af-risk" aria-label="${t("Filter by risk", "تصفية حسب الخطورة")}">
                  <option value="">${t("All Risk Tiers", "كل مستويات الخطورة")}</option>
                  ${["Low", "Medium", "High"]
										.map(
											(r) =>
												`<option value="${r}" ${filters.risk === r ? "selected" : ""}>${esc(riskLabel(r))}</option>`,
										)
										.join("")}
                </select>
                <select class="select filter-select" id="af-doc" aria-label="${t("Filter by physician", "تصفية حسب الطبيب")}">
                  <option value="">${t("All Physicians", "كل الأطباء")}</option>
                  ${doctors.map((d) => `<option value="${d.id}" ${String(filters.doctor_id) === String(d.id) ? "selected" : ""}>${esc(d.name)}</option>`).join("")}
                </select>
                <button type="button" class="btn btn-secondary btn-sm" id="af-apply">${t("Filter", "تصفية")}</button>
                ${hasActiveFilter ? `<button type="button" class="btn btn-ghost btn-sm" id="af-reset">${t("Reset", "مسح")}</button>` : ""}
              </div>
            </div>
          </div>

          ${renderTable({
						columns: [
							{ key: "id", label: "#", render: (a) => ltr(`#${a.id}`) },
							{
								key: "patient_name",
								label: t("Patient", "المريض"),
								render: (a) => `
                  <div class="cell-primary">${esc(a.patient_name)}</div>
                  <div class="cell-sub">${ltr(a.patient_phone || "")}</div>
                `,
							},
							{
								key: "doctor_name",
								label: t("Physician", "الطبيب"),
								render: (a) => `
                  <div class="cell-primary">${esc(a.doctor_name)}</div>
                  <div class="cell-sub">${esc(a.specialty_label)}</div>
                `,
							},
							{
								key: "when",
								label: t("Schedule", "الموعد"),
								render: (a) => `
                  <div class="cell-primary">${ltr(a.appointment_date)}</div>
                  <div class="cell-sub">${ltrRange(a.appointment_time, a.end_time)}</div>
                `,
							},
							{
								key: "status",
								label: t("Status", "الحالة"),
								render: (a) => statusPill(a.status, a.status_label),
							},
							{
								key: "risk",
								label: t("Attendance Risk", "مخاطر الغياب"),
								render: (a) =>
									riskPill(a.risk_category, a.risk_label, a.prob_pct),
							},
							{
								key: "ops",
								label: t("Actions", "الإجراءات"),
								render: (a) => `
                  <div class="btn-row">
                    <button type="button" class="btn btn-secondary btn-sm" data-pass-id="${a.id}">${ICONS.ticket} <span>${t("Pass", "التذكرة")}</span></button>
                    <button type="button" class="btn btn-secondary btn-sm" data-edit-appt="${a.id}">${t("Edit", "تعديل")}</button>
                    ${a.status === "scheduled" ? `<button type="button" class="btn btn-soft-success btn-sm" data-st-id="${a.id}" data-st-val="confirmed">${t("Confirm", "تأكيد")}</button>` : ""}
                    ${a.status === "confirmed" ? `<button type="button" class="btn btn-primary btn-sm" data-st-id="${a.id}" data-st-val="completed">${t("Complete", "إتمام")}</button>` : ""}
                    ${["scheduled", "confirmed"].includes(a.status) ? `<button type="button" class="btn btn-soft-warning btn-sm" data-st-id="${a.id}" data-st-val="cancelled">${t("Cancel", "إلغاء")}</button>` : ""}
                    ${
											canDelete
												? `<button type="button" class="icon-btn icon-btn-danger" data-del-appt="${a.id}" aria-label="${t("Delete appointment", "حذف الموعد")} #${a.id}" title="${t("Delete", "حذف")}">${ICONS.trash}</button>`
												: ""
										}
                  </div>
                `,
							},
						],
						rows: appts,
						emptyText: t(
							"No appointments match your current filter.",
							"لا توجد مواعيد مطابقة للتصفية الحالية.",
						),
					})}

          <div class="table-footer">
            <span>${t("Showing", "عرض")} ${ltr(appts.length)} ${t("appointment(s)", "موعد")}</span>
          </div>
        </section>
      `
					: `
        <section class="card-surface animate-in">
          <div class="card-header">
            <div>
              <h2>${t("Daily Physician Lanes", "المسارات اليومية للأطباء")}</h2>
              <span class="card-header-sub">${esc(gridData?.day_label || "")} — ${ltr(gridData?.date || gridDate)}</span>
            </div>
            <div class="btn-row">
              <input class="input input-ltr" style="width:auto;" aria-label="${t("Schedule date", "تاريخ الجدول")}" type="date" id="grid-date-input" value="${esc(gridDate)}"/>
              <button type="button" class="btn btn-secondary btn-sm" id="grid-today-btn">${t("Today", "اليوم")}</button>
              <button type="button" class="btn btn-primary btn-sm" id="grid-load-btn">${t("Load Date", "عرض التاريخ")}</button>
            </div>
          </div>

          <div class="chart-legend-inline" style="margin-bottom:1rem;flex-wrap:wrap;">
            <span class="chart-legend-item"><span class="donut-swatch" style="background:#bae6fd;"></span>${t("Scheduled / Confirmed", "مجدول / مؤكد")}</span>
            <span class="chart-legend-item"><span class="donut-swatch" style="background:var(--success);"></span>${t("Completed", "مكتمل")}</span>
            <span class="chart-legend-item"><span class="donut-swatch" style="background:#cbd5e1;"></span>${t("Break / Blocked", "استراحة / محظور")}</span>
            <span class="chart-legend-item"><span class="donut-swatch" style="border:1px dashed #0284c7;background:#fff;"></span>${t("Open Slot", "متاح للحجز")}</span>
          </div>

          <div class="gantt-list">
            ${(gridData?.lanes || [])
							.map(
								(lane) => `
              <div class="gantt-lane">
                <div class="gantt-lane-head">
                  <div>
                    <strong style="font-size:0.90625rem;">${esc(lane.doctor_name)}</strong>
                    <span class="muted-small" style="margin-inline-start:0.5rem;">${esc(lane.specialty)}</span>
                  </div>
                  <span class="pill-badge pill-neutral">${ltrRange(lane.shift_start, lane.shift_end)}</span>
                </div>
                <div class="gantt-track">
                  ${
										(lane.blocks || []).length === 0
											? `<span class="muted-small">${t("Off-duty on selected day", "خارج أيام الدوام في هذا التاريخ")}</span>`
											: (lane.blocks || [])
													.sort((a, b) => a.start.localeCompare(b.start))
													.map(
														(b) =>
															`<span class="gantt-block t-${esc(b.type)}">${ltrRange(b.start, b.end)} <span>${esc(b.label)}</span></span>`,
													)
													.join("")
									}
                </div>
              </div>
            `,
							)
							.join("")}
          </div>
        </section>
      `
			}
    `;

		container
			.querySelector("#appt-new-btn")
			?.addEventListener("click", () => openBookModal(patients, doctors));

		container.querySelectorAll("[data-atab]").forEach((btn) => {
			btn.addEventListener("click", () => {
				tab = btn.getAttribute("data-atab");
				draw();
			});
		});

		const applyFilters = () => {
			filters = {
				q: container.querySelector("#af-q")?.value || "",
				status: container.querySelector("#af-status")?.value || "",
				risk: container.querySelector("#af-risk")?.value || "",
				doctor_id: container.querySelector("#af-doc")?.value || "",
			};
			draw();
		};

		container
			.querySelector("#af-apply")
			?.addEventListener("click", applyFilters);
		container.querySelector("#af-q")?.addEventListener("keydown", (e) => {
			if (e.key === "Enter") applyFilters();
		});
		container.querySelector("#af-reset")?.addEventListener("click", () => {
			filters = { status: "", doctor_id: "", risk: "", q: "" };
			draw();
		});

		container.querySelectorAll("[data-pass-id]").forEach((btn) => {
			btn.addEventListener("click", () => {
				const a = appts.find(
					(x) => x.id === Number(btn.getAttribute("data-pass-id")),
				);
				if (a) openDigitalPassModal(a);
			});
		});

		container.querySelectorAll("[data-edit-appt]").forEach((btn) => {
			btn.addEventListener("click", () => {
				const a = appts.find(
					(x) => x.id === Number(btn.getAttribute("data-edit-appt")),
				);
				if (a) openRescheduleModal(a, doctors);
			});
		});

		container.querySelectorAll("[data-st-id]").forEach((btn) => {
			btn.addEventListener("click", async () => {
				const aid = btn.getAttribute("data-st-id");
				const val = btn.getAttribute("data-st-val");
				await api(`/api/appointments/${aid}/status`, {
					method: "PATCH",
					body: { status: val, reason: `Updated to ${val}` },
				});
				showToast(t("Status updated.", "تم تحديث حالة الموعد."), "success");
				await draw();
			});
		});

		container.querySelectorAll("[data-del-appt]").forEach((btn) => {
			btn.addEventListener("click", async () => {
				await api(`/api/appointments/${btn.getAttribute("data-del-appt")}`, {
					method: "DELETE",
				});
				showToast(t("Appointment deleted.", "تم حذف الموعد."), "info");
				await draw();
			});
		});

		container.querySelector("#grid-load-btn")?.addEventListener("click", () => {
			gridDate =
				container.querySelector("#grid-date-input")?.value || todayIso(0);
			draw();
		});

		container
			.querySelector("#grid-today-btn")
			?.addEventListener("click", () => {
				gridDate = todayIso(0);
				draw();
			});
	}

	await draw();
}

/* ======================== 2. AI NO-SHOW PREDICTION & BENCHMARK ======================== */
export async function renderPredictionView(container) {
	let tab = "calc";
	let predMode = "existing";
	let selectedPatientId = null;
	let targetDate = todayIso(7);
	let smsReceived = true;
	let calcResult = null;
	let auditRows = [];
	let auditLoaded = false;

	const patientsRes = await api("/api/patients");
	const patients = patientsRes.patients || [];
	if (patients.length > 0) {
		selectedPatientId = patients[0].id;
		try {
			calcResult = await api("/api/ai/predict", {
				method: "POST",
				body: {
					mode: "existing",
					patient_id: selectedPatientId,
					appointment_date: targetDate,
					sms_received: smsReceived,
				},
			});
		} catch {
			calcResult = null;
		}
	}

	async function draw() {
		if (tab === "audit" && !auditLoaded) {
			try {
				const res = await api("/api/ai/audit-upcoming", { method: "POST" });
				auditRows = res.audit || [];
				auditLoaded = true;
			} catch {
				auditLoaded = true;
			}
		}

		const meta = state.model_meta || {};
		const comparisons = meta.model_comparison || [];
		const importances = (meta.feature_importances || [])
			.slice(0, 8)
			.map((f) => ({
				label: f.feature,
				value: Math.round(Number(f.importance || 0) * 1000) / 10,
				color: "#0369a1",
			}));

		container.innerHTML = `
      ${renderPageHeader({
				title: t("AI Attendance Risk", "التنبؤ بالغياب (AI)"),
				desc: t(
					"Counterfactual attendance risk scoring, model holdout benchmark, and proactive SMS intervention audit.",
					"حساب احتمالية التغيّب وتفسير العوامل السريرية، ومقارنة أداء النماذج، وتدقيق المواعيد القادمة.",
				),
				badge: meta.model_type || "HistGradientBoosting",
			})}

      <div class="tabs-bar" role="tablist" aria-label="${t("Prediction views", "أقسام التنبؤ")}">
        <button type="button" role="tab" aria-selected="${tab === "calc"}" class="tab-btn ${tab === "calc" ? "is-active" : ""}" data-aitab="calc">
          ${t("What-If Risk Simulator", "حاسبة المخاطر التفاعلية")}
        </button>
        <button type="button" role="tab" aria-selected="${tab === "benchmark"}" class="tab-btn ${tab === "benchmark" ? "is-active" : ""}" data-aitab="benchmark">
          ${t("Model Benchmark", "مقارنة أداء النماذج")}
        </button>
        <button type="button" role="tab" aria-selected="${tab === "audit"}" class="tab-btn ${tab === "audit" ? "is-active" : ""}" data-aitab="audit">
          ${t("Upcoming Risk Audit", "تدقيق المواعيد القادمة")}
        </button>
      </div>

      ${
				tab === "calc"
					? `
        <div class="grid-asymmetric animate-in">
          <section class="card-surface">
            <div class="card-header"><h2>${t("Simulation Parameters", "مدخلات المحاكاة")}</h2></div>
            <form id="ai-calc-form" class="stack-sm">
              <div class="field">
                <label for="ai-mode-sel">${t("Profile Source", "مصدر الملف")}</label>
                <select class="select" id="ai-mode-sel" name="mode">
                  <option value="existing" ${predMode === "existing" ? "selected" : ""}>${t("Registered Patient", "مريض مسجل بالنظام")}</option>
                  <option value="custom" ${predMode === "custom" ? "selected" : ""}>${t("Hypothetical Profile", "ملف مريض افتراضي")}</option>
                </select>
              </div>
              ${
								predMode === "existing"
									? `
                <div class="field">
                  <label for="ai-pat-sel">${t("Patient", "المريض")}</label>
                  <select class="select" id="ai-pat-sel" name="patient_id">
                    ${patients.map((p) => `<option value="${p.id}" ${p.id === selectedPatientId ? "selected" : ""}>${esc(p.full_name)} (${p.age}y)</option>`).join("")}
                  </select>
                </div>
              `
									: `
                <div class="form-grid">
                  <div class="field"><label for="ai-age">${t("Age", "العمر")}</label><input class="input input-ltr" id="ai-age" type="number" name="age" value="34" min="0" max="115"/></div>
                  <div class="field"><label for="ai-gender">${t("Gender", "النوع")}</label><select class="select" id="ai-gender" name="gender"><option value="F">${t("Female", "أنثى")}</option><option value="M">${t("Male", "ذكر")}</option></select></div>
                </div>
                <div class="check-row">
                  <label class="check-item"><input type="checkbox" name="hypertension"/> ${t("Hypertension", "ضغط")}</label>
                  <label class="check-item"><input type="checkbox" name="diabetes"/> ${t("Diabetes", "سكري")}</label>
                  <label class="check-item"><input type="checkbox" name="scholarship"/> ${t("Social Aid", "دعم اجتماعي")}</label>
                </div>
              `
							}
              <div class="field">
                <label for="ai-date">${t("Target Appointment Date", "تاريخ الموعد المستهدف")}</label>
                <input class="input input-ltr" id="ai-date" type="date" name="appointment_date" value="${esc(targetDate)}" required/>
              </div>
              <div class="check-row">
                <label class="check-item"><input type="checkbox" name="sms_received" ${smsReceived ? "checked" : ""}/> ${t("Include SMS reminder confirmation", "تضمين تذكير SMS مسبق")}</label>
              </div>
              <button type="submit" class="btn btn-primary" style="width:100%;">${t("Update Prediction", "تشغيل التنبؤ والتحليل")}</button>
            </form>
          </section>

          <section class="card-surface">
            ${
							!calcResult
								? `<div class="empty-state"><strong>${t("Select parameters and run prediction", "اختر المدخلات وشغّل التنبؤ")}</strong></div>`
								: `
              <div class="stack-lg">
                <div style="display:flex;align-items:flex-start;justify-content:space-between;gap:1rem;padding-bottom:1rem;border-bottom:0.0625rem solid var(--border-subtle);flex-wrap:wrap;">
                  <div>
                    <div class="muted-small">${t("Predicted No-Show Probability", "احتمالية عدم الحضور المتوقعة")}</div>
                    <div style="font-size:2.125rem;font-weight:800;line-height:1.15;margin-top:0.25rem;">${numDisplay(`${calcResult.prediction.prob_pct}%`)}</div>
                  </div>
                  <div>${riskPill(calcResult.prediction.risk_category, calcResult.prediction.risk_label)}</div>
                </div>

                <div>
                  <h3 style="font-size:0.90625rem;font-weight:700;margin-bottom:0.5rem;">${t("Clinical Interpretation", "التفسير السريري للعوامل")}</h3>
                  <ul style="margin:0;padding-inline-start:1.25rem;font-size:0.875rem;color:var(--text-secondary);display:flex;flex-direction:column;gap:0.375rem;">
                    ${(calcResult.prediction.factors || []).map((f) => `<li>${esc(f)}</li>`).join("")}
                  </ul>
                </div>

                <div>
                  <h3 style="font-size:0.90625rem;font-weight:700;margin-bottom:0.625rem;">${t("Counterfactual Feature Shifts", "تأثير كل متغير مقارنة بالموعد الفوري")}</h3>
                  ${renderHorizontalBars(
										(calcResult.prediction.contributions || []).map((c) => ({
											label: c.label,
											value: c.delta_pct,
											signed: true,
											color:
												c.delta_pct >= 0
													? "var(--danger)"
													: "var(--success)",
										})),
										"#0369a1",
										"%",
									)}
                </div>

                <div>
                  <h3 style="font-size:0.90625rem;font-weight:700;margin-bottom:0.5rem;">${t("Booking Lead-Time Sensitivity (0–30 Days)", "منحنى حساسية فترة الحجز المسبق (0–30 يوماً)")}</h3>
                  ${renderAreaLineChart(calcResult.curve || [], { labelKey: "lead_days", valueKey: "prob_pct", color: "#dc2626", unit: "%", maxY: 100 })}
                </div>
              </div>
            `
						}
          </section>
        </div>
      `
					: tab === "benchmark"
						? `
        <div class="grid-2 animate-in">
          <section class="table-card">
            <div class="table-toolbar">
              <div>
                <h2>${t("Holdout Test Benchmark (22,106 Visits)", "مقارنة خوارزميات التعلم الآلي")}</h2>
                <span class="card-header-sub">${t("Evaluated on 20% stratified holdout split", "تقييم موضوعي على 22,106 عينة اختبار معزولة")}</span>
              </div>
            </div>
            ${renderTable({
							columns: [
								{
									key: "model_name",
									label: t("Classifier", "النموذج"),
									render: (m) => `
                    <div class="btn-row">
                      <span class="cell-primary">${esc(m.model_name)}</span>
                      ${m.selected ? `<span class="pill-badge pill-success"><span class="pill-dot" aria-hidden="true"></span>${t("Selected", "المعتمد")}</span>` : ""}
                    </div>
                  `,
								},
								{
									key: "roc_auc",
									label: "ROC-AUC",
									render: (m) => ltr(Number(m.roc_auc).toFixed(3)),
								},
								{
									key: "recall",
									label: t("Recall", "الحساسية"),
									render: (m) => ltr(`${(Number(m.recall) * 100).toFixed(1)}%`),
								},
								{
									key: "balanced_accuracy",
									label: t("Balanced Acc.", "الدقة المتوازنة"),
									render: (m) =>
										ltr(`${(Number(m.balanced_accuracy) * 100).toFixed(1)}%`),
								},
							],
							rows: comparisons,
						})}
          </section>

          <section class="card-surface">
            <div class="card-header">
              <div>
                <h2>${t("Permutation Feature Importance", "الأهمية النسبية للمتغيرات")}</h2>
                <span class="card-header-sub">${t("Mean ROC-AUC drop under feature shuffling", "مقدار التأثير الفعلي لكل متغير في دقة النموذج")}</span>
              </div>
            </div>
            ${renderHorizontalBars(importances, "#0369a1", "%")}
          </section>
        </div>
      `
						: `
        <section class="table-card animate-in">
          <div class="table-toolbar">
            <div>
              <h2>${t("Upcoming Appointments Risk Audit", "تدقيق المواعيد القادمة وإرسال التذكيرات")}</h2>
              <span class="card-header-sub">${t("Dispatch targeted SMS confirmations and re-score attendance probability live", "أرسل تذكيرات SMS للمواعيد عالية الخطورة وأعد تقييم النسبة فوراً")}</span>
            </div>
            <button type="button" class="btn btn-primary btn-sm" id="run-batch-audit">${t("Re-Score Upcoming", "إعادة تقييم الكل")}</button>
          </div>
          ${renderTable({
						columns: [
							{ key: "id", label: "#", render: (r) => ltr(`#${r.id}`) },
							{
								key: "patient",
								label: t("Patient", "المريض"),
								render: (r) => `<div class="cell-primary">${esc(r.patient)}</div>`,
							},
							{ key: "doctor", label: t("Physician", "الطبيب") },
							{
								key: "date",
								label: t("Schedule", "الموعد"),
								render: (r) => `${ltr(r.date)} · ${ltr(r.time)}`,
							},
							{
								key: "risk_label",
								label: t("Attendance Risk", "مستوى الخطورة"),
								render: (r) =>
									riskPill(r.risk_category, r.risk_label, r.prob_pct),
							},
							{
								key: "sms_sent",
								label: t("Outreach", "التأكيد"),
								render: (r) =>
									r.sms_sent
										? `<span class="pill-badge pill-success"><span class="pill-dot" aria-hidden="true"></span>${t("SMS Confirmed", "تم الإرسال")}</span>`
										: `<button type="button" class="btn btn-soft-warning btn-sm" data-send-sms="${r.id}">${t("Send SMS", "إرسال تأكيد SMS")}</button>`,
							},
						],
						rows: auditRows,
						emptyText: t(
							"No upcoming active visits found for audit.",
							"لا توجد مواعيد قادمة نشطة حالياً.",
						),
					})}
        </section>
      `
			}
    `;

		bindChartTooltips(container);

		container.querySelectorAll("[data-aitab]").forEach((btn) => {
			btn.addEventListener("click", () => {
				tab = btn.getAttribute("data-aitab");
				draw();
			});
		});

		container.querySelector("#ai-mode-sel")?.addEventListener("change", (e) => {
			predMode = e.currentTarget.value;
			draw();
		});

		container
			.querySelector("#ai-calc-form")
			?.addEventListener("submit", async (e) => {
				e.preventDefault();
				const fd = new FormData(e.currentTarget);
				if (fd.get("patient_id")) {
					selectedPatientId = Number(fd.get("patient_id"));
				}
				targetDate = String(fd.get("appointment_date") || todayIso(7));
				smsReceived = fd.get("sms_received") === "on";
				const body = {
					mode: predMode,
					patient_id: fd.get("patient_id")
						? Number(fd.get("patient_id"))
						: undefined,
					age: fd.get("age") ? Number(fd.get("age")) : undefined,
					gender: fd.get("gender") || undefined,
					hypertension: fd.get("hypertension") === "on",
					diabetes: fd.get("diabetes") === "on",
					scholarship: fd.get("scholarship") === "on",
					appointment_date: targetDate,
					sms_received: smsReceived,
				};
				calcResult = await api("/api/ai/predict", { method: "POST", body });
				await draw();
			});

		container
			.querySelector("#run-batch-audit")
			?.addEventListener("click", async () => {
				const res = await api("/api/ai/audit-upcoming", { method: "POST" });
				auditRows = res.audit || [];
				auditLoaded = true;
				showToast(
					t(
						`Re-scored ${auditRows.length} upcoming visit(s).`,
						`تم تحديث تقييم ${auditRows.length} موعد قادم.`,
					),
					"success",
				);
				await draw();
			});

		container.querySelectorAll("[data-send-sms]").forEach((btn) => {
			btn.addEventListener("click", async () => {
				const aid = btn.getAttribute("data-send-sms");
				await api(`/api/ai/send-sms/${aid}`, { method: "POST" });
				const res = await api("/api/ai/audit-upcoming", { method: "POST" });
				auditRows = res.audit || [];
				showToast(
					t(
						"SMS dispatched & risk re-scored.",
						"تم إرسال التذكير وتحديث مستوى الخطورة.",
					),
					"success",
				);
				await draw();
			});
		});
	}

	await draw();
}

/* ======================== 3. WAITING-TIME & LIVE QUEUE ======================== */
export async function renderWaitingView(container) {
	const docsRes = await api("/api/doctors");
	const doctors = docsRes.doctors || [];
	let selectedDocId = doctors[0]?.id || 1;
	let targetDate = todayIso(0);
	let targetTime = "10:30";
	let estimate = null;

	async function refreshEstimate() {
		if (!selectedDocId) return;
		try {
			const res = await api("/api/waiting/estimate", {
				method: "POST",
				body: {
					doctor_id: selectedDocId,
					appointment_date: targetDate,
					appointment_time: targetTime,
				},
			});
			estimate = res.estimate;
		} catch {
			estimate = null;
		}
	}

	await refreshEstimate();

	async function draw() {
		const queueRes = await api(
			`/api/waiting/queue?date=${encodeURIComponent(targetDate)}&doctor_id=${selectedDocId}`,
		);
		const queue = queueRes.queue || [];
		const doc = doctors.find((d) => d.id === Number(selectedDocId));

		container.innerHTML = `
      ${renderPageHeader({
				title: t("Queue & Wait Time", "أوقات الانتظار والطابور"),
				desc: t(
					"Deterministic room-entry estimator combining active queue depth, duration buffer, and live physician delay.",
					"حساب شفاف لزمن الانتظار ووقت الدخول المتوقع بناءً على الطابور وتأخير الطبيب اللحظي.",
				),
			})}

      <div class="grid-asymmetric animate-in">
        <section class="card-surface stack-md">
          <div>
            <div class="card-header" style="margin-bottom:0.75rem;">
              <h2>${t("Wait-Time Calculator", "حاسبة زمن الانتظار")}</h2>
            </div>
            <form id="wait-est-form" class="stack-sm">
              <div class="field">
                <label for="wt-doc-sel">${t("Physician Track", "مسار الطبيب")}</label>
                <select class="select" id="wt-doc-sel" name="doctor_id">
                  ${doctors.map((d) => `<option value="${d.id}" ${d.id === Number(selectedDocId) ? "selected" : ""}>${esc(d.name)} (${esc(d.specialization_label)})</option>`).join("")}
                </select>
              </div>
              <div class="field">
                <label for="wt-date">${t("Date", "التاريخ")}</label>
                <input class="input input-ltr" type="date" id="wt-date" name="appointment_date" value="${esc(targetDate)}"/>
              </div>
              <div class="field">
                <label for="wt-time">${t("Scheduled Slot Time", "وقت الموعد")}</label>
                <input class="input input-ltr" type="time" id="wt-time" name="appointment_time" value="${esc(targetTime)}"/>
              </div>
              <button type="submit" class="btn btn-primary" style="width:100%;">${t("Compute Wait Time", "حساب وقت الانتظار")}</button>
            </form>
          </div>

          ${
						doc
							? `
            <div class="card-subtle">
              <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:0.5rem;">
                <span class="muted-small" style="font-weight:600;">${t("Live Physician Delay", "تأخير الطبيب الحالي")}</span>
                <span class="pill-badge ${doc.current_delay_minutes > 0 ? "pill-warning" : "pill-success"}">${ltr(`+${doc.current_delay_minutes}m`)}</span>
              </div>
              <div class="btn-row">
                <button type="button" class="btn btn-secondary btn-sm" data-wt-delay="0" ${doc.current_delay_minutes === 0 ? "disabled" : ""}>${t("On Time (0m)", "منتظم (0m)")}</button>
                <button type="button" class="btn btn-secondary btn-sm" data-wt-delay="${doc.current_delay_minutes + 10}">${ltr("+10m")}</button>
                <button type="button" class="btn btn-soft-warning btn-sm" data-wt-delay="${doc.current_delay_minutes + 20}">${ltr("+20m")}</button>
              </div>
            </div>
          `
							: ""
					}

          ${
						estimate
							? `
            <div class="card-subtle" style="background:var(--brand-soft);">
              <div class="muted-small" style="color:var(--brand-soft-text);font-weight:600;">${t("Estimated Wait", "زمن الانتظار المتوقع")}</div>
              <div style="font-size:1.625rem;font-weight:800;color:var(--brand-primary);margin-top:0.125rem;">${esc(estimate.wait_label)}</div>
              <div style="font-size:0.8125rem;color:var(--text-secondary);margin-top:0.25rem;">
                ${t("Projected Room Call:", "وقت النداء المتوقع:")} <strong>${ltr(estimate.expected_call_time)}</strong>
              </div>
              <p style="margin-top:0.5rem;font-size:0.8125rem;color:var(--text-secondary);">${esc(estimate.explanation)}</p>
            </div>
          `
							: ""
					}
        </section>

        <section class="table-card">
          <div class="table-toolbar">
            <div>
              <h2>${t("Active Track Queue", "طابور الزيارات النشطة")}</h2>
              <span class="card-header-sub">${esc(doc?.name || "")} · ${ltr(targetDate)}</span>
            </div>
            <span class="pill-badge pill-info">${queue.length} ${t("in queue", "بالطابور")}</span>
          </div>
          ${renderTable({
						columns: [
							{ key: "id", label: "#", render: (q) => ltr(`#${q.id}`) },
							{
								key: "time",
								label: t("Slot", "الموعد"),
								render: (q) => ltr(q.time),
							},
							{
								key: "patient",
								label: t("Patient", "المريض"),
								render: (q) => `<div class="cell-primary">${esc(q.patient)}</div>`,
							},
							{
								key: "patients_ahead",
								label: t("Patients Ahead", "مرضى قبله"),
								render: (q) => ltr(q.patients_ahead),
							},
							{
								key: "est_wait_label",
								label: t("Projected Wait", "الانتظار المتوقع"),
								render: (q) =>
									`<span class="pill-badge ${q.est_wait > 20 ? "pill-warning" : "pill-success"}"><span class="pill-dot" aria-hidden="true"></span>${esc(q.est_wait_label)}</span>`,
							},
							{
								key: "expected_call",
								label: t("Est. Entry", "وقت الدخول"),
								render: (q) => ltr(q.expected_call),
							},
						],
						rows: queue,
						emptyText: t(
							"No active visits scheduled in this track on the selected date.",
							"لا توجد مواعيد نشطة في هذا المسار للتاريخ المحدد.",
						),
					})}
        </section>
      </div>
    `;

		container
			.querySelector("#wt-doc-sel")
			?.addEventListener("change", async (e) => {
				selectedDocId = Number(e.currentTarget.value);
				await refreshEstimate();
				await draw();
			});

		container
			.querySelector("#wait-est-form")
			?.addEventListener("submit", async (e) => {
				e.preventDefault();
				const fd = new FormData(e.currentTarget);
				selectedDocId = Number(fd.get("doctor_id"));
				targetDate = String(fd.get("appointment_date"));
				targetTime = String(fd.get("appointment_time"));
				await refreshEstimate();
				await draw();
			});

		container.querySelectorAll("[data-wt-delay]").forEach((btn) => {
			btn.addEventListener("click", async () => {
				const val = Number(btn.getAttribute("data-wt-delay"));
				await api(`/api/doctors/${selectedDocId}/delay`, {
					method: "PATCH",
					body: { delay_minutes: val },
				});
				const d = doctors.find((x) => x.id === Number(selectedDocId));
				if (d) d.current_delay_minutes = val;
				await refreshEstimate();
				showToast(
					t("Physician delay updated.", "تم تحديث تأخير الطبيب."),
					"success",
				);
				await draw();
			});
		});
	}

	await draw();
}

/* ======================== 4. SMART SLOT OPTIMIZER & BACKFILL ======================== */
export async function renderOptimizerView(container) {
	let tab = "slots";
	let rankedSlots = [];

	const [docsRes, patsRes] = await Promise.all([
		api("/api/doctors"),
		api("/api/patients"),
	]);
	const doctors = docsRes.doctors || [];
	const patients = patsRes.patients || [];

	let searchCtx = {
		patient_id: patients[0]?.id || 1,
		doctor_id: doctors[0]?.id || 1,
		preferred_date: todayIso(1),
		preferred_time_of_day: "any",
		horizon_days: 5,
	};

	if (patients.length > 0 && doctors.length > 0) {
		try {
			const initRes = await api("/api/optimizer/recommend", {
				method: "POST",
				body: searchCtx,
			});
			rankedSlots = initRes.slots || [];
		} catch {
			rankedSlots = [];
		}
	}

	function openAddWaitlistModal() {
		openModal({
			title: t("Add to Priority Waitlist", "إضافة مريض لقائمة الانتظار"),
			subtitle: t(
				"Queue a patient for automatic matching when cancelled windows open.",
				"إدراج مريض ليتم ترشيحه تلقائياً فور توفر موعد ملغى مناسب.",
			),
			bodyHtml: `
        <form id="wait-add-form" class="form-grid">
          <div class="field span-full">
            <label for="wl-pat">${t("Patient", "المريض")}</label>
            <select class="select" id="wl-pat" name="patient_id">
              ${patients.map((p) => `<option value="${p.id}">${esc(p.full_name)}</option>`).join("")}
            </select>
          </div>
          <div class="field">
            <label for="wl-spec">${t("Preferred Specialty", "التخصص المطلوب")}</label>
            <select class="select" id="wl-spec" name="preferred_specialization">
              <option value="">${t("Any Specialty", "أي تخصص")}</option>
              ${SPECIALTIES.map((sp) => `<option value="${sp.key}">${t(sp.en, sp.ar)}</option>`).join("")}
            </select>
          </div>
          <div class="field">
            <label for="wl-prio">${t("Clinical Priority", "الأولوية")}</label>
            <select class="select" id="wl-prio" name="priority">
              <option value="urgent">${t("Urgent", "عاجل")}</option>
              <option value="normal" selected>${t("Normal", "عادي")}</option>
              <option value="flexible">${t("Flexible", "مرن")}</option>
            </select>
          </div>
          <div class="field span-full">
            <label for="wl-date">${t("Preferred Date", "التاريخ المفضل")}</label>
            <input class="input input-ltr" id="wl-date" type="date" name="preferred_date" value="${todayIso(1)}"/>
          </div>
        </form>
      `,
			footerHtml: `
        <button type="button" class="btn btn-secondary" id="wl-cancel">${t("Cancel", "إلغاء")}</button>
        <button type="submit" form="wait-add-form" class="btn btn-primary" id="wl-submit">${t("Add to Waitlist", "إضافة للقائمة")}</button>
      `,
			onMount: (dlg) => {
				dlg.querySelector("#wl-cancel")?.addEventListener("click", closeModal);
				dlg
					.querySelector("#wait-add-form")
					?.addEventListener("submit", async (e) => {
						e.preventDefault();
						const submitBtn = dlg.querySelector("#wl-submit") || e.submitter;
						await withButtonLock(submitBtn, async () => {
							const fd = new FormData(e.currentTarget);
							await api("/api/waitlist", {
								method: "POST",
								body: {
									patient_id: Number(fd.get("patient_id")),
									preferred_specialization: fd.get("preferred_specialization"),
									priority: fd.get("priority"),
									preferred_date: fd.get("preferred_date"),
								},
							});
							closeModal();
							tab = "waitlist";
							showToast(
								t("Waitlist entry added.", "تمت الإضافة لقائمة الانتظار."),
								"success",
							);
							await draw();
						});
					});
			},
		});
	}

	async function draw() {
		const [backfillRes, waitRes] = await Promise.all([
			api("/api/optimizer/backfill"),
			api("/api/waitlist"),
		]);
		const openSlots = backfillRes.open_slots || [];
		const waitlist = waitRes.waitlist || [];

		const actionsHtml = `<button type="button" class="btn btn-secondary btn-sm" id="opt-add-wait-btn">${ICONS.plus} <span>${t("Add to Waitlist", "إضافة لقائمة الانتظار")}</span></button>`;

		container.innerHTML = `
      ${renderPageHeader({
				title: t("Slot Optimizer & Backfill", "مُحسِّن المواعيد والتعويض"),
				desc: t(
					"Rank conflict-free slots by date proximity, period match, schedule contiguity, and refill cancellations.",
					"ترتيب أفضل الفترات المتاحة وفق معايير متعددة وتسكين مرضى قائمة الانتظار في المواعيد الملغاة.",
				),
				actionsHtml,
			})}

      <div class="tabs-bar" role="tablist" aria-label="${t("Optimizer views", "أقسام التحسين")}">
        <button type="button" role="tab" aria-selected="${tab === "slots"}" class="tab-btn ${tab === "slots" ? "is-active" : ""}" data-otab="slots">
          ${t("Optimal Slot Recommender", "ترشيح أنسب موعد")}
        </button>
        <button type="button" role="tab" aria-selected="${tab === "backfill"}" class="tab-btn ${tab === "backfill" ? "is-active" : ""}" data-otab="backfill">
          ${t("Cancellation Backfill", "تعويض الإلغاءات")}<span class="tab-count">${openSlots.length}</span>
        </button>
        <button type="button" role="tab" aria-selected="${tab === "waitlist"}" class="tab-btn ${tab === "waitlist" ? "is-active" : ""}" data-otab="waitlist">
          ${t("Priority Waitlist", "قائمة الانتظار")}<span class="tab-count">${waitlist.length}</span>
        </button>
      </div>

      ${
				tab === "slots"
					? `
        <div class="grid-asymmetric animate-in">
          <section class="card-surface">
            <div class="card-header"><h2>${t("Search Preferences", "معايير البحث الذكي")}</h2></div>
            <form id="opt-form" class="stack-sm">
              <div class="field">
                <label for="of-pat">${t("Patient", "المريض")}</label>
                <select class="select" id="of-pat" name="patient_id">
                  ${patients.map((p) => `<option value="${p.id}" ${p.id === searchCtx.patient_id ? "selected" : ""}>${esc(p.full_name)}</option>`).join("")}
                </select>
              </div>
              <div class="field">
                <label for="of-doc">${t("Physician", "الطبيب")}</label>
                <select class="select" id="of-doc" name="doctor_id">
                  ${doctors.map((d) => `<option value="${d.id}" ${d.id === searchCtx.doctor_id ? "selected" : ""}>${esc(d.name)} (${esc(d.specialization_label)})</option>`).join("")}
                </select>
              </div>
              <div class="field">
                <label for="of-date">${t("Preferred Date", "التاريخ المفضل")}</label>
                <input class="input input-ltr" id="of-date" type="date" name="preferred_date" value="${esc(searchCtx.preferred_date)}"/>
              </div>
              <div class="field">
                <label for="of-tod">${t("Time Preference", "الفترة المفضلة")}</label>
                <select class="select" id="of-tod" name="preferred_time_of_day">
                  <option value="any" ${searchCtx.preferred_time_of_day === "any" ? "selected" : ""}>${t("Any Time", "أي فترة")}</option>
                  <option value="morning" ${searchCtx.preferred_time_of_day === "morning" ? "selected" : ""}>${t("Morning", "صباحاً")}</option>
                  <option value="afternoon" ${searchCtx.preferred_time_of_day === "afternoon" ? "selected" : ""}>${t("Afternoon", "مساءً")}</option>
                </select>
              </div>
              <div class="field">
                <label for="of-hor">${t("Search Horizon (days)", "نطاق البحث بالأيام")}</label>
                <input class="input input-ltr" id="of-hor" type="number" name="horizon_days" min="1" max="14" value="${searchCtx.horizon_days}"/>
              </div>
              <button type="submit" class="btn btn-primary" style="width:100%;">${t("Rank Available Slots", "ترتيب أفضل الفترات")}</button>
            </form>
          </section>

          <section class="stack-md">
            <div style="display:flex;align-items:center;justify-content:space-between;gap:0.75rem;">
              <h2 style="font-size:1rem;font-weight:700;">${t("Ranked Conflict-Free Slots", "أفضل المواعيد المرشحة")}</h2>
              <span class="muted-small">${rankedSlots.length} ${t("options", "خيار متاح")}</span>
            </div>
            ${
							rankedSlots.length === 0
								? `<div class="card-surface"><div class="empty-state"><div class="empty-state-icon">${ICONS.optimizer}</div><strong>${t("No open slots found in this horizon", "لا توجد فترات شاغرة في هذا النطاق")}</strong><p>${t("Try widening the search horizon or selecting another date.", "جرّب زيادة نطاق البحث بالأيام أو اختيار تاريخ آخر.")}</p></div></div>`
								: `
              <div class="op-grid">
                ${rankedSlots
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
                      ${formatReasonChips(s.breakdown)}
                      <div style="margin-top:0.625rem;">${riskPill(s.risk_category, s.risk_label, s.noshow_pct)}</div>
                    </div>
                    <button type="button" class="btn btn-primary btn-sm" style="width:100%;" data-opt-book="${idx}">${t("Book This Slot", "حجز هذه الفترة")}</button>
                  </article>
                `,
									)
									.join("")}
              </div>
            `
						}
          </section>
        </div>
      `
					: tab === "backfill"
						? `
        <section class="animate-in">
          ${
						openSlots.length === 0
							? `<div class="card-surface"><div class="empty-state"><div class="empty-state-icon">${ICONS.appointments}</div><strong>${t("No open future cancellations waiting for backfill", "لا توجد مواعيد ملغاة شاغرة بانتظار التعويض حالياً")}</strong><p>${t("When an upcoming appointment is cancelled, matching waitlist patients appear here automatically.", "عند إلغاء أي موعد قادم، يظهر هنا تلقائياً مع أفضل المرشحين من قائمة الانتظار.")}</p></div></div>`
							: `
            <div class="op-grid">
              ${openSlots
								.map(
									(slot) => `
                <article class="op-card">
                  <div>
                    <div style="display:flex;align-items:center;justify-content:space-between;gap:0.5rem;margin-bottom:0.25rem;">
                      <strong>${esc(slot.doctor_name)}</strong>
                      <span class="pill-badge pill-warning">${ltr(`${slot.appointment_date} · ${slot.appointment_time}`)}</span>
                    </div>
                    <div class="muted-small" style="margin-bottom:0.75rem;">${esc(slot.specialty_label)}</div>
                    ${
											(slot.candidates || []).length === 0
												? `<div class="card-subtle muted-small">${t("No waiting-list candidate matches this specialty yet.", "لا يوجد مرشح مطابق في قائمة الانتظار حالياً.")}</div>`
												: `<div class="stack-sm">${(slot.candidates || [])
														.map(
															(c) => `
                          <div class="card-subtle">
                            <div style="display:flex;align-items:center;justify-content:space-between;gap:0.5rem;">
                              <strong style="font-size:0.875rem;">${esc(c.patient_name)}</strong>
                              <span class="pill-badge pill-success">${ltr(`${c.match_score} pts`)} · ${esc(c.priority_label)}</span>
                            </div>
                            ${formatReasonChips(c.reasons)}
                            <button type="button" class="btn btn-primary btn-sm" style="width:100%;margin-top:0.625rem;" data-alloc='${JSON.stringify(
															{
																doctor_id: slot.doctor_id,
																patient_id: c.patient_id,
																waiting_id: c.id,
																appointment_date: slot.appointment_date,
																appointment_time: slot.appointment_time,
																duration_minutes: slot.duration_minutes || 30,
															},
														)}'>${t("Allocate Slot", "تسكين المريض")}</button>
                          </div>
                        `,
														)
														.join("")}</div>`
										}
                  </div>
                </article>
              `,
								)
								.join("")}
            </div>
          `
					}
        </section>
      `
						: `
        <section class="table-card animate-in">
          <div class="table-toolbar">
            <div>
              <h2>${t("Priority Waiting List", "قائمة الانتظار حسب الأولوية")}</h2>
              <span class="card-header-sub">${t("Patients queued for immediate cancellation backfill", "المرضى المسجلون للحصول على أقرب موعد متاح")}</span>
            </div>
          </div>
          ${renderTable({
						columns: [
							{
								key: "patient_name",
								label: t("Patient", "المريض"),
								render: (w) => `<div class="cell-primary">${esc(w.patient_name)}</div>`,
							},
							{ key: "specialty_label", label: t("Specialty", "التخصص") },
							{
								key: "preferred_date",
								label: t("Target Date", "التاريخ المفضل"),
								render: (w) =>
									w.preferred_date
										? ltr(w.preferred_date)
										: `<span class="muted-small">${t("Flexible", "مرن")}</span>`,
							},
							{
								key: "priority_label",
								label: t("Priority", "الأولوية"),
								render: (w) =>
									`<span class="pill-badge ${w.priority === "urgent" ? "pill-danger" : "pill-info"}"><span class="pill-dot" aria-hidden="true"></span>${esc(w.priority_label)}</span>`,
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
									`<button type="button" class="icon-btn icon-btn-danger" data-del-wait="${w.id}" aria-label="${t("Remove from waitlist", "إزالة من قائمة الانتظار")} ${esc(w.patient_name)}" title="${t("Remove", "حذف")}">${ICONS.trash}</button>`,
							},
						],
						rows: waitlist,
						emptyText: t(
							"The priority waiting list is currently empty.",
							"قائمة الانتظار فارغة حالياً.",
						),
					})}
        </section>
      `
			}
    `;

		container
			.querySelector("#opt-add-wait-btn")
			?.addEventListener("click", openAddWaitlistModal);

		container.querySelectorAll("[data-otab]").forEach((btn) => {
			btn.addEventListener("click", () => {
				tab = btn.getAttribute("data-otab");
				draw();
			});
		});

		container
			.querySelector("#opt-form")
			?.addEventListener("submit", async (e) => {
				e.preventDefault();
				const fd = new FormData(e.currentTarget);
				searchCtx = {
					patient_id: Number(fd.get("patient_id")),
					doctor_id: Number(fd.get("doctor_id")),
					preferred_date: String(fd.get("preferred_date")),
					preferred_time_of_day: String(fd.get("preferred_time_of_day")),
					horizon_days: Number(fd.get("horizon_days") || 5),
				};
				const res = await api("/api/optimizer/recommend", {
					method: "POST",
					body: searchCtx,
				});
				rankedSlots = res.slots || [];
				await draw();
			});

		container.querySelectorAll("[data-opt-book]").forEach((btn) => {
			btn.addEventListener("click", async () => {
				const s = rankedSlots[Number(btn.getAttribute("data-opt-book"))];
				if (!s || !searchCtx) return;
				await withButtonLock(btn, async () => {
					await api("/api/appointments", {
						method: "POST",
						body: {
							patient_id: searchCtx.patient_id,
							doctor_id: searchCtx.doctor_id,
							appointment_date: s.date,
							appointment_time: s.start_time,
							reason_for_visit: t("AI-Optimized Slot Booking", "حجز مُحسَّن ذكياً"),
							sms_sent: true,
						},
					});
					const refreshed = await api("/api/optimizer/recommend", {
						method: "POST",
						body: searchCtx,
					});
					rankedSlots = refreshed.slots || [];
					showToast(
						t("Optimal slot booked.", "تم حجز الفترة المرشحة بنجاح."),
						"success",
					);
					await draw();
				});
			});
		});

		container.querySelectorAll("[data-alloc]").forEach((btn) => {
			btn.addEventListener("click", async () => {
				const payload = JSON.parse(btn.getAttribute("data-alloc") || "{}");
				await withButtonLock(btn, async () => {
					await api("/api/optimizer/backfill/allocate", {
						method: "POST",
						body: payload,
					});
					showToast(
						t(
							"Cancelled slot allocated to waitlist patient.",
							"تم تسكين المريض في الموعد الملغى بنجاح.",
						),
						"success",
					);
					await draw();
				});
			});
		});

		container.querySelectorAll("[data-del-wait]").forEach((btn) => {
			btn.addEventListener("click", async () => {
				await api(`/api/waitlist/${btn.getAttribute("data-del-wait")}`, {
					method: "DELETE",
				});
				showToast(t("Entry removed.", "تمت إزالة الطلب."), "info");
				await draw();
			});
		});
	}

	await draw();
}
