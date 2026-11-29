# Test accounts (name + shared password): design

Date: 2026-11-29. Status: approved in conversation ("go with B", "yes go ahead with option 1").

## Intent
Each tester (Evin, the mentor, others) logs in and sees only their own
projects, starting empty. Test scaffolding only: after AICC integration,
AICC's login says who the user is and the name+password login is removed.

## Approaches
| Option | Trade-off | Picked |
|---|---|---|
| A. Personal access codes | real separation; Evin hands out codes, redeploy to add one | no |
| B. Name + shared password | ~2 h; anyone with the password can type another name | **yes** (trusted testers, throwaway) |
| C. Google sign-in | proper accounts; custom OAuth; thrown away by AICC | no |

## Design
- Login form: Name + Password. Name is trimmed, inner spaces collapsed, lower-cased;
  allowed `[a-z0-9 ._-]`, 1–40 chars. Cookie holds the name and an HMAC of
  (password, name), so a name can't be swapped without logging in again.
- All login code lives in `src/aicc_demo/web/test_login.py` and
  `web/src/components/LoginScreen.tsx`. The rest of the app calls only
  `current_user(request) -> str | None`. In AICC, that function reads AICC's
  user instead. Login is on only when `APP_PASSWORD` is set (AICC-sandbox
  ships it off).
- Projects get `owner`. With login on, list shows own projects; any other
  project returns 404 for every route. Duplicate-course and duplicate-name
  checks are per owner. Without login, `owner` is None and everything is shared (as today).
- PDFs filed under `<owner-slug>/<project-slug>/` when there is an owner.
- Existing cloud projects get owner `evin` (one-off Firestore update).
- UI: sidebar shows "Signed in as <name>" and Log out (`POST /api/logout`).
- Known gap (future-improvements): name is not a secret.

## Left to the builder
UI copy and styling, test layout.
