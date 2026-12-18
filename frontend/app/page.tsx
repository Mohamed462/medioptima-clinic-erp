"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Activity, ArrowDownLeft, ArrowLeft, ArrowRight, CalendarDays, Check, Clock3, Download, Globe2, LayoutDashboard, LogOut, Menu, Plus, Search, ShieldCheck, Stethoscope, Users, X, SlidersHorizontal, ScrollText, Building2, MessageCircle, Printer, UserPlus, HeartPulse, AlertTriangle, Copy, Send, Eye, EyeOff } from "lucide-react";

type User = { id: number; username: string; full_name: string; role: string; patient_id?: number; doctor_id?: number };
type ApiResult = Record<string, any>;
type PageKey = "dashboard" | "appointments" | "patients" | "doctors" | "prediction" | "waiting" | "optimizer" | "admin_audit" | "patient_portal" | "erp" | "invoices";

const copy = {
  ar: { brand: "MediOptima", sub: "إدارة العيادة بذكاء", login: "مرحبًا بعودتك", loginSub: "سجّل الدخول إلى مساحة العمل الخاصة بعيادتك", user: "اسم المستخدم", pass: "كلمة المرور", enter: "تسجيل الدخول", title: "لوحة التحكم", dashboard: "نظرة عامة", appointments: "المواعيد", patients: "المرضى", doctors: "الأطباء", prediction: "مخاطر عدم الحضور", waiting: "قائمة الانتظار", optimizer: "تحسين المواعيد", admin_audit: "الحوكمة وسجل التدقيق", portal: "بوابة المريض", erp: "مركز العيادة", invoices: "الفواتير والتحصيل", today: "اليوم", upcoming: "المواعيد القادمة", load: "جاري تحميل بيانات العيادة…", noData: "لا توجد بيانات لعرضها بعد", search: "ابحث بالاسم أو الرقم", newAppt: "موعد جديد", language: "English", logout: "تسجيل الخروج", apptCount: "مواعيد اليوم", patientsCount: "المرضى المسجلون", doctorCount: "الأطباء", waitCount: "قائمة الانتظار", risk: "مخاطر مرتفعة", appointment: "المريض والموعد", physician: "الطبيب", status: "الحالة", riskLevel: "مستوى المخاطرة", date: "التاريخ", time: "الوقت", actions: "إجراء", estimate: "الانتظار المتوقع", explanation: "توقعات داعمة للموظف، وليست تشخيصًا أو قرارًا آليًا.", notice: "بيئة عرض محلية — استخدم بيانات اصطناعية فقط", refresh: "تحديث", error: "تعذّر تحميل البيانات. تحقق من اتصال الخادم ثم أعد المحاولة.", welcome: "صباح الخير", todayAgenda: "جدول اليوم", atAGlance: "ملخص العيادة", priority: "يحتاج متابعة", appointmentList: "إدارة المواعيد", patientList: "دليل المرضى", doctorList: "فريق الأطباء", patientSpace: "مواعيدي الصحية", nextVisit: "الزيارة القادمة", noVisits: "لا توجد مواعيد قادمة حاليًا", patientHint: "يمكنك الاطلاع على مواعيدك وبيانات الزيارة من هذه الصفحة.", all: "الكل", scheduled: "مجدول", confirmed: "مؤكد", arrived: "وصل", completed: "مكتمل", cancelled: "ملغي", noshow: "لم يحضر", low: "منخفض", medium: "متوسط", high: "مرتفع", appointmentRisk: "توزيع مخاطر المواعيد", aiCard: "مؤشر عدم الحضور", modelNote: "مؤشر مبني على بيانات تاريخية؛ يجب التحقق من ملاءمته محليًا قبل استخدامه تشغيليًا.", noAppointments: "لا توجد مواعيد مسجلة", specialty: "التخصص", workHours: "ساعات العمل", queue: "طلب انتظار", priorityUrgent: "عاجل", priorityNormal: "عادي", priorityFlexible: "مرن", changeRole: "تبديل حساب العرض", noResults: "لا توجد نتائج مطابقة", viewDetails: "التفاصيل", currentDay: "مواعيد اليوم", note: "لا تُدخل بيانات مرضى حقيقية", security: "مساحة MediOptima التجريبية", patientUnlinked: "تعذر ربط هذا الحساب بملف مريض. يُرجى التواصل مع العيادة." },
  en: { brand: "MediOptima", sub: "Intelligent clinic operations", login: "Welcome back", loginSub: "Sign in to your clinic workspace", user: "Username", pass: "Password", enter: "Sign in", title: "Workspace", dashboard: "Overview", appointments: "Appointments", patients: "Patients", doctors: "Physicians", prediction: "No-show risk", waiting: "Waiting list", optimizer: "Schedule optimization", admin_audit: "Governance & audit", portal: "Patient portal", erp: "Clinic workspace", invoices: "Billing & invoices", today: "Today", upcoming: "Upcoming appointments", load: "Loading clinic data…", noData: "Nothing to show yet", search: "Search name or ID", newAppt: "New appointment", language: "العربية", logout: "Sign out", apptCount: "Appointments today", patientsCount: "Registered patients", doctorCount: "Physicians", waitCount: "Waiting list", risk: "High risk", appointment: "Patient & appointment", physician: "Physician", status: "Status", riskLevel: "Risk level", date: "Date", time: "Time", actions: "Action", estimate: "Estimated wait", explanation: "Decision support for staff, not a diagnosis or automated decision.", notice: "Local demo — synthetic records only", refresh: "Refresh", error: "Could not load clinic data. Check the server and try again.", welcome: "Good morning", todayAgenda: "Today’s schedule", atAGlance: "Clinic at a glance", priority: "Follow-up needed", appointmentList: "Appointment management", patientList: "Patient directory", doctorList: "Care team", patientSpace: "My healthcare", nextVisit: "Next visit", noVisits: "No upcoming appointments", patientHint: "Review your appointments and visit details here.", all: "All", scheduled: "Scheduled", confirmed: "Confirmed", arrived: "Arrived", completed: "Completed", cancelled: "Cancelled", noshow: "No-show", low: "Low", medium: "Medium", high: "High", appointmentRisk: "Appointment risk profile", aiCard: "No-show indicator", modelNote: "Historical model estimate; validate locally before operational use.", noAppointments: "No appointments recorded", specialty: "Specialty", workHours: "Working hours", queue: "Waiting request", priorityUrgent: "Urgent", priorityNormal: "Normal", priorityFlexible: "Flexible", noResults: "No matching results", viewDetails: "Details", currentDay: "Today’s schedule", note: "Do not enter real patient data", security: "MediOptima demo workspace", patientUnlinked: "This account is not linked to a patient profile. Please contact the clinic." },
};

const routes: { key: PageKey; icon: typeof LayoutDashboard; roles: string[] }[] = [
  { key: "erp", icon: Building2, roles: ["admin", "doctor", "receptionist"] },
  { key: "dashboard", icon: LayoutDashboard, roles: ["admin", "doctor", "receptionist"] },
  { key: "appointments", icon: CalendarDays, roles: ["admin", "doctor", "receptionist"] },
  { key: "patients", icon: Users, roles: ["admin", "doctor", "receptionist"] },
  { key: "doctors", icon: Stethoscope, roles: ["admin", "receptionist"] },
  { key: "prediction", icon: Activity, roles: ["admin", "doctor", "receptionist"] },
  { key: "waiting", icon: Clock3, roles: ["admin", "doctor", "receptionist"] },
  { key: "optimizer", icon: SlidersHorizontal, roles: ["admin", "receptionist"] },
  { key: "admin_audit", icon: ScrollText, roles: ["admin"] },
  { key: "invoices", icon: ScrollText, roles: ["admin", "receptionist"] },
  { key: "patient_portal", icon: ShieldCheck, roles: ["patient"] },
];
const api = async (path: string, options?: RequestInit): Promise<ApiResult> => {
  const method = (options?.method || "GET").toUpperCase();
  const safeToRetry = method === "GET";
  const requestId = typeof crypto !== "undefined" && "randomUUID" in crypto ? crypto.randomUUID() : `${Date.now()}-${Math.random().toString(36).slice(2)}`;
  let lastError: Error | null = null;
  for (let attempt = 0; attempt < (safeToRetry ? 3 : 1); attempt += 1) {
    const controller = new AbortController();
    const timeout = window.setTimeout(() => controller.abort(), 15000);
    const externalSignal = options?.signal;
    const abortFromCaller = () => controller.abort();
    externalSignal?.addEventListener("abort", abortFromCaller, { once: true });
    try {
      const response = await fetch(path, {
        ...options,
        signal: controller.signal,
        credentials: "same-origin",
        headers: { "Content-Type": "application/json", "X-Request-ID": requestId, ...options?.headers },
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        const message = typeof data.error === "string" && data.error.trim() ? data.error : `Request failed (HTTP ${response.status}).`;
        const error = new Error(message) as Error & { status?: number; code?: string };
        error.status = response.status;
        error.code = typeof data.error_code === "string" ? data.error_code : undefined;
        (error as Error & { requestId?: string }).requestId = response.headers.get("x-request-id") || undefined;
        if (safeToRetry && response.status >= 500 && attempt < 2) { lastError = error; await new Promise(resolve => window.setTimeout(resolve, 250 * (attempt + 1))); continue; }
        throw error;
      }
      return data;
    } catch (error) {
      const aborted = error instanceof DOMException && error.name === "AbortError";
      const normalized = aborted ? new Error(externalSignal?.aborted ? "Request cancelled." : "Request timed out. Please retry.") : error instanceof Error ? error : new Error("Request failed.");
      lastError = normalized;
      if (!externalSignal?.aborted && safeToRetry && attempt < 2 && (!((normalized as Error & { status?: number }).status) || (normalized as Error & { status?: number }).status! >= 500)) {
        await new Promise(resolve => window.setTimeout(resolve, 250 * (attempt + 1)));
        continue;
      }
      throw normalized;
    } finally {
      window.clearTimeout(timeout);
      externalSignal?.removeEventListener("abort", abortFromCaller);
    }
  }
  throw lastError || new Error("Request failed.");
};
const localDateIso = (date = new Date()) => {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
};
const localTomorrowIso = () => {
  const tomorrow = new Date();
  tomorrow.setDate(tomorrow.getDate() + 1);
  return localDateIso(tomorrow);
};
const normalizeSearch = (value: unknown) => String(value ?? "")
  .normalize("NFD")
  .replace(/[\u0300-\u036f\u064B-\u065F\u0670]/g, "")
  .trim()
  .toLocaleLowerCase();
const matchesSearch = (query: string, ...values: unknown[]) => {
  const needle = normalizeSearch(query);
  return !needle || values.some((value) => normalizeSearch(value).includes(needle));
};
function useDialogEscape(onClose: () => void, active = true) {
  useEffect(() => {
    if (!active) return;
    const dialogs = Array.from(document.querySelectorAll<HTMLElement>('[role="dialog"]'));
    const dialog = dialogs.at(-1);
    if (!dialog) return;
    const previousFocus = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    const heading = dialog.querySelector<HTMLElement>("h1, h2, h3, [data-dialog-heading]");
    if (heading && !heading.hasAttribute("tabindex")) heading.setAttribute("tabindex", "-1");
    (heading || dialog).focus();
    const focusableSelector = 'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") { event.preventDefault(); onClose(); return; }
      if (event.key !== "Tab") return;
      const focusable = Array.from(dialog.querySelectorAll<HTMLElement>(focusableSelector)).filter(node => !node.hidden && node.getAttribute("aria-hidden") !== "true");
      if (!focusable.length) { event.preventDefault(); dialog.focus(); return; }
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (event.shiftKey && (document.activeElement === first || !dialog.contains(document.activeElement))) { event.preventDefault(); last.focus(); }
      else if (!event.shiftKey && (document.activeElement === last || !dialog.contains(document.activeElement))) { event.preventDefault(); first.focus(); }
    };
    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("keydown", handleKeyDown);
      if (heading?.getAttribute("tabindex") === "-1") heading.removeAttribute("tabindex");
      if (previousFocus?.isConnected) previousFocus.focus();
    };
  }, [active, onClose]);
}

const dateLabel = (value: string, lang: "ar" | "en") => {
  if (!value) return "—";
  const parsed = new Date(`${value}T12:00:00`);
  return Number.isNaN(parsed.valueOf()) ? value : new Intl.DateTimeFormat(lang === "ar" ? "ar-EG" : "en-US", { day: "numeric", month: "short", year: "numeric" }).format(parsed);
};
const numberLabel = (value: number, lang: "ar" | "en") => new Intl.NumberFormat(lang === "ar" ? "ar-EG" : "en-US").format(Number.isFinite(Number(value)) ? Number(value) : 0);
const timePreferenceLabel = (value: string, lang: "ar" | "en") => ({
  any: lang === "ar" ? "أي وقت" : "Any time",
  morning: lang === "ar" ? "الصباح" : "Morning",
  afternoon: lang === "ar" ? "بعد الظهر" : "Afternoon",
  evening: lang === "ar" ? "المساء" : "Evening",
} as Record<string, string>)[String(value || "any").toLowerCase()] || value;
const tKey = (key: string, lang: "ar" | "en") => (copy[lang] as any)[key] || key;

