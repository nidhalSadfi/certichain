import { el, formatDate, status } from "./dom.js";

/** columns: [label, render(row)]; the first one is the row's title on phones. */
export function table(columns, rows, emptyText) {
  if (!rows.length) return el("div.empty", {}, emptyText);
  return el(
    "div.table-responsive",
    {},
    el(
      "table.table.table-stack",
      {},
      el("thead", {}, el("tr", {}, columns.map(([label]) => el("th", { scope: "col" }, label)))),
      el("tbody", {}, rows.map((row) => el("tr", {}, columns.map(([label, render]) => el("td", { "data-label": label }, render(row))))))
    )
  );
}

export const certificateColumns = [
  ["Graduate", (c) => el("div", {}, el("a.fw-medium", { href: `/certificates/${c.id}` }, c.holder_name), el("div.muted.small", {}, c.student_reference))],
  ["Degree", (c) => el("div", {}, c.degree_title, el("div.muted.small", {}, c.field_of_study))],
  ["Reference", (c) => c.reference_number],
  ["Graduated", (c) => formatDate(c.graduation_date)],
  ["Status", (c) => status(c.status)],
];
