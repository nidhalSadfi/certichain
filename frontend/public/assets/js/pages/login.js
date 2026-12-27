import { post } from "../api.js";
import { $, handleForm } from "../dom.js";
import { homeOf, publicPage } from "../layout.js";

const user = await publicPage();
if (user) location.replace(homeOf(user));

handleForm($("#login"), async (data) => {
  const signedIn = await post("auth/login/", Object.fromEntries(data));
  const next = new URLSearchParams(location.search).get("next") ?? "";
  // Only follow paths of this site, never "//elsewhere.example".
  location.assign(/^\/(?![/\\])/.test(next) ? next : homeOf(signedIn));
});
