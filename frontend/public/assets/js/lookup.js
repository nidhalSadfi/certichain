import { parseCertificateId } from "./certificates.js";
import { fieldError, handleForm } from "./dom.js";

/** The "certificate ID" form of the landing and verification pages. Also accepts a pasted verification link. */
export function handleLookup(form) {
  handleForm(form, (data) => {
    const id = parseCertificateId(data.get("certificate_id"));
    if (id) location.assign(`/verify/${id}`);
    else fieldError(form, "certificate_id", "This is not a certificate ID. It has 32 letters and digits, in five groups.");
  });
}