export default function Home() {
  const [lang, setLang] = useState<"ar" | "en">("ar");
  const [user, setUser] = useState<User | null>(null);
  const [boot, setBoot] = useState<ApiResult | null>(null);
  const [page, setPage] = useState<PageKey>("erp");
  const [data, setData] = useState<ApiResult>({});
  const loadedPage = useRef<PageKey | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [signingOut, setSigningOut] = useState(false);
  const [signOutMessage, setSignOutMessage] = useState("");
  const [online, setOnline] = useState(true);
  const [lastRefreshedAt, setLastRefreshedAt] = useState<Date | null>(null);
  const [mobileNav, setMobileNav] = useState(false);
  const [toast, setToast] = useState("");
  const [bookingOpen, setBookingOpen] = useState(false);
  const [recordDialog, setRecordDialog] = useState<"patient" | "doctor" | null>(null);
  const [slotSuggestions, setSlotSuggestions] = useState<any[]>([]);
  const [bookingOptions, setBookingOptions] = useState<{ patients: any[]; doctors: any[] }>({ patients: [], doctors: [] });
  const loadSequence = useRef(0);
  const pageLoadController = useRef<AbortController | null>(null);
  const [booking, setBooking] = useState({ patient_id: "", doctor_id: "", appointment_date: "", appointment_time: "09:00", reason_for_visit: "", new_patient: false, first_name: "", last_name: "", phone: "", age: "35", hypertension: false, diabetes: false, disability: false, scholarship: false });
  const text = useMemo(() => copy[lang], [lang]);

  const bootstrap = useCallback(async () => {
    try {
      const next = await api("/api/bootstrap");
      let active = next;
      if (!active.user && active.local_workspace_enabled) {
        await api("/api/auth/local-workspace", { method: "POST", body: JSON.stringify({ username: "admin", local_workspace: true }) });
        active = await api("/api/bootstrap");
      }
      setBoot(active); setUser(active.user || null);
      const preferred = active.lang === "en" ? "en" : "ar";
      setLang(preferred);
      document.documentElement.lang = preferred; document.documentElement.dir = preferred === "ar" ? "rtl" : "ltr";
      if (!active.user) setPage("erp");
      else if (active.user.role === "patient") setPage("patient_portal");
      else setPage("erp");
    } catch { setError(text.error); }
    finally { setLoading(false); }
  }, [text.error]);

  const loadPage = useCallback(async (target: PageKey, currentUser = user) => {
    pageLoadController.current?.abort();
    const controller = new AbortController();
    pageLoadController.current = controller;
    const request = (path: string, options?: RequestInit) => api(path, { ...options, signal: controller.signal });
    const sequence = ++loadSequence.current;
    const isCurrent = () => sequence === loadSequence.current;
    const updateData = (next: ApiResult) => { if (isCurrent()) { setData(next); loadedPage.current = target; setLastRefreshedAt(new Date()); } };
    setLoading(true); setError("");
    try {
      if (target === "dashboard") {
        const [dashboard, appointments] = await Promise.all([request("/api/dashboard"), request("/api/appointments")]);
        updateData({ ...dashboard, appointments: appointments.appointments || [] });
      }
      else if (target === "appointments") updateData(await request("/api/appointments"));
      else if (target === "patients") updateData(await request("/api/patients"));
      else if (target === "doctors") {
        const [doctorData, appointmentData] = await Promise.all([request("/api/doctors"), request("/api/appointments")]);
        const todayVisits = (appointmentData.appointments || []).filter((appointment: any) => appointment.appointment_date === localDateIso() && !["cancelled", "no_show"].includes(String(appointment.status).toLowerCase()));
        updateData({ doctors: (doctorData.doctors || []).map((doctor: any) => ({ ...doctor, today_appointment_count: todayVisits.filter((appointment: any) => appointment.doctor_id === doctor.id).length })) });
      }
      else if (target === "waiting") {
        const [waitlist, queue] = await Promise.all([currentUser?.role === "doctor" ? Promise.resolve({ waitlist: [] }) : request("/api/waitlist?status=All"), request("/api/waiting/queue")]);
        updateData({ waitlist: waitlist.waitlist || [], queue: queue.queue || [] });
      }
      else if (target === "prediction") updateData(await request("/api/ai/audit-upcoming", { method: "POST", body: JSON.stringify({ days: 30 }) }));
      else if (target === "optimizer") updateData(await request("/api/optimizer/backfill"));
      else if (target === "admin_audit") { const [audit, accounts] = await Promise.all([request("/api/admin/audit-logs"), request("/api/admin/users")]); updateData({ logs: audit.logs || [], users: accounts.users || [], settings: boot?.settings || {} }); }
      else if (target === "patient_portal") {
        const [appointments, waitlist] = await Promise.all([request("/api/appointments"), currentUser?.patient_id ? request("/api/waitlist?status=All") : Promise.resolve({ waitlist: [] })]);
        updateData({ appointments: appointments.appointments || [], waitlist: waitlist.waitlist || [] });
      }
      else if (target === "invoices") updateData(await request("/api/invoices"));
      else if (target === "erp") {
        const requests: Promise<ApiResult>[] = [request("/api/dashboard"), request("/api/appointments"), request("/api/patients"), request("/api/doctors")];
        if (currentUser?.role !== "doctor") requests.push(request("/api/invoices"));
        const [records, aiAudit] = await Promise.all([
          Promise.all(requests),
          request("/api/ai/audit-upcoming", { method: "POST", body: JSON.stringify({ days: 30 }) }).catch(() => null),
        ]);
        const [dashboard, appointments, patients, doctors, invoices] = records;
        updateData({ ...dashboard, appointments: appointments.appointments || [], patients: patients.patients || [], doctors: doctors.doctors || [], invoices: invoices?.invoices || [], aiRiskAlerts: aiAudit?.audit || [], aiRiskAlertsAvailable: Boolean(aiAudit?.ok), aiRiskThreshold: aiAudit?.high_risk_threshold ?? 0.55 });
      }
    } catch (e) {
      if (isCurrent()) {
        setError(e instanceof Error ? e.message : text.error);
        if (loadedPage.current !== target) setData({});
      }
    } finally {
      if (isCurrent()) {
        setLoading(false);
        if (pageLoadController.current === controller) pageLoadController.current = null;
      }
    }
  }, [boot, user, text.error]);

  useEffect(() => { void bootstrap(); }, [bootstrap]);
  useEffect(() => { if (user) void loadPage(page, user); }, [page, user, loadPage]);
  useEffect(() => () => {
    loadSequence.current += 1;
    pageLoadController.current?.abort();
    pageLoadController.current = null;
  }, []);
  useEffect(() => { if (!toast) return; const timer = setTimeout(() => setToast(""), 3000); return () => clearTimeout(timer); }, [toast]);
  useEffect(() => {
    const updateConnection = () => setOnline(navigator.onLine);
    updateConnection();
    window.addEventListener("online", updateConnection);
    window.addEventListener("offline", updateConnection);
    return () => { window.removeEventListener("online", updateConnection); window.removeEventListener("offline", updateConnection); };
  }, []);

  const signIn = async () => {
    if (busy) return;
    setBusy(true); setError(""); setSignOutMessage("");
    try {
      await api("/api/auth/login", { method: "POST", body: JSON.stringify({ username, password }) });
      await bootstrap();
    } catch (e) { setError(e instanceof Error ? e.message : text.error); }
    finally { setPassword(""); setBusy(false); }
  };
  const removeWaitlistEntry = async (entry: any) => {
    if (busy) return;
    const patient = entry.patient_name || entry.full_name || `#${entry.patient_id || ""}`;
    const prompt = user?.role === "patient"
      ? (lang === "ar" ? "إلغاء طلبك للانضمام إلى قائمة الانتظار؟" : "Cancel your request to join the waiting list?")
      : (lang === "ar" ? `إزالة طلب الانتظار للمريض ${patient}؟` : `Remove the waiting-list request for ${patient}?`);
    if (!window.confirm(prompt)) return;
    setBusy(true); setError("");
    try { await api(`/api/waitlist/${entry.id}`, { method: "DELETE" }); setToast(lang === "ar" ? "تمت إزالة طلب الانتظار." : "Waiting-list request removed."); await loadPage(page); }
    catch (e) { setError(e instanceof Error ? e.message : text.error); }
    finally { setBusy(false); }
  };
  const joinPatientWaitlist = async (payload: ApiResult) => {
    if (busy) return;
    setBusy(true); setError("");
    try {
      await api("/api/waitlist", { method: "POST", body: JSON.stringify(payload) });
      setToast(lang === "ar" ? "تم إرسال طلبك إلى قائمة الانتظار." : "Your earlier-visit request was added to the waiting list.");
    } catch (e) { const message = e instanceof Error ? e.message : text.error; setError(message); throw e; }
    finally { setBusy(false); }
  };
  const createReceptionAccount = async (payload: ApiResult) => {
    if (busy) return;
    setBusy(true); setError("");
    try {
      await api("/api/admin/users", { method: "POST", body: JSON.stringify({ ...payload, role: "receptionist" }) });
      setToast(lang === "ar" ? "تم إنشاء حساب موظف الاستقبال." : "Reception account created.");
      await loadPage(page);
    } catch (e) { const message = e instanceof Error ? e.message : text.error; setError(message); throw e; }
    finally { setBusy(false); }
  };
  const saveClinicSettings = async (settings: ApiResult) => {
    if (busy) return;
    setBusy(true); setError("");
    try {
      const result = await api("/api/admin/settings", { method: "PUT", body: JSON.stringify(settings) });
      setBoot(current => current ? { ...current, settings: result.settings } : current);
      setData(current => ({ ...current, settings: result.settings }));
      setToast(lang === "ar" ? "تم حفظ إعدادات العيادة." : "Clinic settings saved.");
    } catch (e) {
      const message = e instanceof Error ? e.message : text.error;
      setError(message);
      throw e;
    } finally { setBusy(false); }
  };
  const checkInAppointment = async (appointment: any) => {
    if (busy) return;
    setBusy(true); setError("");
    try {
      await api(`/api/appointments/${appointment.id}/check-in`, { method: "POST" });
      setToast(lang === "ar" ? "تم تسجيل وصول المريض." : "Patient arrival recorded.");
      await loadPage(page);
    } catch (error) { setError(error instanceof Error ? error.message : text.error); }
    finally { setBusy(false); }
  };
  const signOut = async () => {
    if (signingOut || busy) return;
    setSigningOut(true);
    setBusy(true); setError("");
    try {
      await api("/api/auth/logout", { method: "POST" });
      loadSequence.current += 1;
      setSignOutMessage(lang === "ar" ? "تم تسجيل الخروج بنجاح." : "You have signed out.");
      setUser(null); setData({});
    } catch (e) {
      setError(e instanceof Error ? e.message : text.error);
    } finally { setBusy(false); setSigningOut(false); }
  };
  const changeLanguage = async () => {
    const next = lang === "ar" ? "en" : "ar"; setLang(next);
    document.documentElement.lang = next; document.documentElement.dir = next === "ar" ? "rtl" : "ltr";
    await api("/api/lang", { method: "POST", body: JSON.stringify({ lang: next }) }).catch(() => setError(text.error));
  };
  const goto = (key: PageKey) => { setPage(key); setSearch(""); setMobileNav(false); };
  const openBooking = async () => {
    if (!user) return;
    try {
      const [patientResult, doctorResult] = user.role === "patient"
        ? [null, null]
        : await Promise.all([api("/api/patients"), api("/api/doctors")]);
      const patients = user.role === "patient" ? [] : (patientResult?.patients || []);
      const doctors = user.role === "patient" ? (boot?.public_doctors || []) : (doctorResult?.doctors || []);
      setBookingOptions({ patients, doctors }); setSlotSuggestions([]);
      setBooking({ patient_id: user.patient_id ? String(user.patient_id) : "", doctor_id: "", appointment_date: localTomorrowIso(), appointment_time: "09:00", reason_for_visit: "", new_patient: false, first_name: "", last_name: "", phone: "", age: "35", hypertension: false, diabetes: false, disability: false, scholarship: false });
      setBookingOpen(true);
    } catch (e) { setError(e instanceof Error ? e.message : text.error); }
  };
  const submitBooking = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!user || busy) return;
    if (booking.new_patient && (!booking.first_name.trim() || !booking.last_name.trim())) { setError(lang === "ar" ? "أدخل الاسم الأول واسم العائلة دون تركهما فارغين." : "Enter a first and last name; they cannot contain only spaces."); return; }
    setBusy(true); setError("");
    try {
      let patientId = Number(booking.patient_id);
      if (booking.new_patient) {
        const created = await api("/api/patients", { method: "POST", body: JSON.stringify({ first_name: booking.first_name.trim(), last_name: booking.last_name.trim(), phone: booking.phone.trim(), age: Number(booking.age), hypertension: booking.hypertension, diabetes: booking.diabetes, disability: booking.disability, scholarship: booking.scholarship, preferred_language: lang }) });
        patientId = Number(created.id);
      }
      await api("/api/appointments", { method: "POST", body: JSON.stringify({ ...booking, patient_id: patientId, doctor_id: Number(booking.doctor_id), duration_minutes: 30, sms_sent: false }) });
      setBookingOpen(false); setToast(lang === "ar" ? "تم تسجيل طلب الموعد بنجاح." : "Appointment request saved.");
      await loadPage(page);
    } catch (e) { setError(e instanceof Error ? e.message : text.error); }
    finally { setBusy(false); }
  };
  const recommendSlots = async () => {
    if (busy) return;
    if (!booking.doctor_id) { setError(lang === "ar" ? "اختر الطبيب أولاً لاقتراح مواعيد متاحة." : "Choose a physician first to see available suggestions."); return; }
    setBusy(true); setError("");
    try {
      const result = await api("/api/optimizer/recommend", { method: "POST", body: JSON.stringify({ doctor_id: Number(booking.doctor_id), patient_id: booking.patient_id ? Number(booking.patient_id) : undefined, preferred_date: booking.appointment_date, preferred_time: booking.appointment_time }) });
      setSlotSuggestions(result.slots || []);
      if (!result.slots?.length) setError(lang === "ar" ? "لا توجد مواعيد متاحة في الفترة المقترحة." : "No available slots were found in the suggested period.");
    } catch (e) { setError(e instanceof Error ? e.message : text.error); }
    finally { setBusy(false); }
  };
  const cancelAppointment = async (appointment: any) => {
    const label = `${appointment.patient_name || appointment.patient || ""} · ${appointment.appointment_date || appointment.date || ""} ${appointment.appointment_time || appointment.time || ""}`.trim();
    const question = lang === "ar" ? `تأكيد إلغاء الموعد التالي؟\n${label}\nستتغير الحالة من مجدول/مؤكد إلى ملغي.` : `Cancel this appointment?\n${label}\nIts status will change from scheduled/confirmed to cancelled.`;
    const reason = user?.role === "patient" ? (lang === "ar" ? "إلغاء من بوابة المريض" : "Patient portal cancellation") : window.prompt(lang === "ar" ? "أدخل سبب إلغاء الموعد (سيُحفظ في سجل التدقيق):" : "Enter a cancellation reason (it will be saved in the audit log):");
    if (reason === null) return;
    if (user?.role !== "patient" && !String(reason).trim()) { setError(lang === "ar" ? "سبب الإلغاء مطلوب." : "A cancellation reason is required."); return; }
    if (!window.confirm(question)) return;
    try {
      await api(`/api/appointments/${appointment.id}/status`, { method: "PATCH", body: JSON.stringify({ status: "cancelled", reason: String(reason).trim().slice(0, 250) }) });
      setToast(lang === "ar" ? "تم إلغاء الموعد." : "Appointment cancelled.");
      await loadPage(page);
    } catch (e) { setError(e instanceof Error ? e.message : text.error); }
  };
  const allocateWaitlist = async (slot: any, candidate: any) => {
    if (busy) return;
    const confirmText = lang === "ar" ? `هل تريد عرض الموعد ${slot.appointment_date} ${slot.appointment_time} على ${candidate.patient_name} وتأكيد التسكين؟` : `Allocate ${slot.appointment_date} ${slot.appointment_time} to ${candidate.patient_name}?`;
    if (!window.confirm(confirmText)) return;
    setBusy(true); setError("");
    try {
      await api("/api/optimizer/backfill/allocate", { method: "POST", body: JSON.stringify({ waiting_id: candidate.id, doctor_id: slot.doctor_id, patient_id: candidate.patient_id, appointment_date: slot.appointment_date, appointment_time: slot.appointment_time, duration_minutes: 30 }) });
      setToast(lang === "ar" ? "تم تأكيد التسكين وتسجيله." : "The appointment was allocated and recorded.");
      await loadPage(page);
    } catch (e) { setError(e instanceof Error ? e.message : text.error); }
    finally { setBusy(false); }
  };
  const saveRecord = async (kind: "patient" | "doctor", payload: any) => {
    if (busy) return;
    setBusy(true); setError("");
    try {
      const result = await api(`/api/${kind === "patient" ? "patients" : "doctors"}`, { method: "POST", body: JSON.stringify(payload) });
      setRecordDialog(null);
      setToast(lang === "ar" ? (kind === "patient" ? "تمت إضافة ملف المريض." : "تمت إضافة الطبيب إلى الفريق.") : (kind === "patient" ? "Patient profile added." : "Physician added to the team."));
      await loadPage(page);
      return result;
    } catch (e) { const message = e instanceof Error ? e.message : text.error; setError(message); throw e; }
    finally { setBusy(false); }
  };

  if (loading && !boot) return <main className="screen-center"><span className="loader" />{text.load}</main>;
  if (!user) return <Login lang={lang} text={text} username={username} password={password} setUsername={setUsername} setPassword={setPassword} onSubmit={() => signIn()} busy={busy} error={error} signOutMessage={signOutMessage} onLanguage={changeLanguage} />;

  const allowed = routes.filter((item) => (boot?.allowed_routes || routes.filter((r) => r.roles.includes(user.role)).map((r) => r.key)).includes(item.key));
  const userLabel = user.full_name || user.username;
  const initials = userLabel.split(/\s+/).slice(0, 2).map((w) => w[0]).join("");
  const pageTitle = tKey(page === "patient_portal" ? "portal" : page, lang);
  const clinicName = lang === "ar" ? (boot?.settings?.clinic_name_ar || "عيادة MediOptima") : (boot?.settings?.clinic_name || "MediOptima Clinic");
  const nav = <>{allowed.map(({ key, icon: Icon }) => <button key={key} type="button" aria-current={page === key ? "page" : undefined} className={`nav-item ${key === "erp" ? "nav-home" : ""} ${page === key ? "active" : ""}`} onClick={() => goto(key)}><Icon size={18} /><span>{tKey(key === "patient_portal" ? "portal" : key, lang)}</span>{page === key && <span className="nav-active" />}</button>)}</>;

  return <div className="app-shell">
    <a className="skip-link" href="#main-content">{lang === "ar" ? "انتقل إلى المحتوى الرئيسي" : "Skip to main content"}</a>
    {mobileNav && <button className="nav-backdrop" aria-label={lang === "ar" ? "إغلاق القائمة" : "Close navigation"} onClick={() => setMobileNav(false)} />}
    <aside className={`sidebar ${mobileNav ? "open" : ""}`}>
      <div className="brand"><div className="brand-mark"><Activity size={20} /></div><div><strong>{text.brand}</strong><span>{text.sub}</span></div><button className="mobile-close" onClick={() => setMobileNav(false)} aria-label={lang === "ar" ? "إغلاق القائمة" : "Close navigation"}><X size={18} /></button></div>
      <div className="clinic-identity"><div className="clinic-avatar">م</div><div><b>{clinicName}</b><small>{text.security}</small></div></div>
      <div className="nav-caption">{lang === "ar" ? "مساحة العمل" : "WORKSPACE"}</div><nav id="primary-navigation" aria-label={lang === "ar" ? "التنقل الرئيسي" : "Primary navigation"}>{nav}</nav>
      <div className="sidebar-bottom"><div className="workspace-alert"><span className="workspace-dot"/><div><strong>{text.notice}</strong><small>{text.note}</small></div></div><div className="profile"><div className="avatar">{initials}</div><div className="profile-info"><b>{userLabel}</b><span>{roleName(user.role, lang)}</span></div><button className="icon-button" onClick={signOut} disabled={busy} aria-busy={signingOut} aria-label={signingOut ? (lang === "ar" ? "جارٍ تسجيل الخروج" : "Signing out") : text.logout} title={signingOut ? (lang === "ar" ? "جارٍ تسجيل الخروج" : "Signing out") : text.logout}><LogOut size={17} /></button></div></div>
    </aside>
    <main className="main-area" id="main-content" tabIndex={-1}>
      <header className="topbar"><div className="top-start"><button className="icon-button mobile-menu" onClick={() => setMobileNav(true)} aria-label={lang === "ar" ? "فتح القائمة" : "Open menu"} aria-expanded={mobileNav} aria-controls="primary-navigation"><Menu size={20} /></button><div className="breadcrumbs"><span>{clinicName}</span>{lang === "ar" ? <ArrowLeft size={14} aria-hidden="true"/> : <ArrowRight size={14} aria-hidden="true"/>}<strong>{pageTitle}</strong></div></div><div className="top-actions"><div className="today-pill"><CalendarDays size={15} />{dateLabel(localDateIso(), lang)}</div><span className={`connection ${online ? "" : "connection-offline"}`} role="status"><span />{online ? (lang === "ar" ? "متصل" : "Online") : (lang === "ar" ? "غير متصل" : "Offline")}</span>{lastRefreshedAt && <time className="last-refreshed" dateTime={lastRefreshedAt.toISOString()}>{lang === "ar" ? "تحديث " : "Updated "}{new Intl.DateTimeFormat(lang === "ar" ? "ar-EG" : "en-US", { hour: "2-digit", minute: "2-digit" }).format(lastRefreshedAt)}</time>}<button className="language-button" onClick={changeLanguage}><Globe2 size={16}/>{text.language}</button></div></header>
      <div className="content">
        <div className="page-heading"><div><div className="eyebrow">{text.atAGlance}</div><h1>{page === "dashboard" ? `${text.welcome}، ${userLabel.split(" ")[0]}` : pageTitle}</h1><p>{page === "dashboard" ? text.todayAgenda : pageDescription(page, lang)}</p></div><div className="heading-actions">{(page === "appointments" || page === "patient_portal" || page === "erp") && <button className="primary-button" onClick={openBooking}><Plus size={17}/>{text.newAppt}</button>}{page === "patients" && ["admin", "receptionist"].includes(user.role) && <button className="primary-button" onClick={() => setRecordDialog("patient")}><UserPlus size={17}/>{lang === "ar" ? "إضافة مريض" : "Add patient"}</button>}{page === "doctors" && user.role === "admin" && <button className="primary-button" onClick={() => setRecordDialog("doctor")}><Stethoscope size={17}/>{lang === "ar" ? "إضافة طبيب" : "Add physician"}</button>}{page === "erp" && ["admin", "receptionist"].includes(user.role) && <button className="secondary-button" onClick={() => setRecordDialog("patient")}><UserPlus size={16}/>{lang === "ar" ? "إضافة مريض" : "Add patient"}</button>}{page === "erp" && user.role === "admin" && <button className="secondary-button" onClick={() => setRecordDialog("doctor")}><Stethoscope size={16}/>{lang === "ar" ? "إضافة طبيب" : "Add physician"}</button>}{page === "erp" && user.role !== "doctor" && <button className="secondary-button" onClick={() => goto("invoices")}><ScrollText size={16}/>{lang === "ar" ? "إنشاء فاتورة" : "New invoice"}</button>}{page === "admin_audit" && user.role === "admin" && <a className="secondary-button" href="/api/admin/backup.db" onClick={event => { if (!window.confirm(lang === "ar" ? "سيحتوي الملف على قاعدة بيانات العيادة وبيانات المرضى. هل تريد تنزيل النسخة المحلية؟" : "This file contains the clinic database and patient records. Download the local backup?")) event.preventDefault(); }}><Download size={16}/>{lang === "ar" ? "تنزيل نسخة احتياطية محلية" : "Download local backup"}</a>}<button className="icon-button refresh-button" onClick={() => loadPage(page)} title={text.refresh} aria-label={text.refresh}><ArrowDownLeft size={17}/></button></div></div>
        {error && <div className="error-banner" role="alert"><span>{error}</span><button onClick={() => loadPage(page)}>{text.refresh}</button></div>}
        {loading ? <div className="loading-card" role="status" aria-live="polite" aria-busy="true"><span className="loader"/>{text.load}</div> : <Workspace page={page} data={data} lang={lang} text={text} search={search} setSearch={setSearch} user={user} publicDoctors={boot?.public_doctors || []} onJoinWaitlist={joinPatientWaitlist} onRemoveWaitlist={removeWaitlistEntry} onCancel={cancelAppointment} onCheckIn={checkInAppointment} onAllocate={allocateWaitlist} onNavigate={goto} onRefresh={() => loadPage(page)} onError={setError} onToast={setToast} onSaveSettings={saveClinicSettings} onCreateUser={createReceptionAccount} settings={boot?.settings || {}} onRecordUpdated={(kind: string, rows: any) => setData(current => ({ ...current, [kind]: rows }))} />}
        <div className="clinical-note"><ShieldCheck size={15}/><span>{text.explanation}</span></div>
      </div>
    </main>
    {bookingOpen && <BookingDialog lang={lang} text={text} patients={bookingOptions.patients} doctors={bookingOptions.doctors} booking={booking} setBooking={setBooking} onClose={() => setBookingOpen(false)} onSubmit={submitBooking} onRecommend={recommendSlots} suggestions={slotSuggestions} onSelectSlot={(slot: any) => { setBooking({ ...booking, appointment_date: slot.date, appointment_time: slot.time }); setSlotSuggestions([]); }} busy={busy} error={error} patientMode={user.role === "patient"} allowNewPatient={user.role === "admin" || user.role === "receptionist"} />}
    {recordDialog && <RecordCreateDialog kind={recordDialog} lang={lang} busy={busy} onClose={() => setRecordDialog(null)} onSubmit={(payload: any) => saveRecord(recordDialog, payload)} />}
    {toast && <div className="toast" role="status" aria-live="polite"><Check size={16}/><span>{toast}</span><button type="button" className="toast-dismiss" onClick={() => setToast("")} aria-label={lang === "ar" ? "إغلاق الإشعار" : "Dismiss notification"}><X size={14}/></button></div>}
  </div>;
}

function roleName(role: string, lang: "ar" | "en") { const names: Record<string, [string,string]> = { admin: ["مدير العيادة", "Clinic admin"], doctor: ["طبيب", "Physician"], receptionist: ["موظف استقبال", "Receptionist"], patient: ["مريض", "Patient"] }; return names[role]?.[lang === "ar" ? 0 : 1] || role; }
function pageDescription(page: PageKey, lang: "ar" | "en") { const ar: Record<string,string> = { optimizer: "اقتراحات لإعادة تعبئة المواعيد الملغاة وتحسين استغلال الجداول.", admin_audit: "مراجعة الحسابات وإعدادات العيادة وسجل الإجراءات.", appointments: "تابع الحجوزات والحالات القادمة في العيادة.", patients: "ملفات المرضى المرتبطة بالمواعيد.", doctors: "ساعات العمل والتخصصات المتاحة.", prediction: "أدوات مساندة لتوجيه متابعة الموظفين.", waiting: "طلبات المرضى الباحثين عن موعد أقرب.", patient_portal: "مواعيدك القادمة وملخص زياراتك.", erp: "مركز تشغيل العيادة الموحد.", invoices: "إدارة الفواتير والمدفوعات المرتبطة بملفات المرضى والزيارات." }; const en: Record<string,string> = { optimizer: "Review cancelled slots and match them to earlier appointment requests.", admin_audit: "Review clinic accounts, operational settings, and audit history.", appointments: "Track bookings and upcoming clinic activity.", patients: "Patient records connected to clinic visits.", doctors: "Available specialties and working hours.", prediction: "Decision support for staff follow-up.", waiting: "Patients looking for an earlier appointment.", patient_portal: "Your upcoming visits and appointment details.", erp: "A connected clinic operations workspace.", invoices: "Manage invoices and payments linked to patient and visit records." }; return (lang === "ar" ? ar : en)[page] || ""; }

