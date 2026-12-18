# Known issues and release risks

This register describes limitations found in the current Next.js + Starlette implementation. It is not a claim that each risk has been independently penetration-tested.

## Release blockers for real patient or public multi-clinic use

1. **No clinic/tenant isolation.** The SQLite schema has no clinic identifier. The current model is a single clinic workspace; using the database for separate clinics can expose or mix records.
2. **Local SQLite only.** There is no PostgreSQL adapter or migration. SQLite backup is an admin download, not scheduled backup, encryption, restore verification, or disaster recovery.
3. **Process-local rate limiting.** Authentication limits are in-memory and do not coordinate across workers or restarts. Monitoring and centralized error reporting are not configured.
4. **Deployment controls are incomplete.** Production requires a strong session secret and explicit allowed origins and sets HTTPS-only session cookies, but deployment topology, secret rotation, release rollback, migrations, and operational alerts are not provided.
5. **Clinical model validity is unestablished.** The model uses public historical Brazilian visits. Its patient-grouped holdout is not temporal; transferability, local calibration, clinical utility, and subgroup fairness are unknown. Keep its output advisory and human-reviewed.
6. **Data protection and governance are incomplete.** There is no documented retention/deletion workflow, independent security audit, incident response plan, or validated access review for a real clinic. The demo must contain synthetic data only.

## Product boundaries

- SMS reminders are disabled because no SMS provider, consent workflow, or delivery receipts are connected. WhatsApp text is prepared for staff review in an external app; opening the composer does not send a message.
- Invoice and payment entries are local ledger records. Card and transfer labels are record types only; no funds move and there is no reconciliation, insurance claim processing, or payroll.
- Inventory, procurement, payroll, and insurance claims are not implemented transactional modules.
- Waiting-time estimates and slot rankings use deterministic rules that need clinic-specific configuration and review.
- The legacy Streamlit entrypoint and views are not the supported app and can drift from current workflows. In the local API smoke run, Streamlit `ScriptRunContext` warnings appeared in the server log while requests still returned successfully; isolate framework-specific helpers from API execution when the legacy views are next retired.

## Open user-visible workflow gaps

These are tracked with owners and exit criteria in [DEFERRED_DISPOSITION.md](DEFERRED_DISPOSITION.md), and item IDs refer to [ENHANCEMENT_CATALOG.md](ENHANCEMENT_CATALOG.md).

| Catalog items | Known gap | Impact / required follow-up |
| --- | --- | --- |
| 035, 039, 049–050, 058–059 | Preferred display name, duplicate-merge policy, reviewed contact correction, handoff owner, and request next action are not complete workflows. | Staff/patients may need existing clinic channels; agree operational semantics and role-visible state before implementation. |
| 037, 051–052, 054, 105, 119, 128 | Country-specific phone validation, contact consent/preferences, accessibility preference, minimum-necessary contact visibility, and reminder privacy review are incomplete. | Do not infer consent or outreach preference. Require clinic/privacy policy and review before messaging use. |
| 073–074 | Credit notes and configurable line tax need explicit accounting/jurisdiction decisions. | Current ledger must not be treated as tax/accounting advice or a payment processor; get finance approval before changes. Duplicate generated invoice numbers are rejected, but this does not decide numbering scope or remediation of legacy collisions. |
| 091, 093, 097–098, 103–104, 108, 118 | Independent route authorization audit, role-change metadata, client-error redaction, session expiry/timeout, and retention need further review. | Existing server checks cover tested cases but are not an independent security/privacy audit. Do not use real patient data. |
| 137, 141, 146–147, 160, 165, 169–170, 173–174, 176 | Login/password guidance, field-level server errors, remote-search behavior, full RTL/LTR and localization coverage, chart translations, and assistive-technology review remain incomplete. | Use the browser checklist and disposition map; do not claim complete localization/accessibility coverage. |
| 196, 201, 208, 288 | Narrow-table strategy, actual 200% browser zoom, field-error links, and supported-browser policy remain open. Broader keyboard and screen-reader checks also remain incomplete. | Source/CSS inspection does not replace rendered tests. See [BROWSER_SMOKE_CHECKLIST.md](BROWSER_SMOKE_CHECKLIST.md). |
| 218, 225–232, 235, 240 | Safe caching, performance baselines, code splitting, virtualization, pagination/server search, skeletons, structured diagnostics, and route-state coverage are not complete. | Do not optimize without measured thresholds and a defined patient-data boundary. Large lists may be slow and some failure states may need further review. |
| 243–247, 251, 254–257, 259, 263, 266–267, 269–270 | Model calibration/uncertainty, confidence intervals, staff feedback, accessible chart tables, date-filtered/actual-vs-estimated reports, optimizer preview, reminder-effect analysis, import validation, provenance exports, acceptance tracking, and probability edge tests remain open. | Model evidence is not local clinical validation; do not use exploratory metrics as a fairness or outcome claim. |

## Existing safeguards and remaining verification

- Database writes use transactions and parameterized SQLite queries; appointment conflict and schedule validation have automated tests.
- API authorization is checked server-side and linked patient/physician accounts are scoped to their permitted records; the current API suite includes representative role and ownership tests.
- Browser verification in this campaign covered desktop Arabic/English rendering and a repaired RTL/LTR sidebar placement. Mobile rendering, keyboard-only use, and screen-reader behavior still need a dedicated pass.
- The current Python test run reports one Starlette deprecation warning: `TestClient` usage with `httpx` is deprecated by the installed Starlette version.
