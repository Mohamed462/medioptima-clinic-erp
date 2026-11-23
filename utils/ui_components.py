"""
Shared Enterprise UI Primitives, Semantic SEO/OpenGraph/JSON-LD Injection,
Bespoke SVG Icons, Responsive Semantic Tables, and Printable/Calendar Pass Builders.
"""

from __future__ import annotations

import html
import json
from datetime import UTC, datetime, timedelta
from typing import Any

try:
    import streamlit as st
    import streamlit.components.v1 as components
except ImportError:  # Pure helpers are also used by the ASGI application.
    st = None
    components = None

from utils.i18n import get_lang, tr

_SVG_PATHS: dict[str, str] = {
    "dashboard": '<path d="M3 3v18h18"/><path d="M7 14l4-4 4 3 5-6"/>',
    "patients": '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
    "doctors": '<path d="M4.8 2.3A.3.3 0 1 0 5 2H4a2 2 0 0 0-2 2v5a6 6 0 0 0 6 6v0a6 6 0 0 0 6-6V4a2 2 0 0 0-2-2h-1a.2.2 0 1 0 .3.3"/><path d="M8 15v1a6 6 0 0 0 6 6v0a6 6 0 0 0 6-6v-4"/><circle cx="20" cy="10" r="2"/>',
    "appointments": '<rect x="3" y="4" width="18" height="18" rx="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/><path d="m9 16 2 2 4-4"/>',
    "prediction": '<path d="M12 2a4 4 0 0 1 4 4v2a4 4 0 0 1-8 0V6a4 4 0 0 1 4-4Z"/><path d="M16 14a4 4 0 0 1 4 4v2H4v-2a4 4 0 0 1 4-4h8Z"/><path d="M12 10v4"/>',
    "waiting": '<circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/>',
    "optimizer": '<circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="6"/><circle cx="12" cy="12" r="2"/>',
    "governance": '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/>',
    "portal": '<path d="M19 21V5a2 2 0 0 0-2-2H7a2 2 0 0 0-2 2v16"/><path d="M2 21h20"/><path d="M9 12h6"/><path d="M12 9v6"/>',
    "pulse": '<path d="M22 12h-4l-3 9L9 3l-3 9H2"/>',
}


def svg_icon(name: str, size: int = 20, stroke: str = "currentColor") -> str:
    """Returns a crisp inline SVG icon without raw OS emoji rendering drift."""
    paths = _SVG_PATHS.get(name, _SVG_PATHS["pulse"])
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
        f'stroke="{stroke}" stroke-width="2.1" stroke-linecap="round" '
        f'stroke-linejoin="round" aria-hidden="true">{paths}</svg>'
    )


