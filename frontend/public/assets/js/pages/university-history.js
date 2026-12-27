import { api } from "../api.js";
import { $, el, formatTime, latestOnly, pager, shortHash, status } from "../dom.js";
import { blockUnlessApproved, privatePage } from "../layout.js";
import { table } from "../tables.js";

const columns = [
  ["Certificate", (e) => el("div", {}, el("a.fw-medium", { href: `/certificates/${e.certificate_uuid}` }, e.reference), el("div.muted.small", {}, e.holder))],
  ["Event", (e) => el("div", {}, status(e.event), e.note && el("div.muted.small", {}, e.note))],
  ["Date", (e) => formatTime(e.at)],
  ["Block", (e) => String(e.block)],
  ["Transaction", (e) => el("span.mono", { title: e.tx }, shortHash(e.tx))],
];

const load = latestOnly(
  (page) => api(`dashboard/history/?page=${page}`),
  (data, page) => $("#list").replaceChildren(table(columns, data.results, "Nothing recorded yet."), pager(data, page, 10, load))
);

const user = await privatePage("UNIVERSITY");
if (!blockUnlessApproved(user)) load(1);
