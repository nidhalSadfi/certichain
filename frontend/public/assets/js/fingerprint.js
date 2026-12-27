// Draws a SHA-256 hash as a 16 x 4 grid, one cell per hexadecimal digit, so two hashes can be compared at a glance.
import { el } from "./dom.js";

/** Cells that differ from `reference` are marked. */
export function fingerprint(hash, reference = hash) {
  const different = [...hash].filter((digit, i) => digit !== reference[i]).length;
  const label = different ? `Hash fingerprint, ${different} of 64 digits differ` : "Hash fingerprint";
  const grid = el("div.fingerprint", { role: "img", "aria-label": label });
  [...hash].forEach((digit, i) => {
    const cell = el(digit === reference[i] ? "span" : "span.differs");
    cell.style.setProperty("--level", 0.12 + (parseInt(digit, 16) / 15) * 0.88);
    grid.append(cell);
  });
  return grid;
}

export async function sha256(data) {
  const bytes = typeof data === "string" ? new TextEncoder().encode(data) : data;
  const digest = await crypto.subtle.digest("SHA-256", bytes);
  return [...new Uint8Array(digest)].map((byte) => byte.toString(16).padStart(2, "0")).join("");
}