def inject_seo_and_dom(
    lang: str,
    route_key: str,
    settings: dict[str, str],
    page_title: str,
    page_desc: str,
) -> None:
    """
    Injects live SEO metadata (meta description, keywords, OpenGraph, Twitter Card,
    canonical, PWA manifest, SVG favicon, JSON-LD MedicalClinic schema), sets html[lang/dir],
    and patches unlabeled Streamlit inputs for clean WCAG/Lighthouse accessibility.
    """
    try:
        from streamlit.runtime.scriptrunner import get_script_run_ctx

        if get_script_run_ctx() is None:
            return
    except ImportError:
        return

    clinic_name = (
        settings.get("clinic_name_ar") if lang == "ar" else settings.get("clinic_name")
    ) or "MediOptima AI"
    keywords = settings.get("seo_keywords", "MediOptima AI, medical scheduling")
    phone = settings.get("clinic_phone", "+1-555-0100")
    address = settings.get("clinic_address", "1200 Medical Innovation Blvd")
    fee = settings.get("consultation_fee", "85")
    currency = settings.get("currency", "USD")

    schema_obj = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "MedicalClinic",
                "name": clinic_name,
                "description": page_desc,
                "telephone": phone,
                "address": {
                    "@type": "PostalAddress",
                    "streetAddress": address,
                },
                "priceRange": f"{currency} {fee}",
                "availableLanguage": ["ar", "en"],
            },
            {
                "@type": "SoftwareApplication",
                "name": "MediOptima AI",
                "applicationCategory": "HealthApplication",
                "operatingSystem": "Web",
                "inLanguage": lang,
                "description": page_desc,
            },
        ],
    }

    payload = {
        "lang": lang,
        "dir": "rtl" if lang == "ar" else "ltr",
        "route": route_key,
        "title": page_title,
        "description": page_desc,
        "keywords": keywords,
        "locale": "ar_AR" if lang == "ar" else "en_US",
        "jsonld": json.dumps(schema_obj, ensure_ascii=False),
    }
    payload_json = json.dumps(payload, ensure_ascii=False)

    components.html(
        f"""
        <script>
        (function() {{
            try {{
                var cfg = {payload_json};
                var doc = window.parent.document;
                if (!doc) return;
                var htmlEl = doc.documentElement;
                htmlEl.setAttribute('lang', cfg.lang);
                htmlEl.setAttribute('dir', cfg.dir);
                doc.title = cfg.title;

                function upsertMeta(attrName, attrVal, content) {{
                    var sel = 'meta[' + attrName + '="' + attrVal + '"]';
                    var el = doc.head.querySelector(sel);
                    if (!el) {{
                        el = doc.createElement('meta');
                        el.setAttribute(attrName, attrVal);
                        doc.head.appendChild(el);
                    }}
                    el.setAttribute('content', content);
                }}

                function upsertLink(rel, href, extra) {{
                    var el = doc.head.querySelector('link[rel="' + rel + '"]');
                    if (!el) {{
                        el = doc.createElement('link');
                        el.setAttribute('rel', rel);
                        doc.head.appendChild(el);
                    }}
                    el.setAttribute('href', href);
                    if (extra) {{
                        Object.keys(extra).forEach(function(k) {{ el.setAttribute(k, extra[k]); }});
                    }}
                }}

                var baseOrigin = window.parent.location.origin;
                var canonicalUrl = baseOrigin + '/?lang=' + cfg.lang;
                var ogImgUrl = baseOrigin + '/app/static/og-banner.jpg';

                upsertMeta('name', 'description', cfg.description);
                upsertMeta('name', 'keywords', cfg.keywords);
                upsertMeta('name', 'robots', 'index, follow');
                upsertMeta('name', 'theme-color', '#0284c7');

                upsertMeta('property', 'og:type', 'website');
                upsertMeta('property', 'og:title', cfg.title);
                upsertMeta('property', 'og:description', cfg.description);
                upsertMeta('property', 'og:image', ogImgUrl);
                upsertMeta('property', 'og:url', canonicalUrl);
                upsertMeta('property', 'og:locale', cfg.locale);

                upsertMeta('name', 'twitter:card', 'summary_large_image');
                upsertMeta('name', 'twitter:title', cfg.title);
                upsertMeta('name', 'twitter:description', cfg.description);
                upsertMeta('name', 'twitter:image', ogImgUrl);

                upsertLink('canonical', canonicalUrl);
                upsertLink('manifest', '/app/static/manifest.json');
                upsertLink('icon', '/app/static/favicon.svg', {{ type: 'image/svg+xml' }});

                var ld = doc.getElementById('medioptima-jsonld');
                if (!ld) {{
                    ld = doc.createElement('script');
                    ld.id = 'medioptima-jsonld';
                    ld.type = 'application/ld+json';
                    doc.head.appendChild(ld);
                }}
                ld.textContent = cfg.jsonld;

                // Patch accessibility labels on hidden/collapsed Streamlit inputs
                var patchA11y = function() {{
                    doc.querySelectorAll('input:not([aria-label])').forEach(function(inp, idx) {{
                        var ph = inp.getAttribute('placeholder');
                        inp.setAttribute('aria-label', ph || ('field_' + idx));
                    }});
                    doc.querySelectorAll('input[type="password"]').forEach(function(inp) {{
                        if (!inp.getAttribute('autocomplete')) {{
                            inp.setAttribute('autocomplete', 'current-password');
                        }}
                    }});
                }};
                patchA11y();
                setTimeout(patchA11y, 350);
            }} catch (e) {{}}
        }})();
        </script>
        """,
        height=0,
    )


