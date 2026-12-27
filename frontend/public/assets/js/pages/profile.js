import { api, post } from "../api.js";
import { $, el, facts, formatTime, handleForm, status, toast } from "../dom.js";
import { privatePage } from "../layout.js";

const user = await privatePage();
const roles = { UNIVERSITY: "University administrator", STUDENT: "Graduate", PLATFORM: "Platform operator" };

const names = el(
  "form.mt-4",
  {},
  el(
    "div.row.g-3",
    {},
    [
      ["first_name", "First name", "given-name"],
      ["last_name", "Last name", "family-name"],
    ].map(([name, label, autocomplete]) =>
      el("div.col-sm-6", {}, el("label.form-label", { for: name }, label), el("input.form-control", { id: name, name, value: user[name], maxlength: 150, autocomplete }))
    )
  ),
  el("button.btn.btn-primary.mt-3", { type: "submit" }, "Save name")
);
$("#account").append(
  facts([
    ["Username", user.username],
    ["Email", user.email],
    ["Role", roles[user.role]],
    ["Status", status(user.status)],
    ["Member since", formatTime(user.date_joined)],
  ]),
  names
);
handleForm(names, async (data) => {
  await api("auth/me/", { method: "PATCH", body: Object.fromEntries(data) });
  toast("Name saved");
});

if (user.university) {
  const { university } = user;
  const panel = $("#university");
  panel.hidden = false;
  panel.append(
    facts([
      ["Name", university.name],
      ["Registration", university.registration_number],
      ["Official email", university.official_email],
      ["Status", status(university.status)],
      ["Signing", university.wallet_type === "MANAGED" ? "Encrypted wallet kept on the server" : "Your own MetaMask wallet"],
      ["Wallet address", university.wallet_address && el("span.mono", {}, university.wallet_address)],
    ]),
    el("p.muted.small.mt-3.mb-0", {}, "These details were checked by the platform operator, who can change them on request.")
  );
}

const passwordForm = $("#change-password");
passwordForm.elements.username.value = user.username;
handleForm(passwordForm, async (data, form) => {
  await post("auth/change-password/", { current_password: data.get("current_password"), new_password: data.get("new_password") });
  form.reset();
  toast("Password changed");
});
