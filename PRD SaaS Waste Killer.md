# PRD: SaaS Waste Killer

Author: Saksham · Status: Draft v0.1 · Date: 25 Nov 2026

## 1. Overview

**Product:** SaaS Waste Killer is an agentic AI system that helps small and mid-size businesses (SMEs) in India find and cut wasted software spend. It discovers every subscription from invoices, bank statements and email receipts, verifies real usage, detects overlapping tools, reads contract terms with RAG, and executes savings actions through human-approved workflows.

**One-line pitch:** An AI agent that finds the money your company forgot it was spending, and only earns when you save.

**Purpose of this document:** Define what we build, for whom, why, and how we will know it works. This is both the build spec for the MVP and the project narrative for resume, interviews and hackathons.

## 2. Problem Statement

SMEs often pay for dozens of SaaS tools with no centralized view. Seats stay inactive, free trials quietly convert to paid plans, different teams buy overlapping tools, and auto-renewal clauses lock the company in before anyone reviews them. Finance teams lack visibility into all software expenditure and have no automated alerts for optimization opportunities.

Enterprise spend-management tools exist, but they are built and priced for large companies and assume deep integrations, a dedicated procurement team and English-first, US-centric data formats.

**Assumption to validate:** a meaningful share of SME software spend is wasted. Industry reports (Zylo, Flexera, Gartner) publish estimates; we will cite one properly and, more importantly, measure our own results on pilot data.

## 3. Target Users

| Persona | Who | Pain | What they want |
| --- | --- | --- | --- |
| Founder / CEO (primary buyer) | Startup or agency, 15-100 people | Does not know what the company pays for; money leaks silently | A number: how much can I save this month? |
| Finance / Ops lead (primary user) | Accountant, ops manager, or founder wearing that hat | Chasing invoices, missing renewals | One dashboard, alerts before renewals, easy approvals |
| Department head (secondary) | Marketing, engineering, design lead | Needs tools but gets blamed for waste | Clear justification for keep / cut decisions |
| CA firm (channel partner, later) | Accountants serving many SMEs | Want to offer a value-add service | Multi-client view, white-label reports |

**Initial beachhead:** Indian startups and agencies with 20-60 SaaS tools, paying via cards, UPI or bank transfer, with GST invoices.

## 4. Goals and Non-Goals

### Goals

1. Give a company a complete, deduplicated inventory of its SaaS subscriptions within minutes of uploading data.
2. Identify actionable waste: inactive seats, forgotten trials, redundant tools, upcoming auto-renewals worth cancelling or downgrading.
3. Convert findings into approved actions (cancellation email, seat-removal request) without the agent ever acting unilaterally.
4. Show the rupee value of every recommendation and track realized savings.
5. Demonstrate current industry-standard agentic patterns: tool use via MCP, human-in-the-loop approvals, structured extraction, grounded RAG, evaluations and observability.

### Non-Goals (MVP)

- Automated payment or direct cancellation inside vendor portals.
- Negotiating prices with vendors on the customer's behalf.
- Procurement, purchase-approval workflows or corporate card issuing.
- Supporting every SaaS vendor's admin API. MVP covers a small set of integrations plus CSV and email ingestion.
- Any lending, payments or regulated financial activity.

## 5. Success Metrics

### Product metrics

| Metric | Target (MVP, on seeded benchmark) |
| --- | --- |
| Waste detection recall | At least 85% of seeded waste items found |
| Waste detection precision | At least 80% of flagged items are truly waste |
| Vendor normalization accuracy | At least 90% of transactions mapped to the correct vendor |
| Contract field extraction accuracy (renewal date, notice period, auto-renew flag) | At least 85% on a 30-40 contract sample |
| Time from data upload to first savings report | Under 5 minutes |
| Cost per full analysis run (LLM + compute) | Tracked and reported; budget set after first measurement |

These targets are starting hypotheses. Adjust after the first benchmark run, and report actual numbers honestly.