def render_page_header(
    title: str,
    subtitle: str,
    icon_key: str,
    eyebrow: str | None = None,
    badge_text: str | None = None,
    lang: str | None = None,
) -> None:
    """Renders a unified semantic <h1> page header without Streamlit anchor-link clutter."""
    active_lang = lang or get_lang()
    icon_html = svg_icon(icon_key, size=22, stroke="#ffffff")
    eyebrow_html = (
        f'<span class="page-hero-eyebrow">{html.escape(eyebrow)}</span>'
        if eyebrow
        else ""
    )
    badge_html = (
        f'<span class="page-hero-badge">{html.escape(badge_text)}</span>'
        if badge_text
        else ""
    )
    dir_attr = "rtl" if active_lang == "ar" else "ltr"
    st.markdown(
        f"""
        <header class="page-hero-header" dir="{dir_attr}">
            <div class="page-hero-main">
                <div class="page-hero-icon">{icon_html}</div>
                <div class="page-hero-copy">
                    <div class="page-hero-meta">
                        {eyebrow_html}
                        {badge_html}
                    </div>
                    <h1 class="page-hero-title">{html.escape(title)}</h1>
                    <p class="page-hero-sub">{html.escape(subtitle)}</p>
                </div>
            </div>
        </header>
        """,
        unsafe_allow_html=True,
    )


def render_semantic_table(
    rows: list[dict[str, Any]],
    columns: list[tuple[str, str]],
    caption: str = "",
    badge_columns: set[str] | None = None,
    ltr_columns: set[str] | None = None,
    empty_msg: str = "",
    lang: str | None = None,
) -> None:
    """
    Renders an accessible, SEO-indexable HTML <table> that automatically reflows
    into zero-clipping stacked cards on mobile viewports (<768px).
    """
    active_lang = lang or get_lang()
    if not rows:
        st.info(
            empty_msg
            or tr("No records to display.", "لا توجد سجلات للعرض.", active_lang)
        )
        return

    badges = badge_columns or set()
    ltrs = ltr_columns or set()

    head_cells = "".join(
        f'<th scope="col">{html.escape(label)}</th>' for _, label in columns
    )
    body_rows: list[str] = []
    for row in rows:
        tds: list[str] = []
        for key, label in columns:
            raw_val = row.get(key, "—")
            if raw_val is None or raw_val == "":
                raw_val = "—"
            if key in badges:
                cell_inner = str(raw_val)
            else:
                escaped = html.escape(str(raw_val))
                cell_inner = (
                    f'<span dir="ltr">{escaped}</span>' if key in ltrs else escaped
                )
            tds.append(f'<td data-label="{html.escape(label)}">{cell_inner}</td>')
        body_rows.append(f"<tr>{''.join(tds)}</tr>")

    cap_html = (
        f'<caption class="sr-only">{html.escape(caption)}</caption>' if caption else ""
    )
    dir_attr = "rtl" if active_lang == "ar" else "ltr"
    st.markdown(
        f"""
        <div class="saas-table-wrap" dir="{dir_attr}">
            <table class="saas-table">
                {cap_html}
                <thead><tr>{head_cells}</tr></thead>
                <tbody>{"".join(body_rows)}</tbody>
            </table>
        </div>
        """,
        unsafe_allow_html=True,
    )


def status_pill(raw_status: str | None, display_label: str) -> str:
    """Formats an appointment or entity status as a styled semantic pill span."""
    key = (raw_status or "").strip().lower()
    variant = {
        "completed": "tbl-pill-ok",
        "confirmed": "tbl-pill-info",
        "scheduled": "tbl-pill-neutral",
        "cancelled": "tbl-pill-warn",
        "no-show": "tbl-pill-danger",
        "seated": "tbl-pill-ok",
        "waiting": "tbl-pill-info",
    }.get(key, "tbl-pill-neutral")
    return f'<span class="tbl-pill {variant}">{html.escape(display_label)}</span>'


def risk_pill(raw_risk: str | None, display_label: str) -> str:
    """Formats an AI no-show risk tier as a semantic pill span."""
    key = (raw_risk or "").strip().lower()
    variant = {
        "low": "tbl-pill-ok",
        "medium": "tbl-pill-warn",
        "high": "tbl-pill-danger",
    }.get(key, "tbl-pill-neutral")
    return f'<span class="tbl-pill {variant}">{html.escape(display_label)}</span>'


