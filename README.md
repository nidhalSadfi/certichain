# CertiChain

**Trust every certificate. Verify everything.**

CertiChain is a web application for issuing and verifying academic certificates. A university issues a diploma as a PDF, and the SHA-256 hash of that PDF is written to an Ethereum smart contract. Anyone can then check a diploma by QR code, certificate ID or by uploading the file, and gets one of five answers: valid, modified, revoked, invalid or not found.

![Landing page](docs/screenshots/landing.png)

| | |
|---|---|
| Smart contract | Solidity 0.8.28, OpenZeppelin, Hardhat, Ganache |
| Backend | Python 3.13, Django 5.2, Django REST Framework, web3.py, PyMuPDF, qrcode |
| Database | PostgreSQL 14 or newer |
| Frontend | HTML, CSS, JavaScript modules, Bootstrap 5 (no build step, no CDN) |
| Tests | Hardhat, Django test runner on a real chain, Playwright |

More detail: [technical documentation](docs/architecture.md) · [presentation guide and demo script](docs/presentation.md) · [progress checklist](docs/progress.md)

## Install (Windows)

You need [Python 3.12+](https://www.python.org/downloads/), [Node.js 20 or 22](https://nodejs.org/), [PostgreSQL 14+](https://www.postgresql.org/download/windows/) and Microsoft Edge or Chrome for the browser tests. PostgreSQL only has to be installed: the setup creates its own private database server on port 5433 and does not touch existing databases.

From the `certichain` folder:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
```

This installs the packages, writes a `.env` with random secrets, creates the database, starts Ganache, deploys the contract and applies the migrations. It is safe to run again.

## Run

The first time, with sample data:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\start.ps1 -Demo
```

Open <http://localhost:8000>. Later, leave out `-Demo`. `Ctrl+C` stops the website; this stops the database and blockchain too:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\stop.ps1
```

Certificates, accounts and the blockchain are kept in `.local/`, so everything is still there after a restart.

### Demo accounts

`-Demo` creates the accounts below with random passwords, saved in `.local/demo-accounts.json`.

| Username | Role | Page |
|---|---|---|
| `operator` | Platform operator, approves universities | <http://localhost:8000/admin/> |
| `carthage` | University administrator | <http://localhost:8000/login> |
| `amira@student.test` and three others | Student | <http://localhost:8000/login> |

## Everyday tasks

**Approve a new university.** Sign in to the admin site as `operator`, open Universities, tick the university, choose *Approve and authorize the wallet on the blockchain*, then Go.

**Activation and password emails.** In development they are printed in the server window. The university also sees a new student's activation link on screen. For real email, set `EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend` and the `EMAIL_HOST…` values in `.env`.

**Scan with a phone.** A phone cannot open `localhost`. In `.env`, set `PUBLIC_BASE_URL` to this PC's network address, for example `http://192.168.1.20:8000`, and add `192.168.1.20` to `DJANGO_ALLOWED_HOSTS`. Start with `start.ps1 -Lan`, then issue a **new** certificate: QR codes printed earlier keep the old address. Use the phone's own camera app, because browsers only allow a website to use the camera over https or on localhost.

**Sign with MetaMask.** MetaMask adds the CertiChain network by itself the first time it signs. Use any account made for testing: approval gives it play money for its fees. The local chain also has ready-made accounts, listed by:

```powershell
node contracts\scripts\wallets.js
```

Do not use account 0, which owns the registry. Register a university with *our own MetaMask wallet* and approve it. MetaMask then asks for confirmation on every issuance and revocation. These accounts hold play money only: never use them on a real network.

## Test

```powershell
powershell -ExecutionPolicy Bypass -File scripts\test.ps1
```

| Suite | Count | What it covers |
|---|---|---|
| Smart contract | 15 | Registration, duplicates, access control, retrieval, revocation |
| Backend and API | 76 | Accounts, roles, PDF validation, hashing, issuance, recovery, every verification result, privacy |
| Browser | 18 | The full demonstration scenario, camera scan, tampering, wallet signing, phone and tablet layouts |

The backend and browser tests start their own temporary blockchain and database, so demo data is never changed. To run one suite:

```powershell
cd contracts; npx hardhat test
```

```powershell
cd backend; .venv\Scripts\python manage.py test verification
```

```powershell
cd e2e; npx playwright test --headed
```

## Folders

```
certichain/
├─ contracts/            Solidity contract, deployment and Ganache scripts, contract tests
├─ backend/
│  ├─ config/            Settings, URLs, security headers, test runner
│  ├─ accounts/          Users, roles, sign-in, activation, passwords
│  ├─ universities/      University accounts, approval, wallets, demo data command
│  ├─ students/          Enrolments and invitations
│  ├─ certificates/      Issuance, PDF, hash, QR code, revocation
│  ├─ blockchain/        web3.py client, encrypted wallets, RPC endpoint for MetaMask
│  ├─ verification/      Public verification and its log
│  └─ dashboard/         Statistics and history
├─ frontend/public/      Pages, styles and scripts; talks to the backend only through /api/
├─ hosting/              Blockchain and start script for a free web host (with Dockerfile)
├─ e2e/                  Browser tests
├─ docs/                 Documentation, diagrams, screenshots
├─ scripts/              setup, start, stop, test
└─ .env.example          Every configuration value, explained
```

## If something goes wrong

| Message | Cause and fix |
|---|---|
| *PostgreSQL 14 or newer was not found* | Install it, or set `PG_BIN` to the `bin` folder of an existing installation. |
| *PostgreSQL did not start on port 5433* | Another program may use the port. Change `DB_PORT` in `.env`. Details are in `.local/postgres.log`. |
| *The blockchain network cannot be reached* | Ganache is not running. Run `start.ps1` again. Details are in `.local/ganache.err.log`. |
| MetaMask reports a wrong nonce | The local chain was reset. In MetaMask: Settings, Advanced, Clear activity tab data. |
| A download opens in a download manager | Programs such as Internet Download Manager intercept PDF downloads. The file is the same. |

**Start from zero.** Stop everything, delete `.local/`, `contracts/deployments/ganache.json` and `.env`, then run the setup again. Always delete them together: a database without its blockchain contains certificates that can no longer be verified.

## Host it for free

Live demonstration: <https://certichain-uam9.onrender.com> (the first visit can take a minute or more, see the limits below).

The website and its blockchain run in one container on [Render](https://render.com), and all data is in a [Neon](https://neon.com) PostgreSQL database. Render's free plan wipes the disk at every restart, so the chain writes each block to PostgreSQL and replays it when it starts (`hosting/chain.js`).

1. Create a Neon project and note its **direct** connection details (not the pooled ones).
2. On Render, create a web service from this repository: runtime Docker, instance type Free, health check path `/`.
3. Give it these environment variables. Use new random values, not those of your local `.env`.

| Variable | Value |
|---|---|
| `DB_HOST`, `DB_NAME`, `DB_USER`, `DB_PASSWORD` | From Neon |
| `DJANGO_SECRET_KEY`, `KEYSTORE_PASSPHRASE` | Long random texts |
| `REGISTRY_OWNER_PRIVATE_KEY` | A new Ethereum key that never holds real funds |
| `BLOCKCHAIN_CHAIN_ID` | Any unused number other than 1337 |
| `CLIENT_IP_HEADER` | `CF-Connecting-IP` |

The first start creates the tables and deploys the contract. Losing `REGISTRY_OWNER_PRIVATE_KEY`, `KEYSTORE_PASSPHRASE` or the database makes the hosted certificates unusable, so keep a copy.

To add the sample data, save the same variables in `.local/render.env` and run `backend/.venv/Scripts/python.exe scripts/seed_hosted.py https://your-site.onrender.com`. When the repository was added to Render by its public address, start updates by hand with **Manual Deploy**.

Limits of the free plans: the site sleeps after 15 minutes without visitors and needs a while to wake up; Render blocks SMTP, so emails only appear in its log.

## Production

This is an academic demonstration on a private Ganache chain, also when it is hosted. See [what a real deployment needs](docs/architecture.md#limits-and-what-a-real-deployment-needs).
