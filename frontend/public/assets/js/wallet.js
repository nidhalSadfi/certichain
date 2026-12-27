// Browser wallet (MetaMask). The backend prepares each transaction; the wallet shows it, signs it and sends it.
// The university's private key never leaves the wallet.

export const hasWallet = () => Boolean(window.ethereum);

async function selectNetwork(chainId) {
  const { ethereum } = window;
  if ((await ethereum.request({ method: "eth_chainId" })).toLowerCase() === chainId.toLowerCase()) return;
  try {
    await ethereum.request({ method: "wallet_switchEthereumChain", params: [{ chainId }] });
  } catch (error) {
    if (error.code !== 4902) throw error; // 4902: the wallet does not know this network yet
    await ethereum.request({
      method: "wallet_addEthereumChain",
      params: [
        {
          chainId,
          chainName: "CertiChain demo network",
          rpcUrls: [new URL("/api/blockchain/rpc/", location.origin).href],
          nativeCurrency: { name: "Test Ether", symbol: "ETH", decimals: 18 },
        },
      ],
    });
  }
}

function explain(error) {
  if (error.code === 4001) return new Error("You declined the request in your wallet. Nothing was recorded.");
  if (error.code === -32002) return new Error("Your wallet already has a request open. Open MetaMask to answer it.");
  return new Error(error.message || "The wallet could not send the transaction.");
}

/** Ask for the user's address, for the registration form. */
export async function connect() {
  if (!hasWallet()) throw new Error("MetaMask was not found in this browser.");
  try {
    return (await window.ethereum.request({ method: "eth_requestAccounts" }))[0];
  } catch (error) {
    throw explain(error);
  }
}

/** Sign and send a prepared transaction. Returns its hash. */
export async function sendTransaction({ chainId, ...transaction }) {
  if (!hasWallet()) throw new Error("This university signs with MetaMask, which was not found in this browser.");
  try {
    const accounts = await window.ethereum.request({ method: "eth_requestAccounts" });
    if (!accounts.some((account) => account.toLowerCase() === transaction.from.toLowerCase())) {
      throw new Error(`Select the university's account ${transaction.from} in MetaMask, then try again.`);
    }
    await selectNetwork(chainId);
    return await window.ethereum.request({ method: "eth_sendTransaction", params: [transaction] });
  } catch (error) {
    throw explain(error);
  }
}
