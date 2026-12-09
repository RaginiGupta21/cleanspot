# Authentication and authorisation design

**Authentication** answers "who are you?". **Authorisation** answers "what are you allowed to do?". CleanSpot keeps them separate:
`services/auth.py` handles the first, `services/rbac.py` the second.

## 1. The five kinds of user

| Role | How the account is created | Purpose |
|---|---|---|
| Guest | none (not signed in) | Browse public pages, report and confirm anonymously |
| Citizen | self-registration (username and password only) | Optional: see own reports, stable daily limit |
| Analyst | created by an administrator | Analytics, model training, anonymised exports |
| Government authority | created by an administrator, with an organisation name | Record official responses with references |
| Administrator | the first one from the command line, later ones by an administrator | Moderation, accounts, audit log |

Government, analyst and administrator accounts can never be self-registered. This is deliberate: anyone can claim to be "the municipality".

## 2. Authentication (proving identity)

```
Sign in form --> auth.authenticate(username, password)
                   |-- unknown user?  -> hash a dummy password anyway (same timing), log it, generic error
                   |-- account locked? -> log it, "try again in 15 minutes"
                   |-- wrong password / deactivated -> count the failure; lock after 5; generic error
                   `-- correct -> reset counter, record last sign-in, write audit row, return an Actor(role, org)
```
- **Passwords** are stored only as PBKDF2-HMAC-SHA256 hashes (200,000 iterations, random 16-byte salt per user), compared in constant time.
- **Password policy:** minimum length by role (citizen 8, analyst and government 10, admin 12), common passwords and "same as username" rejected.
- **Generic errors:** the message never says whether the username exists.
- **Lockout:** stored in the database per account (5 failures, 15 minutes), so refreshing the page does not reset it. Failures are committed before the error is raised (a bug caught by a unit test: the counter was first rolled back with the transaction).
- **Sessions:** the signed-in Actor lives in Streamlit's per-tab session state and expires after 30 minutes without activity.
- **Temporary passwords:** accounts created or reset by an administrator must set a new password before anything else (navigation is limited to the Account page).
- **No email, so recovery is different:** a citizen receives a one-time recovery code at sign-up (shown once, stored only as a hash). Using it resets the password and issues a new code. Staff ask an administrator to reset their password.
- **Guests** get a random per-session token. Only its salted HMAC is stored, used for rate limits and one-vote-per-report. Signed-in accounts use a stable key derived from the account id, so limits persist across visits.

## 3. Authorisation (what each role may do)

| Action | Guest | Citizen | Analyst | Government | Admin |
|---|---|---|---|---|---|
| Submit a report | Yes | Yes |  |  |  |
| Confirm or dispute a report | Yes | Yes |  |  |  |
| See my own reports |  | Yes |  |  |  |
| View analytics and model results |  |  | Yes | Yes | Yes |
| Recompute hotspots and priorities |  |  | Yes |  | Yes |
| Train the prediction model |  |  | Yes |  | Yes |
| Export anonymised data |  |  | Yes |  | Yes |
| Verify, reject or resolve reports |  |  |  |  | Yes |
| Record official authority responses |  |  |  | Yes |  |
| Record that a report was forwarded |  |  |  | Yes | Yes |
| Create and manage staff accounts |  |  |  |  | Yes |
| Read the audit log |  |  |  |  | Yes |
| Manage own account and password |  | Yes | Yes | Yes | Yes |

### Separation of duties (the rules that protect trust)
1. **Staff cannot report or confirm problems.** Community evidence stays separate from institutional action. A staff member who wants to report uses a guest session or a citizen account.
2. **Only government accounts can record that an authority acknowledged, acted or cleared a problem.** An administrator may record only "forwarded" (something the administrator really did). So an administrator cannot fabricate official action.
3. **Every official response needs a reference** (ticket, letter number, email date) and is shown publicly with the organisation name.
4. **Only administrators moderate** (verify, reject, resolve) and manage accounts. An administrator cannot deactivate their own account or the last active administrator.
5. **Analysts cannot change report state.** They read, analyse, run analytics and export anonymised data.

### Where it is enforced (defence in depth)
| Layer | What it does |
|---|---|
| Navigation (`app.py`) | pages a role cannot use are not shown |
| Page guard (`guard()`) | a restricted page stops with a message if reached anyway |
| **Service layer (`require()`)** | **the real control**: every sensitive function checks the actor's permission, so a missing UI check cannot grant access |
| Database | CHECK constraints on roles, response types, statuses |

## 4. Audit log
Append-only table `audit_log`: sign-ins, failures, lockouts, password changes and resets, account creation and deactivation, moderation,
official responses, analytics runs, model training and exports (who, role, action, target, time). Administrators read it in Administration > Audit log.

## 5. Threats considered and known limits
| Concern | Handling or limit |
|---|---|
| Password guessing | per-account lockout, slow hashing, generic errors |
| Someone pretending to be government | no self-registration for staff; responses carry organisation and reference |
| Privilege escalation through the UI | permission checks live in services, not only in pages |
| Stolen database | passwords and recovery codes are hashed; reporter identities are salted HMACs |
| Lockout abuse | an attacker can lock a known username for 15 minutes (the usual trade-off) |
| **Session lost on browser refresh** | Streamlit keeps state per tab. Refreshing or opening a deep link signs you out. Click the sidebar links instead |
| No multi-factor authentication, no email verification | acceptable for a student pilot; for production put the app behind OIDC (`st.login`) or a reverse proxy with SSO and add MFA |
| HTTPS | provided by the hosting platform; do not expose the app over plain HTTP |
| Demo accounts | `scripts/create_demo_users.py` creates public credentials for local demos only and refuses when `CLEANSPOT_ENV=production` |