function RecordCreateDialog({ kind, lang, busy, onClose, onSubmit }: { kind: "patient" | "doctor"; lang: "ar" | "en"; busy: boolean; onClose: () => void; onSubmit: (payload: any) => Promise<any> }) {
  const ar = lang === "ar";
  useDialogEscape(onClose, !busy);
  const [message, setMessage] = useState("");
  const [duplicateCandidates, setDuplicateCandidates] = useState<any[]>([]);
  const [pendingPatient, setPendingPatient] = useState<any>(null);
  const [checkingDuplicates, setCheckingDuplicates] = useState(false);
  const weekdays = [["Monday", ar ? "الإثنين" : "Monday"], ["Tuesday", ar ? "الثلاثاء" : "Tuesday"], ["Wednesday", ar ? "الأربعاء" : "Wednesday"], ["Thursday", ar ? "الخميس" : "Thursday"], ["Friday", ar ? "الجمعة" : "Friday"], ["Saturday", ar ? "السبت" : "Saturday"], ["Sunday", ar ? "الأحد" : "Sunday"]];
  const specialties = ["General Practice", "Cardiology", "Neurology", "Pediatrics", "Dermatology", "Orthopedics", "Dentistry", "Family Medicine"];
  const submit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (busy) return;
    setMessage("");
    const form = new FormData(event.currentTarget);
    if (kind === "patient") {
      const payload = { first_name: String(form.get("first_name") || "").trim(), last_name: String(form.get("last_name") || "").trim(), phone: String(form.get("phone") || "").trim(), email: form.get("email"), age: Number(form.get("age")), gender: form.get("gender"), date_of_birth: form.get("date_of_birth"), address: form.get("address"), emergency_contact_name: form.get("emergency_contact_name"), emergency_contact_phone: form.get("emergency_contact_phone"), hypertension: form.has("hypertension"), diabetes: form.has("diabetes"), alcoholism: form.has("alcoholism"), disability: form.has("disability"), scholarship: form.has("scholarship"), sms_reminder: form.has("sms_reminder"), preferred_language: form.get("preferred_language"), notes: form.get("notes") };
      setCheckingDuplicates(true);
      try {
        const result = await api("/api/patients/possible-duplicates", { method: "POST", body: JSON.stringify(payload) });
        if (result.candidates?.length) { setDuplicateCandidates(result.candidates); setPendingPatient(payload); return; }
        await onSubmit(payload);
      } catch (e) { setMessage(e instanceof Error ? e.message : (ar ? "تعذر التحقق من الملفات المشابهة." : "Could not check for similar patient profiles.")); }
      finally { setCheckingDuplicates(false); }
      return;
    }
    const start = String(form.get("start_time")), end = String(form.get("end_time")), breakStart = String(form.get("break_start")), breakEnd = String(form.get("break_end"));
    if (start >= end || (breakStart && breakEnd && (breakStart >= breakEnd || breakStart < start || breakEnd > end))) { setMessage(ar ? "راجع ساعات الدوام والاستراحة؛ يجب أن تقع الاستراحة داخل ساعات العمل." : "Check the clinic and break times; the break must fall within working hours."); return; }
    const days = form.getAll("working_days").map(String);
    if (!days.length) { setMessage(ar ? "اختر يوم عمل واحدًا على الأقل." : "Choose at least one working day."); return; }
    await onSubmit({ name: String(form.get("name") || "").trim(), specialization: form.get("specialization"), phone: String(form.get("phone") || "").trim(), email: form.get("email"), working_days: days.join(","), start_time: start, end_time: end, break_start: breakStart, break_end: breakEnd, slot_duration_minutes: Number(form.get("slot_duration_minutes")), room_number: form.get("room_number") }).catch(e => setMessage(e instanceof Error ? e.message : (ar ? "تعذر إضافة الطبيب." : "Could not add physician.")));
  };
  return <div className="dialog-backdrop" onMouseDown={e => { if (e.target === e.currentTarget) onClose(); }}><section className="booking-dialog record-create-dialog" role="dialog" aria-modal="true" aria-labelledby="record-create-title"><header><div><div className="eyebrow">{kind === "patient" ? (ar ? "ملف جديد" : "NEW PATIENT PROFILE") : (ar ? "إعداد الفريق" : "CARE TEAM")}</div><h2 id="record-create-title">{kind === "patient" ? (ar ? "إضافة مريض" : "Add patient") : (ar ? "إضافة طبيب" : "Add physician")}</h2><p>{kind === "patient" ? (ar ? "سترتبط بيانات المريض بمواعيده وفواتيره وملفه." : "The profile will connect to appointments, invoices, and visit history.") : (ar ? "أدخل التخصص وساعات العمل ليظهر الطبيب في إدارة المواعيد." : "Set the specialty and hours so the physician is available in scheduling.")}</p></div><button className="icon-button" onClick={onClose} aria-label={ar ? "إغلاق" : "Close"}><X size={18}/></button></header><form onSubmit={submit} onInput={() => { setDuplicateCandidates([]); setPendingPatient(null); }}><div className="booking-fields">{kind === "patient" ? <><label>{ar ? "الاسم الأول" : "First name"}<input name="first_name" required maxLength={80} autoFocus/></label><label>{ar ? "اسم العائلة" : "Last name"}<input name="last_name" required maxLength={80}/></label><label>{ar ? "رقم الهاتف" : "Phone"}<input name="phone" required type="tel" maxLength={30} autoComplete="tel" placeholder="+20 …"/></label><label>{ar ? "البريد الإلكتروني" : "Email"}<input name="email" type="email" maxLength={120} autoComplete="email"/></label><label>{ar ? "العمر" : "Age"}<input name="age" type="number" required min="0" max="120" defaultValue="35"/></label><label>{ar ? "النوع" : "Gender"}<select name="gender" defaultValue="F"><option value="F">{ar ? "أنثى" : "Female"}</option><option value="M">{ar ? "ذكر" : "Male"}</option><option value="Other">{ar ? "آخر" : "Other"}</option></select></label><label>{ar ? "تاريخ الميلاد" : "Date of birth"}<input name="date_of_birth" type="date"/></label><label>{ar ? "لغة التواصل" : "Preferred language"}<select name="preferred_language" defaultValue={lang}><option value="ar">العربية</option><option value="en">English</option></select></label><label className="wide-field">{ar ? "العنوان" : "Address"}<input name="address" maxLength={250}/></label><label>{ar ? "جهة اتصال الطوارئ" : "Emergency contact"}<input name="emergency_contact_name" maxLength={120}/></label><label>{ar ? "هاتف الطوارئ" : "Emergency phone"}<input name="emergency_contact_phone" type="tel" maxLength={30}/></label><div className="wide-field patient-flags"><strong><HeartPulse size={16}/>{ar ? "معلومات تجهيز الرعاية (للفريق المخوّل)" : "Care preparation (authorized staff only)"}</strong><label><input type="checkbox" name="hypertension"/>{ar ? "ضغط الدم" : "Hypertension"}</label><label><input type="checkbox" name="diabetes"/>{ar ? "السكري" : "Diabetes"}</label><label><input type="checkbox" name="alcoholism"/>{ar ? "معلومة صحية إضافية" : "Additional health flag"}</label><label><input type="checkbox" name="disability"/>{ar ? "دعم الوصول" : "Accessibility support"}</label><label><input type="checkbox" name="scholarship"/>{ar ? "دعم اجتماعي" : "Social support"}</label><label><input type="checkbox" name="sms_reminder" defaultChecked/>{ar ? "السماح بالتذكيرات" : "Allow reminders"}</label><small>{ar ? "لا تظهر العلامات الصحية والاجتماعية في رسائل واتساب." : "Health and social flags are never included in WhatsApp messages."}</small></div><label className="wide-field">{ar ? "ملاحظات الملف" : "Profile notes"}<textarea name="notes" rows={3} maxLength={1000}/></label></> : <><label className="wide-field">{ar ? "اسم الطبيب" : "Physician name"}<input name="name" required maxLength={120} autoFocus/></label><label>{ar ? "التخصص" : "Specialty"}<select name="specialization" defaultValue="General Practice">{specialties.map(s => <option key={s} value={s}>{s}</option>)}</select></label><label>{ar ? "رقم الهاتف" : "Phone"}<input name="phone" required type="tel" maxLength={30}/></label><label>{ar ? "البريد الإلكتروني" : "Email"}<input name="email" type="email" maxLength={120}/></label><label>{ar ? "بداية الدوام" : "Start"}<input name="start_time" type="time" required defaultValue="09:00"/></label><label>{ar ? "نهاية الدوام" : "End"}<input name="end_time" type="time" required defaultValue="17:00"/></label><label>{ar ? "بداية الاستراحة" : "Break start"}<input name="break_start" type="time" defaultValue="12:30"/></label><label>{ar ? "نهاية الاستراحة" : "Break end"}<input name="break_end" type="time" defaultValue="13:30"/></label><label>{ar ? "مدة الموعد بالدقائق" : "Slot minutes"}<select name="slot_duration_minutes" defaultValue="30"><option value="15">15</option><option value="20">20</option><option value="30">30</option><option value="45">45</option><option value="60">60</option></select></label><label>{ar ? "الغرفة" : "Room"}<input name="room_number" defaultValue="101" maxLength={20}/></label><fieldset className="wide-field weekday-picker"><legend>{ar ? "أيام العمل" : "Working days"}</legend><div>{weekdays.map(([day, label]) => <label key={day}><input type="checkbox" name="working_days" value={day} defaultChecked={["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"].includes(day)}/>{label}</label>)}</div></fieldset></>}</div>{duplicateCandidates.length > 0 && <div className="duplicate-review" role="alert"><strong>{ar ? "توجد ملفات قد تكون للمريض نفسه. راجعها قبل إضافة ملف آخر." : "Possible matching patient profiles were found. Review them before adding another record."}</strong>{duplicateCandidates.map(candidate => <p key={candidate.id}><bdi dir="ltr">#{candidate.id}</bdi> · {candidate.full_name} · <bdi dir="ltr">{candidate.phone || "—"}</bdi>{candidate.email ? ` · ${candidate.email}` : ""}<small>{ar ? `سبب المطابقة: ${candidate.matched_on.map((field: string) => ({phone:"الهاتف",email:"البريد",name:"الاسم"}[field] || field)).join("، ")}` : `Matched on: ${candidate.matched_on.join(", ")}`}</small></p>)}<button type="button" className="secondary-button" disabled={busy || checkingDuplicates || !pendingPatient} onClick={() => { if (!pendingPatient) return; setCheckingDuplicates(true); void onSubmit(pendingPatient).catch(e => setMessage(e instanceof Error ? e.message : (ar ? "تعذر حفظ الملف." : "Could not save profile."))).finally(() => setCheckingDuplicates(false)); }}>{checkingDuplicates ? (ar ? "جارٍ التحقق…" : "Checking…") : (ar ? "راجعت الملفات، أنشئ ملفًا منفصلًا" : "Reviewed; create a separate profile")}</button></div>}{message && <div className="form-error" role="alert">{message}</div>}<footer><button type="button" className="secondary-button" onClick={onClose}>{ar ? "إلغاء" : "Cancel"}</button><button className="primary-button" disabled={busy || checkingDuplicates || duplicateCandidates.length > 0}>{busy ? <span className="button-spinner"/> : <Check size={16}/>} {kind === "patient" ? (ar ? "حفظ ملف المريض" : "Save patient") : (ar ? "إضافة الطبيب" : "Add physician")}</button></footer></form></section></div>;
}

function Login({ lang, text, username, password, setUsername, setPassword, onSubmit, busy, error, signOutMessage, onLanguage }: any) {
  const [showPassword, setShowPassword] = useState(false);
  return <main className="login-screen"><div className="login-top"><div className="brand"><div className="brand-mark"><Activity size={20}/></div><div><strong>{text.brand}</strong><span>{text.sub}</span></div></div><button className="language-button" onClick={onLanguage}><Globe2 size={16}/>{text.language}</button></div><div className="login-grid"><section className="login-story"><div className="story-badge"><span className="pulse-dot"/>{lang === "ar" ? "منظومة تشغيل العيادة" : "Clinic operations platform"}</div><h1>{lang === "ar" ? <>المواعيد بوضوح.<br/><em>الرعاية بانسيابية.</em></> : <>Clear appointments.<br/><em>Better clinic flow.</em></>}</h1><p>{lang === "ar" ? "أدِر المواعيد، الطاقم، قائمة الانتظار، ومؤشرات الحضور من مساحة عمل واحدة." : "Manage appointments, care teams, waiting lists, and attendance insights in one workspace."}</p><div className="story-metrics"><div><strong>01</strong><span>{lang === "ar" ? "إدارة المواعيد" : "Appointment operations"}</span></div><div><strong>02</strong><span>{lang === "ar" ? "تنظيم الانتظار" : "Queue coordination"}</span></div><div><strong>03</strong><span>{lang === "ar" ? "مؤشرات مساندة" : "Decision support"}</span></div></div><div className="abstract-visual"><div className="visual-orbit orbit-a"/><div className="visual-orbit orbit-b"/><div className="visual-center"><Activity size={36}/></div><div className="visual-chip chip-one"><CalendarDays size={15}/><span>{lang === "ar" ? "موعد مؤكد" : "Visit confirmed"}</span><Check size={14}/></div><div className="visual-chip chip-two"><Activity size={15}/><span>{lang === "ar" ? "متابعة منظمة" : "Coordinated follow-up"}</span></div><div className="visual-chip chip-three"><Clock3 size={15}/><span>{lang === "ar" ? "انتظار أوضح" : "Clearer wait time"}</span></div></div></section><section className="login-card"><div className="card-heading"><div className="mini-shield"><ShieldCheck size={19}/></div><h2>{text.login}</h2><p>{text.loginSub}</p></div>{signOutMessage && <p className="signout-confirmation" role="status">{signOutMessage}</p>}<form onSubmit={(e) => { e.preventDefault(); onSubmit(); }}><label>{text.user}<input value={username} onChange={(e) => setUsername(e.target.value)} autoComplete="username" placeholder={lang === "ar" ? "اسم المستخدم" : "Username"} required /></label><label>{text.pass}<span className="password-control"><input type={showPassword ? "text" : "password"} value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" placeholder="••••••••" required /><button type="button" className="password-visibility" onClick={() => setShowPassword(value => !value)} aria-label={showPassword ? (lang === "ar" ? "إخفاء كلمة المرور" : "Hide password") : (lang === "ar" ? "إظهار كلمة المرور" : "Show password")}>{showPassword ? <EyeOff size={16}/> : <Eye size={16}/>}</button></span></label>{error && <div className="form-error" role="alert">{error}</div>}<button className="primary-button login-submit" disabled={busy}>{busy ? <span className="button-spinner"/> : null}{text.enter}<ArrowRight size={17}/></button></form><div className="login-foot"><ShieldCheck size={14}/>{lang === "ar" ? "تسجيل دخول آمن ومساحة عمل خاصة بالعيادة" : "Secure sign-in to your clinic workspace"}</div></section></div><footer className="login-footer">© 2026 MediOptima AI · {text.security}</footer></main>;
}

function Workspace({ page, data, lang, text, search, setSearch, user, publicDoctors, onJoinWaitlist, onRemoveWaitlist, onCancel, onCheckIn, onAllocate, onNavigate, onRefresh, onError, onToast, onSaveSettings, onCreateUser, onRecordUpdated, settings }: any) {
  const [appointmentStatus, setAppointmentStatus] = useState("all");
  const [appointmentSort, setAppointmentSort] = useState("soonest");
  const [waitlistPriority, setWaitlistPriority] = useState("all");
  const [appointmentDoctor, setAppointmentDoctor] = useState("all");
  const [appointmentFrom, setAppointmentFrom] = useState("");
  const [appointmentTo, setAppointmentTo] = useState("");
  const [auditAction, setAuditAction] = useState("all");
  const [userStatusBusyId, setUserStatusBusyId] = useState<number | null>(null);
  const [resetPasswordUserId, setResetPasswordUserId] = useState<number | null>(null);
  const [resetPassword, setResetPassword] = useState("");
  const [resetPasswordBusy, setResetPasswordBusy] = useState(false);
  const [resetPasswordError, setResetPasswordError] = useState("");
  const submitPasswordReset = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (resetPasswordUserId == null || resetPasswordBusy) return;
    setResetPasswordBusy(true); setResetPasswordError("");
    try {
      await api(`/api/admin/users/${resetPasswordUserId}/reset-password`, { method: "POST", body: JSON.stringify({ new_password: resetPassword }) });
      setResetPassword(""); setResetPasswordUserId(null);
      onToast(lang === "ar" ? "تم تغيير كلمة المرور. سلّمها لصاحب الحساب بأمان." : "Password reset. Share the new password securely.");
      await onRefresh();
    } catch (e) { setResetPasswordError(e instanceof Error ? e.message : text.error); }
    finally { setResetPasswordBusy(false); }
  };
  const [removingWaitlistId, setRemovingWaitlistId] = useState<number | null>(null);
  const handleRemoveWaitlist = async (entry: any) => { setRemovingWaitlistId(entry.id); try { await onRemoveWaitlist(entry); } finally { setRemovingWaitlistId(null); } };
  const setUserActive = async (account: any) => {
    if (account.id === user.id || userStatusBusyId != null) return;
    const nextActive = !account.is_active;
    const label = account.full_name || account.username;
    if (!window.confirm(lang === "ar" ? `${nextActive ? "إعادة تفعيل" : "إيقاف"} حساب ${label}؟` : `${nextActive ? "Reactivate" : "Suspend"} ${label}’s account?`)) return;
    setUserStatusBusyId(account.id);
    try { await api(`/api/admin/users/${account.id}`, { method: "PATCH", body: JSON.stringify({ is_active: nextActive }) }); await onRefresh(); }
    catch (e) { onError(e instanceof Error ? e.message : text.error); }
    finally { setUserStatusBusyId(null); }
  };
  const [profile, setProfile] = useState<any>(null);
  const [patientEditOpen, setPatientEditOpen] = useState(false);
  const [patientEdit, setPatientEdit] = useState<any>({});
  const [patientEditBusy, setPatientEditBusy] = useState(false);
  const [patientEditError, setPatientEditError] = useState("");
  const [profileLoadingId, setProfileLoadingId] = useState<number | null>(null);
  const profileRequest = useRef(0);
  const openProfile = async (kind: "patients" | "doctors", id: number) => {
    const requestId = ++profileRequest.current;
    setProfile(null); setPatientEditOpen(false); setProfileLoadingId(id);
    try { const result = await api(`/api/${kind}/${id}/profile`); if (requestId === profileRequest.current) setProfile(result); }
    catch (e) { if (requestId === profileRequest.current) onError(e instanceof Error ? e.message : text.error); }
    finally { if (requestId === profileRequest.current) setProfileLoadingId(null); }
  };
  const closeProfile = () => {
    const editableKeys = ["first_name", "last_name", "phone", "email", "emergency_contact_name", "emergency_contact_phone"];
    const hasUnsavedPatientChanges = profile?.patient && patientEditOpen && editableKeys.some(key => String(patientEdit[key] || "") !== String(profile.patient[key] || ""));
    if (hasUnsavedPatientChanges && !window.confirm(lang === "ar" ? "لديك تغييرات اتصال غير محفوظة. هل تريد إغلاق الملف؟" : "You have unsaved contact changes. Close this profile?")) return;
    profileRequest.current += 1; setProfileLoadingId(null); setProfile(null); setPatientEditOpen(false);
  };
  const savePatientEdit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!profile?.patient || patientEditBusy) return;
    setPatientEditBusy(true); setPatientEditError("");
    try {
      await api("/api/patients/" + profile.patient.id, { method: "PUT", body: JSON.stringify({ ...profile.patient, ...patientEdit }) });
      const updated = await api("/api/patients/" + profile.patient.id + "/profile");
      setProfile(updated); onRecordUpdated("patients", (data.patients || []).map((row: any) => row.id === profile.patient.id ? { ...row, ...updated.patient, full_name: `${updated.patient.first_name} ${updated.patient.last_name}` } : row)); setPatientEditOpen(false);
      onToast(lang === "ar" ? "تم حفظ بيانات المريض وتسجيل التغيير." : "Patient details saved and audited.");
    } catch (e) { setPatientEditError(e instanceof Error ? e.message : text.error); }
    finally { setPatientEditBusy(false); }
  };
  const saveDoctorEdit = async (updates: ApiResult) => {
    if (!profile?.doctor) return;
    await api("/api/doctors/" + profile.doctor.id, { method: "PUT", body: JSON.stringify(updates) });
    const updated = await api("/api/doctors/" + profile.doctor.id + "/profile");
    setProfile(updated);
    onRecordUpdated("doctors", (data.doctors || []).map((row: any) => row.id === profile.doctor.id ? { ...row, ...updated.doctor } : row));
    onToast(lang === "ar" ? "تم حفظ جدول الطبيب وتسجيل التغيير." : "Physician schedule saved and audited.");
  };
  useDialogEscape(closeProfile, Boolean(profile));
  if (page === "erp") return <ErpWorkspace lang={lang} role={user.role} data={data} onNavigate={onNavigate} />;
  if (page === "invoices") return <InvoiceWorkspace lang={lang} invoices={data.invoices || []} role={user.role} search={search} setSearch={setSearch} onRefresh={onRefresh} defaultCurrency={settings.currency || "EGP"} />;
  if (page === "patient_portal") {
    const appointments = data.appointments || [];
    const waitlist = (data.waitlist || []).filter((entry: any) => ["waiting", "pending"].includes(String(entry.status || "").toLowerCase()));
    const mine = appointments.filter((a: any) => user.patient_id != null && a.patient_id === user.patient_id);
    const upcoming = mine.filter((a: any) => ["scheduled", "confirmed"].includes(a.status));
    const pastVisits = mine.filter((a: any) => !["scheduled", "confirmed"].includes(a.status) || a.appointment_date < localDateIso()).sort((a: any, b: any) => `${b.appointment_date} ${b.appointment_time}`.localeCompare(`${a.appointment_date} ${a.appointment_time}`));
    return <><section className="patient-welcome"><div className="patient-symbol"><CalendarDays size={26}/></div><div><span>{text.nextVisit}</span><h2>{user.patient_id == null ? text.patientUnlinked : (upcoming.length ? dateLabel(upcoming[0].appointment_date, lang) : text.noVisits)}</h2><p>{text.patientHint}</p></div><div className="patient-illustration"><Activity size={54}/></div></section><section className="section-card portal-prep"><strong>{lang === "ar" ? "قبل زيارتك" : "Before your visit"}</strong><ul><li>{lang === "ar" ? "احضر قبل الموعد بعشر دقائق إن أمكن." : "If possible, arrive about 10 minutes before your appointment."}</li><li>{lang === "ar" ? "أحضر رقم الموعد وأي مستند طلبته العيادة." : "Bring your appointment reference and any documents requested by the clinic."}</li></ul></section>{settings.clinic_phone && <section className="section-card portal-contact"><div><strong>{lang === "ar" ? "تحتاج إلى مساعدة؟" : "Need help?"}</strong><p>{lang === "ar" ? "تواصل مع العيادة بشأن موعدك." : "Contact the clinic about your appointment."}</p></div><a className="secondary-button" dir="ltr" href={`tel:${String(settings.clinic_phone).replace(/[^+\d]/g, "")}`}><Building2 size={15}/>{settings.clinic_phone}</a></section>}<section className="section-card"><SectionHeader title={text.upcoming} count={upcoming.length}/><AppointmentTable appointments={upcoming} lang={lang} text={text} onCancel={onCancel} showCalendarInvite showDetails showRescheduleRequest onRefresh={onRefresh}/></section>{pastVisits.length > 0 && <section className="section-card"><SectionHeader title={lang === "ar" ? "سجل زياراتي" : "My visit history"} count={pastVisits.length}/><AppointmentTable appointments={pastVisits} lang={lang} text={text} showDetails/></section>}{user.patient_id != null && <><PatientWaitlistRequests entries={waitlist} lang={lang} onRemove={onRemoveWaitlist}/><PatientWaitlistForm doctors={publicDoctors} lang={lang} onSubmit={onJoinWaitlist}/></>}</>;
  }
  if (page === "dashboard") {
    const k = data.kpis || {};
    const todayIso = localDateIso();
    const todayAppointments = (data.appointments || []).filter((a: any) => a.appointment_date === todayIso);
    const upcoming = (data.appointments || []).filter((a: any) => a.appointment_date >= todayIso && ["scheduled", "confirmed"].includes(String(a.status).toLowerCase()));
    const agendaDate = todayAppointments.length ? todayIso : upcoming.map((a: any) => a.appointment_date).sort()[0];
    const appointments = todayAppointments.length ? todayAppointments : (agendaDate ? upcoming.filter((a: any) => a.appointment_date === agendaDate) : []);
    const agendaTitle = todayAppointments.length || !agendaDate ? text.todayAgenda : (lang === "ar" ? "أقرب يوم عمل" : "Next clinic day");
    const riskCounts = riskSummary(data.charts?.risk_chart || []);
    const cards = [ ["apptCount", k.today_total ?? appointments.length, CalendarDays, "blue"], ["patientsCount", k.total_patients ?? "—", Users, "violet"], ["doctorCount", k.total_doctors ?? "—", Stethoscope, "green"], ["waitCount", k.waitlist_count ?? "—", Clock3, "amber"] ] as const;
    return <><section className="metric-grid">{cards.map(([label, value, Icon, color]) => <div className="metric-card" key={label}><div className={`metric-icon ${color}`}><Icon size={18}/></div><span>{text[label]}</span><strong>{value}</strong><small>{text.today}</small></div>)}</section><div className="dashboard-grid"><section className="section-card schedule-card"><SectionHeader title={agendaTitle} count={appointments.length} actionLabel={lang === "ar" ? "كل المواعيد" : "All appointments"} onAction={() => onNavigate("appointments")}/><AppointmentTable appointments={appointments.slice(0, 6)} lang={lang} text={text}/></section><section className="section-card risk-card"><SectionHeader title={text.appointmentRisk} actionLabel={lang === "ar" ? "مؤشرات الحضور" : "Attendance insights"} onAction={() => onNavigate("prediction")}/><div className="risk-score"><span className="risk-ring"><b>{riskCounts.high}</b><small>{text.high}</small></span><div className="risk-legend"><div><i className="dot high"/>{text.high}<b>{riskCounts.high}</b></div><div><i className="dot medium"/>{text.medium}<b>{riskCounts.medium}</b></div><div><i className="dot low"/>{text.low}<b>{riskCounts.low}</b></div></div></div><div className="model-disclaimer">{text.modelNote}</div></section></div></>;
  }
  if (page === "appointments" || page === "prediction") {
    const appointments = data.appointments || data.audit || data.items || data.risks || [];
    const physicianNames = Array.from(new Set(appointments.map((a: any) => a.doctor_name || a.doctor_full_name || a.doctor).filter(Boolean))) as string[];
    const filtered = appointments.filter((a: any) => {
      const physician = a.doctor_name || a.doctor_full_name || a.doctor || "";
      const date = String(a.appointment_date || a.date || "");
      const status = String(a.status || "scheduled").toLowerCase();
      return (appointmentStatus === "all" || (appointmentStatus === "needs-confirmation" ? status === "scheduled" : status === appointmentStatus)) && (appointmentDoctor === "all" || physician === appointmentDoctor) && (!appointmentFrom || date >= appointmentFrom) && (!appointmentTo || date <= appointmentTo) && matchesSearch(search, a.patient_name, a.patient_full_name, a.patient, physician, a.id, date, a.appointment_time, a.status);
    });
    const exportParams = new URLSearchParams();
    if (appointmentStatus !== "all") exportParams.set("status", appointmentStatus);
    if (search) exportParams.set("q", search);
    if (appointmentFrom) exportParams.set("date_from", appointmentFrom);
    if (appointmentTo) exportParams.set("date_to", appointmentTo);
    if (appointmentDoctor !== "all") {
      const selectedPhysician = appointments.find((row: any) => (row.doctor_name || row.doctor_full_name || row.doctor) === appointmentDoctor);
      if (selectedPhysician?.doctor_id) exportParams.set("doctor_id", String(selectedPhysician.doctor_id));
    }
    const exportHref = `/api/appointments/export.csv${exportParams.size ? `?${exportParams.toString()}` : ""}`;
    const sortedAppointments = [...filtered].sort((a: any, b: any) => {
      const key = (row: any) => `${row.appointment_date || row.date || ""}T${row.appointment_time || row.time || "00:00"}`;
      return appointmentSort === "latest" ? key(b).localeCompare(key(a)) : key(a).localeCompare(key(b));
    });
    const evidence = data.model_evidence || {};
    const metrics = evidence.test_metrics || {};
    const highRiskCount = appointments.filter((a: any) => riskClass(String(a.risk_category || a.risk || "").toLowerCase()) === "high").length;
    return <>{page === "prediction" && <section className="ai-command-card"><div className="ai-command-top"><div className="ai-command-icon"><Activity size={21}/></div><div><span className="eyebrow">{lang === "ar" ? "مساعد المتابعة الذكي" : "AI FOLLOW-UP ASSISTANT"}</span><h2>{lang === "ar" ? "اعرف من يحتاج متابعة اليوم" : "Know who may need a reminder"}</h2><p>{lang === "ar" ? "يرتب المواعيد بحسب احتمال عدم الحضور ليقرر فريق العيادة من يتواصل معه." : "Appointments are ranked by estimated no-show risk to help staff prioritize outreach."}</p></div><button className="primary-button" onClick={() => document.querySelector(".ai-priority-table")?.scrollIntoView({ behavior: "smooth", block: "start" })}>{lang === "ar" ? "ابدأ المتابعة" : "Start follow-up"}<ArrowDownLeft size={16}/></button></div><div className="ai-action-summary"><div><strong>{appointments.length}</strong><span>{lang === "ar" ? "موعد تمت مراجعته" : "visits reviewed"}</span></div><div><strong>{highRiskCount}</strong><span>{lang === "ar" ? "أولوية تواصل" : "priority follow-ups"}</span></div><p>{metrics.recall != null ? (lang === "ar" ? `في الاختبار التاريخي، التقط النموذج نحو ${Math.round(Number(metrics.recall) * 100)}٪ من حالات الغياب. استخدمه لترتيب الاتصال فقط؛ قرار التواصل للموظف.` : `On historical test data, the model identified about ${Math.round(Number(metrics.recall) * 100)}% of no-shows. Use it to prioritize calls; staff decide what to do.`) : (lang === "ar" ? "يعرض المؤشر ترتيبًا مساعدًا للمواعيد القادمة." : "The indicator helps prioritize upcoming visits.")}</p></div><details className="ai-evidence-details"><summary>{lang === "ar" ? "كيف تم تقييم النموذج؟" : "How was the model evaluated?"}</summary><div className="ai-metric-row"><div><span>ROC-AUC</span><strong>{metrics.roc_auc != null ? Number(metrics.roc_auc).toFixed(3) : "—"}</strong></div><div><span>{lang === "ar" ? "الحالات التي التقطها" : "No-shows identified"}</span><strong>{metrics.recall != null ? `${(Number(metrics.recall) * 100).toFixed(1)}%` : "—"}</strong></div><div><span>{lang === "ar" ? "دقة التنبيهات" : "Alert precision"}</span><strong>{metrics.precision != null ? `${(Number(metrics.precision) * 100).toFixed(1)}%` : "—"}</strong></div><div><span>{lang === "ar" ? "معايرة الاحتمال" : "Probability calibration"}</span><strong>{metrics.brier_score != null ? Number(metrics.brier_score).toFixed(3) : "—"}</strong></div></div><p className="ai-evidence-note">{lang === "ar" ? `اختبار تاريخي على ${Number(evidence.total_samples || 0).toLocaleString("ar-EG")} سجل من ${evidence.dataset_name || "بيانات عامة"}. هذه الأرقام لا تثبت الأداء على مرضى العيادة، والدقة الحالية تعني ضرورة مراجعة التنبيه بشريًا.` : `Historical test on ${Number(evidence.total_samples || 0).toLocaleString("en-US")} records from ${evidence.dataset_name || "public data"}. This does not establish clinic performance; alerts require human review.`}</p>{evidence.model_artifact_sha256 && evidence.training_timestamp && <p className="ai-evidence-protocol">{lang === "ar" ? `نسخة النموذج (بصمة SHA-256): ${evidence.model_type || "—"} · ${String(evidence.model_artifact_sha256).slice(0, 12)}. تشغيل التدريب والتقييم التاريخي: ${String(evidence.training_timestamp).slice(0, 10)}.` : `Model version (artifact SHA-256): ${evidence.model_type || "—"} · ${String(evidence.model_artifact_sha256).slice(0, 12)}. Training and historical evaluation run: ${String(evidence.training_timestamp).slice(0, 10)}.`}</p>}{evidence.split_method && <p className="ai-evidence-protocol">{lang === "ar" ? `تم الفصل حسب المريض لتجنب تسرب الزيارات بين التدريب والاختبار. تداخل المعرّفات: ${evidence.patient_group_overlap ?? "—"}.` : `Patients were separated across train/test to prevent visit leakage. ID overlap: ${evidence.patient_group_overlap ?? "—"}.`}</p>}<ModelSubgroups rows={evidence.subgroup_metrics} lang={lang}/></details></section>}{page === "appointments" && <DailyScheduleGrid lang={lang}/>}<section className={`section-card ${page === "prediction" ? "ai-priority-table" : ""}`}><div className="table-toolbar"><SectionHeader title={page === "prediction" ? text.appointmentRisk : text.appointmentList} count={filtered.length}/><SearchField value={search} onChange={setSearch} lang={lang}/><label className="filter-select-label"><span>{text.status}</span><select value={appointmentStatus} onChange={event => setAppointmentStatus(event.target.value)} aria-label={lang === "ar" ? "تصفية المواعيد حسب الحالة" : "Filter appointments by status"}><option value="all">{text.all}</option>{page === "appointments" && <option value="needs-confirmation">{lang === "ar" ? "بانتظار التأكيد" : "Needs confirmation"}</option>}<option value="scheduled">{text.scheduled}</option><option value="confirmed">{text.confirmed}</option><option value="completed">{text.completed}</option><option value="cancelled">{text.cancelled}</option><option value="no-show">{text.noshow}</option></select></label><label className="filter-select-label"><span>{lang === "ar" ? "الترتيب" : "Sort"}</span><select value={appointmentSort} onChange={event => setAppointmentSort(event.target.value)} aria-label={lang === "ar" ? "ترتيب المواعيد حسب التاريخ والوقت" : "Sort appointments by date and time"}><option value="soonest">{lang === "ar" ? "الأقرب أولًا" : "Soonest first"}</option><option value="latest">{lang === "ar" ? "الأبعد أولًا" : "Latest first"}</option></select></label><label className="filter-select-label"><span>{text.physician}</span><select value={appointmentDoctor} onChange={event => setAppointmentDoctor(event.target.value)} aria-label={lang === "ar" ? "تصفية حسب الطبيب" : "Filter by physician"}><option value="all">{text.all}</option>{physicianNames.map(name => <option key={name} value={name}>{name}</option>)}</select></label><label className="date-filter"><span>{lang === "ar" ? "من" : "From"}</span><input type="date" value={appointmentFrom} onChange={event => setAppointmentFrom(event.target.value)} aria-label={lang === "ar" ? "من تاريخ" : "From date"}/></label><label className="date-filter"><span>{lang === "ar" ? "إلى" : "To"}</span><input type="date" value={appointmentTo} onChange={event => setAppointmentTo(event.target.value)} aria-label={lang === "ar" ? "إلى تاريخ" : "To date"}/></label>{(search || appointmentStatus !== "all" || appointmentDoctor !== "all" || appointmentFrom || appointmentTo) && <button type="button" className="clear-filters" onClick={() => { setSearch(""); setAppointmentStatus("all"); setAppointmentDoctor("all"); setAppointmentFrom(""); setAppointmentTo(""); setAppointmentSort("soonest"); }}>{lang === "ar" ? "مسح عوامل التصفية" : "Clear filters"}</button>}</div>{page === "prediction" && <div className="notice-inline"><ShieldCheck size={17}/><span>{lang === "ar" ? "التنبؤ لتنظيم أولوية المتابعة فقط. لا يغيّر الموعد ولا يمنع الخدمة." : "Predictions only prioritize follow-up. They never change or restrict care."}</span></div>}{sortedAppointments.length === 0 ? <Empty text={appointments.length ? text.noResults : text.noAppointments}/> : <AppointmentTable appointments={sortedAppointments} lang={lang} text={text} showRisk={page === "prediction"} showWhatsApp showDetails showReschedule={page === "appointments"} onRefresh={onRefresh} onCancel={page === "appointments" ? onCancel : undefined} onCheckIn={page === "appointments" && ["admin", "receptionist"].includes(user.role) ? onCheckIn : undefined}/> }</section></>;
  }
  if (page === "optimizer") {
    const slots = data.open_slots || [];
    return <section className="section-card"><SectionHeader title={lang === "ar" ? "المواعيد الملغاة المطابقة لقائمة الانتظار" : "Cancelled slots matched to the waiting list"} count={slots.length}/>{slots.length === 0 ? <Empty text={lang === "ar" ? "لا توجد مواعيد ملغاة مفتوحة تحتاج إلى إعادة تعبئة." : "There are no cancelled slots waiting to be filled."}/> : <div className="backfill-list">{slots.map((slot: any, i: number) => <article className="backfill-card" key={`${slot.appointment_date}-${slot.appointment_time}-${i}`}><div className="backfill-slot"><div className="metric-icon amber"><CalendarDays size={18}/></div><div><strong>{dateLabel(slot.appointment_date, lang)} · {slot.appointment_time}</strong><span>{slot.doctor_name} · {slot.specialty_label || slot.doctor_specialization}</span></div></div><div className="backfill-candidates">{(slot.candidates || []).length ? slot.candidates.map((candidate: any) => <div className="candidate-row" key={candidate.id}><div><strong>{candidate.patient_name}</strong><span>{candidate.priority_label || candidate.priority} · {candidate.reasons}</span></div><button className="secondary-button" onClick={() => onAllocate(slot, candidate)}>{lang === "ar" ? "تأكيد التسكين" : "Allocate slot"}</button></div>) : <p>{lang === "ar" ? "لا توجد طلبات انتظار مناسبة لهذا الموعد." : "No matching waiting-list requests for this slot."}</p>}</div></article>)}</div>}</section>;
  }
  if (page === "admin_audit") {
    const settings = data.settings || {};
    const users = data.users || [];
    const auditRows = (data.logs || []).filter((entry: any) => entry.action !== "DEMO_LOGIN");
    const auditActions = Array.from(new Set(auditRows.map((entry: any) => String(entry.action || "")).filter(Boolean))).sort() as string[];
    const auditExportParams = new URLSearchParams();
    if (auditAction !== "all") auditExportParams.set("action", auditAction);
    if (search) auditExportParams.set("q", search);
    const auditExportHref = "/api/admin/audit-logs/export.csv" + (auditExportParams.size ? "?" + auditExportParams.toString() : "");
    const logs = auditRows.filter((entry: any) => (auditAction === "all" || entry.action === auditAction) && matchesSearch(search, entry.username, entry.action_label, entry.action, entry.details, entry.created_at));
    return <div className="governance-grid"><section className="section-card"><SectionHeader title={lang === "ar" ? "إعدادات العيادة والسياسات" : "Clinic settings & policies"}/><ClinicSettingsForm settings={settings} lang={lang} onSave={onSaveSettings}/><div className="policy-list"><div><span>{lang === "ar" ? "إرسال SMS" : "SMS delivery"}</span><strong>{lang === "ar" ? "غير مفعّل" : "Not configured"}</strong></div><div><span>{lang === "ar" ? "قاعدة البيانات" : "Data store"}</span><strong>SQLite · {lang === "ar" ? "محلي" : "Local"}</strong></div></div><p className="model-disclaimer">{lang === "ar" ? "توقع عدم الحضور مؤشر إرشادي، ويظل قرار المتابعة للموظف." : "No-show risk is advisory; follow-up remains a staff decision."}</p></section><section className="section-card"><SectionHeader title={lang === "ar" ? "حسابات الفريق" : "Team accounts"} count={users.length}/><details className="team-account-create"><summary>{lang === "ar" ? "إنشاء حساب موظف استقبال" : "Create receptionist account"}</summary><ReceptionAccountForm lang={lang} onSave={onCreateUser}/></details>{resetPasswordUserId != null && <form className="reception-account-form" onSubmit={submitPasswordReset}><strong>{lang === "ar" ? `تغيير كلمة مرور ${users.find((u: any) => u.id === resetPasswordUserId)?.full_name || "الحساب"}` : `Reset password for ${users.find((u: any) => u.id === resetPasswordUserId)?.full_name || "account"}`}</strong><label>{lang === "ar" ? "كلمة المرور الجديدة (10 أحرف على الأقل)" : "New password (at least 10 characters)"}<input type="password" required minLength={10} autoComplete="new-password" value={resetPassword} onChange={event => setResetPassword(event.target.value)}/></label>{resetPasswordError && <div className="form-error" role="alert">{resetPasswordError}</div>}<button className="primary-button" disabled={resetPasswordBusy}>{resetPasswordBusy ? <span className="button-spinner"/> : <Check size={16}/>} {lang === "ar" ? "حفظ كلمة المرور" : "Save password"}</button><button type="button" className="secondary-button" onClick={() => { setResetPasswordUserId(null); setResetPassword(""); setResetPasswordError(""); }}>{lang === "ar" ? "إلغاء" : "Cancel"}</button></form>}<div className="table-scroll" tabIndex={0}><table><thead><tr><th scope="col">{lang === "ar" ? "المستخدم" : "User"}</th><th scope="col">{lang === "ar" ? "الصلاحية" : "Role"}</th><th scope="col">{lang === "ar" ? "الحالة" : "Status"}</th><th scope="col">{lang === "ar" ? "إجراء" : "Action"}</th></tr></thead><tbody>{users.map((u: any) => <tr key={u.id}><td>{u.full_name || u.username}<small>@{u.username}</small></td><td>{u.role_label || u.role}</td><td>{u.is_active ? (lang === "ar" ? "مفعّل" : "Active") : (lang === "ar" ? "موقوف" : "Inactive")}</td><td><button type="button" className="secondary-button" disabled={u.id === user.id || userStatusBusyId != null} aria-busy={userStatusBusyId === u.id} onClick={() => void setUserActive(u)}>{userStatusBusyId === u.id ? (lang === "ar" ? "جارٍ الحفظ…" : "Saving…") : (u.is_active ? (lang === "ar" ? "إيقاف" : "Suspend") : (lang === "ar" ? "إعادة التفعيل" : "Reactivate"))}</button><button type="button" className="secondary-button" onClick={() => { setResetPasswordUserId(u.id); setResetPassword(""); setResetPasswordError(""); }}>{lang === "ar" ? "تغيير كلمة المرور" : "Reset password"}</button></td></tr>)}</tbody></table></div></section><section className="section-card governance-audit"><div className="section-heading"><div><h2>{lang === "ar" ? "سجل التدقيق" : "Audit log"}</h2><span className="count-chip" aria-live="polite">{logs.length}</span></div><div className="audit-controls"><SearchField value={search} onChange={setSearch} lang={lang} label={lang === "ar" ? "ابحث بالمستخدم أو الإجراء أو الوقت" : "Search actor, action, or time"}/><label className="filter-select-label">{lang === "ar" ? "نوع الإجراء" : "Action type"}<select className="filter-select" value={auditAction} onChange={event => setAuditAction(event.target.value)} aria-label={lang === "ar" ? "تصفية سجل التدقيق حسب الإجراء" : "Filter audit log by action"}><option value="all">{lang === "ar" ? "كل الإجراءات" : "All actions"}</option>{auditActions.map(action => <option key={action} value={action}>{action}</option>)}</select></label><a className="secondary-button audit-export" href={auditExportHref} download onClick={event => { if (!window.confirm(lang === "ar" ? "سيحتوي الملف على تفاصيل سجل الإجراءات. هل تريد تنزيله؟" : "This file contains audit details. Download it?")) event.preventDefault(); }}><Download size={15}/>{lang === "ar" ? "تصدير السجل" : "Export log"}</a></div></div>{logs.length === 0 ? <Empty text={auditRows.length ? text.noResults : text.noData}/> : <div className="table-scroll" tabIndex={0}><table><thead><tr><th scope="col">{lang === "ar" ? "الوقت" : "Time"}</th><th scope="col">{lang === "ar" ? "المستخدم" : "User"}</th><th scope="col">{lang === "ar" ? "الإجراء" : "Action"}</th><th scope="col">{lang === "ar" ? "التفاصيل" : "Details"}</th></tr></thead><tbody>{logs.map((log: any, i: number) => <tr key={log.id || i}><td dir="ltr">{log.created_at}</td><td>{log.username}</td><td>{log.action_label || log.action}</td><td>{log.details || log.description || "—"}</td></tr>)}</tbody></table></div>}</section></div>;
  }
  if (page === "waiting") {
    const queue = data.queue || [];
    const waitlist = (data.waitlist || []).filter((r: any) => (waitlistPriority === "all" || String(r.priority || "normal").toLowerCase() === waitlistPriority) && matchesSearch(search, r.patient_name, r.full_name, r.patient_id, r.doctor_name, r.preferred_specialization, r.priority, r.preferred_date, r.status));
    return <div className="dashboard-grid waiting-workspace"><section className="section-card"><SectionHeader title={lang === "ar" ? "طابور اليوم ووقت الانتظار التقديري" : "Today’s queue and estimated waits"} count={queue.length}/>{queue.length ? <div className="table-scroll" tabIndex={0}><table><caption className="sr-only">{lang === "ar" ? "طابور اليوم" : "Today’s queue"}</caption><thead><tr><th scope="col">{text.appointment}</th><th scope="col">{text.physician}</th><th scope="col">{text.time}</th><th scope="col">{lang === "ar" ? "عدد المواعيد قبلك" : "Patients ahead"}</th><th scope="col">{text.estimate}</th><th scope="col">{lang === "ar" ? "النداء المتوقع" : "Expected call"}</th></tr></thead><tbody>{queue.map((r: any) => <tr key={r.id}><td>{r.patient}</td><td>{r.doctor}</td><td dir="ltr">{r.time}</td><td>{r.patients_ahead}</td><td><span className="specialty-tag">{r.est_wait_label || `${r.est_wait} min`}</span></td><td dir="ltr">{r.expected_call || "—"}</td></tr>)}</tbody></table></div> : <Empty text={lang === "ar" ? "لا توجد مواعيد في طابور اليوم." : "There are no appointments in today’s queue."}/>}<p className="model-disclaimer">{lang === "ar" ? "الوقت تقديري للمساعدة في تنظيم الزيارة وقد يتغير أثناء اليوم." : "Wait times are estimates for planning and may change during the day."}</p></section><section className="section-card"><div className="table-toolbar"><SectionHeader title={lang === "ar" ? "طلبات المواعيد الأقرب" : "Earlier appointment requests"} count={waitlist.length}/><SearchField value={search} onChange={setSearch} lang={lang}/><label className="filter-select-label"><span>{lang === "ar" ? "الأولوية" : "Priority"}</span><select value={waitlistPriority} onChange={event => setWaitlistPriority(event.target.value)} aria-label={lang === "ar" ? "تصفية الطلبات حسب الأولوية" : "Filter requests by priority"}><option value="all">{text.all}</option><option value="urgent">{text.priorityUrgent}</option><option value="normal">{text.priorityNormal}</option><option value="flexible">{text.priorityFlexible}</option></select></label>{waitlistPriority !== "all" && <button type="button" className="clear-filters" onClick={() => setWaitlistPriority("all")}>{lang === "ar" ? "مسح الأولوية" : "Clear priority"}</button>}</div>{waitlist.length === 0 ? <Empty text={(data.waitlist || []).length ? text.noResults : text.noData}/> : <div className="table-scroll" tabIndex={0}><table><thead><tr><th scope="col">{text.appointment}</th><th scope="col">{lang === "ar" ? "التخصص" : "Specialty"}</th><th scope="col">{lang === "ar" ? "الأولوية" : "Priority"}</th><th scope="col">{text.date}</th>{user.role !== "doctor" && <th scope="col">{text.actions}</th>}</tr></thead><tbody>{waitlist.map((r: any) => <tr key={r.id}><td>{r.patient_name || r.full_name || `#${r.patient_id || "—"}`}</td><td>{r.preferred_specialization || "—"}</td><td>{r.priority}</td><td>{dateLabel(r.preferred_date, lang)}</td>{user.role !== "doctor" && <td><button type="button" className="secondary-button" disabled={removingWaitlistId != null} aria-busy={removingWaitlistId === r.id} onClick={() => void handleRemoveWaitlist(r)}>{removingWaitlistId === r.id ? (lang === "ar" ? "جارٍ الإزالة…" : "Removing…") : (lang === "ar" ? "إزالة الطلب" : "Remove request")}</button></td>}</tr>)}</tbody></table></div>}</section></div>;
  }
  const key = page === "patients" ? "patients" : page === "doctors" ? "doctors" : "waitlist";
  const rows = data[key] || [];
  const filtered = rows.filter((r: any) => page === "patients"
    ? matchesSearch(search, r.full_name, r.first_name, r.last_name, r.id, r.phone, r.email)
    : page === "doctors"
      ? matchesSearch(search, r.name, r.id, r.phone, r.email, r.specialization, r.specialization_label, r.working_days)
      : matchesSearch(search, r.patient_name, r.full_name, r.patient_id, r.doctor_name, r.preferred_specialization, r.priority, r.preferred_date));
  const isDoctorPage = page === "doctors";
  return <>
    <section className="section-card">
      <div className="table-toolbar"><SectionHeader title={page === "patients" ? text.patientList : isDoctorPage ? text.doctorList : text.waiting} count={filtered.length}/><SearchField value={search} onChange={setSearch} lang={lang}/></div>
      {!filtered.length ? <Empty text={rows.length ? text.noResults : text.noData}/> : <div className="table-scroll" tabIndex={0}><table><thead><tr>{isDoctorPage ? <><th scope="col">{text.physician}</th><th scope="col">{text.specialty}</th><th scope="col">{text.workHours}</th></> : page === "patients" ? <><th scope="col">{text.appointment}</th><th scope="col">{lang === "ar" ? "الهاتف" : "Phone"}</th><th scope="col">{lang === "ar" ? "العمر" : "Age"}</th><th scope="col">{lang === "ar" ? "ملاحظات للفريق" : "Care flags"}</th></> : <><th scope="col">{text.appointment}</th><th scope="col">{text.physician}</th><th scope="col">{lang === "ar" ? "الأولوية" : "Priority"}</th><th scope="col">{text.date}</th><th scope="col">{text.actions}</th></>}</tr></thead><tbody>{filtered.map((r: any) => <tr key={r.id}>{isDoctorPage ? <><td><div className="person-cell"><div className="table-avatar doctor"><Stethoscope size={15}/></div><button className="profile-open" onClick={() => void openProfile("doctors", r.id)} aria-busy={profileLoadingId === r.id}>{r.name}</button></div><small className="doctor-today-count">{lang === "ar" ? "مواعيد اليوم:" : "Today:"} {r.today_appointment_count ?? 0}</small></td><td><span className="specialty-tag">{r.specialization_label || r.specialization || r.specialty || "—"}</span></td><td dir="ltr" className="ltr-cell">{r.start_time || "09:00"} – {r.end_time || "17:00"}<small>{r.days_label || r.working_days || ""}</small></td></> : page === "patients" ? <><td><div className="person-cell"><div className="table-avatar"><Users size={15}/></div><button className="profile-open" onClick={() => void openProfile("patients", r.id)} aria-busy={profileLoadingId === r.id}>{r.full_name || `${r.first_name || ""} ${r.last_name || ""}`}</button></div></td><td dir="ltr" className="ltr-cell">{r.phone || "—"}</td><td>{r.age ?? "—"}</td><td><span className="specialty-tag">{r.conditions_label || (lang === "ar" ? "لا توجد علامات مسجلة" : "No flags recorded")}</span></td></> : <><td>{r.patient_name || r.full_name || `#${r.patient_id || "—"}`}</td><td>{r.doctor_name || r.specialization || "—"}</td><td>{r.priority || "normal"}</td><td>{dateLabel(r.preferred_date, lang)}</td><td><button type="button" className="secondary-button" onClick={() => void onRemoveWaitlist(r)}>{lang === "ar" ? "إزالة الطلب" : "Remove request"}</button></td></>}</tr>)}</tbody></table></div>}
    </section>
    {profile && <div className="dialog-backdrop" onMouseDown={event => { if (event.target === event.currentTarget) closeProfile(); }}><section className="booking-dialog profile-dialog" role="dialog" aria-modal="true" aria-labelledby="profile-title"><header><div><div className="eyebrow">{profile.patient ? (lang === "ar" ? "ملف المريض" : "PATIENT PROFILE") : (lang === "ar" ? "ملف الطبيب" : "PHYSICIAN PROFILE")}</div><h2 id="profile-title">{profile.patient ? `${profile.patient.first_name} ${profile.patient.last_name}` : profile.doctor?.name}</h2><p>{profile.patient ? profile.patient.phone : (profile.doctor?.specialization_label || profile.doctor?.specialization)}</p></div><button className="icon-button" onClick={closeProfile} aria-label={lang === "ar" ? "إغلاق" : "Close"}><X size={18}/></button></header>
      {profile.patient && ["admin", "receptionist"].includes(user.role) && <button type="button" className="secondary-button profile-edit-toggle" onClick={() => { setPatientEdit(profile.patient); setPatientEditError(""); setPatientEditOpen(value => !value); }}>{patientEditOpen ? (lang === "ar" ? "إغلاق التحرير" : "Close editor") : (lang === "ar" ? "تحرير بيانات الاتصال" : "Edit contact details")}</button>}
      {patientEditOpen && <form className="profile-edit-form" onSubmit={savePatientEdit}>{[["first_name", lang === "ar" ? "الاسم الأول" : "First name"], ["last_name", lang === "ar" ? "اسم العائلة" : "Last name"], ["phone", lang === "ar" ? "الهاتف" : "Phone"], ["email", lang === "ar" ? "البريد الإلكتروني" : "Email"], ["emergency_contact_name", lang === "ar" ? "جهة اتصال الطوارئ" : "Emergency contact"], ["emergency_contact_phone", lang === "ar" ? "هاتف الطوارئ" : "Emergency phone"]].map(([key, label]) => <label key={key}>{label}<input required={key === "first_name" || key === "phone"} type={key === "email" ? "email" : "text"} maxLength={key.includes("phone") ? 30 : 120} value={patientEdit[key] || ""} onChange={event => setPatientEdit({ ...patientEdit, [key]: event.target.value })}/></label>)}{patientEditError && <div className="form-error wide-field" role="alert">{patientEditError}</div>}<button className="primary-button wide-field" disabled={patientEditBusy}>{patientEditBusy ? <span className="button-spinner"/> : <Check size={16}/>} {lang === "ar" ? "حفظ التغييرات" : "Save changes"}</button></form>}
      <div className="profile-facts">{profile.patient ? <><span>{lang === "ar" ? "العمر" : "Age"}<b>{profile.patient.age ?? "—"}</b></span><span>{lang === "ar" ? "البريد الإلكتروني" : "Email"}<b>{profile.patient.email || "—"}</b></span><span>{lang === "ar" ? "جهة اتصال الطوارئ" : "Emergency contact"}<b>{profile.patient.emergency_contact_name || "—"} {profile.patient.emergency_contact_phone || ""}</b></span><span className="wide-field">{lang === "ar" ? "ملاحظات الملف" : "Profile notes"}<b>{profile.patient.notes || "—"}</b></span></> : <><span>{lang === "ar" ? "التخصص" : "Specialty"}<b>{profile.doctor?.specialization_label || profile.doctor?.specialization}</b></span><span>{lang === "ar" ? "الهاتف" : "Phone"}<b>{profile.doctor?.phone || "—"}</b></span><span>{lang === "ar" ? "أيام العمل" : "Working days"}<b>{profile.doctor?.working_days || "—"}</b></span><span>{lang === "ar" ? "ساعات العمل" : "Working hours"}<b dir="ltr">{profile.doctor?.start_time}–{profile.doctor?.end_time}</b></span><span>{lang === "ar" ? "الغرفة" : "Room"}<b>{profile.doctor?.room_number || "—"}</b></span><span>{lang === "ar" ? "عدد المواعيد" : "Appointments"}<b>{profile.appointment_count ?? profile.appointments?.length ?? 0}</b></span></>}</div>
      {profile.doctor && user.role === "admin" && <DoctorProfileEditor doctor={profile.doctor} lang={lang} onSave={saveDoctorEdit}/>} {profile.doctor && user.role !== "doctor" && <BlockedSlotManager doctor={profile.doctor} slots={(data.blocked_slots || []).filter((slot: any) => slot.doctor_id === profile.doctor.id)} lang={lang} onRecordsUpdate={onRecordUpdated}/>}
      <section className="section-card profile-history"><SectionHeader title={lang === "ar" ? "سجل المواعيد" : "Appointment history"} count={profile.appointments?.length || 0}/><AppointmentTable appointments={(profile.appointments || []).slice(0, 8)} lang={lang} text={text}/></section>
    </section></div>}
  </>;
}

