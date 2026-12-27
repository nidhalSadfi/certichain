import { api } from "../api.js";
import { $, debounce, latestOnly, pager } from "../dom.js";
import { blockUnlessApproved, privatePage } from "../layout.js";
import { certificateColumns, table } from "../tables.js";

const filters = () => new URLSearchParams([...new FormData($("#filters"))].filter(([, value]) => value));

const load = latestOnly(
  (page) => {
    const query = filters();
    query.set("page", page);
    return api(`certificates/?${query}`);
  },
  (data, page) => {
    const empty = filters().size ? "No certificate matches these filters." : "No certificates yet. Register a student, then issue the first one.";
    $("#list").replaceChildren(table(certificateColumns, data.results, empty), pager(data, page, 10, load));
  }
);

const user = await privatePage("UNIVERSITY");
if (!blockUnlessApproved(user)) {
  const form = $("#filters");
  form.addEventListener("submit", (event) => event.preventDefault());
  form.addEventListener("input", debounce(() => load(1)));
  load(1);
}
