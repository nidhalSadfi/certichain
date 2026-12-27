# Progress checklist

| Phase | Status |
|---|---|
| 1. Analysis and design: requirements, architecture, database, UML, contract structure | Done |
| 2. Blockchain: Ganache, contract, tests, deployment | Done |
| 3. Backend: PostgreSQL, accounts and roles, APIs, hashing, blockchain integration | Done |
| 4. Frontend: 14 pages, both dashboards, public verification | Done |
| 5. Integration and tests: end-to-end scenario, tampering, revocation | Done |
| 6. Documentation and presentation | Done |
| 7. Free hosting on Render and Neon: <https://certichain-uam9.onrender.com> | Done |

## Not verified

- **The real MetaMask extension.** The automated tests replace it with a stand-in that offers the same interface and really signs transactions. The flow through the extension's own windows has to be tried by hand once.
- **A physical phone.** Phone layouts and camera scanning are tested in a desktop browser with a simulated screen and camera.
- **Real email delivery.** Messages are printed or written to files. An SMTP server has not been tried.
- **Other systems.** The scripts are for Windows. The hosted container was run on Linux with the limits of Render's free plan (512 MB, 0.1 CPU): certificates stayed valid after the container was destroyed and recreated. macOS was not tried.
