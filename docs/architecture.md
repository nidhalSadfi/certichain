# CertiChain technical documentation

1. [Requirements](#requirements)
2. [Architecture](#architecture)
3. [Smart contract](#smart-contract)
4. [Issuing a certificate](#issuing-a-certificate)
5. [Verifying a certificate](#verifying-a-certificate)
6. [Database](#database)
7. [REST API](#rest-api)
8. [Security](#security)
9. [Limits and what a real deployment needs](#limits-and-what-a-real-deployment-needs)

## Requirements

**Functional.** Universities register, are approved, register students, issue certificates from an uploaded or generated PDF, search them, revoke them and see statistics. Students activate an account, then view, download and share their own certificates. Anyone verifies a certificate by QR code, ID or document, without an account.

**Non-functional.** No personal data on the blockchain or in public answers; private keys never in the frontend or source control; a certificate is never reported valid when a check could not be made; usable on phones, tablets and computers; every important behaviour covered by an automated test.

![Use cases](diagrams/use-cases.png)

The brief names three roles. A fourth, the **platform operator**, was needed: someone has to decide that a wallet really belongs to a university. The operator approves universities in the admin site, which authorizes their wallet in the contract. The operator cannot issue or revoke certificates; the contract refuses it.

## Architecture

![Architecture](diagrams/architecture.png)

| Decision | Reason |
|---|---|
| The blockchain is the source of truth, PostgreSQL a searchable copy | A certificate only becomes `ISSUED` or `REVOKED` in the database after the contract's event was read back. Public verification reads the contract each time. |
| `web3.py` is the application's only blockchain library | One integration to understand and test. For MetaMask, the server prepares the transaction and the browser passes it on, so the frontend needs no blockchain library. Hardhat's deployment script and contract tests use Ethers.js. |
| Two kinds of wallet | *Managed*: an encrypted key on the server, simplest for a demonstration. *External*: MetaMask, where the university alone controls its key. Both use the same contract functions. |
| Frontend made of static files using `/api/` | Clear separation. Django serves the files from the same address, so secure session cookies work without storing tokens in the browser. |

Class diagram:

![Classes](diagrams/classes.png)

## Smart contract

[`CertificateRegistry.sol`](../contracts/contracts/CertificateRegistry.sol) stores four values per certificate: document hash, issuer address, issue time and revocation time. The certificate ID is the 16 bytes of its UUID.

| Function | Who | Effect |
|---|---|---|
| `authorizeUniversity`, `deauthorizeUniversity` | Contract owner | Give or withdraw the right to issue |
| `registerCertificate(id, hash)` | Authorized university | Records a certificate; refuses a repeated ID or document |
| `revokeCertificate(id)` | The university that issued it | Permanent revocation |
| `getCertificate(id)` | Anyone | Hash, issuer, dates, revocation |
| `verifyCertificate(id, hash)` | Anyone | `NotFound`, `Valid`, `HashMismatch` or `Revoked` |
| `isRegistered`, `isRevoked`, `certificateIdOf` | Anyone | Single lookups |

Events: `CertificateRegistered`, `CertificateRevoked`, `UniversityAuthorized`, `UniversityDeauthorized`. Ownership uses OpenZeppelin's `Ownable2Step`, so it cannot be transferred to a mistyped address. There is no function to edit or delete a certificate.

## Issuing a certificate

![Issuance sequence](diagrams/sequence-issuance.png)

Writing to a database and to a blockchain cannot be one atomic operation, so each step can be repeated safely:

| Interrupted when | State | Recovery |
|---|---|---|
| The blockchain is down before starting | Nothing is created | Try again later |
| The contract refuses the transaction | `FAILED` with the reason | Retry or discard |
| Sent, but the answer is lost | `PENDING` with its transaction hash | Retry waits for the same transaction; it is not sent twice |
| MetaMask signed, but the browser closed | `PENDING` | Retry finds the entry in the contract's event log |

A certificate in `PENDING` or `FAILED` is never shown to the student and verifies as invalid.

## Verifying a certificate

![Verification sequence](diagrams/sequence-verification.png)

An existing ID proves nothing by itself. The result is **valid** only if every check passes:

1. The ID is registered in the contract.
2. The issuer's address is the wallet of the university shown.
3. The contract does not show it as revoked.
4. The SHA-256 of the document equals the registered hash, compared by the contract.

| Result | Meaning |
|---|---|
| `VALID` | All checks passed |
| `TAMPERED` | The document's hash differs |
| `REVOKED` | Withdrawn, whatever the document |
| `INVALID` | Never confirmed on the blockchain, unknown to the platform, signed by another wallet, or no document left to compare |
| `NOT_FOUND` | Unknown to the platform and the blockchain |

If the blockchain cannot be reached, the API answers `503` and the page says the check was not completed. It never guesses.

**ID or document?** Checking an ID compares the copy held by the platform. It shows that the record is genuine, not that the PDF someone received is the same file. The result page says so and asks for the PDF.

## Database

![Database](diagrams/database.png)

Main rules enforced by PostgreSQL itself:

- One reference number per university, one student reference per university, one certificate per document hash.
- An `ISSUED` or `REVOKED` certificate must have a transaction hash and an issue date.
- An `APPROVED` university must have a wallet address, in the right format.
- Rows that others depend on cannot be deleted.

Additions to the brief's list: `holder_name` keeps the name as printed when issued, `block_number` and `failure_reason` support the history and retries, and one user can be enrolled at several universities.

## REST API

JSON over HTTP, session cookie authentication. Unsafe requests need the `X-CSRFToken` header.

| Method and path | Access | Purpose |
|---|---|---|
| `POST /api/auth/register/` | Public | Register a university |
| `POST /api/auth/login/`, `POST /api/auth/logout/` | Public, signed in | Session |
| `GET /api/auth/session/` | Public | Who is signed in |
| `GET PATCH /api/auth/me/` | Signed in | Own profile |
| `POST /api/auth/change-password/` | Signed in | |
| `POST /api/auth/request-link/`, `POST /api/auth/set-password/` | Public | Activation and password reset |
| `GET /api/universities/` | Public | Approved universities and their wallets |
| `GET /api/universities/me/` | University | |
| `GET POST /api/students/`, `GET PATCH /api/students/{id}/` | Approved university | Own students. `?search=` |
| `POST /api/students/{id}/invite/` | Approved university | New activation link |
| `GET /api/certificates/` | University, student | `?search= &status= &student= &graduated_from= &graduated_to= &ordering= &page=` |
| `POST /api/certificates/` | Approved university | Issue. Multipart, optional `document` |
| `GET /api/certificates/{uuid}/` | Its university, its student | Details |
| `GET …/document/`, `GET …/qr/`, `GET …/chain/` | Same | PDF, QR code, live blockchain entry |
| `POST …/register/` | Its university | Retry, or confirm with `transaction_hash` |
| `POST …/revoke/` | Its university | `reason`, and `transaction_hash` to confirm |
| `DELETE /api/certificates/{uuid}/` | Its university | Only if never registered |
| `GET /api/verification/{uuid}/` | Public | Verify the platform's copy |
| `POST /api/verification/{uuid}/` | Public | Verify an uploaded `document` |
| `GET /api/dashboard/university/`, `GET /api/dashboard/history/` | University | Statistics, history |
| `GET /api/dashboard/student/` | Student | |
| `GET /api/blockchain/status/` | Public | Network state |

For a university with its own wallet, issue and revoke answer with an unsigned `transaction`. The browser has it signed, then repeats the call with the `transaction_hash`.

## Security

| Threat | Protection |
|---|---|
| Forged certificate | Only authorized wallets can register; the issuer is compared with the university shown |
| Edited document | SHA-256 compared with the blockchain |
| Altered database or storage | Verification uses the contract's hash and revocation, not the database's |
| Stolen passwords | Salted scrypt hashes, 10 characters minimum, common passwords refused, 10 sign-in attempts per minute |
| Account guessing | Sign-in and reset answers are the same for known and unknown accounts |
| Access to someone else's data | Queries are limited to the owner; anything else answers 404 |
| SQL injection | Django ORM only |
| Cross-site scripting | Text is inserted as text; a content security policy allows only this site's scripts |
| Cross-site request forgery | CSRF token on every state-changing request, `SameSite` cookies |
| Malicious uploads | Size, page count and real PDF structure checked; encrypted files, scripts and embedded files refused; original file names ignored |
| Private documents exposed | Stored in the database without any address, read only through a permission check |
| Private key leaks | University keys encrypted in the database with a passphrase that is only in `.env`; `.env` is excluded from Git; keys are never logged or returned |
| Personal data | Public results shorten the name; student ID, email, reference and revocation reason are never shown. Verification logs hold nothing about the visitor |

## Limits and what a real deployment needs

**Limits of the approach**

- A blockchain proves that a university registered a document, not that the content was true. A dishonest university can register a false diploma.
- Trust starts with the operator who links a wallet to a university.
- Any change to the file, even re-saving it, gives a different hash. Graduates must share the original PDF.
- Hashes and dates stay on the chain permanently. They contain no personal data, but this should be part of a privacy assessment.
- Ganache runs on one computer, or in one container when hosted. It demonstrates the mechanism, not the decentralisation of a real network: whoever controls that server and its database could restart the chain with a different history.

**Before real use**

- Deploy to a public or consortium Ethereum network and have the contract audited.
- Keep the owner key and managed university keys in a hardware or cloud key service, or require external wallets. The owner should be a multi-signature wallet.
- Serve over https with `DJANGO_DEBUG=false` and Gunicorn, as the `Dockerfile` does. An https `PUBLIC_BASE_URL` turns on secure cookies, HSTS and the redirect.
- Use a shared cache such as Redis, so that rate limits hold across several server processes.
- Add two-factor sign-in for universities, encrypted backups, monitoring and an antivirus scan of uploads.
- On a public network confirmations take longer than the 30 seconds allowed here: move that wait to a background task.