function ErpWorkspace({ lang, role, data, onNavigate }: { lang: "ar" | "en"; role: string; data: any; onNavigate: (key: PageKey) => void }) {
  const appointments = data.appointments || [], patients = data.patients || [], doctors = data.doctors || [], invoices = data.invoices || [];
  const highRiskAppointments = (data.aiRiskAlerts || []).filter((a: any) => riskClass(String(a.risk_category || "").toLowerCase()) === "high").map((a: any) => ({ ...a, patient_name: a.patient, doctor_name: a.doctor, appointment_date: a.date, appointment_time: a.time }));
  const highRiskThreshold = Math.round(Number(data.aiRiskThreshold ?? 0.55) * 100);
  const today = localDateIso();
  const todayVisits = appointments.filter((a: any) => a.appointment_date === today && !["cancelled", "no-show"].includes(a.status));
  const unpaid = invoices.filter((i: any) => !["paid", "void"].includes(i.status));
  const currency = (cents: number, code = "EGP") => new Intl.NumberFormat(lang === "ar" ? "ar-EG" : "en-US", { style: "currency", currency: code }).format((cents || 0) / 100);
  const cards = [
    { label: lang === "ar" ? "مواعيد اليوم" : "Today’s visits", value: todayVisits.length, icon: CalendarDays, route: "appointments" as PageKey },
    { label: lang === "ar" ? "ملفات المرضى" : "Patient records", value: patients.length, icon: Users, route: "patients" as PageKey },
    { label: lang === "ar" ? "الأطباء" : "Physicians", value: doctors.length, icon: Stethoscope, route: "doctors" as PageKey },
    ...(role !== "doctor" ? [{ label: lang === "ar" ? "فواتير مستحقة" : "Open invoices", value: unpaid.length, icon: ScrollText, route: "invoices" as PageKey }] : []),
  ];
  const modules: { key: PageKey; label: string; description: string; icon: typeof Activity }[] = [
    { key: "appointments", label: lang === "ar" ? "إدارة المواعيد" : "Appointments", description: lang === "ar" ? "الحجوزات، التأكيدات، والإلغاءات" : "Bookings, confirmations, and changes", icon: CalendarDays },
    { key: "patients", label: lang === "ar" ? "ملفات المرضى" : "Patient profiles", description: lang === "ar" ? "بيانات المريض وسجل الزيارات" : "Patient details and visit history", icon: Users },
    { key: "doctors", label: lang === "ar" ? "ملفات الأطباء" : "Physician profiles", description: lang === "ar" ? "التخصص والجداول والمرضى المرتبطون" : "Specialties, schedules, and care team", icon: Stethoscope },
    { key: "waiting", label: lang === "ar" ? "الانتظار" : "Queue & waitlist", description: lang === "ar" ? "تنظيم الحضور وطلبات الموعد الأقرب" : "Coordinate arrivals and earlier slots", icon: Clock3 },
    ...(role !== "doctor" ? [{ key: "invoices" as PageKey, label: lang === "ar" ? "الفواتير والتحصيل" : "Billing & invoices", description: lang === "ar" ? "إصدار فاتورة مرتبطة بزيارة وتسجيل السداد" : "Invoice a visit and record payments", icon: ScrollText }] : []),
    { key: "prediction", label: lang === "ar" ? "مؤشرات الحضور" : "Attendance insights", description: lang === "ar" ? "تنبيه مساعد لمتابعة الموظف" : "Staff follow-up support", icon: Activity },
    ...(role !== "doctor" ? [{ key: "optimizer" as PageKey, label: lang === "ar" ? "تحسين الجدول" : "Schedule optimization", description: lang === "ar" ? "مطابقة الفترات الشاغرة مع قائمة الانتظار" : "Match open slots with waiting requests", icon: SlidersHorizontal }] : []),
  ];
  return <div className="erp-shell connected-erp">
    <section className="erp-banner"><div><span className="erp-overline">{lang === "ar" ? "تشغيل العيادة" : "CLINIC OPERATIONS"}</span><h2>{lang === "ar" ? "كل رحلة المريض في مساحة واحدة" : "One connected patient journey"}</h2><p>{lang === "ar" ? "من حجز الموعد إلى الزيارة والفاتورة، ترتبط السجلات مباشرة بقاعدة بيانات العيادة." : "Appointments, visits, and billing now share the clinic’s patient and physician records."}</p></div><div className="erp-banner-mark"><Building2 size={38}/><span>ERP</span></div></section>
    <div className="erp-stat-row">{cards.map(({ label, value, icon: Icon, route }) => <button key={route} onClick={() => onNavigate(route)}><span><Icon size={16}/>{label}</span><strong>{value}</strong><small>{lang === "ar" ? "من سجلات العيادة" : "From clinic records"}</small></button>)}</div>
    <section className={`section-card ai-risk-alerts ${highRiskAppointments.length ? "has-high-risk" : ""}`}>
      <div className="ai-risk-alert-heading"><div className="ai-risk-alert-icon"><AlertTriangle size={21}/></div><div><span className="eyebrow">{lang === "ar" ? "مراجعة المواعيد القادمة · 30 يومًا" : "UPCOMING VISITS · NEXT 30 DAYS"}</span><h2>{lang === "ar" ? "تنبيهات احتمال الغياب المرتفع" : "High no-show probability alerts"}</h2><p>{data.aiRiskAlertsAvailable ? (lang === "ar" ? "رتّب فريق الاستقبال التواصل مع هذه الحالات. التنبيه لا يغيّر الموعد أو الخدمة." : "Prioritize a reminder for these visits. Alerts never change appointments or care.") : (lang === "ar" ? "تعذر تحميل توقعات النموذج الآن. يمكنك فتح مؤشرات الحضور للمحاولة مرة أخرى." : "Model alerts could not load. Open attendance insights to retry.")}</p></div><div className="ai-risk-alert-count"><strong>{data.aiRiskAlertsAvailable ? highRiskAppointments.length : "—"}</strong><span>{lang === "ar" ? "حالة للمتابعة" : "to review"}</span></div></div>
      {data.aiRiskAlertsAvailable && highRiskAppointments.length > 0 ? <><AppointmentTable appointments={highRiskAppointments.slice(0, 4)} lang={lang} text={copy[lang]} showRisk showWhatsApp/><div className="ai-risk-alert-footer"><span>{lang === "ar" ? `يظهر التنبيه عندما يبلغ الاحتمال ${highRiskThreshold}٪ أو أكثر، وفق إعداد العيادة.` : `Alerts appear at ${highRiskThreshold}% probability or above, based on clinic settings.`}</span><button className="subtle-link" onClick={() => onNavigate("prediction")}>{lang === "ar" ? `عرض كل ${highRiskAppointments.length} تنبيه` : `Review all ${highRiskAppointments.length} alerts`}<ArrowLeft size={14}/></button></div></> : <div className="ai-risk-alert-empty">{data.aiRiskAlertsAvailable ? <><ShieldCheck size={18}/><span>{lang === "ar" ? `لا توجد مواعيد تجاوزت حد ${highRiskThreshold}٪ خلال الثلاثين يومًا القادمة.` : `No upcoming visits crossed the ${highRiskThreshold}% threshold in the next 30 days.`}</span></> : <button className="secondary-button" onClick={() => onNavigate("prediction")}>{lang === "ar" ? "فتح مؤشرات الحضور" : "Open attendance insights"}</button>}</div>}
    </section>
    <section className="section-card erp-workflows"><div className="erp-section-heading"><div><span className="eyebrow">{lang === "ar" ? "مسارات العمل" : "WORKFLOWS"}</span><h2>{lang === "ar" ? "انتقل مباشرة إلى العمل" : "Go straight to work"}</h2></div></div><div className="erp-module-grid">{modules.map(({ key, label, description, icon: Icon }) => <button className="erp-module-card" key={key} onClick={() => onNavigate(key)}><span className="erp-module-icon"><Icon size={18}/></span><span className="erp-module-text"><b>{label}</b><small>{description}</small></span><span className="erp-card-footer"><small>{lang === "ar" ? "فتح المسار" : "Open workflow"}</small><ArrowLeft size={14}/></span></button>)}</div></section>
    <div className="erp-linked-grid"><section className="section-card"><div className="section-heading"><div><h2>{lang === "ar" ? "جدول اليوم" : "Today’s schedule"}</h2><span className="count-chip">{todayVisits.length}</span></div><button className="subtle-link" onClick={() => onNavigate("appointments")}>{lang === "ar" ? "كل المواعيد" : "All appointments"}<ArrowLeft size={14}/></button></div><AppointmentTable appointments={todayVisits.slice(0, 6)} lang={lang} text={copy[lang]} showWhatsApp /></section>{role !== "doctor" && <section className="section-card"><div className="section-heading"><div><h2>{lang === "ar" ? "متابعة الفواتير" : "Billing follow-up"}</h2><span className="count-chip">{unpaid.length}</span></div><button className="subtle-link" onClick={() => onNavigate("invoices")}>{lang === "ar" ? "إدارة الفواتير" : "Manage invoices"}<ArrowLeft size={14}/></button></div>{unpaid.slice(0, 5).map((invoice: any) => <article className="erp-record" key={invoice.id}><div className="erp-record-symbol"><ScrollText size={16}/></div><div className="erp-record-main"><strong>{invoice.invoice_number}</strong><span>{invoice.patient_name} · {invoice.doctor_name}</span></div><div className="erp-record-trailing"><b>{currency(invoice.total_cents - invoice.paid_cents, invoice.currency)}</b><span className="status-pill medium">{invoice.status === "partially_paid" ? (lang === "ar" ? "جزئي" : "Part paid") : (lang === "ar" ? "مستحقة" : "Due")}</span></div></article>)}{!unpaid.length && <Empty text={lang === "ar" ? "لا توجد فواتير مفتوحة." : "No open invoices."}/>}</section>}</div>
    <p className="erp-footnote"><ShieldCheck size={15}/>{lang === "ar" ? "صلاحيات كل مسار تُطبّق من الخادم. تسجيل وسيلة دفع هنا يوثّق التحصيل في دفتر العيادة ولا ينفذ خصمًا مصرفيًا." : "Access is enforced by the server. Recording a payment documents clinic collection; it does not charge a bank or card."}</p>
  </div>;
}

