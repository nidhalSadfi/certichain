// Prints the Ganache development accounts, for importing one into MetaMask.
// These keys only control play money on your local chain.
require("dotenv").config({ path: require("path").join(__dirname, "..", "..", ".env"), quiet: true });
const { HDNodeWallet, Mnemonic } = require("ethers");

const mnemonic = Mnemonic.fromPhrase(process.env.GANACHE_MNEMONIC);
for (let i = 0; i < 10; i++) {
  const wallet = HDNodeWallet.fromMnemonic(mnemonic, `m/44'/60'/0'/0/${i}`);
  console.log(`${i}  ${wallet.address}  ${wallet.privateKey}${i === 0 ? "  (registry owner, do not give to a university)" : ""}`);
}