def build_ics_invite(
    appt: dict[str, Any],
    clinic_name: str = "MediOptima Medical Center",
    clinic_address: str = "1200 Medical Innovation Blvd",
) -> bytes:
    """Builds an RFC 5545 .ics calendar file for an appointment."""
    appt_date = str(appt.get("appointment_date") or datetime.now().strftime("%Y-%m-%d"))
    start_t = str(appt.get("appointment_time") or "09:00")
    end_t = str(appt.get("end_time") or "")
    start_dt = datetime.strptime(f"{appt_date} {start_t}", "%Y-%m-%d %H:%M")
    if end_t:
        end_dt = datetime.strptime(f"{appt_date} {end_t}", "%Y-%m-%d %H:%M")
    else:
        end_dt = start_dt + timedelta(minutes=int(appt.get("duration_minutes") or 30))

    doc_name = str(appt.get("doctor_name") or "Attending Physician")
    spec = str(appt.get("doctor_specialty") or appt.get("doctor_specialization") or "")
    room = str(appt.get("doctor_room") or "Main Clinic")
    pat_name = (
        f"{appt.get('patient_first_name', '')} {appt.get('patient_last_name', '')}".strip()
        or "Patient"
    )
    reason = str(appt.get("reason_for_visit") or "Medical Consultation")
    uid = f"medioptima-appt-{appt.get('id', '0')}@medioptima.local"
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")

    ics_lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//MediOptima AI//Clinical Scheduling//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "BEGIN:VEVENT",
        f"UID:{uid}",
        f"DTSTAMP:{stamp}",
        f"DTSTART:{start_dt.strftime('%Y%m%dT%H%M00')}",
        f"DTEND:{end_dt.strftime('%Y%m%dT%H%M00')}",
        f"SUMMARY:{clinic_name} - {doc_name} ({spec})",
        f"DESCRIPTION:Patient: {pat_name}\\nDoctor: {doc_name}\\nReason: {reason}\\nPass ID: OPT-{int(appt.get('id', 0)):04d}",
        f"LOCATION:{clinic_name} - Room {room} - {clinic_address}",
        "STATUS:CONFIRMED",
        "END:VEVENT",
        "END:VCALENDAR",
    ]
    return ("\r\n".join(ics_lines) + "\r\n").encode("utf-8")