function InvoiceWorkspace({ lang, invoices, role, search, setSearch, onRefresh, defaultCurrency }: { lang: "ar" | "en"; invoices: any[]; role: string; search: string; setSearch: (value: string) => void; onRefresh: () => void; defaultCurrency: string }) {
  const ar = lang === "ar";
  const [statusFilter, setStatusFilter] = useState("all");
  const isOverdue = (invoice: any) => !["paid", "void"].includes(invoice.status) && Boolean(invoice.due_date) && invoice.due_date < localDateIso();
  const visibleInvoices = invoices.filter((invoice: any) => (statusFilter === "all" || (statusFilter === "overdue" ? isOverdue(invoice) : invoice.status === statusFilter)) && matchesSearch(search, invoice.invoice_number, invoice.patient_name, invoice.doctor_name, invoice.issue_date, invoice.due_date, invoice.status));
  const receivables = invoices.filter((invoice: any) => !["paid", "void"].includes(invoice.status) && invoice.due_date).reduce((groups: Record<string, { current: number; days30: number; days60: number; older: number }>, invoice: any) => {
    const currency = invoice.currency || "EGP";
    const group = groups[currency] ||= { current: 0, days30: 0, days60: 0, older: 0 };
    const age = Math.floor((new Date(`${localDateIso()}T12:00:00`).getTime() - new Date(`${invoice.due_date}T12:00:00`).getTime()) / 86400000);
    const bucket = age < 0 ? "current" : age <= 30 ? "days30" : age <= 60 ? "days60" : "older";
    group[bucket] += Math.max(0, invoice.total_cents - invoice.paid_cents);
    return groups;
  }, {});
  const [open, setOpen] = useState(false), [patients, setPatients] = useState<any[]>([]), [doctors, setDoctors] = useState<any[]>([]), [appointments, setAppointments] = useState<any[]>([]);
  const [selected, setSelected] = useState<any>(null), [message, setMessage] = useState(""), [busy, setBusy] = useState(false);
  const [collectionDate, setCollectionDate] = useState(localDateIso());
  const [collectionSummary, setCollectionSummary] = useState<any[]>([]);
  const [form, setForm] = useState({ patient_id: "", doctor_id: "", appointment_id: "", description: ar ? "كشف طبي" : "Consultation", quantity: "1", unit_price: "", discount: "0", tax_rate: "0", due_date: "", currency: defaultCurrency });
  const [payment, setPayment] = useState({ amount: "", method: "cash", reference: "" });
  const [lines, setLines] = useState([{ description: ar ? "كشف طبي" : "Consultation", quantity: "1", unit_price: "" }]);
  const invoicePreview = (() => {
    const subtotal = lines.reduce((sum, line) => sum + Math.max(0, Math.round(Number(line.quantity || 0) * Number(line.unit_price || 0) * 100)), 0);
    const discountCents = Math.min(subtotal, Math.max(0, Math.round(Number(form.discount || 0) * 100)));
    const taxCents = Math.round((subtotal - discountCents) * Math.max(0, Number(form.tax_rate || 0)) / 100);
    return { subtotal, discountCents, taxCents, total: subtotal - discountCents + taxCents };
  })();
  const closeInvoiceDraft = () => {
    const hasChanges = Boolean(form.patient_id || form.doctor_id || form.appointment_id || form.due_date || Number(form.discount) || Number(form.tax_rate) || lines.some(line => line.description.trim() !== (ar ? "كشف طبي" : "Consultation") || Number(line.unit_price) > 0 || Number(line.quantity) !== 1));
    if (hasChanges && !window.confirm(ar ? "لديك مسودة فاتورة غير محفوظة. هل تريد إغلاقها؟" : "This invoice draft has unsaved changes. Close it?")) return;
    setOpen(false);
  };
  useDialogEscape(closeInvoiceDraft, open && !busy);
  useDialogEscape(() => setSelected(null), Boolean(selected) && !busy);
  useEffect(() => { if (!open) return; Promise.all([api("/api/patients"), api("/api/doctors"), api("/api/appointments")]).then(([p,d,a]) => { setPatients(p.patients || []); setDoctors(d.doctors || []); setAppointments(a.appointments || []); }).catch(e => setMessage(e.message)); }, [open]);
  useEffect(() => { let current = true; api(`/api/billing/cash-summary?date=${encodeURIComponent(collectionDate)}`).then(result => { if (current) setCollectionSummary(result.collections || []); }).catch(e => { if (current) setMessage(e.message); }); return () => { current = false; }; }, [collectionDate, invoices]);
  const money = (cents: number, currency = "EGP") => { try { return new Intl.NumberFormat(ar ? "ar-EG" : "en-US", { style: "currency", currency }).format((cents || 0) / 100); } catch { return `${((cents || 0) / 100).toFixed(2)} ${currency}`; } };
  const create = async (e: React.FormEvent) => { e.preventDefault(); if (busy) return; setBusy(true); setMessage(""); try { const created = await api("/api/invoices", { method: "POST", body: JSON.stringify({ ...form, patient_id: Number(form.patient_id), doctor_id: Number(form.doctor_id), appointment_id: form.appointment_id ? Number(form.appointment_id) : null, items: lines.map(line => ({ description: line.description, quantity: Number(line.quantity), unit_price: Number(line.unit_price) })) }) }); setOpen(false); setSelected(created.invoice); setPayment({amount:"",method:"cash",reference:""}); onRefresh(); } catch (err) { setMessage(err instanceof Error ? err.message : "Request failed"); } finally { setBusy(false); } };
  const show = async (id: number) => { try { const result = await api(`/api/invoices/${id}`); setSelected(result.invoice); setPayment({ amount: "", method: "cash", reference: "" }); setMessage(""); } catch (e) { setMessage(e instanceof Error ? e.message : "Request failed"); } };
  const recordPayment = async (e: React.FormEvent) => { e.preventDefault(); if (!selected || busy) return; setBusy(true); try { const r = await api(`/api/invoices/${selected.id}/payments`, { method: "POST", body: JSON.stringify(payment) }); setSelected(r.invoice); setPayment({ amount: "", method: "cash", reference: "" }); onRefresh(); } catch (e) { setMessage(e instanceof Error ? e.message : "Request failed"); } finally { setBusy(false); } };
  const voidInvoice = async () => { if (!selected || busy || !window.confirm(ar ? "سيتم وضع الفاتورة كملغاة وتسجيل الإجراء في سجل التدقيق. لا يمكن إلغاء فاتورة عليها دفعات مسجلة. متابعة؟" : "This marks the invoice as void and records the action in the audit log. An invoice with recorded payments cannot be voided. Continue?")) return; setBusy(true); try { const r = await api(`/api/invoices/${selected.id}/void`, { method: "POST" }); setSelected(r.invoice); onRefresh(); } catch (e) { setMessage(e instanceof Error ? e.message : "Request failed"); } finally { setBusy(false); } };
  const reversePayment = async (paymentRow: any) => { if (!selected || busy || paymentRow.reversal_id) return; const reason = window.prompt(ar ? "سبب تصحيح الدفعة (مطلوب)" : "Reason for correcting this payment (required)"); if (!reason?.trim()) return; if (!window.confirm(ar ? "سيُسجل عكس الدفعة كحدث تدقيق منفصل. متابعة؟" : "This will record a separate audited payment reversal. Continue?")) return; setBusy(true); try { const r = await api(`/api/invoices/${selected.id}/payments/${paymentRow.id}/reverse`, { method: "POST", body: JSON.stringify({ reason }) }); setSelected(r.invoice); onRefresh(); } catch (e) { setMessage(e instanceof Error ? e.message : "Request failed"); } finally { setBusy(false); } };
  const status = (s: string) => ({ issued: ar ? "مستحقة" : "Issued", partially_paid: ar ? "مدفوعة جزئيًا" : "Partially paid", paid: ar ? "مدفوعة" : "Paid", void: ar ? "ملغاة" : "Void" }[s] || s);
  const paymentMethod = (method: string) => ({ cash: ar ? "نقدًا" : "Cash", card: ar ? "بطاقة" : "Card", transfer: ar ? "تحويل" : "Transfer", insurance: ar ? "تأمين" : "Insurance" }[method] || method);
  return <div className="invoice-workspace"><section className="section-card invoice-summary"><div><span className="eyebrow">{ar ? "الحسابات والتحصيل" : "BILLING & COLLECTION"}</span><h2>{ar ? "فواتير مرتبطة بملفات المرضى والزيارات" : "Invoices linked to patient and visit records"}</h2><p>{ar ? "كل فاتورة محفوظة مركزيًا مع بنودها ومدفوعاتها وسجلها." : "Invoices, line items, and payment entries are stored with an audit trail."}</p></div><button className="primary-button" onClick={() => { setMessage(""); setForm({patient_id:"",doctor_id:"",appointment_id:"",description:ar?"كشف طبي":"Consultation",quantity:"1",unit_price:"",discount:"0",tax_rate:"0",due_date:"",currency:defaultCurrency}); setLines([{description:ar?"كشف طبي":"Consultation",quantity:"1",unit_price:""}]); setOpen(true); }}><Plus size={16}/>{ar ? "إنشاء فاتورة" : "Create invoice"}</button></section>
    <section className="section-card"><div className="section-heading"><div><h2>{ar ? "ملخص التحصيل اليومي" : "Daily collection summary"}</h2><p className="model-disclaimer">{ar ? "حسب وسيلة الدفع والعملة؛ بعد استبعاد الدفعات المعكوسة." : "Grouped by payment method and currency; excludes reversed payments."}</p></div><label className="date-filter"><span>{ar ? "التاريخ" : "Date"}</span><input type="date" value={collectionDate} onChange={event => setCollectionDate(event.target.value)} aria-label={ar ? "تاريخ ملخص التحصيل" : "Collection summary date"}/></label></div>{collectionSummary.length ? <div className="receivables-grid">{collectionSummary.map((row: any) => <article className="metric-card" key={`${row.currency}-${row.method}`}><span>{paymentMethod(row.method)} · {row.currency}</span><strong>{money(row.collected_cents, row.currency)}</strong><small>{row.payment_count} {ar ? "دفعة مسجلة" : "recorded payments"}</small></article>)}</div> : <Empty text={ar ? "لا توجد مدفوعات مسجلة في هذا التاريخ." : "No payments recorded on this date."}/>}</section>
    {message && <div className="error-banner" role="alert">{message}</div>}
    {Object.keys(receivables).length > 0 && <section className="section-card receivables-card"><SectionHeader title={ar ? "أعمار المبالغ المستحقة" : "Accounts receivable aging"}/><p className="model-disclaimer">{ar ? "تعرض كل عملة على حدة؛ لا تُجمع أرصدة بعملات مختلفة." : "Balances are grouped by currency and are never added across currencies."}</p><div className="receivables-grid">{Object.entries(receivables).map(([currency, buckets]) => <div className="receivable-currency" key={currency}><strong>{currency}</strong><span>{ar ? "غير مستحق" : "Not yet due"}<b>{money(buckets.current, currency)}</b></span><span>{ar ? "1–30 يومًا" : "1–30 days"}<b>{money(buckets.days30, currency)}</b></span><span>{ar ? "31–60 يومًا" : "31–60 days"}<b>{money(buckets.days60, currency)}</b></span><span>{ar ? "أكثر من 60 يومًا" : "Over 60 days"}<b>{money(buckets.older, currency)}</b></span></div>)}</div></section>}
    <section className="section-card"><div className="section-heading"><div><h2>{ar ? "سجل الفواتير" : "Invoice register"}</h2><span className="count-chip" aria-live="polite">{visibleInvoices.length}</span></div><SearchField value={search} onChange={setSearch} lang={lang} label={ar ? "ابحث برقم الفاتورة أو اسم المريض أو الطبيب" : "Search invoice, patient, or physician"}/><label className="invoice-status-filter"><span>{ar ? "الحالة" : "Status"}</span><select value={statusFilter} onChange={event => setStatusFilter(event.target.value)} aria-label={ar ? "تصفية الفواتير حسب الحالة" : "Filter invoices by status"}><option value="all">{ar ? "كل الحالات" : "All statuses"}</option><option value="issued">{ar ? "مستحقة" : "Issued"}</option><option value="partially_paid">{ar ? "مدفوعة جزئيًا" : "Partially paid"}</option><option value="overdue">{ar ? "متأخرة" : "Overdue"}</option><option value="paid">{ar ? "مدفوعة" : "Paid"}</option><option value="void">{ar ? "ملغاة" : "Void"}</option></select></label><button className="subtle-link" onClick={onRefresh}>{ar ? "تحديث" : "Refresh"}<ArrowDownLeft size={14}/></button></div>{visibleInvoices.length ? <div className="table-scroll" tabIndex={0}><table><thead><tr><th scope="col">{ar ? "رقم الفاتورة" : "Invoice"}</th><th scope="col">{ar ? "المريض" : "Patient"}</th><th scope="col">{ar ? "الطبيب / الموعد" : "Physician / visit"}</th><th scope="col">{ar ? "الإجمالي" : "Total"}</th><th scope="col">{ar ? "المتبقي" : "Balance"}</th><th scope="col">{ar ? "الاستحقاق" : "Due date"}</th><th scope="col">{ar ? "الحالة" : "Status"}</th><th scope="col">{ar ? "التفاصيل" : "Details"}</th></tr></thead><tbody>{visibleInvoices.map((i: any) => <tr key={i.id}><td><strong><bdi dir="ltr">{i.invoice_number}</bdi></strong><small>{dateLabel(i.issue_date, lang)}</small></td><td>{i.patient_name}</td><td>{i.doctor_name}<small>{i.appointment_date ? `${dateLabel(i.appointment_date, lang)} · ${i.appointment_time}` : (ar ? "بدون موعد مرتبط" : "No linked visit")}</small></td><td>{money(i.total_cents, i.currency)}</td><td>{money(i.status === "void" ? 0 : i.total_cents-i.paid_cents, i.currency)}</td><td>{i.due_date ? dateLabel(i.due_date, lang) : "—"}<small>{isOverdue(i) ? (ar ? "متأخرة" : "Overdue") : ""}</small></td><td><span className={`status-pill ${i.status === "paid" ? "completed" : i.status === "void" ? "cancelled" : isOverdue(i) ? "high" : "medium"}`}>{isOverdue(i) ? (ar ? "متأخرة" : "Overdue") : status(i.status)}</span></td><td><button className="secondary-button" onClick={() => void show(i.id)}>{ar ? "فتح" : "Open"}</button></td></tr>)}</tbody></table></div> : <Empty text={invoices.length ? (ar ? "لا توجد فواتير مطابقة للبحث." : "No invoices match this search.") : (ar ? "لا توجد فواتير بعد. أنشئ فاتورة مرتبطة بمريض وطبيب أو زيارة." : "No invoices yet. Create one linked to a patient and physician or visit." )}/>}</section>
    <p className="erp-footnote"><ShieldCheck size={15}/>{ar ? "وسائل الدفع تسجل التحصيل داخل النظام فقط. لا يوجد تكامل مع بوابة دفع أو خصم بطاقة." : "Payment methods record clinic collection only. No payment gateway or card charge is connected."}</p>
    {open && <div className="dialog-backdrop" onMouseDown={(e) => { if (e.target === e.currentTarget) closeInvoiceDraft(); }}><section className="booking-dialog" role="dialog" aria-modal="true" aria-labelledby="new-invoice-title"><header><div><div className="eyebrow">{ar ? "حسابات العيادة" : "CLINIC BILLING"}</div><h2 id="new-invoice-title">{ar ? "فاتورة جديدة" : "New invoice"}</h2></div><button className="icon-button" onClick={closeInvoiceDraft} aria-label={ar ? "إغلاق" : "Close"}><X size={18}/></button></header><form onSubmit={create}><div className="booking-fields"><label>{ar ? "المريض" : "Patient"}<select required value={form.patient_id} onChange={e => setForm({...form, patient_id:e.target.value, appointment_id:""})}><option value="">{ar ? "اختر المريض" : "Select patient"}</option>{patients.map(p => <option key={p.id} value={p.id}>{p.full_name}</option>)}</select></label><label>{ar ? "الطبيب" : "Physician"}<select required value={form.doctor_id} onChange={e => setForm({...form, doctor_id:e.target.value, appointment_id:""})}><option value="">{ar ? "اختر الطبيب" : "Select physician"}</option>{doctors.map(d => <option key={d.id} value={d.id}>{d.name} · {d.specialization_label || d.specialization}</option>)}</select></label><label className="wide-field">{ar ? "ربط بموعد (اختياري)" : "Link appointment (optional)"}<select value={form.appointment_id} onChange={e => setForm({...form, appointment_id:e.target.value})}><option value="">{ar ? "بدون موعد مرتبط" : "No linked visit"}</option>{appointments.filter(a => String(a.patient_id)===form.patient_id && String(a.doctor_id)===form.doctor_id).map(a => <option key={a.id} value={a.id}>#{a.id} · {dateLabel(a.appointment_date,lang)} · {a.appointment_time}</option>)}</select></label>{lines.map((line, index) => <div className="invoice-item-fields wide-field" key={index}><label>{ar ? `البند ${index + 1}` : `Item ${index + 1}`}<input required maxLength={180} value={line.description} onChange={e => setLines(lines.map((row,i) => i===index ? {...row,description:e.target.value} : row))}/></label><label>{ar ? "الكمية" : "Quantity"}<input type="number" min="1" max="100" required value={line.quantity} onChange={e => setLines(lines.map((row,i) => i===index ? {...row,quantity:e.target.value} : row))}/></label><label>{ar ? "سعر الوحدة" : "Unit price"}<input type="number" min="0" step="0.01" required value={line.unit_price} onChange={e => setLines(lines.map((row,i) => i===index ? {...row,unit_price:e.target.value} : row))}/></label>{lines.length > 1 && <button className="cancel-visit" type="button" onClick={() => { if (window.confirm(ar ? "حذف هذا البند غير المحفوظ؟" : "Remove this unsaved invoice line?")) setLines(lines.filter((_,i) => i!==index)); }}>{ar ? "حذف البند" : "Remove"}</button>}</div>)}<button className="secondary-button wide-field" type="button" onClick={() => setLines([...lines,{description:"",quantity:"1",unit_price:""}])}><Plus size={14}/>{ar ? "إضافة بند" : "Add item"}</button><div className="invoice-preview-total wide-field" aria-live="polite"><span>{ar ? "المجموع الفرعي" : "Subtotal"}<b>{money(invoicePreview.subtotal, form.currency)}</b></span><span>{ar ? "الخصم" : "Discount"}<b>−{money(invoicePreview.discountCents, form.currency)}</b></span><span>{ar ? "الضريبة" : "Tax"}<b>{money(invoicePreview.taxCents, form.currency)}</b></span><strong>{ar ? "الإجمالي التقديري" : "Estimated total"}<b>{money(invoicePreview.total, form.currency)}</b></strong></div><label>{ar ? "الخصم" : "Discount"}<input type="number" min="0" step="0.01" value={form.discount} onChange={e => setForm({...form, discount:e.target.value})}/></label><label>{ar ? "الضريبة %" : "Tax %"}<input type="number" min="0" max="25" step="0.01" value={form.tax_rate} onChange={e => setForm({...form, tax_rate:e.target.value})}/></label><label>{ar ? "تاريخ الاستحقاق" : "Due date"}<input type="date" min={localDateIso()} value={form.due_date} onChange={e => setForm({...form,due_date:e.target.value})}/></label><label>{ar ? "العملة" : "Currency"}<select value={form.currency} onChange={e => setForm({...form,currency:e.target.value})}><option value="EGP">EGP</option><option value="USD">USD</option><option value="SAR">SAR</option></select></label></div>{message && <div className="form-error">{message}</div>}<footer><button type="button" className="secondary-button" onClick={closeInvoiceDraft}>{ar ? "إغلاق" : "Close"}</button><button className="primary-button" disabled={busy}>{busy ? <span className="button-spinner"/> : <Check size={16}/>} {ar ? "حفظ الفاتورة" : "Save invoice"}</button></footer></form></section></div>}
    {selected && <div className="dialog-backdrop" onMouseDown={(e) => { if (e.target === e.currentTarget) setSelected(null); }}><section className="booking-dialog invoice-dialog" role="dialog" aria-modal="true" aria-labelledby="invoice-detail-title"><header><div><div className="eyebrow"><bdi dir="ltr">{selected.invoice_number}</bdi></div><h2 id="invoice-detail-title">{selected.patient_name}</h2><p>{selected.doctor_name} · {dateLabel(selected.issue_date,lang)}{selected.appointment_id ? <> · {ar ? "زيارة" : "Visit"} <bdi dir="ltr">#{selected.appointment_id}</bdi></> : ""}</p></div><div className="invoice-dialog-actions"><button className="secondary-button print-invoice" onClick={() => window.print()}><Printer size={16}/>{ar ? "طباعة الفاتورة" : "Print invoice"}</button><button className="icon-button" onClick={() => setSelected(null)} aria-label={ar ? "إغلاق" : "Close"}><X size={18}/></button></div></header><div className="invoice-details">
        <div className="invoice-line"><strong>{ar ? "فاتورة خدمات طبية" : "Medical invoice"} · {status(selected.status)}</strong>
          <span>{selected.due_date && (ar ? "الاستحقاق " : "Due ") + dateLabel(selected.due_date, lang)}</span></div>
        <div className="invoice-line"><span>{ar ? "قبل الخصم والضريبة" : "Subtotal"}</span><b>{money(selected.subtotal_cents,selected.currency)}</b></div>
        <div className="invoice-line"><span>{ar ? "الخصم" : "Discount"}</span><b>{money(selected.discount_cents,selected.currency)}</b></div>
        <div className="invoice-line"><span>{ar ? "الضريبة" : "Tax"}</span><b>{money(selected.tax_cents,selected.currency)}</b></div><div className="invoice-detail-totals"><span>{ar ? "الإجمالي" : "Total"}<b>{money(selected.total_cents,selected.currency)}</b></span><span>{ar ? "المسدد" : "Paid"}<b>{money(selected.paid_cents,selected.currency)}</b></span><span>{ar ? "المتبقي" : "Balance"}<b>{money(selected.status === "void" ? 0 : selected.total_cents-selected.paid_cents,selected.currency)}</b></span></div><h3>{ar ? "البنود" : "Items"}</h3>{selected.items.map((item:any) => <div className="invoice-line" key={item.id}><span>{item.description} · {item.quantity} × {money(item.unit_price_cents,selected.currency)}</span><b>{money(item.line_total_cents,selected.currency)}</b></div>)}<h3>{ar ? "المدفوعات المسجلة" : "Recorded payments"}</h3>{selected.payments.map((p:any) => <div className="invoice-line" key={p.id}><span>{paymentMethod(p.method)} · {new Date(String(p.paid_at).replace(" ", "T") + "Z").toLocaleDateString(ar ? "ar-EG" : "en-US", {year:"numeric",month:"long",day:"numeric"})}{p.reference ? <> · <bdi dir="ltr">{p.reference}</bdi></> : ""}{p.recorded_by_name || p.recorded_by_username ? ` · ${ar ? "سجّلها" : "Recorded by"}: ${p.recorded_by_name || p.recorded_by_username}` : ""}</span><b>{money(p.amount_cents,selected.currency)}</b>{p.reversal_id ? <small className="status-pill cancelled">{ar ? `معكوسة: ${p.reversal_reason}` : `Reversed: ${p.reversal_reason}`}</small> : role === "admin" && <button type="button" className="cancel-visit" disabled={busy} onClick={() => void reversePayment(p)}>{ar ? "تصحيح الدفعة" : "Reverse payment"}</button>}</div>)}{!selected.payments.length && <small>{ar ? "لا توجد مدفوعات مسجلة." : "No payments recorded."}</small>}</div>{selected.status !== "paid" && selected.status !== "void" && <form className="payment-form" onSubmit={recordPayment}><h3>{ar ? "تسجيل دفعة" : "Record a payment"}</h3><div className="booking-fields"><label>{ar ? "المبلغ" : "Amount"}<input required type="number" min="0.01" step="0.01" max={(selected.total_cents-selected.paid_cents)/100} value={payment.amount} onChange={e=>setPayment({...payment,amount:e.target.value})}/></label><label>{ar ? "الوسيلة" : "Method"}<select value={payment.method} onChange={e=>setPayment({...payment,method:e.target.value})}><option value="cash">{ar ? "نقدًا" : "Cash"}</option><option value="card">{ar ? "بطاقة (تسجيل فقط)" : "Card (record only)"}</option><option value="transfer">{ar ? "تحويل" : "Transfer"}</option><option value="insurance">{ar ? "تأمين" : "Insurance"}</option></select></label><label className="wide-field">{ar ? "مرجع العملية" : "Reference"}<input maxLength={120} value={payment.reference} onChange={e=>setPayment({...payment,reference:e.target.value})}/></label></div><button className="primary-button" disabled={busy}><Check size={16}/>{ar ? "تسجيل الدفعة" : "Record payment"}</button></form>}{role === "admin" && selected.paid_cents === 0 && selected.status !== "void" && <button className="cancel-visit" onClick={() => voidInvoice()} disabled={busy}>{ar ? "إلغاء الفاتورة" : "Void invoice"}</button>}{message && <div className="form-error" role="alert">{message}</div>}</section></div>}
  </div>;
}
function DailyScheduleGrid({ lang }: { lang: "ar" | "en" }) {
  const ar = lang === "ar";
  const [date, setDate] = useState(localDateIso());
  const [expanded, setExpanded] = useState(false);
  const [schedule, setSchedule] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => {
    if (!expanded) return;
    let current = true;
    setLoading(true); setError("");
    api(`/api/appointments/schedule-grid?date=${encodeURIComponent(date)}`)
      .then(result => { if (current) setSchedule(result); })
      .catch(e => { if (current) setError(e instanceof Error ? e.message : (ar ? "تعذر تحميل الجدول." : "Could not load the schedule.")); })
      .finally(() => { if (current) setLoading(false); });
    return () => { current = false; };
  }, [date, expanded, ar]);
  const moveDate = (offset: number) => { const target = new Date(`${date}T12:00:00`); target.setDate(target.getDate() + offset); setDate(localDateIso(target)); };
  const typeLabel = (type: string) => type === "open" ? (ar ? "متاح" : "Open") : type === "break" ? (ar ? "استراحة" : "Break") : type === "blocked" ? (ar ? "محظور" : "Blocked") : statusText(type, lang);
  return <details className="daily-schedule-panel" onToggle={event => setExpanded(event.currentTarget.open)}><summary>{ar ? "عرض الجدول اليومي حسب الطبيب" : "View daily schedule by physician"}</summary>{expanded && <section className="daily-schedule-content"><div className="schedule-date-controls"><button type="button" className="secondary-button" onClick={() => moveDate(-1)}>{ar ? "اليوم السابق" : "Previous day"}</button><label>{ar ? "تاريخ الجدول" : "Schedule date"}<input type="date" value={date} onChange={event => setDate(event.target.value)}/></label><button type="button" className="secondary-button" onClick={() => setDate(localDateIso())}>{ar ? "اليوم" : "Today"}</button><button type="button" className="secondary-button" onClick={() => moveDate(1)}>{ar ? "اليوم التالي" : "Next day"}</button></div>{loading && <p role="status" aria-live="polite">{ar ? "جارٍ تحميل الجدول…" : "Loading schedule…"}</p>}{error && <div className="form-error" role="alert">{error}</div>}{!loading && !error && schedule && (schedule.lanes || []).length === 0 && <Empty text={ar ? "لا توجد فترات عمل في هذا اليوم." : "No physician shifts are scheduled for this day."}/>}{!loading && (schedule?.lanes || []).map((lane: any) => <section className="day-schedule-lane" key={lane.doctor_id}><header><h3>{lane.doctor_name}</h3><span>{lane.specialty}{lane.room_number ? ` · ${ar ? "الغرفة" : "Room"} ${lane.room_number}` : ""} · <bdi dir="ltr">{lane.shift_start}–{lane.shift_end}</bdi></span></header><ol>{[...(lane.blocks || [])].sort((a: any,b: any) => a.start.localeCompare(b.start)).map((block: any,index: number) => <li key={`${block.start}-${block.end}-${block.type}-${index}`} className={`schedule-block ${block.type}`}><time dir="ltr">{block.start}–{block.end}</time><span className="schedule-block-type">{typeLabel(block.type)}</span><span>{block.label}</span></li>)}</ol></section>)}</section>}</details>;
}

function DoctorProfileEditor({ doctor, lang, onSave }: { doctor: any; lang: "ar" | "en"; onSave: (updates: ApiResult) => Promise<void> }) {
  const ar = lang === "ar";
  const dayOptions = ar ? [["Sunday", "الأحد"], ["Monday", "الإثنين"], ["Tuesday", "الثلاثاء"], ["Wednesday", "الأربعاء"], ["Thursday", "الخميس"], ["Friday", "الجمعة"], ["Saturday", "السبت"]] : [["Sunday", "Sunday"], ["Monday", "Monday"], ["Tuesday", "Tuesday"], ["Wednesday", "Wednesday"], ["Thursday", "Thursday"], ["Friday", "Friday"], ["Saturday", "Saturday"]];
  const [open, setOpen] = useState(false), [saving, setSaving] = useState(false), [error, setError] = useState("");
  const [form, setForm] = useState<any>({});
  useEffect(() => setForm({ ...doctor, days: String(doctor.working_days || "").split(",").map((day: string) => day.trim()).filter(Boolean) }), [doctor]);
  const submit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault(); if (saving) return;
    if (!form.days?.length) { setError(ar ? "اختر يوم عمل واحدًا على الأقل." : "Choose at least one working day."); return; }
    if (form.start_time >= form.end_time || form.break_start >= form.break_end || form.break_start < form.start_time || form.break_end > form.end_time) { setError(ar ? "راجع ساعات العمل والاستراحة." : "Check the clinic and break times."); return; }
    setSaving(true); setError("");
    const updates = { name: String(form.name || "").trim(), specialization: String(form.specialization || "").trim(), phone: String(form.phone || "").trim(), email: form.email || "", working_days: form.days.join(","), start_time: form.start_time, end_time: form.end_time, break_start: form.break_start, break_end: form.break_end, slot_duration_minutes: Number(form.slot_duration_minutes), room_number: form.room_number || "" };
    try { await onSave(updates); setOpen(false); } catch (e) { setError(e instanceof Error ? e.message : (ar ? "تعذر تحديث بيانات الطبيب." : "Could not update physician details.")); } finally { setSaving(false); }
  };
  const field = (name: string, label: string, type = "text", required = false) => <label>{label}<input name={name} type={type} required={required} maxLength={type === "text" ? 120 : undefined} value={form[name] || ""} onChange={event => setForm({ ...form, [name]: event.target.value })}/></label>;
  return <section className="section-card doctor-profile-editor"><button type="button" className="secondary-button" onClick={() => { setError(""); setOpen(value => !value); }}>{open ? (ar ? "إغلاق محرر الجدول" : "Close schedule editor") : (ar ? "تحرير بيانات الطبيب والجدول" : "Edit physician and schedule")}</button>{open && <form className="doctor-edit-form" onSubmit={submit}>{field("name", ar ? "الاسم" : "Name", "text", true)}{field("specialization", ar ? "التخصص" : "Specialty", "text", true)}{field("phone", ar ? "الهاتف" : "Phone", "tel", true)}{field("email", ar ? "البريد الإلكتروني" : "Email", "email")}<fieldset className="doctor-days wide-field"><legend>{ar ? "أيام العمل" : "Working days"}</legend>{dayOptions.map(([value, label]) => <label key={value}><input type="checkbox" checked={(form.days || []).includes(value)} onChange={event => setForm({ ...form, days: event.target.checked ? [...(form.days || []), value] : form.days.filter((day: string) => day !== value) })}/>{label}</label>)}</fieldset>{field("start_time", ar ? "بداية العمل" : "Shift starts", "time", true)}{field("end_time", ar ? "نهاية العمل" : "Shift ends", "time", true)}{field("break_start", ar ? "بداية الاستراحة" : "Break starts", "time", true)}{field("break_end", ar ? "نهاية الاستراحة" : "Break ends", "time", true)}<label>{ar ? "مدة الموعد بالدقائق" : "Slot duration (minutes)"}<input type="number" min="10" max="120" required value={form.slot_duration_minutes || 30} onChange={event => setForm({ ...form, slot_duration_minutes: event.target.value })}/></label>{field("room_number", ar ? "الغرفة" : "Room")}<div className="wide-field">{error && <div className="form-error" role="alert">{error}</div>}<button className="primary-button" disabled={saving}>{saving ? <span className="button-spinner"/> : <Check size={16}/>} {ar ? "حفظ بيانات الطبيب والجدول" : "Save physician and schedule"}</button></div></form>}</section>;
}

function BlockedSlotManager({ doctor, slots, lang, onRecordsUpdate }: { doctor: any; slots: any[]; lang: "ar" | "en"; onRecordsUpdate: (kind: string, rows: any) => void }) {
  const ar = lang === "ar";
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const submit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault(); if (busy) return;
    const form = event.currentTarget; const values = new FormData(form);
    setBusy(true); setError("");
    try { await api("/api/doctors/blocked-slots", { method: "POST", body: JSON.stringify({ doctor_id: doctor.id, blocked_date: values.get("blocked_date"), start_time: values.get("start_time"), end_time: values.get("end_time"), reason: String(values.get("reason") || "").trim() }) }); form.reset(); const current = await api("/api/doctors"); onRecordsUpdate("blocked_slots", current.blocked_slots || []); }
    catch (e) { setError(e instanceof Error ? e.message : (ar ? "تعذر حجب الفترة." : "Could not block the time.")); }
    finally { setBusy(false); }
  };
  const remove = async (slot: any) => {
    if (busy || !window.confirm(ar ? "إزالة فترة الحجب من جدول الطبيب؟" : "Remove this blocked period from the physician’s schedule?")) return;
    setBusy(true); setError("");
    try { await api(`/api/doctors/blocked-slots/${slot.id}`, { method: "DELETE" }); const current = await api("/api/doctors"); onRecordsUpdate("blocked_slots", current.blocked_slots || []); }
    catch (e) { setError(e instanceof Error ? e.message : (ar ? "تعذر إزالة فترة الحجب." : "Could not remove the blocked period.")); }
    finally { setBusy(false); }
  };
  return <section className="section-card blocked-slots-card"><SectionHeader title={ar ? "فترات عدم التوفر" : "Unavailable periods"} count={slots.length}/><form className="blocked-slot-form" onSubmit={submit}><label>{ar ? "التاريخ" : "Date"}<input name="blocked_date" type="date" min={localDateIso()} required/></label><label>{ar ? "من" : "From"}<input name="start_time" type="time" required/></label><label>{ar ? "إلى" : "To"}<input name="end_time" type="time" required/></label><label>{ar ? "السبب" : "Reason"}<input name="reason" maxLength={120} placeholder={ar ? "إجازة أو اجتماع" : "Leave or meeting"}/></label><button className="primary-button" disabled={busy}>{busy ? <span className="button-spinner"/> : <Plus size={15}/>} {ar ? "حجب الفترة" : "Block time"}</button></form>{error && <div className="form-error" role="alert">{error}</div>}{slots.length ? <ul className="blocked-slot-list">{slots.map((slot: any) => <li key={slot.id}><span><bdi dir="ltr">{slot.blocked_date} · {slot.start_time}–{slot.end_time}</bdi><small>{slot.reason || (ar ? "غير متاح" : "Unavailable")}</small></span><button type="button" className="secondary-button" disabled={busy} onClick={() => void remove(slot)}>{ar ? "إزالة" : "Remove"}</button></li>)}</ul> : <p className="model-disclaimer">{ar ? "لا توجد فترات محجوبة مسجلة." : "No blocked periods are recorded."}</p>}</section>;
}

function PatientWaitlistRequests({ entries, lang, onRemove }: { entries: any[]; lang: "ar" | "en"; onRemove: (entry: any) => Promise<void> }) {
  const ar = lang === "ar";
  const [busyId, setBusyId] = useState<number | null>(null);
  const remove = async (entry: any) => {
    if (busyId != null) return;
    setBusyId(entry.id);
    try { await onRemove(entry); } finally { setBusyId(null); }
  };
  return <section className="section-card patient-waitlist-card"><SectionHeader title={ar ? "طلباتي في قائمة الانتظار" : "My waiting-list requests"} count={entries.length}/>{entries.length ? <div className="backfill-list">{entries.map((entry: any) => <article className="backfill-card patient-request-card" key={entry.id}><div className="backfill-slot"><div className="metric-icon amber"><Clock3 size={18}/></div><div><strong>{entry.specialty_label || (ar ? "أي تخصص" : "Any specialty")}</strong><span>{entry.doctor_name || (ar ? "أي طبيب متاح" : "Any physician")} · {entry.preferred_date ? dateLabel(entry.preferred_date, lang) : (ar ? "أي تاريخ" : "Any date")}</span><span>{ar ? "الفترة" : "Time preference"}: {timePreferenceLabel(entry.preferred_time_of_day, lang)} · {entry.status_label}</span></div></div><button type="button" className="secondary-button" disabled={busyId != null} onClick={() => remove(entry)}>{busyId === entry.id ? <span className="button-spinner"/> : <X size={15}/>} {ar ? "إلغاء الطلب" : "Cancel request"}</button></article>)}</div> : <Empty text={ar ? "ليس لديك طلب انتظار حاليًا." : "You do not have an active waiting-list request."}/>}</section>;
}

function PatientWaitlistForm({ doctors, lang, onSubmit }: { doctors: any[]; lang: "ar" | "en"; onSubmit: (payload: ApiResult) => Promise<void> }) {
  const ar = lang === "ar";
  const specialties = Array.from(new Set(doctors.map(doctor => doctor.specialization_label || doctor.specialization).filter(Boolean))) as string[];
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");
  const submit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (saving) return;
    const form = event.currentTarget;
    const values = new FormData(form);
    setSaving(true); setMessage("");
    try { await onSubmit({ preferred_doctor_id: values.get("doctor_id") || undefined, preferred_specialization: values.get("specialty") || undefined, preferred_date: values.get("preferred_date") || undefined, preferred_time_of_day: values.get("time_of_day"), priority: "normal", notes: String(values.get("notes") || "").trim() }); form.reset(); }
    catch (e) { setMessage(e instanceof Error ? e.message : (ar ? "تعذر إرسال الطلب." : "Could not send the request.")); }
    finally { setSaving(false); }
  };
  return <section className="section-card patient-waitlist-card"><div className="section-heading"><div><h2>{ar ? "طلب موعد أقرب" : "Request an earlier visit"}</h2></div></div><p className="model-disclaimer">{ar ? "تحتاج العيادة إلى تأكيد هذا الطلب. سيظل موعدك الحالي كما هو إلى ذلك الحين." : "The clinic must confirm this request. Your existing appointment stays unchanged until then."}</p><form className="booking-fields" onSubmit={submit}><label>{ar ? "الطبيب المفضل (اختياري)" : "Preferred physician (optional)"}<select name="doctor_id" defaultValue=""><option value="">{ar ? "أي طبيب متاح" : "Any physician"}</option>{doctors.map(doctor => <option key={doctor.id} value={doctor.id}>{doctor.name} · {doctor.specialization_label || doctor.specialization}</option>)}</select></label><label>{ar ? "التخصص (اختياري)" : "Specialty (optional)"}<select name="specialty" defaultValue=""><option value="">{ar ? "أي تخصص" : "Any specialty"}</option>{specialties.map(specialty => <option key={specialty} value={specialty}>{specialty}</option>)}</select></label><label>{ar ? "التاريخ المفضل" : "Preferred date"}<input type="date" name="preferred_date" min={localDateIso()}/></label><label>{ar ? "الفترة المناسبة" : "Preferred time"}<select name="time_of_day"><option value="any">{ar ? "أي وقت" : "Any time"}</option><option value="morning">{ar ? "الصباح" : "Morning"}</option><option value="afternoon">{ar ? "بعد الظهر" : "Afternoon"}</option><option value="evening">{ar ? "المساء" : "Evening"}</option></select></label><label className="wide-field">{ar ? "ملاحظة للعيادة (اختياري)" : "Note for the clinic (optional)"}<textarea name="notes" maxLength={250} rows={2}/></label>{message && <div className="form-error wide-field" role="alert">{message}</div>}<button className="primary-button wide-field" disabled={saving}>{saving ? <span className="button-spinner"/> : <Clock3 size={16}/>} {ar ? "إرسال طلب الانتظار" : "Send waiting-list request"}</button></form></section>;
}

