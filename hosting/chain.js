// The blockchain for a host that wipes its disk (Render's free plan).
//
// Ganache runs in memory. Each block's signed transactions are written to PostgreSQL before the sender gets an
// answer, and replayed in the same order with the same timestamps at the next start. Transactions are replayed with
// their original signatures, so the journal cannot be used to invent one for a wallet whose key is unknown.
const fs = require("fs");
const http = require("http");
const { Transaction, Wallet, getCreateAddress } = require("ethers");
const ganache = require("ganache");
const { Client } = require("pg");

const env = (name) => {
  if (!process.env[name]) throw new Error(`${name} is not set`);
  return process.env[name];
};
const chainId = Number(env("BLOCKCHAIN_CHAIN_ID"));
const port = Number(new URL(env("BLOCKCHAIN_RPC_URL")).port);
const owner = new Wallet(env("REGISTRY_OWNER_PRIVATE_KEY"));
const artifact = JSON.parse(fs.readFileSync(env("CONTRACT_ARTIFACT"), "utf8"));

const provider = ganache.provider({
  chain: { chainId, networkId: chainId },
  // One funded account: the registry owner. Keys stay outside the node.
  wallet: { accounts: [{ secretKey: owner.privateKey, balance: "0x" + (10n ** 24n).toString(16) }], lock: true },
  logging: { quiet: true },
});
const call = (method, ...params) => provider.request({ method, params });

/** A new connection for each use: they are rare, and an open one would keep a serverless database awake. */
async function withDatabase(work) {
  const client = new Client({
    host: env("DB_HOST"),
    port: Number(process.env.DB_PORT || 5432),
    user: env("DB_USER"),
    password: env("DB_PASSWORD"),
    database: env("DB_NAME"),
    ssl: process.env.PGSSLMODE === "verify-full",
    connectionTimeoutMillis: 20000,
    query_timeout: 20000,
  });
  await client.connect();
  try {
    return await work(client);
  } finally {
    await client.end();
  }
}

/** Rebuild the signed bytes of a mined transaction, and check that they really give the same hash. */
function signedBytes(mined) {
  const transaction = Transaction.from({
    type: Number(mined.type || 0),
    chainId,
    nonce: Number(mined.nonce),
    to: mined.to,
    value: BigInt(mined.value),
    data: mined.input,
    gasLimit: BigInt(mined.gas),
    ...(Number(mined.type || 0) === 2
      ? { maxFeePerGas: BigInt(mined.maxFeePerGas), maxPriorityFeePerGas: BigInt(mined.maxPriorityFeePerGas) }
      : { gasPrice: BigInt(mined.gasPrice) }),
    ...(mined.accessList ? { accessList: mined.accessList } : {}),
    signature: { r: pad(mined.r), s: pad(mined.s), v: BigInt(mined.v) },
  });
  if (transaction.hash !== mined.hash) throw new Error(`Cannot rebuild transaction ${mined.hash}`);
  return transaction.serialized;
}
const pad = (value) => "0x" + BigInt(value).toString(16).padStart(64, "0");

let journaled = 0;

async function journalNewBlocks() {
  const latest = Number(await call("eth_blockNumber"));
  if (latest === journaled) return;
  const rows = [];
  for (let number = journaled + 1; number <= latest; number++) {
    const block = await call("eth_getBlockByNumber", "0x" + number.toString(16), true);
    rows.push([number, Number(block.timestamp), JSON.stringify(block.transactions.map(signedBytes))]);
  }
  await withDatabase(async (client) => {
    await client.query("BEGIN");
    // The block number is the primary key, so two instances can never write competing histories.
    for (const row of rows) {
      await client.query("INSERT INTO blockchain_chainblock (number, timestamp, transactions) VALUES ($1, $2, $3)", row);
    }
    await client.query("COMMIT");
  });
  journaled = latest;
}

async function replay() {
  const { rows } = await withDatabase((client) =>
    client.query("SELECT number, timestamp, transactions FROM blockchain_chainblock ORDER BY number")
  );
  if (!rows.length) return;
  await call("evm_setTime", Number(rows[0].timestamp) * 1000);
  await call("miner_stop");
  for (const row of rows) {
    const hashes = [];
    for (const signed of row.transactions) hashes.push(await call("eth_sendRawTransaction", signed));
    await call("evm_mine", { timestamp: Number(row.timestamp), blocks: 1 });
    const block = await call("eth_getBlockByNumber", "latest", false);
    if (Number(block.number) !== Number(row.number) || Number(block.timestamp) !== Number(row.timestamp)
        || block.transactions.join() !== hashes.join()) {
      throw new Error(`Block ${row.number} does not replay to the same result`);
    }
  }
  await call("miner_start");
  await call("evm_setTime", Date.now());
  journaled = rows.length;
}

/** The registry is always the owner's first transaction, so its address follows from the owner's key. */
async function publishContract() {
  const address = getCreateAddress({ from: owner.address, nonce: 0 });
  if (journaled === 0) {
    const signed = await owner.signTransaction({
      type: 2,
      chainId,
      nonce: 0,
      data: artifact.bytecode,
      gasLimit: 5_000_000,
      maxFeePerGas: 10n ** 10n,
      maxPriorityFeePerGas: 10n ** 9n,
    });
    await call("eth_sendRawTransaction", signed);
    await journalNewBlocks();
  }
  if ((await call("eth_getCode", address, "latest")) === "0x") throw new Error("The registry contract is missing");
  fs.writeFileSync(env("DEPLOYMENT_FILE"), JSON.stringify({ address, chainId, owner: owner.address, abi: artifact.abi }));
  return address;
}

function answer({ id = null, method, params = [] }) {
  return provider.request({ method, params }).then(
    (result) => ({ jsonrpc: "2.0", id, result }),
    (error) => ({ jsonrpc: "2.0", id, error: { code: error.code ?? -32000, message: error.message, data: error.data } })
  );
}

let queue = Promise.resolve();

/** Transactions go one at a time. One that cannot be journaled must not be believed: stop, and restart without it. */
function send(request) {
  const result = queue.then(async () => {
    const response = await answer(request);
    await journalNewBlocks();
    return response;
  });
  queue = result.catch((error) => {
    console.error("Could not save a block, restarting the chain:", error.message);
    process.exit(1);
  });
  return result;
}

function serve() {
  const server = http.createServer(async (request, response) => {
    try {
      const chunks = [];
      for await (const chunk of request) chunks.push(chunk);
      const body = JSON.parse(Buffer.concat(chunks).toString());
      const handle = (item) => (item.method === "eth_sendRawTransaction" ? send(item) : answer(item));
      const result = Array.isArray(body) ? await Promise.all(body.map(handle)) : await handle(body);
      response.setHeader("Content-Type", "application/json");
      response.end(JSON.stringify(result));
    } catch {
      response.statusCode = 400;
      response.end();
    }
  });
  server.listen(port, "127.0.0.1");
}

(async () => {
  const started = Date.now();
  await replay();
  const address = await publishContract();
  serve();
  console.log(`Chain ${chainId} ready at block ${journaled}, registry ${address} (${Date.now() - started} ms)`);
})().catch((error) => {
  console.error(error.message);
  process.exit(1);
});
