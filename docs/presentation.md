# Presentation guide

About 15 minutes: 7 of slides, 6 of demonstration, 2 of conclusion.

## Slides

1. **CertiChain.** Trust every certificate. Verify everything.
2. **The problem.** Diplomas are easy to edit and slow to check. Verification depends on emails, phone calls and someone answering.
3. **The idea.** Do not publish the diploma. Publish its fingerprint, signed by the university, where nobody can change it. *Show the landing page and change one letter of the sample diploma.*
4. **Who does what.** University, student, employer, operator. `diagrams/use-cases.png`
5. **Architecture.** `diagrams/architecture.png`. The blockchain decides; the database makes it searchable.
6. **Smart contract.** Four values per certificate, no personal data. Only the issuer can revoke. Nobody can edit.
7. **Issuance and verification.** `diagrams/sequence-issuance.png`, `diagrams/sequence-verification.png`
8. **Demonstration.**
9. **Security and tests.** 15 contract, 72 backend and 18 browser tests, on a real chain.
10. **Limits and next steps.** From the [technical documentation](architecture.md#limits-and-what-a-real-deployment-needs).

## Before the demonstration

- [ ] Run `scripts\start.ps1 -Demo` and check that the footer says *Blockchain connected*.
- [ ] Have the passwords from `.local/demo-accounts.json` ready, but not on the projected screen.
- [ ] Open two windows: one normal for the university, one private for the employer.
- [ ] Keep a PDF editor ready for the tampering step.
- [ ] Pause Internet Download Manager if it is installed, so that the PDF downloads normally.

## Demonstration script

| | Do | Say |
|---|---|---|
| 1 | Sign in as `carthage` | The university has an approved wallet |
| 2 | Students: register a new one, copy the activation link | The student chooses the password; the university never knows it |
| 3 | Issue certificate: fill in the form, submit | The PDF is created and hashed, and the hash is written to the contract |
| 4 | Point at the ID, hash, transaction and block | This is all the blockchain knows. There is no name in it |
| 5 | Private window: open the activation link, choose a password, download the PDF | The student owns and shares the diploma |
| 6 | Sign out, open the verification page, scan the QR code or type the ID | No account needed, and the name is shortened |
| 7 | Upload the downloaded PDF: **valid** | Same fingerprint |
| 8 | Edit the PDF, save it, upload it: **modified** | One change, and the whole fingerprint is different |
| 9 | As the university: revoke, with a reason | A new transaction. The issuance stays in the history |
| 10 | As the employer: reload. **Revoked** | Nobody had to be informed |

Without a PDF editor, this makes a tampered copy by adding one character to the end of the file (it still opens normally):

```powershell
Copy-Item diploma.pdf edited.pdf; Add-Content edited.pdf " "
```

If live conditions fail, `docs/screenshots/` contains every step, and `cd e2e; npx playwright test scenario --headed` replays the scenario automatically.

## Questions to expect

**Why not just a database?** The person who controls a database can change it without a trace. Here the university's signature and the time are public, and even the platform cannot alter them. The tests show it: changing the hash in the database does not change the verification result.

**Why not store the PDF on the blockchain?** It would be public forever, and expensive. A 32-byte hash is enough to recognise the document.

**Can someone find the diploma from the hash?** No. SHA-256 cannot be reversed, and each document contains a random ID, which also prevents guessing.

**What if the university's key is stolen?** The operator withdraws its authorization, so the thief can no longer issue. Certificates issued before remain verifiable, and wrong ones have to be examined.

**What if a university closes?** Its certificates stay verifiable as long as the network exists and the graduate keeps the PDF.

**Is it decentralised?** The contract is. This demonstration runs it on one local node, and the website itself is a central service. On a public network anyone could also check a hash directly against the contract.

**What does it cost?** Ganache is free. On a public network each registration and revocation is a paid transaction, and reading is free. A layer 2 network or registering many diplomas at once would lower the cost.