function ReceptionAccountForm({ lang, onSave }: { lang: "ar" | "en"; onSave: (payload: ApiResult) => Promise<void> }) {
  const ar = lang === "ar";
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");
  const submit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (saving) return;
    const form = event.currentTarget;
    const values = new FormData(form);
    setSaving(true); setMessage("");
    try {
      await onSave({ username: String(values.get("username") || "").trim(), full_name: String(values.get("full_name") || "").trim(), password: String(values.get("password") || ""), email: String(values.get("email") || "").trim(), phone: String(values.get("phone") || "").trim() });
      form.reset();
    } catch (e) { setMessage(e instanceof Error ? e.message : (ar ? "تعذر إنشاء الحساب." : "Could not create the account.")); }
    finally { setSaving(false); }
  };
  return <form className="reception-account-form" onSubmit={submit}><div className="booking-fields"><label>{ar ? "الاسم الكامل" : "Full name"}<input name="full_name" required maxLength={120} autoComplete="name"/></label><label>{ar ? "اسم المستخدم" : "Username"}<input name="username" required minLength={3} maxLength={80} autoComplete="username"/></label><label>{ar ? "كلمة مرور مؤقتة" : "Temporary password"}<input name="password" type="password" required minLength={10} autoComplete="new-password"/><small>{ar ? "استخدم 10 أحرف على الأقل، وسلّمها للموظف بأمان." : "Use at least 10 characters and share it securely."}</small></label><label>{ar ? "البريد الإلكتروني (اختياري)" : "Email (optional)"}<input name="email" type="email" maxLength={120} autoComplete="email"/></label><label>{ar ? "الهاتف (اختياري)" : "Phone (optional)"}<input name="phone" type="tel" maxLength={30} autoComplete="tel"/></label></div>{message && <div className="form-error" role="alert">{message}</div>}<button className="primary-button" disabled={saving}>{saving ? <span className="button-spinner"/> : <UserPlus size={16}/>} {ar ? "إنشاء الحساب" : "Create account"}</button></form>;
}

