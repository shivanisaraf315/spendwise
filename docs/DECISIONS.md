# Phase 0 technical decisions

Approved by the project owner on 29 December 2026. These decisions take precedence over conflicting passages in the [PRD v2.0](SpendWise_PRD.docx) and [SRS v4.0](SpendWise_SRS.pdf) only on the points below. Both originals remain unchanged. Other proposed defaults and release dates still need review.

| Topic and source | Approved interpretation |
| --- | --- |
| Architecture, SRS §§16 and 21 | Retain the domain-oriented modular monolith, pragmatic Clean Architecture, feature-based frontend and versioned REST API under `/api/v1`. Use typed module interfaces, dependency injection and repositories. Coordinate cross-module writes atomically and dispatch events after commit. |
| Identity, F02–F03, F43–F44 and SRS §11 | Firebase Authentication replaces application-managed password hashing, including the Argon2id proposal, and custom recovery tokens. Firebase handles verification and recovery. The API validates tokens, checks verification and account state, and enforces ownership on each operation. Retain revocation and deletion requirements. |
| Assistant, F36 and SRS §26 | Resolve the open provider choice in favor of Gemini API function calling. Validate arguments and derive owner scope from the session. Allow only read-only backend tools, minimize disclosed data and keep arithmetic deterministic. Ask for clarification or report insufficient data. Core functions remain available during outages. |
| Currency, PRD ledger rules and SRS §22 | Narrow configurable single currency to INR only at launch. Reject other currencies in input and imports. Use Decimal arithmetic, Indian grouping and DD/MM/YYYY display dates. |
| Import, F10–F13 | Manual entry must work without uploads. Offer optional generic CSV column mapping, preview, validation, duplicate review and confirmed import. Bank-specific templates are not a launch prerequisite. |
| Dashboard, F16 and SRS INT-02 | Follow the approved responsive light and dark Figma designs. Use the [local reference](design/SpendWise.png), accessible chart alternatives and live user calculations. |
| Runtime and packaging | Target Python 3.13 and Node.js 24 pending dependency compatibility checks. Defer Docker configuration until the application foundation is functional. |
| Hosting, SRS §§25–26 | Target Neon PostgreSQL, Vercel frontend and Render backend. Verify free-tier availability, limits, backup and deletion feasibility before provisioning. Seek approval before incurring costs or changing providers. |
| Release scope, PRD §3 and SRS §14 | Retain F01–F44. Prioritize a working MVP. The December 31 candidate remains a target only. The [delivery sequence](ROADMAP.md) is proposed and does not reclassify source priorities. |

## Phase 2 amendment

The owner approved 8–128 characters for new passwords, superseding the SRS FR-002.01 proposal. No character class is required. Firebase enforces the policy for new passwords without forcing password changes at sign-in. The backend never receives passwords.

## Still open

Confirm the delivery milestones, projection inputs and forecast thresholds. Before accepting real data, verify hosting retention, recovery objectives, account deletion and backup expiry against the proposed privacy rules. Record future exceptions with the affected requirement IDs, rationale and owner approval.
