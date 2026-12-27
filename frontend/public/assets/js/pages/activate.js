import { post } from "../api.js";
import { $, el, handleForm } from "../dom.js";
import { homeOf, publicPage } from "../layout.js";

publicPage();
const link = new URLSearchParams(location.hash.slice(1));
const uid = link.get("uid");
const token = link.get("token");
$(uid && token ? "#password-section" : "#request-section").hidden = false;
history.replaceState(null, "", location.pathname); // keep the one-time token out of the browser history

handleForm($("#request"), async (data, form) => {
  const answer = await post("auth/request-link/", Object.fromEntries(data));
  form.replaceChildren(el("p.mb-0", { role: "status" }, answer.detail));
});

handleForm($("#set-password"), async (data) => {
  const user = await post("auth/set-password/", { uid, token, password: data.get("password") });
  location.assign(homeOf(user));
});
