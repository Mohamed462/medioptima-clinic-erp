# MediOptima — 80 user experience improvements delivered

This checklist records behaviors present in the unified clinic workspace. The numbered items are specific user-visible affordances and safeguards, not proposed work.

## Navigation and everyday use
1. Clinic operations open on one ERP home screen.
2. Navigation labels are available in Arabic and English.
3. Arabic pages use right-to-left direction.
4. English pages use left-to-right direction.
5. Navigation options are limited by the signed-in role.
6. The mobile sidebar has an open/close control.
7. The mobile sidebar closes from its backdrop.
8. The current user and role remain visible in the workspace.
9. Current date and service connection state appear in the top bar.
10. Each page can be refreshed in place.
11. Loading state is shown while records are fetched.
12. Load errors remain visible with a retry action.
13. Completed actions show a short confirmation toast.
14. Searchable lists show a distinct no-match state.
15. Empty lists explain what the user can do next.

## Patient records and registration
16. The patient page has a direct Add patient action for authorized staff.
17. First and family names are required.
18. Phone number is required and uses a phone input.
19. Email is checked with browser email validation.
20. Age is constrained to a sensible range.
21. Gender can be recorded at registration.
22. Date of birth is available on the registration form.
23. Address is available on the registration form.
24. Emergency contact name and phone can be recorded.
25. Preferred communication language can be selected.
26. Reminder permission can be recorded.
27. Chronic health flags are separate checkboxes.
28. Accessibility support can be recorded.
29. Social support status can be recorded.
30. Health and social flags are explicitly excluded from WhatsApp message text.
31. Patient notes have a bounded input length.
32. Patient records are searchable by name and profile fields.
33. Patient names open a dedicated profile view.
34. Patient profile shows demographics and contact details together.
35. Patient profile links to visit history.
36. Patient profile links to its invoices when present.

## Doctors and schedules
37. The doctors page has an Add physician action for clinic administrators.
38. Doctor name and phone are required at entry.
39. Specialties can be selected from a standard list.
40. Clinic hours use time pickers.
41. Break start and end can be set.
42. Break time is checked against clinic hours before save.
43. At least one working day must be selected.
44. Slot length is chosen from supported durations.
45. Room number can be recorded on the doctor profile.
46. Doctor records are searchable.
47. Doctor names open a profile with schedule and appointment context.

## Appointments, AI, and follow-up
48. Existing-patient and new-patient booking are separate, clear paths.
49. New patient registration can continue directly into appointment booking.
50. Available appointment suggestions incorporate schedule fit, patient preferences, and a bounded attendance-likelihood adjustment.
51. Suggested slot scores expose their base score and adjustment.
52. Staff retain the final appointment selection and confirmation.
53. The no-show indicator is framed as staff follow-up support.
54. Model evaluation detail is available on demand instead of dominating the workspace.
55. Appointment risk and evidence are shown alongside relevant appointment rows.
56. Appointment cancellation is offered only for future active appointments.
57. Patient portal appointments are scoped to the patient account.

## WhatsApp message composer
58. WhatsApp opens in a focused modal with recipient and visit summary.
59. The confirmation, reminder, and prompt-confirmation templates are selectable.
60. Message language can be switched independently of the interface language.
61. The message body is editable before opening WhatsApp.
62. A message can be copied to the clipboard.
63. Character count and text limit are visible.
64. The WhatsApp handoff requires a deliberate user click.
65. The clinic system does not claim that a message was sent.
66. No medical details are inserted into reminder templates.

## Billing and readability
67. Invoice creation supports multiple line items.
68. Quantity, unit price, discount, and tax are entered separately.
69. Invoices may be linked to a patient, doctor, and visit.
70. Invoice details separate total, paid amount, and balance.
71. Partial payments are recorded as ledger entries.
72. Print view isolates invoice content and hides interactive controls.
73. The interface enforces a larger minimum type size across compact legacy components.
74. Text inputs and select controls use larger readable type and hit areas.
75. Page and section headings use a stronger type scale.
76. Dialog layouts collapse to a single column on narrow screens.
77. Long forms remain scrollable without covering their close and save actions.
78. Tables retain horizontal scrolling on small screens instead of compressing text.
79. Keyboard focus and descriptive labels are kept on new dialogs and controls.
80. Synthetic demonstration records are clearly marked and do not overwrite existing clinic records.

## Verification notes
- The WhatsApp path is a user-reviewed wa.me handoff; no WhatsApp Business API or automatic sender is configured.
- The AI score is an operational hint, not a clinical judgment or proof of local model performance.
- Synthetic demonstration additions are idempotent and only enabled in demo mode.
