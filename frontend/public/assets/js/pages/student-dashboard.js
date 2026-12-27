import { api } from "../api.js";
import { $, copyText, el, formatDate, showError, status } from "../dom.js";
import { privatePage } from "../layout.js";

await privatePage("STUDENT");
try {
  const [summary, certificates] = await Promise.all([api("dashboard/student/"), api("certificates/?page_size=100")]);
  $("#enrolments").textContent = summary.enrolments.map((e) => `${e.full_name}, ${e.university_name} (${e.student_reference})`).join(" · ");
  $("#figures").replaceChildren(
    ...[
      ["In force", summary.issued],
      ["Revoked", summary.revoked],
      ["Times verified", summary.verifications],
    ].map(([label, value]) => el("div", {}, el("dt", {}, label), el("dd", {}, String(value))))
  );
  $("#list").replaceChildren(
    ...(certificates.results.length ? certificates.results.map(card) : [el("div.panel.empty", {}, "No certificates yet. They appear here as soon as your university issues them.")])
  );
} catch (error) {
  showError(error);
}

function card(certificate) {
  const url = `/api/certificates/${certificate.id}`;
  return el(
    "article.panel.d-flex.flex-wrap.justify-content-between.align-items-center.gap-3",
    {},
    el(
      "div",
      {},
      status(certificate.status, certificate.status === "ISSUED" ? "In force" : null),
      el("h2.mt-1.mb-1", {}, el("a", { href: `/certificates/${certificate.id}` }, certificate.degree_title)),
      el("p.mb-0.muted", {}, `${certificate.field_of_study}, ${certificate.university_name}, ${formatDate(certificate.graduation_date)}`)
    ),
    el(
      "div.d-flex.flex-wrap.gap-2",
      {},
      el("a.btn.btn-primary", { href: `${url}/document/` }, "Download PDF"),
      el("button.btn.btn-outline-primary", { type: "button", onclick: () => copyText(certificate.verification_url, "Verification link copied") }, "Copy verification link")
    )
  );
}
