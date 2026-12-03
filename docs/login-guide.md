# How to open HRC and log in

Step-by-step guide to start the sign-in service (Keycloak), open the HRC web app and log in with
two-factor authentication (MFA). Run every command from the repo root (`hrc-platform/`).

## Links at a glance

| What | Link | Log in as |
|---|---|---|
| HRC web app (Docker) | http://localhost:3000 | a test user (see below) |
| HRC web app (`npm run dev`) | http://localhost:5173 | a test user |
| Keycloak admin console | https://localhost:8443/admin | `admin` |

## Before you start

1. **Docker Desktop** is installed and running.
2. **An authenticator app on your phone**: Google Authenticator, Microsoft Authenticator or FreeOTP (all free).
3. **A `.env` file** in the repo root. If you don't have one:
   ```powershell
   Copy-Item .env.example .env
   ```
   Open `.env` and fill in:
   ```
   KEYCLOAK_ADMIN_PASSWORD=<choose a password for the admin console>
   HRC_TEST_USER_PASSWORD=<choose a password for the test users>
   ```
   Put real values only in `.env` (git ignores it). Never put them in `.env.example`, which is committed.

## Step 1: Start Keycloak (sign-in service)

```powershell
docker compose --project-directory . -f docker/keycloak/compose.yaml up -d --wait
```

Wait until it prints **Healthy** (about 30 seconds the first time).

## Step 2: Start the web app

```powershell
docker compose -f frontend/docker-compose.yml up -d --build
```

Or, if you have Node.js 20+ installed: `cd frontend`, `npm install`, `npm run dev`.

## Step 3: Open the app

Open **http://localhost:3000** (or http://localhost:5173 if you used `npm run dev`).
You'll see the HRC sign-in page. Click **Sign in with Keycloak**.

## Step 4: Log in (first time: set up MFA)

1. On the Keycloak page, enter a **username** from the table below and the password you set as
   `HRC_TEST_USER_PASSWORD` in `.env`.
2. The first time, you'll see **Mobile Authenticator Setup** with a QR code:
   1. Open your authenticator app and scan the QR code. Can't scan? Click *Unable to scan?* and type the key instead.
   2. Enter the **6-digit code** the app shows.
   3. Give the device a name (e.g. `my phone`) and click **Submit**.
3. You're in. Your name and role are shown at the bottom of the sidebar.

| Username | Role | Pages you can open |
|---|---|---|
| `commander` | Regional Incident Commander | Network, Alerts, Dispatch, Approvals |
| `hospitalmanager` | Hospital Manager | Network, Alerts, Approvals |
| `icuconsultant` | ICU Consultant | Network, Alerts, Approvals |
| `dispatcher` | Ambulance Dispatcher | Network, Alerts, Dispatch |
| `bedmanager` | Bed Manager | Network, Alerts |

Each user sets up MFA on their own first login.

## Step 5: Log in again (every time after)

1. Click **Log out** at the bottom of the sidebar.
2. Click **Sign in with Keycloak**, then enter your username and password.
3. Enter the **current 6-digit code** from your authenticator app (it changes every 30 seconds).

To try a different user, use a private/incognito window, or log out first.

## Admin console (manage users, reset MFA)

1. Open **https://localhost:8443/admin**. The browser warns about the certificate (it's self-signed
   for local use): click **Advanced → Continue to localhost**.
2. Log in as `admin` with the `KEYCLOAK_ADMIN_PASSWORD` from `.env`.
3. In the left sidebar click **Manage realms**, then **hrc**. This is the app's realm; *master* is Keycloak's own.
4. Useful pages:
   - **Users**: the test users. Click **Search** or type `*` if the list looks empty.
   - **Realm roles**: the five HRC roles.
   - **Authentication**: `hrc browser with MFA` should say *Used by: Browser flow*.

**Someone lost their phone?** Go to **Users** → the user → **Credentials**, find the **otp** entry and
click **⋮ → Delete**. They scan a new QR code on their next login.

## Troubleshooting

| Problem | Fix |
|---|---|
| `required variable ... is missing a value` | The passwords are missing from `.env` (not `.env.example`). See *Before you start*. |
| Page at :3000 or :5173 doesn't load | The web app isn't running. Do Step 2. |
| "Could not reach the sign-in service (Keycloak)" | Keycloak isn't running. Do Step 1. |
| Login asks for no code / no QR | Your Keycloak was created before MFA was added. Recreate it (this deletes local Keycloak data, which is reloaded from the realm file): `docker compose --project-directory . -f docker/keycloak/compose.yaml down -v`, then Step 1 again. |
| "Invalid authenticator code" | Use the code currently shown (they change every 30 s). Check your phone's clock is set automatically. |
| "Account is temporarily disabled" | Too many wrong attempts in a short time. Wait 1 minute and try again. |
| "Your account has no HRC role" | The user has no HRC role. In the admin console: Users → user → **Role mapping** → assign one. |
| Can't find the `hrc` realm in the admin console | Click **Manage realms** at the top of the left sidebar, then **hrc**. |

## Stop everything

```powershell
docker compose -f frontend/docker-compose.yml down
docker compose --project-directory . -f docker/keycloak/compose.yaml down
```

(`down` keeps users and MFA set-ups; `down -v` deletes them.)
