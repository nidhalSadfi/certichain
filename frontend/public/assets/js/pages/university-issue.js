import { api, post } from "../api.js";
import { finish } from "../certificates.js";
import { $, copyText, debounce, el, facts, fieldError, handleForm, icon, latestOnly, showError } from "../dom.js";
import { fingerprint } from "../fingerprint.js";
import { blockUnlessApproved, privatePage } from "../layout.js";

function start() {
  const form = $("#issue");
  const progress = $("#progress");
  form.elements.graduation_date.max = new Date().toLocaleDateString("en-CA");
  loadStudents("", new URLSearchParams(location.search).get("student"));
  $("#student-search").addEventListener("input", debounce((event) => loadStudents(event.target.value)));
  form.addEventListener("change", () => {
    const upload = form.elements.source.value === "upload";
    $("#upload-field").hidden = !upload;
    form.elements.document.required = upload;
  });

  handleForm(form, async (data) => {
    const file = data.get("document");
    if (data.get("source") !== "upload") data.delete("document");
    else if (file.size > 5 * 1024 * 1024) return fieldError(form, "document", "The file is larger than 5 MB.");
    data.delete("source");
    progress.textContent = "Hashing the document and writing to the blockchain…";
    try {
      const answer = await post("certificates/", data);
      let { certificate } = answer;
      if (answer.transaction) {
        try {
          certificate = await finish(`certificates/${certificate.id}/register/`, {}, answer.transaction, () => {
            progress.textContent = "Confirm the transaction in MetaMask…";
          });
        } catch (error) {
          showError(error); // the record exists: its page offers to sign again
        }
      }
      showResult(certificate);
    } finally {
      progress.textContent = "";
    }
  });
}

const loadStudents = latestOnly(
  (search) => api(`students/?page_size=100&search=${encodeURIComponent(search)}`),
  ({ results, count }, search, selected) => {
    const select = $("#student");
    const first = results.length ? `Choose a student (${count})` : "No student found";
    select.replaceChildren(
      el("option", { value: "" }, first),
      ...results.map((s) => el("option", { value: s.id, selected: String(s.id) === selected }, `${s.full_name} (${s.student_reference})`))
    );
    if (search && results.length === 1) select.value = results[0].id;
  }
);

function showResult(certificate) {
  const issued = certificate.status === "ISSUED";
  const page = `/certificates/${certificate.id}`;
  const content = issued
    ? [
        el("h1", { tabindex: "-1" }, icon("patch-check-fill"), " Certificate issued"),
        el("p", {}, `${certificate.degree_title}, ${certificate.holder_name}`),
        el(
          "div.row.g-4",
          {},
          el(
            "div.col-md-8",
            {},
            facts([
              ["Certificate ID", el("span.mono", {}, certificate.id)],
              ["SHA-256 hash", el("div", {}, el("span.mono", {}, certificate.sha256), el("div.mt-2", {}, fingerprint(certificate.sha256)))],
              ["Transaction", el("span.mono", {}, certificate.transaction_hash)],
              ["Block", String(certificate.block_number)],
            ])
          ),
          el("div.col-md-4", {}, el("img.qr", { src: `/api/certificates/${certificate.id}/qr/`, alt: "QR code of the verification page", width: 220, height: 220 }))
        ),
        el(
          "div.d-flex.flex-wrap.gap-2.mt-4",
          {},
          el("a.btn.btn-primary", { href: page }, "Open certificate"),
          el("button.btn.btn-outline-primary", { type: "button", onclick: () => copyText(certificate.verification_url, "Verification link copied") }, "Copy verification link"),
          el("a.btn.btn-outline-primary", { href: "/university/issue" }, "Issue another")
        ),
      ]
    : [
        el("h1", { tabindex: "-1" }, "Saved, but not on the blockchain yet"),
        el("p.measure", {}, certificate.failure_reason || "The transaction was not confirmed.", " The certificate is not valid until it is registered. Open it to try again or discard it."),
        el("a.btn.btn-primary", { href: page }, "Open certificate"),
      ];
  $("#issue").hidden = true;
  $(".page-head").hidden = true;
  const section = $("#issued");
  section.className = "panel";
  section.replaceChildren(...content);
  section.hidden = false;
  $("h1", section).focus();
}

const user = await privatePage("UNIVERSITY");
if (!blockUnlessApproved(user)) start();
