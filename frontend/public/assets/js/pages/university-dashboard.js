import { api } from "../api.js";
import { $, el, formatDate, showError, status } from "../dom.js";
import { blockUnlessApproved, privatePage } from "../layout.js";
import { certificateColumns, table } from "../tables.js";

const user = await privatePage("UNIVERSITY");
if (!blockUnlessApproved(user)) {
  $("#name").textContent = user.university.name;
  api("dashboard/university/").then(render).catch(showError);
}

function render({ students, certificates, verifications, recent_certificates }) {
  const figures = [
    ["Certificates in force", certificates.ISSUED],
    ["Revoked", certificates.REVOKED],
    ["Students", students],
    ["Verifications", verifications.total],
  ];
  const unfinished = certificates.PENDING + certificates.FAILED;
  if (unfinished) figures.push(["Not on the blockchain yet", unfinished]);
  $("#figures").replaceChildren(...figures.map(([label, value]) => el("div", {}, el("dt", {}, label), el("dd", {}, String(value)))));
  $("#chart").replaceChildren(...dailyChart(verifications.per_day));
  $("#results").replaceChildren(resultList(verifications));
  $("#recent").replaceChildren(table(certificateColumns, recent_certificates, "No certificates yet. Register a student, then issue the first one."));
}

function dailyChart(days) {
  const highest = Math.max(...days.map((day) => day.count));
  if (!highest) return [el("div.empty", {}, "Nobody has checked a certificate in this period.")];
  const label = (day) => `${formatDate(day.date)}: ${day.count} ${day.count === 1 ? "check" : "checks"}`;
  const svg = (name, attributes) => {
    const node = document.createElementNS("http://www.w3.org/2000/svg", name);
    for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
    return node;
  };
  const bars = days.map((day) => {
    const plot = svg("svg", { "aria-hidden": "true" });
    const height = (day.count / highest) * 100;
    // Taller than needed, so that only the top corners are visibly rounded.
    if (day.count) plot.append(svg("rect", { x: 0, y: `${100 - height}%`, width: "100%", height: "150%", rx: 4 }));
    return el("button", { type: "button", "aria-label": label(day) }, plot, el("span.tip", { "aria-hidden": "true" }, label(day)));
  });
  return [
    el("p.muted.small.mb-2", {}, `Checks per day, highest ${highest}`),
    el("div.bars", { role: "group", "aria-label": "Checks per day" }, bars),
    el("div.bars-axis", { "aria-hidden": "true" }, el("span", {}, formatDate(days[0].date)), el("span", {}, "Today")),
  ];
}

function resultList({ total, by_result, by_source }) {
  if (!total) return el("div.empty", {}, "Results appear here after the first check.");
  const line = (label, count) => el("li", {}, el("span.flex-grow-1", {}, label), el("strong", {}, String(count)));
  return el(
    "div",
    {},
    el("ul.checks", {}, ["VALID", "TAMPERED", "REVOKED", "INVALID"].map((result) => line(status(result), by_result[result]))),
    el("p.muted.small.mt-3.mb-0", {}, `${by_source.QR} by QR code, ${by_source.LINK} by ID or link, ${by_source.UPLOAD} by uploaded document`)
  );
}
