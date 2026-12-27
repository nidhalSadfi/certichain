import { api } from "../api.js";
import { chainAction } from "../certificates.js";
import { $, copyText, el, facts, formatDate, formatTime, handleForm, showError, status, toast } from "../dom.js";
import { fingerprint } from "../fingerprint.js";
import { privatePage } from "../layout.js";

const user = await privatePage("UNIVERSITY", "STUDENT");
const id = location.pathname.split("/")[2];
const isUniversity = user.role === "UNIVERSITY";
load();

async function load() {
  try {
    render(await api(`certificates/${id}/`));
  } catch (error) {
    const text = error.status === 404 ? "This certificate does not exist or belongs to someone else." : error.message;
    $("#content").replaceChildren(el("div.panel", {}, el("h1", {}, "Certificate unavailable"), el("p.mb-0", {}, text)));
  }
}

function render(certificate) {
  const onChain = ["ISSUED", "REVOKED"].includes(certificate.status);
  const sections = [
    el(
      "div.page-head",
      {},
      el("div", {}, status(certificate.status), el("h1.mt-1", {}, certificate.degree_title), el("p.muted", {}, `${certificate.holder_name}, ${certificate.university_name}`)),
      el("div.d-flex.flex-wrap.gap-2", {}, onChain ? actions(certificate) : unfinishedActions(certificate))
    ),
    !onChain && el("div.alert.alert-warning", {}, certificate.failure_reason || "The blockchain has not confirmed this certificate.", " It is not valid until it is registered."),
    certificate.revocation &&
      el(
        "div.alert.alert-warning",
        {},
        el("strong", {}, `Revoked on ${formatTime(certificate.revocation.revoked_at)}. `),
        certificate.revocation.reason,
        el("div.mono.mt-1", {}, certificate.revocation.transaction_hash)
      ),
    el(
      "div.row.g-4",
      {},
      el(
        "div.col-xl-8",
        {},
        el(
          "section.panel.mb-4",
          {},
          el("h2", {}, "Certificate"),
          facts([
            ["Holder", certificate.holder_name],
            ["Student ID", certificate.student_reference],
            ["Field of study", certificate.field_of_study],
            ["Graduated", formatDate(certificate.graduation_date)],
            ["Reference", certificate.reference_number],
            ["Certificate ID", el("span.mono", {}, certificate.id)],
          ])
        ),
        el("section.panel", { id: "chain" }, el("h2", {}, "On the blockchain"), el("p.mb-0.muted", {}, "Reading the blockchain…"))
      ),
      onChain &&
        el(
          "div.col-xl-4",
          {},
          el(
            "section.panel",
            {},
            el("h2", {}, "Share and verify"),
            el("img.qr.d-block.mb-3", { src: `/api/certificates/${certificate.id}/qr/`, alt: "QR code of the verification page", width: 220, height: 220 }),
            el("p.mono", {}, certificate.verification_url),
            el(
              "div.d-flex.flex-wrap.gap-2",
              {},
              el("button.btn.btn-outline-primary", { type: "button", onclick: () => copyText(certificate.verification_url, "Verification link copied") }, "Copy link"),
              el("a.btn.btn-outline-primary", { href: `/api/certificates/${certificate.id}/qr/?download` }, "Download QR code"),
              el("a.btn.btn-outline-primary", { href: `/verify/${certificate.id}`, target: "_blank" }, "Check status")
            )
          )
        )
    ),
  ];
  $("#content").replaceChildren(...sections.filter(Boolean));
  loadChain(certificate);
}

function actions(certificate) {
  const revoke = () => bootstrap.Modal.getOrCreateInstance("#revoke-modal").show();
  return [
    el("a.btn.btn-primary", { href: `/api/certificates/${certificate.id}/document/` }, "Download PDF"),
    isUniversity && certificate.status === "ISSUED" && el("button.btn.btn-outline-danger", { type: "button", onclick: revoke }, "Revoke"),
  ];
}

function unfinishedActions(certificate) {
  const run = (action) => async (event) => {
    event.target.disabled = true;
    try {
      await action();
    } catch (error) {
      showError(error);
      load();
    }
  };
  const register = run(async () => {
    render(await chainAction(certificate.id, "register", {}, () => toast("Confirm the transaction in MetaMask")));
    toast("Registered on the blockchain");
  });
  const discard = run(async () => {
    await api(`certificates/${certificate.id}/`, { method: "DELETE" });
    location.assign("/university/certificates");
  });
  return [
    el("button.btn.btn-primary", { type: "button", onclick: register }, "Register on the blockchain"),
    el("button.btn.btn-outline-danger", { type: "button", onclick: discard }, "Discard"),
  ];
}

async function loadChain(certificate) {
  const section = $("#chain");
  const show = (...nodes) => section.replaceChildren(el("h2", {}, "On the blockchain"), ...nodes);
  try {
    const chain = await api(`certificates/${certificate.id}/chain/`);
    if (!chain.registered) return show(el("p.mb-0", {}, "Nothing is registered under this ID yet."));
    show(
      ...(chain.matches_database
        ? []
        : [el("div.alert.alert-danger", {}, chain.revoked ? "The blockchain already shows this certificate as revoked. Revoke it here too, to record the reason." : "The blockchain entry differs from the platform's record. Contact the platform operator.")]),
      facts([
        ["SHA-256 hash", el("div", {}, el("span.mono", {}, chain.document_hash), el("div.mt-2", {}, fingerprint(chain.document_hash, certificate.sha256)))],
        ["Registered", formatTime(chain.issued_at)],
        ["Revoked", formatTime(chain.revoked_at)],
        ["Issuer wallet", el("span.mono", {}, chain.issuer)],
        ["Smart contract", el("span.mono", {}, chain.contract_address)],
        ["Transaction", certificate.transaction_hash && el("span.mono", {}, certificate.transaction_hash)],
        ["Block", certificate.block_number && String(certificate.block_number)],
      ])
    );
  } catch (error) {
    show(el("p.mb-0", {}, error.message));
  }
}

handleForm($("#revoke"), async (data, form) => {
  const certificate = await chainAction(id, "revoke", { reason: data.get("reason") }, () => toast("Confirm the transaction in MetaMask"));
  bootstrap.Modal.getInstance("#revoke-modal").hide();
  form.reset();
  render(certificate);
  toast("Certificate revoked");
});
