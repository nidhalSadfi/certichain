import { api } from "../api.js";
import { parseCertificateId } from "../certificates.js";
import { $, el, facts, formatDate, formatTime, icon } from "../dom.js";
import { fingerprint } from "../fingerprint.js";
import { publicPage } from "../layout.js";

const VERDICTS = {
  VALID: ["shield-fill-check", "Valid certificate"],
  TAMPERED: ["file-earmark-x-fill", "Modified document"],
  REVOKED: ["slash-circle-fill", "Revoked certificate"],
  INVALID: ["x-octagon-fill", "Invalid certificate"],
  NOT_FOUND: ["question-circle-fill", "Certificate not found"],
};
const verdict = $("#verdict");
const details = $("#details");
const id = parseCertificateId(decodeURIComponent(location.pathname.split("/")[2] ?? ""));

publicPage();
if (id) check();
else showVerdict("NOT_FOUND", "This address does not contain a certificate ID.", [el("a", { href: "/verify" }, "Enter another certificate ID")]);

function showVerdict(result, message, content) {
  const [iconName, title] = VERDICTS[result];
  verdict.className = `verdict verdict-${result}`;
  verdict.replaceChildren(
    el("div.container.d-flex.align-items-center.gap-3.gap-md-4", {}, el("div.verdict-icon", {}, icon(iconName)), el("div", {}, el("h1", {}, title), el("p", {}, message)))
  );
  document.title = `${title} | CertiChain`;
  details.replaceChildren(...content);
}

async function check(file) {
  try {
    const fromQr = new URLSearchParams(location.search).get("src") === "qr";
    let answer;
    if (file) {
      const body = new FormData();
      body.append("document", file);
      answer = await api(`verification/${id}/`, { method: "POST", body });
    } else answer = await api(`verification/${id}/${fromQr ? "?source=qr" : ""}`);
    render(answer, file);
  } catch (error) {
    const text = error.data?.document ? [error.data.document].flat().join(" ") : error.message;
    if (file) return ($("#upload-message").textContent = text);
    verdict.className = "verdict";
    verdict.replaceChildren(el("div.container", {}, el("h1", {}, "The check could not be completed"), el("p", {}, `${text} This says nothing about the certificate itself.`)));
    details.replaceChildren(el("button.btn.btn-primary", { type: "button", onclick: () => location.reload() }, "Try again"));
  }
}

function uploadPanel(answer, file) {
  const input = el("input.visually-hidden", { type: "file", id: "verify-document", accept: "application/pdf,.pdf" });
  const choose = (chosen) => {
    if (!chosen) return;
    $("#upload-message").textContent = "Checking the document…";
    check(chosen);
  };
  input.addEventListener("change", () => choose(input.files[0]));
  const zone = el("label.dropzone", {}, input, el("strong", {}, file ? "Check another PDF" : "Choose the PDF you received"), el("span.d-block.muted", {}, "or drop it here. It is compared, then discarded."));
  zone.addEventListener("dragover", (event) => (event.preventDefault(), zone.classList.add("over")));
  zone.addEventListener("dragleave", () => zone.classList.remove("over"));
  zone.addEventListener("drop", (event) => {
    event.preventDefault();
    zone.classList.remove("over");
    choose(event.dataTransfer.files[0]);
  });
  return el(
    "section.panel.mb-4",
    {},
    el("h2", {}, file ? "Document checked" : "Is your copy the same document?"),
    file
      ? el("p", {}, el("span.mono", {}, file.name))
      : el("p", {}, answer.result === "VALID" ? "The record is valid. A PDF someone sent you could still have been edited, so check that file too." : "Check the file you were sent against the registered fingerprint."),
    zone,
    el("p.mt-2.mb-0", { id: "upload-message", role: "status" })
  );
}

function checkLine(passed, yes, no, unknown) {
  const [iconName, kind, text] = passed === null ? ["dash-circle", "skip", unknown] : passed ? ["check-circle-fill", "pass", yes] : ["x-circle-fill", "fail", no];
  const mark = icon(iconName);
  mark.classList.add(kind);
  return el("li", {}, mark, el("span", {}, text));
}

function render(answer, file) {
  const { certificate, blockchain, checks } = answer;
  if (!blockchain) {
    return showVerdict(answer.result, answer.message, [
      el("p", {}, "Certificate ID ", el("span.mono", {}, answer.certificate_id)),
      el("p.measure", {}, "Check the ID against the diploma. If it is correct, ask the graduate or the university for an explanation before accepting the document."),
      el("a.btn.btn-primary", { href: "/verify" }, "Check another certificate"),
    ]);
  }

  const document_ = file ? "The document you uploaded" : "The registry's copy";
  const left = el(
    "div.col-lg-6",
    {},
    certificate &&
      el(
        "section.panel.mb-4",
        {},
        el("h2", {}, "Certificate"),
        facts([
          ["Degree", el("strong", {}, certificate.degree_title)],
          ["Field of study", certificate.field_of_study],
          ["Issued to", certificate.holder],
          ["University", certificate.university],
          ["Graduated", formatDate(certificate.graduation_date)],
        ]),
        el("p.muted.small.mt-3.mb-0", {}, "The name is shortened to protect the graduate. Compare it with the full name on the document.")
      ),
    uploadPanel(answer, file)
  );
  const right = el(
    "div.col-lg-6",
    {},
    el(
      "section.panel.mb-4",
      {},
      el("h2", {}, "What was checked"),
      el(
        "ul.checks",
        {},
        checkLine(checks.registered, "Registered on the blockchain"),
        checkLine(checks.issuer_matches, "Signed by the university's wallet", "Not signed by the university's wallet"),
        checkLine(checks.not_revoked, "Not revoked", `Revoked by the university on ${formatTime(blockchain.revoked_at)}`),
        checkLine(checks.document_matches, `${document_} matches the registered hash`, `${document_} does not match the registered hash`, "No document could be compared")
      )
    ),
    el(
      "section.panel.mb-4",
      {},
      el("h2", {}, "Document fingerprint"),
      el(
        "div.row.g-3",
        {},
        el("div.col-sm-6", {}, el("p.mb-1.muted", {}, "On the blockchain"), fingerprint(blockchain.registered_hash)),
        blockchain.computed_hash && el("div.col-sm-6", {}, el("p.mb-1.muted", {}, document_), fingerprint(blockchain.computed_hash, blockchain.registered_hash))
      )
    ),
    el(
      "details.panel",
      {},
      el("summary", {}, "Blockchain record"),
      el(
        "div.mt-3",
        {},
        facts([
          ["Certificate ID", el("span.mono", {}, answer.certificate_id)],
          ["Registered", formatTime(blockchain.issued_at)],
          ["Registered hash", el("span.mono", {}, blockchain.registered_hash)],
          ["Computed hash", blockchain.computed_hash && el("span.mono", {}, blockchain.computed_hash)],
          ["Issuer wallet", el("span.mono", {}, blockchain.issuer)],
          ["Smart contract", el("span.mono", {}, blockchain.contract_address)],
          ["Transaction", el("span.mono", {}, blockchain.transaction_hash)],
          ["Block", blockchain.block_number && String(blockchain.block_number)],
        ])
      )
    )
  );
  showVerdict(answer.result, answer.message, [el("div.row.g-4", {}, left, right)]);
  if (file) scrollTo({ top: 0, behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
}
