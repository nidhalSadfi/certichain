import { $, icon } from "../dom.js";
import { fingerprint, sha256 } from "../fingerprint.js";
import { publicPage } from "../layout.js";
import { handleLookup } from "../lookup.js";

publicPage();
handleLookup($("#lookup"));

// Hashing in the browser needs https or localhost.
if (window.isSecureContext) {
  const fields = [$("#demo-name"), $("#demo-grade")];
  const digest = () => sha256(fields.map((field) => field.value).join("\n"));
  const original = await digest();
  $("#demo-registered").replaceChildren(fingerprint(original));

  const update = async () => {
    const current = await digest();
    const same = current === original;
    $("#demo-current").replaceChildren(fingerprint(current, original));
    const verdict = $("#demo-verdict");
    verdict.className = `demo-verdict mt-3 mb-0 ${same ? "pass" : "fail"}`;
    verdict.replaceChildren(icon(same ? "shield-fill-check" : "file-earmark-x-fill"), same ? " Identical to the registered diploma" : " Modified: the fingerprints no longer match");
  };
  fields.forEach((field) => field.addEventListener("input", update));
  update();
} else $("#demo").hidden = true;
