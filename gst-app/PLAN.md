# GSTMitra: GST compliance assistant (product plan)

**One line:** An app that keeps small Indian businesses GST-compliant: it checks bills, reminds them of due dates, explains GST notices in their language and shares data with their CA.

> GST due dates, late fees and limits change through government notifications. Verify every rule on gst.gov.in and with a CA before relying on it. All rule values in the backend are kept in `backend/app/rules.py` so they can be updated in one place.

## 1. Problem
1. About 1.5 crore GST-registered businesses; most are small shops, traders and service providers.
2. They miss due dates and pay late fees (Rs 50/day, Rs 20/day for nil returns) plus 18% a year interest on late tax.
3. They lose input tax credit (ITC) when suppliers file late or print wrong GSTINs.
4. GST notices are in English legal language they cannot follow.
5. They depend fully on a CA and documents go back and forth on WhatsApp.
6. Tally, Zoho Books and ClearTax are built for accountants, not shop owners.

## 2. Users
1. **Main:** small businesses with Rs 20 lakh to Rs 5 crore turnover.
2. **Second:** CAs and tax consultants with 50–500 clients each. Each CA brings many businesses.
3. **Start with** one state and one language (for example Tamil Nadu, Tamil + English).

## 3. Features

### Version 1 (months 1–3)
1. GSTIN / PAN / IFSC check (uses `india_business_mcp`) — **built**
2. Bill scanner: photo → GSTIN, invoice number, date, taxable value, CGST/SGST/IGST (Claude vision)
3. Bill check: GSTIN check digit, CGST+SGST vs IGST, tax maths, totals, invoice number, date — **built**
4. Due date calendar with WhatsApp / push / SMS reminders — **due dates built**
5. Late fee and interest calculator — **built**
6. Notice explainer: upload a notice, get a plain-language explanation, deadline and documents needed
7. Share with CA: the month's bills as ZIP + Excel

### Version 2 (months 4–6)
1. ITC matching against the GSTR-2B file
2. Supplier risk score (needs live GSTIN status from a GSP API)
3. Sales invoice maker, shared on WhatsApp
4. CA web dashboard
5. WhatsApp bot: send a bill photo, get the check result

### Version 3 (months 7–12)
1. Prepare GSTR-1 JSON for upload
2. Direct filing through a licensed GSP
3. E-invoice (turnover over Rs 5 crore) and e-way bill (goods over Rs 50,000)
4. Voice input; more languages

## 4. Screens
1. Onboarding: phone OTP, enter GSTIN, auto-fill
2. Home: next due date countdown, month's tax summary, alerts
3. Scan bill → extracted data → green / yellow / red result
4. Bills list (purchases and sales, by month)
5. Calendar
6. Notices
7. Suppliers
8. Share with CA
9. Settings (language, plan, business profile)
10. CA web dashboard (v2)

## 5. Technology
| Part | Choice |
|---|---|
| Mobile app | Flutter (Android first) |
| Backend | Python + FastAPI (`gst-app/backend`), reusing `india_business_mcp` |
| Database | PostgreSQL |
| Files | AWS S3, Mumbai region |
| OCR + AI | Claude API (vision + text) |
| WhatsApp | Meta WhatsApp Cloud API (or Gupshup / Interakt) |
| Payments | Razorpay subscriptions with UPI AutoPay |
| Push | Firebase Cloud Messaging |
| Hosting | AWS Mumbai (data stays in India) |
| CA dashboard | Next.js (v2) |

Live GSTIN status and return filing need a licensed **GSP** (GST Suvidha Provider) API; the public GST portal search has a captcha.

## 6. Pricing
| Plan | Price | Includes |
|---|---|---|
| Free | Rs 0 | GSTIN checks, reminders, 10 bill scans a month |
| Basic | Rs 199/month (Rs 1,999/year) | Unlimited scans, notice explainer, CA sharing |
| Pro | Rs 499/month (Rs 4,999/year) | ITC matching, supplier risk, invoice maker, WhatsApp bot |
| CA | Rs 2,999/month, up to 50 clients | CA dashboard, bulk reminders |

Example: 2,000 paying businesses at about Rs 250 plus 50 CAs ≈ Rs 6.5 lakh a month.

## 7. Running costs (rough)
AWS Rs 5–15k, Claude API Rs 1–3 per bill, WhatsApp about Rs 0.12–0.90 per message, GSP Rs 0.5–2 per call, Apple developer Rs 8k/year, Google Play about Rs 2.1k once. Roughly Rs 30–50k a month at the start.

## 8. Timeline
1. Weeks 1–2: interview 20 shop owners and 5 CAs; Figma designs
2. Weeks 3–4: backend, login, database
3. Weeks 5–7: Flutter app: onboarding, scan, result
4. Week 8: calendar, reminders, late fee
5. Week 9: notice explainer
6. Week 10: CA sharing, Razorpay
7. Weeks 11–12: test with 20–30 real businesses
8. Month 4: Play Store launch, then iOS

## 9. Legal
1. DPDP Act 2023: consent, privacy policy, data deletion, breach reporting
2. Store data in India
3. Disclaimer: an assistant, not legal or tax advice; a CA confirms before filing
4. Register a company or LLP, own GST registration, current account
5. Filing on users' behalf needs a GSP partnership
6. Encrypt PAN, GSTIN and bill data at rest and in transit

## 10. Competitors
| Competitor | Weakness | Our edge |
|---|---|---|
| ClearTax | Built for CAs, complex | Simple, mobile, local language |
| Vyapar / myBillBook | Billing first, weak compliance alerts | Compliance + notice explainer |
| Tally | Desktop, needs training | Phone camera + WhatsApp |
| Khatabook | Credit ledger, not GST | GST-focused |

## 11. Marketing
1. Sign up CAs first (free for 3 months)
2. Trader associations and market committees
3. Short Reels / YouTube in Tamil and Hindi
4. Free GSTIN checker web page for search traffic
5. Referrals: one free month per paying referral
6. Push before GSTR-9 (31 December) and in April

## 12. Metrics
Weekly active businesses, bills scanned per user, free→paid conversion (aim 3–5%), monthly churn (under 5%), reminders vs on-time filings, active CAs and clients per CA.

## 13. Risks
| Risk | Plan |
|---|---|
| GST rules change | All values in `rules.py`; review monthly |
| OCR mistakes | User confirms extracted fields; flag low confidence |
| AI explains a notice wrongly | Always "confirm with your CA"; quote the notice section |
| GSP API cost | Cache; call only when needed |
| Users won't pay | Show money saved ("you avoided Rs 1,500 in late fees") |

## 14. Next steps
1. Interview 10 shop owners and 3 CAs
2. Pick one state and one language
3. Design 5 screens: onboarding, home, scan, result, calendar
4. ~~Backend wrapping the validators~~ — started in `backend/`
5. Bill scanner with the Claude API
