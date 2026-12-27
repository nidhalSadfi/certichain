// Actions on certificates shared by several pages.
import { post } from "./api.js";
import { sendTransaction } from "./wallet.js";

/**
 * Run an action that writes to the blockchain. When the university signs with its own wallet the API answers
 * with a transaction: have it signed, then report its hash so the server can check the result on the chain.
 */
export async function chainAction(certificateId, action, body = {}, onSign = () => {}) {
  const path = `certificates/${certificateId}/${action}/`;
  const answer = await post(path, body);
  return answer.transaction ? finish(path, body, answer.transaction, onSign) : answer.certificate;
}

export async function finish(path, body, transaction, onSign = () => {}) {
  onSign();
  const transaction_hash = await sendTransaction(transaction);
  return (await post(path, { ...body, transaction_hash })).certificate;
}

export function parseCertificateId(text) {
  const match = text.trim().match(/[0-9a-f]{8}-?[0-9a-f]{4}-?[0-9a-f]{4}-?[0-9a-f]{4}-?[0-9a-f]{12}/i);
  if (!match) return null;
  return match[0].replaceAll("-", "").toLowerCase().replace(/^(.{8})(.{4})(.{4})(.{4})(.{12})$/, "$1-$2-$3-$4-$5");
}
