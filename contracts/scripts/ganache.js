// Starts the local blockchain. Chain data is kept in .local/chain, so certificates survive a restart.
const path = require("path");
const root = path.join(__dirname, "..", "..");
require("dotenv").config({ path: path.join(root, ".env"), quiet: true });
const ganache = require("ganache");

const mnemonic = process.env.GANACHE_MNEMONIC;
if (!mnemonic) {
  console.error("GANACHE_MNEMONIC is missing. Run scripts/setup.ps1 first.");
  process.exit(1);
}
const chainId = Number(process.env.BLOCKCHAIN_CHAIN_ID || 1337);
const port = Number(new URL(process.env.BLOCKCHAIN_RPC_URL || "http://127.0.0.1:8545").port || 8545);

const server = ganache.server({
  chain: { chainId, networkId: chainId },
  // GANACHE_IN_MEMORY=1 gives automated tests a throwaway chain.
  database: process.env.GANACHE_IN_MEMORY === "1" ? {} : { dbPath: path.join(root, ".local", "chain") },
  // Accounts are locked: every transaction must be signed by its key holder.
  wallet: { mnemonic, totalAccounts: 10, defaultBalance: 1000, lock: true },
  logging: { quiet: true },
});

server.listen(port, "127.0.0.1", (error) => {
  if (error) {
    console.error(error.message);
    process.exit(1);
  }
  console.log(`Ganache listening on http://127.0.0.1:${port} (chain ID ${chainId})`);
});

for (const signal of ["SIGINT", "SIGTERM"]) {
  process.on(signal, async () => {
    await server.close();
    process.exit(0);
  });
}