function ClinicSettingsForm({ settings, lang, onSave }: { settings: ApiResult; lang: "ar" | "en"; onSave: (settings: ApiResult) => Promise<void> }) {
  const ar = lang === "ar";
  const [form, setForm] = useState({ clinic_name: settings.clinic_name || "", clinic_name_ar: settings.clinic_name_ar || "", high_risk_threshold: String(settings.high_risk_threshold ?? "0.55"), consultation_fee: String(settings.consultation_fee ?? "0"), patient_cancellation_hours: String(settings.patient_cancellation_hours ?? "24"), invoice_number_prefix: String(settings.invoice_number_prefix ?? "MO"), currency: settings.currency || "EGP" });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => setForm({ clinic_name: settings.clinic_name || "", clinic_name_ar: settings.clinic_name_ar || "", high_risk_threshold: String(settings.high_risk_threshold ?? "0.55"), consultation_fee: String(settings.consultation_fee ?? "0"), patient_cancellation_hours: String(settings.patient_cancellation_hours ?? "24"), invoice_number_prefix: String(settings.invoice_number_prefix ?? "MO"), currency: settings.currency || "EGP" }), [settings]);
  const submit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (saving) return;
    setSaving(true); setError("");
    try { await onSave(form); }
    catch (e) { setError(e instanceof Error ? e.message : (ar ? "تعذر حفظ الإعدادات." : "Could not save settings.")); }
    finally { setSaving(false); }
  };
  return <form className="clinic-settings-form" onSubmit={submit}><div className="booking-fields"><label>{ar ? "اسم العيادة بالإنجليزية" : "Clinic name (English)"}<input required maxLength={120} value={form.clinic_name} onChange={event => setForm({ ...form, clinic_name: event.target.value })}/></label><label>{ar ? "اسم العيادة بالعربية" : "Clinic name (Arabic)"}<input required maxLength={120} dir="rtl" value={form.clinic_name_ar} onChange={event => setForm({ ...form, clinic_name_ar: event.target.value })}/></label><label>{ar ? "حد تنبيه المخاطر (0.05–0.95)" : "Risk alert threshold (0.05–0.95)"}<input required type="number" min="0.05" max="0.95" step="0.01" value={form.high_risk_threshold} onChange={event => setForm({ ...form, high_risk_threshold: event.target.value })}/></label><label>{ar ? "رسوم الاستشارة" : "Consultation fee"}<input required type="number" min="0" step="0.01" value={form.consultation_fee} onChange={event => setForm({ ...form, consultation_fee: event.target.value })}/></label><label>{ar ? "مهلة الإلغاء الإلكتروني (ساعة)" : "Online cancellation window (hours)"}<input required type="number" min="0" max="720" step="1" value={form.patient_cancellation_hours} onChange={event => setForm({ ...form, patient_cancellation_hours: event.target.value })}/><small>{ar ? "بعد هذه المهلة، يتواصل المريض مع العيادة لإلغاء الموعد." : "After this window, patients should contact the clinic to cancel."}</small></label><label>{ar ? "بادئة أرقام الفواتير" : "Invoice number prefix"}<input required minLength={1} maxLength={12} pattern="[A-Za-z0-9-]+" value={form.invoice_number_prefix} onChange={event => setForm({ ...form, invoice_number_prefix: event.target.value.toUpperCase() })}/></label><label>{ar ? "العملة الافتراضية" : "Default currency"}<select value={form.currency} onChange={event => setForm({ ...form, currency: event.target.value })}><option value="EGP">EGP</option><option value="USD">USD</option><option value="SAR">SAR</option></select></label></div>{error && <div className="form-error" role="alert">{error}</div>}<button className="primary-button" disabled={saving}>{saving ? <span className="button-spinner"/> : <Check size={16}/>} {ar ? "حفظ الإعدادات" : "Save settings"}</button></form>;
}

function SearchField({ value, onChange, lang, label }: { value: string; onChange: (value: string) => void; lang: "ar" | "en"; label?: string }) {
  const searchLabel = label || (lang === "ar" ? "ابحث بالاسم أو الرقم" : "Search name or ID");
  const clearLabel = lang === "ar" ? "مسح البحث" : "Clear search";
  return <div className="search-box"><Search size={16}/><input value={value} onChange={event => onChange(event.target.value)} placeholder={searchLabel} aria-label={searchLabel}/>{value && <button type="button" className="clear-search" aria-label={clearLabel} title={clearLabel} onClick={() => onChange("")}><X size={14}/></button>}</div>;
}

function SectionHeader({ title, count, actionLabel, onAction }: { title: string; count?: number; actionLabel?: string; onAction?: () => void }) {
  const locale = typeof document !== "undefined" && document.documentElement.lang === "en" ? "en-US" : "ar-EG";
  const visibleCount = count === undefined ? undefined : new Intl.NumberFormat(locale).format(count);
  return <div className="section-heading"><div><h2>{title}</h2>{visibleCount !== undefined && <span className="count-chip" aria-live="polite">{visibleCount}</span>}</div>{onAction && actionLabel ? <button className="subtle-link" onClick={onAction}>{actionLabel}<ArrowLeft size={14}/></button> : null}</div>;
}
function Empty({ text }: { text: string }) { return <div className="empty-state"><div className="empty-icon"><CalendarDays size={23}/></div><span>{text}</span></div>; }
function riskSummary(rows: any[]) { const summary = { high: 0, medium: 0, low: 0 }; for (const row of rows) { const r = String(row.key || row.risk_category || row.risk || "low").toLowerCase(); const amount = Number(row.value ?? 1); if (r.includes("high") || r.includes("مرتفع")) summary.high += amount; else if (r.includes("medium") || r.includes("متوسط")) summary.medium += amount; else summary.low += amount; } return summary; }
function whatsappMessage(appointment: any, lang: "ar" | "en", template: string) {
  const date = dateLabel(appointment.appointment_date || appointment.date || "", lang);
  const time = appointment.appointment_time || appointment.time || "";
  if (lang === "ar") {
    if (template === "reminder") return "تذكير من العيادة: موعدكم " + date + " الساعة " + time + ". إذا احتجتم إلى تغيير الموعد، يرجى التواصل معنا.";
    if (template === "urgent") return "نرجو تأكيد موعدكم " + date + " الساعة " + time + " في أقرب وقت، أو التواصل مع العيادة إذا تعذر الحضور. شكرًا لكم.";
    return "مرحبًا، تم تسجيل موعدكم في العيادة يوم " + date + " الساعة " + time + ". يرجى الرد لتأكيد الحضور. شكرًا لكم.";
  }
  if (template === "reminder") return "Clinic reminder: your appointment is " + date + " at " + time + ". Please contact us if you need to change it.";
  if (template === "urgent") return "Please confirm your clinic appointment on " + date + " at " + time + " as soon as possible, or contact us if you cannot attend. Thank you.";
  return "Hello, your clinic appointment is booked for " + date + " at " + time + ". Please reply to confirm your attendance. Thank you.";
}
function whatsappReminderUrl(phone: string, appointment: any, lang: "ar" | "en", template = "confirm", messageOverride?: string) {
  const number = String(phone || "").replace(/\D/g, "");
  if (!number) return "";
  const message = messageOverride ?? whatsappMessage(appointment, lang, template);
  return "https://wa.me/" + number + "?text=" + encodeURIComponent(message);
}
function WhatsAppComposer({ appointment, lang, onClose }: { appointment: any; lang: "ar" | "en"; onClose: () => void }) {
  const ar = lang === "ar";
  useDialogEscape(onClose);
  const [messageLang, setMessageLang] = useState<"ar" | "en">(lang);
  const [template, setTemplate] = useState("confirm");
  const [message, setMessage] = useState(() => whatsappMessage(appointment, lang, "confirm"));
  const [copied, setCopied] = useState(false);
  const [contactAuthorized, setContactAuthorized] = useState(false);
  useEffect(() => { setMessage(whatsappMessage(appointment, messageLang, template)); setCopied(false); setContactAuthorized(false); }, [appointment, messageLang, template]);
  const link = whatsappReminderUrl(appointment.patient_phone, appointment, messageLang, template, message);
  const date = dateLabel(appointment.appointment_date || appointment.date || "", lang);
  const time = appointment.appointment_time || appointment.time || "";
  const copyText = async () => { try { await navigator.clipboard.writeText(message); setCopied(true); } catch { setCopied(false); } };
  return <div className="dialog-backdrop whatsapp-backdrop" onMouseDown={e => { if (e.target === e.currentTarget) onClose(); }}><section className="booking-dialog whatsapp-composer" role="dialog" aria-modal="true" aria-labelledby="whatsapp-title"><header><div><div className="eyebrow">{ar ? "مركز رسائل العيادة" : "CLINIC MESSAGE CENTER"}</div><h2 id="whatsapp-title"><MessageCircle size={22}/>{ar ? "تأكيد الموعد عبر واتساب" : "Appointment message"}</h2><p>{ar ? "راجع النص وعدّله قبل فتح واتساب. لن تُرسل الرسالة تلقائيًا." : "Review and edit the message before opening WhatsApp. Nothing is sent automatically."}</p></div><button className="icon-button" onClick={onClose} aria-label={ar ? "إغلاق" : "Close"}><X size={18}/></button></header><div className="whatsapp-recipient"><div className="table-avatar"><Users size={18}/></div><div><strong>{appointment.patient_name || appointment.patient_full_name || "Patient"}</strong><span dir="ltr">{appointment.patient_phone || "—"}</span></div><div className="whatsapp-visit"><b>{date}</b><span dir="ltr">{time}</span></div></div><div className="booking-fields whatsapp-fields"><label>{ar ? "قالب الرسالة" : "Message template"}<select value={template} onChange={e => setTemplate(e.target.value)}><option value="confirm">{ar ? "تأكيد الموعد" : "Appointment confirmation"}</option><option value="reminder">{ar ? "تذكير بالموعد" : "Appointment reminder"}</option><option value="urgent">{ar ? "تأكيد مطلوب سريعًا" : "Prompt confirmation"}</option></select></label><label>{ar ? "لغة الرسالة" : "Message language"}<select value={messageLang} onChange={e => setMessageLang(e.target.value as "ar" | "en")}><option value="ar">العربية</option><option value="en">English</option></select></label></div><label className="whatsapp-message-label">{ar ? "نص الرسالة — قابل للتعديل" : "Message text — editable"}<textarea dir={messageLang === "ar" ? "rtl" : "ltr"} value={message} onChange={e => setMessage(e.target.value)} maxLength={1500} rows={6}/><small>{message.length}/1500 · {ar ? "لا نضيف بيانات طبية إلى الرسالة." : "No medical details are added to this message."}</small></label><label className="external-contact-confirm"><input type="checkbox" checked={contactAuthorized} onChange={event => setContactAuthorized(event.target.checked)}/><span>{ar ? "راجعت جهة الاتصال والنص، ولدي صلاحية فتح تطبيق مراسلة خارجي لهذا الغرض." : "I reviewed the contact and message and am authorized to open an external messaging app."}</span></label><footer><button type="button" className="secondary-button" onClick={() => void copyText()}><Copy size={16}/>{copied ? (ar ? "تم النسخ" : "Copied") : (ar ? "نسخ الرسالة" : "Copy message")}</button><button type="button" className="secondary-button" onClick={onClose}>{ar ? "إغلاق" : "Close"}</button><a className={"primary-button " + (!link || !message.trim() || !contactAuthorized ? "disabled-link" : "")} aria-disabled={!link || !message.trim() || !contactAuthorized} href={link && message.trim() && contactAuthorized ? link : undefined} target="_blank" rel="noreferrer" onClick={e => { if (!link || !message.trim() || !contactAuthorized) e.preventDefault(); }}><Send size={16}/>{ar ? "فتح واتساب للمراجعة والإرسال" : "Open WhatsApp to review and send"}</a></footer></section></div>;
}
function RescheduleDialog({ appointment, lang, onClose, onSaved }: any) {
  const ar = lang === "ar";
  const [appointmentDate, setAppointmentDate] = useState(String(appointment.appointment_date || ""));
  const [appointmentTime, setAppointmentTime] = useState(String(appointment.appointment_time || ""));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  useDialogEscape(onClose, !busy);
  const submit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (busy) return;
    setBusy(true); setError("");
    try {
      await api(`/api/appointments/${appointment.id}/reschedule`, { method: "POST", body: JSON.stringify({ appointment_date: appointmentDate, appointment_time: appointmentTime }) });
      await onSaved?.();
      onClose();
    } catch (e) { setError(e instanceof Error ? e.message : (ar ? "تعذرت إعادة جدولة الموعد." : "Could not reschedule this appointment.")); }
    finally { setBusy(false); }
  };
  return <div className="dialog-backdrop" onMouseDown={event => { if (event.target === event.currentTarget && !busy) onClose(); }}><section className="booking-dialog" role="dialog" aria-modal="true" aria-labelledby="reschedule-title"><header><div><div className="eyebrow">{ar ? "تحديث الموعد" : "UPDATE APPOINTMENT"}</div><h2 id="reschedule-title">{ar ? "إعادة جدولة الموعد" : "Reschedule appointment"}</h2><p>{appointment.patient_name} · {appointment.doctor_name}</p></div><button type="button" className="icon-button" onClick={onClose} disabled={busy} aria-label={ar ? "إغلاق" : "Close"}><X size={18}/></button></header><form onSubmit={submit}><div className="booking-fields"><label>{ar ? "التاريخ الجديد" : "New date"}<input type="date" min={localDateIso()} required value={appointmentDate} onChange={event => setAppointmentDate(event.target.value)}/></label><label>{ar ? "الوقت الجديد" : "New time"}<input type="time" required value={appointmentTime} onChange={event => setAppointmentTime(event.target.value)}/></label></div>{error && <div className="form-error" role="alert">{error}</div>}<p className="booking-footnote">{ar ? "سيبقى رقم الموعد نفسه. سيتحقق النظام من دوام الطبيب والتعارضات، ويسجل التغيير." : "The appointment reference stays the same. Availability and conflicts are checked, and the change is recorded."}</p><footer><button type="button" className="secondary-button" disabled={busy} onClick={onClose}>{ar ? "إلغاء" : "Cancel"}</button><button className="primary-button" disabled={busy}>{busy ? <span className="button-spinner"/> : <Check size={16}/>} {ar ? "حفظ الموعد الجديد" : "Save new time"}</button></footer></form></section></div>;
}

