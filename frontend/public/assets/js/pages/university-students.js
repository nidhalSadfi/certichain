import { api, post } from "../api.js";
import { $, copyText, debounce, el, handleForm, latestOnly, pager, showError, status, toast } from "../dom.js";
import { blockUnlessApproved, privatePage } from "../layout.js";
import { table } from "../tables.js";

function showInvitation(name, link) {
  const panel = $("#invitation");
  panel.hidden = !link;
  if (!link) return;
  panel.replaceChildren(
    el("h2", {}, "Activation link"),
    el("p", {}, `Sent by email to ${name}. You can also pass it on yourself. It works once, for three days.`),
    el("button.btn.btn-outline-primary", { type: "button", onclick: () => copyText(link, "Activation link copied"), "data-link": link }, "Copy activation link")
  );
}

async function invite(student) {
  try {
    const { activation_link } = await post(`students/${student.id}/invite/`);
    showInvitation(student.full_name, activation_link);
    toast(`Activation link sent to ${student.email}`);
  } catch (error) {
    showError(error);
  }
}

const columns = [
  ["Student", (s) => el("div", {}, el("span.fw-medium", {}, s.full_name), el("div.muted.small", {}, s.email))],
  ["Student ID", (s) => el("span.text-nowrap", {}, s.student_reference)],
  ["Account", (s) => (s.account_status === "PENDING" ? status("PENDING", "Not activated") : status(s.account_status))],
  ["Certificates", (s) => String(s.certificate_count)],
  [
    "Actions",
    (s) =>
      el(
        "div.d-flex.gap-2.flex-wrap",
        {},
        el("a.btn.btn-sm.btn-outline-primary", { href: `/university/issue?student=${s.id}` }, "Issue"),
        s.account_status === "PENDING" && el("button.btn.btn-sm.btn-outline-primary", { type: "button", onclick: () => invite(s) }, "Resend link")
      ),
  ],
];

const load = latestOnly(
  (page) => api(`students/?page=${page}&search=${encodeURIComponent($("#search").value)}`),
  (data, page) =>
    $("#list").replaceChildren(
      table(columns, data.results, $("#search").value ? "No student matches this search." : "No students yet. Register the first one with the form."),
      pager(data, page, 10, load)
    )
);

const user = await privatePage("UNIVERSITY");
if (!blockUnlessApproved(user)) {
  handleForm($("#add"), async (data, form) => {
    const student = await post("students/", Object.fromEntries(data));
    form.reset();
    toast(`${student.full_name} registered`);
    showInvitation(student.full_name, student.activation_link);
    load(1);
  });
  $("#search").addEventListener("input", debounce(() => load(1)));
  load(1);
}