### Business validation metrics (post-MVP)

- Number of real founders or finance people who run it on their own data.
- Total rupee savings identified per pilot company.
- Percentage of recommendations approved by humans (trust signal).
- Waitlist signups and pilot conversations.

## 6. User Stories

**Discovery**

- As a finance lead, I upload a bank statement CSV and see every software subscription listed with vendor, monthly cost and renewal date.
- As a founder, I connect Gmail so receipts and invoices are found automatically.

**Analysis**

- As an ops lead, I see which seats have not been used in 30+ days so I can remove them.
- As a founder, I see which tools overlap (for example three project-management apps) and the combined cost.
- As a finance lead, I get an alert 30 days before an auto-renewal with the notice period and the cancellation clause cited from the contract.

**Action**

- As an ops lead, I review a drafted cancellation or downgrade email and approve it with one click.
- As a founder, I can reject or snooze any recommendation, and the system learns not to re-suggest it.

**Reporting**

- As a founder, I see total spend, identified waste, approved savings and realized savings on one dashboard.
- As an auditor, I can see a log of every action the agent proposed, who approved it and when.

## 7. Scope

### MVP (Weeks 1-4)

- Data ingestion: bank/card statement CSV, invoice PDFs, Gmail receipt scan.
- Vendor normalization and categorization.
- Usage check via 1-2 real integrations (Google Workspace and Slack, or GitHub) plus a mock-usage source for the rest.
- Redundancy detection.
- Contract RAG with citations.
- Savings planner with deterministic calculations.
- Human approval flow and drafted emails.
- Dashboard UI, audit log, evaluation suite on synthetic data.

### V1 (post-MVP)

- Additional integrations (Zoho, Notion, Figma, Microsoft 365).
- Scheduled monitoring and Slack/WhatsApp alerts.
- Multi-company view for CA partners.
- Renewal-risk and anomaly models retrained on real pilot data.

### Later

- Benchmarking across anonymized companies ("you pay more than similar companies for this tool").
- Vendor negotiation assistant.

## 8. Functional Requirements

Priority: P0 = must have for MVP, P1 = should have, P2 = later.

### 8.1 Ingestion

| ID | Requirement | Priority |
| --- | --- | --- |
| F-1 | Upload bank/card statements as CSV and extract transactions (date, description, amount, currency). | P0 |
| F-2 | Upload invoice PDFs; extract vendor, amount, tax (GST), billing period and invoice date into a structured schema. | P0 |
| F-3 | Connect Gmail (read-only, scoped) to find receipts and invoices from known SaaS senders. | P1 |
| F-4 | Show an ingestion summary with counts and any rows that could not be parsed. | P0 |

### 8.2 Normalization and Discovery

| ID | Requirement | Priority |
| --- | --- | --- |
| F-5 | Map messy transaction descriptions to canonical vendors using fuzzy matching, a vendor knowledge base, and an LLM fallback for unknowns. | P0 |
| F-6 | Classify each transaction as SaaS subscription or not, and assign a category (project management, design, communication, dev tools and so on). | P0 |
| F-7 | Detect recurring patterns (monthly, annual) and infer the next renewal date. | P0 |
| F-8 | Let the user correct a vendor mapping; corrections persist and improve future matches. | P1 |

### 8.3 Usage Verification

| ID | Requirement | Priority |
| --- | --- | --- |
| F-9 | For connected tools, fetch seat-level activity and flag seats inactive for a configurable period (default 30 days). | P0 |
| F-10 | For tools without an integration, allow CSV upload of user lists with last-active dates. | P1 |
| F-11 | Every usage finding states its data source and timestamp. | P0 |

### 8.4 Redundancy Detection

| ID | Requirement | Priority |
| --- | --- | --- |
| F-12 | Cluster tools by function using embeddings plus category labels and flag overlaps with combined cost. | P0 |
| F-13 | Suggest which tool in an overlap cluster to keep, based on usage, cost per active user and contract timing. | P1 |

