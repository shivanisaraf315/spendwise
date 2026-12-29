# SpendWise development guidelines

Read the PRD and SRS in docs/ alongside docs/DECISIONS.md and docs/ROADMAP.md.
Apply approved decisions only to the conflicts they address. Report unresolved
conflicts before implementing affected work. Preserve the original documents.

PROJECT
SpendWise is a responsive, AI-powered personal financial management and decision intelligence platform for Indian users.

ARCHITECTURE
- Domain-oriented modular monolith.
- Pragmatic Clean Architecture.
- Feature-based frontend.
- REST APIs under /api/v1.
- Repository pattern and dependency injection.
- Selective event-driven processing.
- Independent, reusable and testable business modules.

TECHNOLOGY STACK
- React, TypeScript, Vite, Tailwind CSS, shadcn/ui, Lucide and Plotly.
- Python, FastAPI, Pydantic, SQLAlchemy, PostgreSQL and Alembic.
- Target Python 3.13 and Node.js 24. Verify dependency compatibility before pinning.
- Firebase Authentication owns passwords, verification and recovery. Never store password hashes locally. Use Firebase Cloud Messaging for approved push features.
- Gemini API with function calling.
- Pandas, NumPy, Scikit-learn and Statsmodels.
- Power BI for separate analytics.
- Pytest, Postman, Selenium and GitHub Actions. Defer Docker until the foundation works.
- Target Neon PostgreSQL, Vercel frontend and Render backend subject to free-tier availability and approval for any cost.

UI REQUIREMENTS
- Responsive desktop, tablet and mobile layouts.
- Light and dark themes.
- Lime green accent #A3E66D.
- Forest green #073D30.
- Light background #F5F6F5.
- Dark background #101714.
- Inter typography, reusable components and accessible interfaces.
- Follow the approved responsive light and dark Figma dashboards. See docs/design/SpendWise.png. Treat sample numbers as illustrative only.

FINANCIAL REQUIREMENTS
- INR only for the initial release, with Indian number formatting.
- DD/MM/YYYY display dates.
- Dynamic user-specific financial calculations.
- Decimal arithmetic for monetary calculations.
- Support manual entry independently of optional CSV import with generic column mapping.
- Prevent double-counting transfers, credit card repayments and savings allocations.
- Never modify actual financial records through simulations.
- Never hardcode financial results, user inputs or AI responses.
- Clearly distinguish synthetic demo data from actual user data.

AI REQUIREMENTS
- Gemini must use validated backend financial tools.
- Financial calculations must be deterministic.
- AI must not have unrestricted database access.
- Handle ambiguous requests and insufficient financial data appropriately.
- Provide graceful fallback when AI services are unavailable.

SECURITY
- Validate Firebase authentication tokens.
- Enforce user-level resource ownership.
- Validate and sanitize inputs.
- Never expose secrets or commit credentials.
- Use environment variables.
- Avoid logging sensitive financial information.
- Minimize financial information sent to external AI services.

DEVELOPMENT RULES
- Follow the approved requirements and architecture.
- Keep modules loosely coupled.
- Avoid unnecessary abstraction and infrastructure complexity.
- Use meaningful naming and maintainable code.
- Write tests for business logic and critical financial operations.
- Do not introduce paid services without approval.
- Do not implement unapproved features.
- Do not silently change architectural decisions.
- Report contradictions, missing requirements and implementation risks.
- Prioritize a functional MVP before advanced features.
- Do not claim functionality is complete without verification.
- Preserve existing repository files and documentation.
