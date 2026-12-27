require("dotenv").config({ path: require("path").join(__dirname, "..", ".env"), quiet: true });
require("@nomicfoundation/hardhat-toolbox");

const { BLOCKCHAIN_RPC_URL, BLOCKCHAIN_CHAIN_ID, REGISTRY_OWNER_PRIVATE_KEY } = process.env;

module.exports = {
  solidity: {
    version: "0.8.28",
    // "paris" keeps the bytecode compatible with Ganache.
    settings: { optimizer: { enabled: true, runs: 200 }, evmVersion: "paris" },
  },
  networks: {
    ganache: {
      url: BLOCKCHAIN_RPC_URL || "http://127.0.0.1:8545",
      chainId: Number(BLOCKCHAIN_CHAIN_ID || 1337),
      accounts: REGISTRY_OWNER_PRIVATE_KEY ? [REGISTRY_OWNER_PRIVATE_KEY] : [],
    },
  },
};