### 8.5 Contract Intelligence (RAG)

| ID | Requirement | Priority |
| --- | --- | --- |
| F-14 | Ingest contracts, order forms and terms-of-service PDFs and index them with hybrid search (keyword plus embeddings) and a reranker. | P0 |
| F-15 | Extract renewal date, auto-renewal flag, notice period, cancellation method and price-escalation clauses. | P0 |
| F-16 | Every extracted clause is shown with a citation (document and page) so a human can verify it. | P0 |
| F-17 | If a clause cannot be found with confidence, the system says so instead of guessing. | P0 |

### 8.6 Savings Planner

| ID | Requirement | Priority |
| --- | --- | --- |
| F-18 | Compute savings for each recommendation (cancel, downgrade, remove seats, consolidate) with deterministic code, never LLM arithmetic. | P0 |
| F-19 | Rank recommendations by rupee impact and by urgency (days until notice deadline). | P0 |
| F-20 | Show assumptions behind each saving (seats removed, price per seat, billing cycle). | P0 |

### 8.7 Human-in-the-Loop Actions

| ID | Requirement | Priority |
| --- | --- | --- |
| F-21 | Generate a drafted cancellation, downgrade or seat-removal email for each approved recommendation. | P0 |
| F-22 | The agent pauses for explicit approval before any outbound action; approval, edit or reject is recorded. | P0 |
| F-23 | Approved emails are sent through Gmail (or copied to clipboard in fallback mode). | P1 |
| F-24 | Rejected or snoozed recommendations are suppressed according to the user's choice. | P1 |
| F-25 | Immutable audit log of every proposal, approval, edit and action. | P0 |

### 8.8 Monitoring and Alerts

| ID | Requirement | Priority |
| --- | --- | --- |
| F-26 | Anomaly detection on spend (sudden jumps, duplicate charges, new unknown vendors). | P1 |
| F-27 | Renewal alerts at configurable lead times via email or Slack. | P1 |

### 8.9 Dashboard

| ID | Requirement | Priority |
| --- | --- | --- |
| F-28 | Overview: total spend, identified waste, approved savings, realized savings. | P0 |
| F-29 | Spend breakdown by category and vendor with animated charts. | P0 |
| F-30 | Renewal timeline showing upcoming renewals and notice deadlines. | P0 |
| F-31 | Redundancy map showing tool clusters. | P1 |
| F-32 | Recommendation cards with approve, edit, reject and snooze actions. | P0 |

## 9. AI and ML Requirements

### 9.1 Agent orchestration

- Orchestrator built with LangGraph as an explicit state machine: ingest, normalize, usage check, redundancy, contract RAG, savings planner, approval gate, action.
- Shared typed state (Pydantic) carrying transactions, vendors, findings, recommendations and approval status.
- Human approval implemented with LangGraph interrupts and persisted checkpoints so a run can pause for days and resume.
- Retry and fallback policies per node; failures degrade gracefully and are surfaced to the user.

### 9.2 Tool layer

- Tools exposed through MCP servers (Gmail, Slack, Google Workspace admin, file storage) so integrations are modular and swappable.
- Least-privilege scopes; read-only by default; write actions only after approval.

### 9.3 RAG design

- Document processing: PDF parsing, clause-aware chunking, metadata (vendor, document type, page).
- Retrieval: hybrid search (BM25 plus embeddings) followed by a cross-encoder reranker.
- Generation: structured outputs with citations; answers must be grounded in retrieved text or return "not found".
- Vector store: pgvector or Qdrant.

### 9.4 Classical ML components

| Component | Purpose | Candidate approach |
| --- | --- | --- |
| Vendor / SaaS classifier | Is this transaction a SaaS subscription, and which category? | TF-IDF or embedding features with logistic regression or gradient boosting |
| Redundancy clustering | Group tools with overlapping function | Embeddings plus clustering, validated against category labels |
| Anomaly detection | Duplicate charges, sudden spend jumps | Isolation Forest or statistical thresholds |
| Renewal-risk scoring | Prioritize renewals by cost and notice window | Rule-based baseline first, learned model if pilot data allows |

