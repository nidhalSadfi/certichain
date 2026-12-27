import { post } from "../api.js";
import { $, handleForm, showError } from "../dom.js";
import { publicPage } from "../layout.js";
import { connect } from "../wallet.js";

publicPage();
const form = $("#register");

form.addEventListener("change", () => {
  const external = form.elements.wallet_type.value === "EXTERNAL";
  $("#wallet-field").hidden = !external;
  form.elements.wallet_address.required = external;
});

$("#connect-wallet").addEventListener("click", async () => {
  try {
    form.elements.wallet_address.value = await connect();
  } catch (error) {
    showError(error);
  }
});

handleForm(form, async (data) => {
  await post("auth/register/", Object.fromEntries(data));
  location.assign("/university");
});