def build_printable_pass_html(
    appt: dict[str, Any],
    lang: str,
    clinic_name: str = "MediOptima Medical Center",
    clinic_address: str = "1200 Medical Innovation Blvd",
) -> bytes:
    """Generates a self-contained printable HTML Official Digital Appointment Pass."""
    is_ar = lang == "ar"
    dir_attr = "rtl" if is_ar else "ltr"
    appt_id = int(appt.get("id") or 0)
    pat_name = html.escape(
        f"{appt.get('patient_first_name', '')} {appt.get('patient_last_name', '')}".strip()
    )
    doc_name = html.escape(str(appt.get("doctor_name") or ""))
    room = html.escape(str(appt.get("doctor_room") or "—"))
    date_s = html.escape(str(appt.get("appointment_date") or ""))
    time_s = html.escape(
        f"{appt.get('appointment_time', '')} – {appt.get('end_time', '')}"
    )
    reason = html.escape(str(appt.get("reason_for_visit") or "—"))
    status_s = html.escape(str(appt.get("status") or "scheduled").capitalize())
    title_txt = (
        f"تذكرة موعد طبي رسمية — #{appt_id}"
        if is_ar
        else f"Official Medical Appointment Pass — #{appt_id}"
    )
    print_btn_txt = "طباعة التذكرة" if is_ar else "Print Appointment Pass"

    qr_rects = []
    for r in range(7):
        for c in range(7):
            corner = (r < 2 and c < 2) or (r < 2 and c > 4) or (r > 4 and c < 2)
            if corner or ((r * 7 + c + appt_id * 5) * 13) % 3 == 0:
                qr_rects.append(
                    f'<rect x="{c * 8 + 4}" y="{r * 8 + 4}" width="6" height="6" rx="1.2" fill="#0b1120"/>'
                )
    qr_svg = f'<svg viewBox="0 0 64 64" width="64" height="64" aria-hidden="true">{"".join(qr_rects)}</svg>'

    html_doc = f"""<!DOCTYPE html>
<html lang="{lang}" dir="{dir_attr}">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{html.escape(title_txt)}</title>
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
<link href="https://fonts.googleapis.com/css2?family=Cairo:wght@500;600;700&family=JetBrains+Mono:wght@500;600&family=Plus+Jakarta+Sans:wght@500;600;700&display=swap" rel="stylesheet" />
<style>
  body {{ font-family: {"'Cairo'" if is_ar else "'Plus Jakarta Sans'"}, system-ui, sans-serif; background: #f6f8fb; color: #0f172a; margin: 0; padding: 2.5rem 1.25rem; }}
  .wrap {{ max-width: 44rem; margin: 0 auto; }}
  .card {{ background: #ffffff; border: 0.0625rem solid #d5dce6; border-radius: 1rem; overflow: hidden; box-shadow: 0 0.75rem 2rem -0.5rem rgba(15,23,42,0.1); }}
  .head {{ background: #0b1120; color: #ffffff; padding: 1.25rem 1.5rem; display: flex; justify-content: space-between; align-items: center; gap: 1rem; }}
  .head small {{ color: #94a3b8; font-size: 0.8125rem; display: block; margin-top: 0.2rem; }}
  .badge {{ background: rgba(56,189,248,0.14); color: #7dd3fc; border: 0.0625rem solid rgba(56,189,248,0.32); padding: 0.25rem 0.75rem; border-radius: 999rem; font-family: 'JetBrains Mono', monospace; font-weight: 600; font-size: 0.78125rem; white-space: nowrap; }}
  .body {{ display: grid; grid-template-columns: 1fr auto; gap: 1.5rem; padding: 1.5rem; align-items: center; }}
  .grid {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 1rem 1.5rem; }}
  .lbl {{ font-size: 0.75rem; color: #64748b; font-weight: 600; }}
  .val {{ font-size: 0.96875rem; font-weight: 600; margin-top: 0.2rem; }}
  .mono {{ font-family: 'JetBrains Mono', monospace; direction: ltr; unicode-bidi: isolate; display: inline-block; }}
  .qr {{ background: #f8fafc; border: 0.0625rem solid #e5e9f0; border-radius: 0.625rem; padding: 0.5rem; display: grid; place-items: center; }}
  .foot {{ background: #f8fafc; border-top: 0.0625rem dashed #d5dce6; padding: 0.875rem 1.5rem; display: flex; justify-content: space-between; align-items: center; gap: 1rem; font-size: 0.8125rem; color: #475569; }}
  .actions {{ text-align: center; margin-top: 1.25rem; }}
  .btn {{ background: #0369a1; color: #ffffff; border: 0; border-radius: 0.625rem; padding: 0.6875rem 1.375rem; font-family: inherit; font-size: 0.90625rem; font-weight: 600; cursor: pointer; }}
  @media print {{ .actions {{ display: none; }} body {{ background: #ffffff; padding: 0; }} .card {{ box-shadow: none; }} }}
</style>
</head>
<body>
<div class="wrap">
  <div class="card">
    <div class="head">
      <div><strong>{html.escape(clinic_name)}</strong><small>{html.escape(clinic_address)}</small></div>
      <span class="badge" dir="ltr">PASS #OPT-{appt_id:04d} · {status_s}</span>
    </div>
    <div class="body">
      <div class="grid">
        <div><div class="lbl">{"المريض" if is_ar else "Patient"}</div><div class="val">{pat_name}</div></div>
        <div><div class="lbl">{"الطبيب" if is_ar else "Physician"}</div><div class="val">{doc_name}</div></div>
        <div><div class="lbl">{"التاريخ" if is_ar else "Date"}</div><div class="val"><span class="mono">{date_s}</span></div></div>
        <div><div class="lbl">{"الوقت" if is_ar else "Time Slot"}</div><div class="val"><span class="mono">{time_s}</span></div></div>
        <div><div class="lbl">{"الغرفة" if is_ar else "Clinic Room"}</div><div class="val"><span class="mono">{room}</span></div></div>
        <div><div class="lbl">{"سبب الزيارة" if is_ar else "Reason"}</div><div class="val">{reason}</div></div>
      </div>
      <div class="qr">{qr_svg}</div>
    </div>
    <div class="foot">
      <span>{"يرجى الحضور قبل الموعد بـ 10 دقائق لإتمام إجراءات الاستقبال." if is_ar else "Please arrive 10 minutes prior to your scheduled consultation."}</span>
      <span class="mono">MediOptima AI</span>
    </div>
  </div>
  <div class="actions"><button type="button" class="btn" onclick="window.print()">{print_btn_txt}</button></div>
</div>
</body>
</html>
"""
    return html_doc.encode("utf-8")