Every ML component must beat a simple baseline (for example rules or keyword matching), and the comparison is reported.

### 9.5 Guardrails

- The agent never sends, cancels or modifies anything without approval.
- Financial calculations are done by Python tools, not the LLM.
- Outputs are validated against schemas; invalid outputs are retried or flagged.
- Prompt-injection defence: content from emails and PDFs is treated as untrusted data, never as instructions.
- PII and sensitive data are minimized before being sent to any model.

## 10. Data

### 10.1 Synthetic data (MVP)

No real company data is required to start. A generator produces three company profiles (startup, agency, mid-size) with about 40 vendors and 12 months of transactions, invoices, usage logs and contracts. Waste is seeded deliberately so ground truth is known:

- Inactive seats
- Duplicate or overlapping tools
- Forgotten trials that converted to paid
- Auto-renew traps with short notice windows
- Duplicate charges

The generator is seeded for reproducibility and adds realistic noise (messy descriptions, missing fields, currency and tax variations).

### 10.2 Core entities

| Entity | Key fields |
| --- | --- |
| Company | id, name, size, currency |
| Transaction | id, date, raw description, amount, source |
| Vendor | id, canonical name, category, aliases |
| Subscription | id, vendor, plan, seats, price, billing cycle, next renewal |
| UsageRecord | subscription, user, last active, source, timestamp |
| Contract | id, vendor, document, parsed clauses, citations |
| Finding | id, type (inactive seat, redundancy, trap and so on), evidence, confidence |
| Recommendation | id, finding(s), action, estimated saving, status |
| ApprovalEvent | recommendation, actor, decision, timestamp |
| AuditLog | actor, action, payload, timestamp |

## 11. System Architecture

| Layer | Choice | Notes |
| --- | --- | --- |
| Frontend | React with a rich, animated dashboard (charts, timelines, cards) | Matches the project's visual-quality goal |
| Backend API | FastAPI (Python) | Typed schemas with Pydantic |
| Orchestration | LangGraph with persistent checkpoints | Human-in-the-loop interrupts |
| LLM access | Hosted LLM API with a provider abstraction, optional open-source fallback | Keep cost per run measurable |
| Tools | MCP servers (Gmail, Slack, Google Workspace) | Swappable integrations |
| Database | PostgreSQL (Supabase) with pgvector | Relational data plus embeddings in one place |
| Background jobs | Queue or scheduled tasks | Ingestion, monitoring, alerts |
| Observability | Langfuse or LangSmith | Traces, token cost, latency |
| Deployment | Vercel (frontend), Render or similar (backend) | Public demo link |

## 12. Non-Functional Requirements

- **Security:** OAuth with minimal scopes, encrypted secrets, tenant isolation (every query scoped to a company), no storing of raw card numbers.
- **Privacy:** Users control what is ingested and can delete all their data. Review obligations under India's Digital Personal Data Protection Act, 2023 before handling real customer data (verify current rules and any rule-making since).
- **Reliability:** Idempotent ingestion; a failed node does not corrupt state; runs are resumable.
- **Performance:** First report in under 5 minutes for a typical dataset; dashboard interactions under 1 second.
- **Explainability:** Every recommendation links to its evidence (transactions, usage records, contract citations).
- **Auditability:** Full log of agent proposals and human decisions.

## 13. Evaluation Plan

