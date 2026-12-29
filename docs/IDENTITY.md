# Identity and onboarding

## Trust boundary

Firebase Web 13.5.1 handles email/password and Google sign-in. Firebase Admin 7.8.0 owns backend verification. The browser uses Firebase session persistence for the current tab. Reloading restores a session. Closing the tab normally ends local persistence. The application stores the theme separately and never writes financial drafts or passwords to local storage.

The API accepts a bearer ID token over HTTPS or loopback development HTTP. The [Admin token verifier](https://firebase.google.com/docs/auth/admin/verify-id-tokens) checks the signature, issuer, audience and expiry. The server also requests [revocation checks](https://firebase.google.com/docs/auth/admin/manage-sessions). Unverified users cannot load or change private records. Sign-out requests account-wide Firebase refresh-token revocation before local sign-out. If the server cannot confirm revocation the UI warns the user. An expired session requires sign-in again.

The service takes identity exclusively from the verified token. The client cannot choose a resource owner. Profile writes reject unknown fields. Google linking requires an authenticated user and the provider popup. A matching email alone never merges database records. When a provider conflicts, sign in with the existing method and use **Account & Security → Link Google account**. No Firebase Admin credentials are bundled in the browser.

## Account navigation

Select the initials in the header to see your name, email and verification status. The initials use the saved name, Firebase name or email prefix. Tab moves through the links. Arrow keys, Home and End also move focus. Escape closes the dropdown and returns focus to the avatar.

- **My Profile** opens your saved estimates or the unfinished onboarding draft.
- **Account & Security** shows connected Firebase providers. Password accounts can request a reset email. Google accounts manage their password through Google.
- **Settings** switches appearance. Save your profile to persist the theme with the account. Notification preferences, privacy controls and deletion remain future work.
- **Sign out** revokes Firebase refresh tokens and closes the local session.

## API

All paths below are relative to `/api/v1`. Private responses use `Cache-Control: no-store`. Profile saves submit the current form controls, including browser autofill. The client reads the committed profile back through GET and checks every value and the next revision before reporting success.

| Method and path | Contract |
| --- | --- |
| GET /health | Public application and live database probe. |
| POST /me/sync | Verified user. No body. Upserts the UID and normalized email, creates a missing profile once and returns the saved profile. |
| GET /me | Verified user. Returns only the caller’s profile after synchronization. |
| PUT /me | Verified user. Replace the entire snapshot using the last returned revision. Explicit null amounts are allowed. Missing fields return 422 to prevent unintended clearing. Returns the updated profile with a new revision. |
| POST /auth/logout | Signed-in user including pending verification. No body. Revokes refresh tokens and returns 204. |

Errors use an error object with a numeric code and safe message. Handle 401 by signing in, 403 by verifying the email, 404 by synchronizing the missing profile, 409 by reloading or resolving an identity conflict, 422 by correcting inputs and 503 by retrying later. See [Swagger](http://127.0.0.1:8000/docs) for the schema.

Revision 0001_identity creates public.sw_users and public.sw_profiles. UID primary keys and the unique email constraint provide indexed lookups. A foreign key keeps profiles tied to users. Both tables have creation and update timestamps. No passwords or provider tokens are saved.

Profile fields include display_name (up to 100 characters), timezone (IANA), theme, INR currency, completed, revision and as_of. Supply as_of as an ISO date no later than today in the selected zone. The UI shows DD/MM/YYYY. Income, essential expenses, discretionary expenses and debt commitments are monthly estimates. Savings and reserve target are balances. Send decimal strings for income, essential, discretionary, debt, savings and reserve. Up to 14 integer digits and two fractional digits are allowed. Blank amounts become null. Zero is a known amount. Onboarding can finish with unknown estimates and no upload. Estimates are not ledger records. The profile stores the most recent snapshot.

## Verification record

- The suite includes ESLint, TypeScript, the production build, Vitest, Ruff, Pytest including the opt-in database case, pip check, npm audit and pip-audit on pinned application dependencies. Firebase Admin required HTTPX 0.28.1. The isolated CLI used for the emulator is outside app dependencies.
- The live Neon migration and Alembic comparison passed. HTTP health reported connected. Missing and malformed credentials returned 401. Firebase Admin authorized a read-only lookup and Firebase listed localhost as an authorized domain.
- Unit tests substitute Firebase verification for expired, revoked, disabled and unverified identities. The opt-in integration test substitutes the authenticated principal and uses real PostgreSQL commits in a dedicated random schema. It checks duplicate sync, conflicting email, invalid owner fields, stale writes, cross-user isolation and draft restoration.
- Chrome and Playwright exercised the real status page and the Firebase Auth emulator separately. Emulator scenarios passed for protected routing, registration, verification resend, email actions, draft restoration after sign-out, onboarding completion, autofill, repeated edits, duplicate registration, password reset, incorrect credentials and restoration of saved values after another login. The owner confirmed live email/password login, verification and delivery, Google sign-in and forgot password. The owner also confirmed profile persistence. Playwright verified keyboard access, responsive account navigation, password reset from Account & Security, Google linking in the emulator and connected methods after reload. Live Google linking still needs a consenting account.
- An initial temporary-table test collided with a reused pooled session. Its synthetic tables were removed and the test now uses unique schemas. The final check found no leftover test schemas or synthetic fixtures in the public user table.

## Reproduce verification

Use the [setup instructions](../README.md). From backend with the project virtual environment active, set `$env:RUN_NEON_TESTS="1"` and run `python -m pytest -q` only against the development database. Without the flag the integration case is skipped. Use `ruff check --target-version py313 backend/app backend/tests database/migrations` from the root with Ruff installed separately.

For the optional browser suite, make Playwright resolvable by Node and install Chrome. Start the two normal servers. Run `node tests/browser.cjs` at the root. In a separate terminal with Firebase CLI available run `firebase emulators:start --project demo-spendwise --only auth --config tests/firebase.json` from the root. Run `python ../tests/identity_qa.py` in backend. The test API binds to loopback port 8001, uses the Auth emulator on 9099 and removes its own disposable database schema after execution. The test browser redirects the development SDK to the demo project and allows the public Google iframe helper script for the emulated popup. Authentication requests target the emulator. Do not set emulator variables on the normal API. Stop the emulator after testing. Keep emulator logs private.

## Manual acceptance

1. Open [registration](http://localhost:5173/register) with a test inbox you control. Use an 8–128 character password. Before verification, confirm that /dashboard redirects to /verify. Test resend and open the newest verification email.
2. With Firebase-hosted email actions, return to the original tab and choose **I’ve verified my email**. The optional custom action route is /auth/action. Hosted reset and verification links use Firebase's configured templates. No console templates or provider policies were changed.
3. Save a draft with a blank and a zero. Reload, complete onboarding, update the profile and sign out. Confirm the protected page redirects and a later sign-in returns to the dashboard with the saved values.
4. Request a reset at /forgot-password. Use the newest link and verify the previous password fails. New passwords must be 8–128 characters. No uppercase, lowercase, numeric or special character is required. The web forms and Firebase project enforce this policy. Existing accounts do not have to upgrade on sign-in.
5. With a separate test Google account, exercise the popup and consent. Test cancellation and account linking from a verified password profile. Verify subsequent sign-in returns to the same owner’s profile. Use only synthetic estimates.

No production deployment or billing changes were made. Before release, review provider quotas, email security settings, password policy, rate limiting and data lifecycle requirements. Account deletion, detailed privacy controls and the ledger are outside this implementation.