function RescheduleRequestDialog({ appointment, lang, onClose, onSaved }: any) {
  const ar = lang === "ar";
  const [preferredDate, setPreferredDate] = useState("");
  const [timeWindow, setTimeWindow] = useState("any");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const submit = async (event: React.FormEvent) => {
    event.preventDefault(); setBusy(true); setError("");
    try { await api(`/api/appointments/${appointment.id}/reschedule-request`, { method: "POST", body: JSON.stringify({ preferred_date: preferredDate || null, preferred_time_of_day: timeWindow }) }); onSaved?.(); onClose(); }
    catch (e) { setError(e instanceof Error ? e.message : (ar ? "تعذر إرسال الطلب." : "Could not send the request.")); }
    finally { setBusy(false); }
  };
  return <div className="dialog-backdrop" onMouseDown={event => { if (event.target === event.currentTarget && !busy) onClose(); }}><section className="booking-dialog" role="dialog" aria-modal="true" aria-labelledby="reschedule-request-title"><header><div><div className="eyebrow">{ar ? "طلب للعيادة" : "REQUEST TO CLINIC"}</div><h2 id="reschedule-request-title">{ar ? "طلب تغيير الموعد" : "Request a new time"}</h2><p>{appointment.doctor_name} · {dateLabel(appointment.appointment_date, lang)} · {appointment.appointment_time}</p></div><button type="button" className="icon-button" onClick={onClose} disabled={busy} aria-label={ar ? "إغلاق" : "Close"}><X size={18}/></button></header><form onSubmit={submit}><div className="booking-fields"><label>{ar ? "التاريخ المفضل (اختياري)" : "Preferred date (optional)"}<input type="date" min={localDateIso()} value={preferredDate} onChange={event => setPreferredDate(event.target.value)}/></label><label>{ar ? "الفترة المفضلة" : "Preferred time"}<select value={timeWindow} onChange={event => setTimeWindow(event.target.value)}><option value="any">{ar ? "أي وقت" : "Any time"}</option><option value="morning">{ar ? "صباحًا" : "Morning"}</option><option value="afternoon">{ar ? "بعد الظهر" : "Afternoon"}</option></select></label></div>{error && <div className="form-error" role="alert">{error}</div>}<p className="booking-footnote">{ar ? "سيبقى الموعد الحالي كما هو حتى تتواصل العيادة معك." : "Your current appointment stays as scheduled until the clinic contacts you."}</p><footer><button type="button" className="secondary-button" disabled={busy} onClick={onClose}>{ar ? "إلغاء" : "Cancel"}</button><button className="primary-button" disabled={busy}>{busy ? <span className="button-spinner"/> : <Check size={16}/>} {ar ? "إرسال الطلب" : "Send request"}</button></footer></form></section></div>;
}

function AppointmentTable({ appointments, lang, text, showRisk = false, onCancel, showWhatsApp = false, showCalendarInvite = false, showDetails = false, showReschedule = false, showRescheduleRequest = false, onRefresh, onCheckIn }: any) {
  const [whatsappTarget, setWhatsappTarget] = useState<any>(null);
  const [selectedDetails, setSelectedDetails] = useState<any>(null);
  const [rescheduleTarget, setRescheduleTarget] = useState<any>(null);
  const [rescheduleRequestTarget, setRescheduleRequestTarget] = useState<any>(null);
  const [appointmentHistory, setAppointmentHistory] = useState<any[]>([]);
  const [detailsLoading, setDetailsLoading] = useState(false);
  const [detailsError, setDetailsError] = useState("");
  const [cancellingId, setCancellingId] = useState<number | null>(null);
  const [checkingInId, setCheckingInId] = useState<number | null>(null);
  const openDetails = async (appointment: any) => {
    setSelectedDetails(appointment); setAppointmentHistory([]); setDetailsError(""); setDetailsLoading(true);
    try { const result = await api(`/api/appointments/${appointment.id}/history`); setAppointmentHistory(result.history || []); }
    catch (error) { setDetailsError(error instanceof Error ? error.message : (lang === "ar" ? "تعذر تحميل سجل الموعد." : "Could not load appointment history.")); }
    finally { setDetailsLoading(false); }
  };
  useDialogEscape(() => setSelectedDetails(null), Boolean(selectedDetails) && !detailsLoading);
  const handleCancel = async (appointment: any) => {
    setCancellingId(appointment.id);
    try { await onCancel(appointment); } finally { setCancellingId(null); }
  };
  const handleCheckIn = async (appointment: any) => {
    setCheckingInId(appointment.id);
    try { await onCheckIn(appointment); } finally { setCheckingInId(null); }
  };
  if (!appointments?.length) return <Empty text={text.noAppointments}/>;
  return <><div className="table-scroll" tabIndex={0}><table><caption className="sr-only">{text.appointmentList}</caption><thead><tr><th scope="col">{text.appointment}</th><th scope="col">{text.physician}</th><th scope="col">{text.date}</th><th scope="col">{text.status}</th>{showRisk && <th scope="col">{text.riskLevel}</th>}{(onCancel || showWhatsApp || showCalendarInvite || showDetails || showReschedule || showRescheduleRequest || onCheckIn) && <th scope="col">{text.actions}</th>}</tr></thead><tbody>{appointments.map((a: any, i: number) => {
    const patient = a.patient_name || a.patient_full_name || a.patient || (a.patient_first_name ? `${a.patient_first_name} ${a.patient_last_name || ""}` : `#${a.patient_id || "—"}`);
    const physician = a.doctor_name || a.doctor_full_name || a.doctor || "—";
    const status = String(a.status || "scheduled").toLowerCase();
    const appointmentDate = String(a.appointment_date || a.date || "");
    const canManage = appointmentDate >= localDateIso() && ["scheduled", "confirmed"].includes(status);
    const canCheckIn = appointmentDate === localDateIso() && ["scheduled", "confirmed"].includes(status);
    const risk = String(a.risk_category || a.risk || "low").toLowerCase();
    return <tr key={a.id || i}><td><div className="person-cell"><div className="table-avatar"><Users size={15}/></div><div><strong dir="auto">{patient}</strong><small>{a.appointment_time || a.time || ""}</small>{showRisk && a.factors?.length > 0 && <small className="risk-context">{a.factors.slice(0, 2).join(" · ")}</small>}</div></div></td><td><span className="doctor-cell"><span className="doctor-dot"/>{physician}</span></td><td><div>{dateLabel(appointmentDate, lang)}</div></td><td><span className={"status-pill " + statusClass(status)}><i/>{statusText(status, lang)}</span></td>{showRisk && <td><span className={"risk-label " + riskClass(risk)}><i/>{riskText(risk, lang)}{a.prob_pct != null && <small>{a.prob_pct}</small>}{a.prob_pct == null && a.predicted_noshow_prob != null && <small>{Math.round(a.predicted_noshow_prob * 100)}%</small>}</span></td>}{(onCancel || showWhatsApp || showCalendarInvite || showDetails || showReschedule || showRescheduleRequest || onCheckIn) && <td className="appointment-actions">{onCheckIn && canCheckIn && !a.checked_in_at && <button type="button" className="secondary-button" disabled={checkingInId === a.id} aria-busy={checkingInId === a.id} onClick={() => void handleCheckIn(a)}>{checkingInId === a.id ? (lang === "ar" ? "جارٍ تسجيل الوصول…" : "Checking in…") : (lang === "ar" ? "تسجيل الوصول" : "Check in")}</button>}{showDetails && <button type="button" className="secondary-button" onClick={() => void openDetails(a)}>{lang === "ar" ? "التفاصيل" : "Details"}</button>}{showReschedule && canManage && <button type="button" className="secondary-button" onClick={() => setRescheduleTarget(a)}>{lang === "ar" ? "إعادة الجدولة" : "Reschedule"}</button>}{showRescheduleRequest && canManage && <button type="button" className="secondary-button" onClick={() => setRescheduleRequestTarget(a)}>{lang === "ar" ? "طلب تغيير الموعد" : "Request a new time"}</button>}{showCalendarInvite && canManage && <a className="secondary-button calendar-invite" href={`/api/appointments/${a.id}/invite.ics`} download aria-label={lang === "ar" ? `إضافة موعد ${patient} إلى التقويم` : `Add appointment for ${patient} to calendar`}><CalendarDays size={14}/>{lang === "ar" ? "التقويم" : "Calendar"}</a>}{showWhatsApp && canManage && a.patient_phone && <button className="whatsapp-open" onClick={() => setWhatsappTarget({ ...a, patient_name: patient })}><MessageCircle size={16}/>{lang === "ar" ? "رسالة واتساب" : "WhatsApp message"}</button>}{onCancel && canManage && <button type="button" className="cancel-visit" disabled={cancellingId === a.id} aria-busy={cancellingId === a.id} onClick={() => void handleCancel(a)}>{cancellingId === a.id ? (lang === "ar" ? "جارٍ الإلغاء…" : "Cancelling…") : (lang === "ar" ? "إلغاء" : "Cancel")}</button>}</td>}</tr>;
  })}</tbody></table></div>{whatsappTarget && <WhatsAppComposer appointment={whatsappTarget} lang={lang} onClose={() => setWhatsappTarget(null)}/>} {rescheduleTarget && <RescheduleDialog appointment={rescheduleTarget} lang={lang} onClose={() => setRescheduleTarget(null)} onSaved={onRefresh}/>} {rescheduleRequestTarget && <RescheduleRequestDialog appointment={rescheduleRequestTarget} lang={lang} onClose={() => setRescheduleRequestTarget(null)} onSaved={onRefresh}/>} {selectedDetails && <div className="dialog-backdrop" onMouseDown={event => { if (event.target === event.currentTarget) setSelectedDetails(null); }}><section className="booking-dialog" role="dialog" aria-modal="true" aria-labelledby="appointment-details-title"><header><div><div className="eyebrow">{lang === "ar" ? "تفاصيل الموعد" : "APPOINTMENT DETAILS"}</div><h2 id="appointment-details-title">{selectedDetails.patient_name || selectedDetails.patient_full_name || selectedDetails.patient || ""}</h2><p>{selectedDetails.doctor_name || selectedDetails.doctor || ""} · {dateLabel(selectedDetails.appointment_date || selectedDetails.date || "", lang)} · {selectedDetails.appointment_time || selectedDetails.time || ""}</p></div><button type="button" className="icon-button" onClick={() => setSelectedDetails(null)} aria-label={lang === "ar" ? "إغلاق" : "Close"}><X size={18}/></button></header><div className="profile-history"><h3>{lang === "ar" ? "الحالة الحالية" : "Current status"}: {statusText(String(selectedDetails.status || "scheduled"), lang)}</h3><h3>{lang === "ar" ? "سجل الحالة" : "Status history"}</h3>{detailsLoading ? <p role="status">{lang === "ar" ? "جارٍ تحميل السجل…" : "Loading history…"}</p> : detailsError ? <div className="form-error" role="alert">{detailsError}</div> : appointmentHistory.length ? appointmentHistory.map(item => <div className="invoice-line" key={item.id}><span>{item.old_status_label} → {item.new_status_label}</span><bdi dir="ltr">{item.changed_at}</bdi></div>) : <p>{lang === "ar" ? "لا توجد تغييرات مسجلة." : "No status changes recorded."}</p>}</div></section></div>}</>;
}
function ModelSubgroups({ rows, lang }: { rows: Record<string, Record<string, any>>; lang: "ar" | "en" }) {
  const segments = Object.entries(rows || {}).flatMap(([dimension, groups]) =>
    Object.entries(groups || {}).map(([name, values]) => ({ dimension, name, ...values }))
  );
  if (!segments.length) return null;
  return <details className="ai-subgroups"><summary>{lang === "ar" ? "مراجعة الأخطاء حسب العمر والجنس" : "Review errors by age and gender"}</summary><div className="table-scroll" tabIndex={0}><table><thead><tr><th scope="col">{lang === "ar" ? "الفئة" : "Segment"}</th><th scope="col">n</th><th scope="col">{lang === "ar" ? "معدل الغياب الفعلي" : "Observed no-show"}</th><th scope="col">Recall</th><th scope="col">{lang === "ar" ? "إنذارات كاذبة" : "False-positive rate"}</th></tr></thead><tbody>{segments.map((row: any) => <tr key={row.dimension + "-" + row.name}><td>{(row.dimension === "gender" ? (lang === "ar" ? "الجنس" : "Gender") : (lang === "ar" ? "العمر" : "Age")) + " · " + row.name}</td><td>{numberLabel(row.n, lang)}{Number(row.n) < 30 && <small className="sample-size-warning">{lang === "ar" ? "عدد قليل؛ تُفسر النتيجة بحذر" : "Small sample; interpret cautiously"}</small>}</td><td>{(Number(row.no_show_rate) * 100).toFixed(1)}%</td><td>{(Number(row.recall) * 100).toFixed(1)}%</td><td>{(Number(row.false_positive_rate) * 100).toFixed(1)}%</td></tr>)}</tbody></table></div><small>{lang === "ar" ? "مقارنة استكشافية على مجموعة الاختبار العامة، وليست اعتمادًا للإنصاف أو الأداء محليًا." : "Exploratory comparison on the public test set; not a certification of fairness or local performance."}</small></details>;
}

function statusClass(status: string) { if (status.includes("arriv")) return "confirmed"; if (status.includes("confirm")) return "confirmed"; if (status.includes("complet")) return "completed"; if (status.includes("cancel")) return "cancelled"; if (status.includes("no-show")) return "high"; return "scheduled"; }
function statusText(status: string, lang: "ar" | "en") { const key = status.includes("arriv") ? "arrived" : status.includes("confirm") ? "confirmed" : status.includes("complet") ? "completed" : status.includes("cancel") ? "cancelled" : status.includes("no-show") ? "noshow" : "scheduled"; return tKey(key, lang); }
function riskClass(risk: string) { return risk.includes("high") || risk.includes("مرتفع") ? "high" : risk.includes("medium") || risk.includes("متوسط") ? "medium" : "low"; }
function riskText(risk: string, lang: "ar" | "en") { return tKey(riskClass(risk), lang); }

function BookingDialog({ lang, text, patients, doctors, booking, setBooking, onClose, onSubmit, onRecommend, suggestions, onSelectSlot, busy, error, patientMode, allowNewPatient }: any) {
  const ar = lang === "ar";
  useDialogEscape(onClose, !busy);
  const patient = patients.find((p: any) => String(p.id) === String(booking.patient_id));
  const selectedDoctor = doctors.find((doctor: any) => String(doctor.id) === String(booking.doctor_id));
  const clinicTimeZone = Intl.DateTimeFormat().resolvedOptions().timeZone;
  const flags = patient ? [patient.hypertension && (ar ? "ضغط الدم" : "Hypertension"), patient.diabetes && (ar ? "السكري" : "Diabetes"), patient.disability && (ar ? "احتياج دعم" : "Support needs"), patient.scholarship && (ar ? "دعم اجتماعي" : "Social support")].filter(Boolean) : [];
  const update = (key: string, value: any) => setBooking({ ...booking, [key]: value });
  return <div className="dialog-backdrop" role="presentation" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}><section className="booking-dialog" role="dialog" aria-modal="true" aria-labelledby="booking-title"><header><div><div className="eyebrow">{ar ? "إدارة المواعيد" : "Appointment management"}</div><h2 id="booking-title">{ar ? "حجز موعد جديد" : "Book an appointment"}</h2><p>{ar ? "سجّل المريض والموعد في خطوة واحدة." : "Register a patient and visit in one flow."}</p></div><button className="icon-button" onClick={onClose} aria-label={ar ? "إغلاق" : "Close"}><X size={18}/></button></header><form onSubmit={onSubmit}>
    {!patientMode && allowNewPatient && <div className="booking-mode"><button type="button" className={!booking.new_patient ? "selected" : ""} onClick={() => update("new_patient", false)}>{ar ? "مريض مسجل" : "Existing patient"}</button><button type="button" className={booking.new_patient ? "selected" : ""} onClick={() => update("new_patient", true)}><UserPlus size={15}/>{ar ? "تسجيل مريض جديد" : "Register new patient"}</button></div>}
    <div className="booking-fields">
      {!patientMode && !booking.new_patient && <label className="wide-field">{ar ? "المريض" : "Patient"}<select required value={booking.patient_id} onChange={(e) => update("patient_id", e.target.value)}><option value="">{ar ? "ابحث واختر المريض" : "Choose a patient"}</option>{patients.map((p: any) => <option key={p.id} value={p.id}>{p.full_name || `${p.first_name || ""} ${p.last_name || ""}`}{p.conditions_label && p.conditions_label !== "لا يوجد" ? ` · ${p.conditions_label}` : ""}</option>)}</select></label>}
      {!patientMode && booking.new_patient && <><label>{ar ? "الاسم الأول" : "First name"}<input required value={booking.first_name} onChange={e => update("first_name", e.target.value)} maxLength={80}/></label><label>{ar ? "اسم العائلة" : "Last name"}<input required value={booking.last_name} onChange={e => update("last_name", e.target.value)} maxLength={80}/></label><label>{ar ? "الهاتف" : "Phone"}<input required type="tel" value={booking.phone} onChange={e => update("phone", e.target.value)} maxLength={30}/></label><label>{ar ? "العمر" : "Age"}<input required type="number" min="0" max="120" value={booking.age} onChange={e => update("age", e.target.value)}/></label><div className="wide-field patient-flags"><strong><HeartPulse size={16}/>{ar ? "معلومات تساعد الفريق على الاستعداد" : "Help the care team prepare"}</strong><label><input type="checkbox" checked={booking.hypertension} onChange={e => update("hypertension", e.target.checked)}/>{ar ? "ضغط الدم" : "Hypertension"}</label><label><input type="checkbox" checked={booking.diabetes} onChange={e => update("diabetes", e.target.checked)}/>{ar ? "السكري" : "Diabetes"}</label><label><input type="checkbox" checked={booking.disability} onChange={e => update("disability", e.target.checked)}/>{ar ? "يحتاج دعمًا إضافيًا" : "Accessibility support"}</label><label><input type="checkbox" checked={booking.scholarship} onChange={e => update("scholarship", e.target.checked)}/>{ar ? "دعم اجتماعي" : "Social support"}</label><small>{ar ? "تظهر هذه المعلومات للفريق المخول فقط، ولا تُرسل برسائل التذكير." : "Visible to authorized staff only; excluded from reminders."}</small></div></>}
      <label>{ar ? "الطبيب" : "Physician"}<select required value={booking.doctor_id} onChange={(e) => update("doctor_id", e.target.value)}><option value="">{ar ? "اختر الطبيب" : "Select a physician"}</option>{doctors.map((d: any) => <option key={d.id} value={d.id}>{d.name} · {d.specialization_label || d.specialization}</option>)}</select>{selectedDoctor && <small className="doctor-availability-hint">{selectedDoctor.days_label || selectedDoctor.working_days || ""} · {selectedDoctor.start_time || "09:00"}–{selectedDoctor.end_time || "17:00"}</small>}</label><label>{text.date}<input type="date" required min={localDateIso()} value={booking.appointment_date} onChange={(e) => update("appointment_date", e.target.value)}/></label><label>{text.time}<input type="time" required value={booking.appointment_time} onChange={(e) => update("appointment_time", e.target.value)}/></label><small className="booking-timezone-hint">{ar ? "التوقيت المحلي:" : "Local time:"} {clinicTimeZone}</small><label className="wide-field">{ar ? "سبب الزيارة (اختياري)" : "Visit reason (optional)"}<input value={booking.reason_for_visit} onChange={(e) => update("reason_for_visit", e.target.value)} maxLength={180}/></label>
    </div>
    {flags.length > 0 && <div className="patient-alert" role="status"><AlertTriangle size={18}/><div><strong>{ar ? "تنبيه للفريق قبل الزيارة" : "Care team preparation note"}</strong><span>{ar ? "يرجى مراجعة ملف المريض وتجهيز الدعم المناسب." : "Review the patient profile and prepare appropriate support."}</span><div>{flags.map((f: string) => <b key={f}>{f}</b>)}</div></div></div>}
    <button type="button" className="secondary-button" onClick={onRecommend} disabled={busy}>{ar ? "اقترح أفضل المواعيد المتاحة" : "Find the best available slots"}</button>{suggestions?.length > 0 && <div className="slot-suggestions"><strong>{ar ? "مواعيد مقترحة حسب التوفر والتفضيل ومخاطر الغياب" : "Ranked by availability, preference, and attendance risk"}</strong><div>{suggestions.slice(0, 5).map((slot: any, i: number) => <button type="button" key={`${slot.date}-${slot.start_time}-${i}`} onClick={() => onSelectSlot({ ...slot, time: slot.start_time })}>{dateLabel(slot.date, lang)} · {slot.start_time}<small>{slot.breakdown || slot.score_explanation || (slot.noshow_pct ? `${ar ? "مؤشر الغياب" : "No-show indicator"}: ${slot.noshow_pct}` : (ar ? "أفضل تطابق مع الجدول" : "Best schedule fit"))}</small>{slot.noshow_pct && <small>{ar ? "مؤشر الغياب" : "No-show indicator"}: {slot.noshow_pct}</small>}</button>)}</div></div>}{error && <div className="form-error" role="alert">{error}</div>}<div className="booking-footnote"><ShieldCheck size={15}/>{ar ? "يُراجع النظام التعارض وساعات الطبيب قبل الحفظ. لا يتم إرسال أي رسالة تلقائيًا." : "Availability is checked before saving. No message is sent automatically."}</div><footer><button type="button" className="secondary-button" onClick={onClose}>{ar ? "إلغاء" : "Cancel"}</button><button className="primary-button" disabled={busy}>{busy ? <span className="button-spinner"/> : <Check size={16}/>} {ar ? "حفظ الموعد" : "Save appointment"}</button></footer></form></section></div>;
}