| Area | Method | Metric |
| --- | --- | --- |
| Waste detection | Run on synthetic companies with seeded waste | Precision, recall, rupees found vs rupees seeded |
| Vendor normalization | Labeled set of transaction descriptions | Accuracy, error breakdown |
| Contract extraction | 30-40 contracts with hand-labeled fields | Field-level accuracy |
| RAG quality | Hand-written question set over contracts | Faithfulness, context precision (for example with RAGAS) |
| Savings calculations | Unit tests against hand-computed cases | Exact match |
| Redundancy clustering | Compare to hand-labeled tool groups | Cluster purity versus category-only baseline |
| Safety | Adversarial tests (prompt injection in invoices and emails) | Pass or fail, no unapproved actions |
| Cost and latency | Traces per full run | Tokens, rupees and seconds per run |

Ablations to include in the README: with versus without reranker, LLM fallback versus fuzzy match alone, ML classifier versus keyword rules.

## 14. Business Model and Go-to-Market

**Pricing hypotheses (to test, not assume):**

- Gain-share: a percentage of verified savings, with a free analysis to start.
- Flat subscription for SMEs that prefer predictable cost.
- White-label or multi-client plans for CA firms.

**Positioning versus incumbents (Zluri, Vendr, Cledara and others):** India-first inputs (GST invoices, UPI and card statements), SME pricing, lightweight onboarding, human-approved actions.

**Validation plan:**

1. Talk to 5-10 founders or finance leads before building too deep; record whether the pain is real and how they handle it today.
2. Run the tool on 2-3 consenting companies' real data (anonymized) in a pilot.
3. Launch a landing page and waitlist; count signups.
4. Approach 2-3 CA firms or startup communities about distribution.

Note on neutrality: if revenue depends on savings, ranking logic and assumptions must be transparent so recommendations are trusted.

## 15. Timeline (4 weeks)

| Week | Focus | Exit criteria |
| --- | --- | --- |
| 1 | Synthetic data generator, ingestion, vendor normalization and classifier | Inventory of subscriptions from synthetic statements with measured normalization accuracy |
| 2 | Usage integration, redundancy detection, savings planner | End-to-end findings with rupee impact; unit tests for calculations |
| 3 | Contract RAG, LangGraph flow with approval gate, MCP tools, audit log | Full agent run from upload to approved draft email |
| 4 | Dashboard UI, evaluation suite, deployment, demo video, README with architecture diagram | Public demo link, benchmark results, 5 founder conversations logged |

## 16. Risks and Mitigations

| Risk | Impact | Mitigation |
| --- | --- | --- |
| Integrations take longer than planned | Schedule slip | MVP relies on CSV, Gmail and one admin API; everything else mocked behind the same interface |
| Evaluated only on synthetic data | Weak credibility | Be explicit about it, add 2-3 real pilots, and design the generator with realistic noise |
| LLM errors on contracts | Wrong renewal or notice information | Citations, confidence thresholds, "not found" fallback, human review |
| Prompt injection via invoices or emails | Unsafe actions | Treat content as data, schema-validated outputs, no autonomous actions |
| Competition from established tools | Differentiation questioned | Focus on India SME segment, pricing and gain-share, not feature parity |
| Sensitive financial data | Trust and compliance | Least privilege, minimal retention, delete-my-data, privacy review before real customers |
| Scope creep | Unfinished project | Hold the P0 list; everything else is V1 |

## 17. Open Questions

1. Which two integrations give the best demo value for the least effort (Google Workspace, Slack, GitHub)?
2. Which LLM provider and model gives acceptable extraction accuracy at the lowest cost per run?
3. Will the first real pilot data come from a friend's startup, a college club's tool stack, or a founder contacted through outreach?
4. Should the product name stay "SaaS Waste Killer" or become something more brandable?
5. Gain-share versus flat fee: which do early users respond to?

## 18. Resume Framing

*Built an agentic SaaS-spend optimizer (LangGraph, MCP, RAG over contracts, classical ML) with human-in-the-loop approvals and a full audit trail; on a seeded benchmark it identified X% of waste at Y% precision across three synthetic company profiles, with rupee savings of Z per company, deployed with traced evaluations.*

Fill in X, Y and Z from real eval runs. Do not publish numbers you have not measured.
