// Small DOM helpers. Text is always inserted as text, never as HTML, so data cannot inject markup.

export const $ = (selector, root = document) => root.querySelector(selector);

/** el("a.btn", { href }, "text", node, [nodes]) */
export function el(spec, props = {}, ...children) {
  const [tag, ...classes] = spec.split(".");
  const node = document.createElement(tag || "div");
  node.classList.add(...classes);
  for (const [name, value] of Object.entries(props)) {
    if (value === null || value === undefined || value === false) continue;
    if (name.startsWith("on")) node.addEventListener(name.slice(2), value);
    else node.setAttribute(name, value === true ? "" : value);
  }
  node.append(...children.flat().filter((child) => child !== null && child !== undefined && child !== false));
  return node;
}

export const icon = (name) => el(`i.bi.bi-${name}`, { "aria-hidden": "true" });

const dateFormat = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "long", year: "numeric" });
const timeFormat = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
/** For dates without a time ("2026-06-30"), read as local midnight so the day never shifts. */
export const formatDate = (value) => (value ? dateFormat.format(new Date(`${value}T00:00:00`)) : "");
export const formatTime = (value) => (value ? timeFormat.format(new Date(value)) : "");
export const shortHash = (value) => (value ? `${value.slice(0, 10)}…${value.slice(-6)}` : "");

const STATUS = {
  ISSUED: ["patch-check-fill", "Issued"],
  REVOKED: ["slash-circle-fill", "Revoked"],
  PENDING: ["hourglass-split", "Pending"],
  FAILED: ["exclamation-triangle-fill", "Failed"],
  ACTIVE: ["check-circle-fill", "Active"],
  APPROVED: ["check-circle-fill", "Approved"],
  SUSPENDED: ["pause-circle-fill", "Suspended"],
  VALID: ["shield-fill-check", "Valid"],
  TAMPERED: ["file-earmark-x-fill", "Modified"],
  INVALID: ["x-octagon-fill", "Invalid"],
  NOT_FOUND: ["question-circle-fill", "Not found"],
};
export function status(value, label) {
  const [iconName, text] = STATUS[value];
  return el(`span.status.status-${value}`, {}, icon(iconName), label ?? text);
}

/** Definition list from [label, value] pairs; empty values are skipped. */
export function facts(pairs) {
  return el("dl.facts", {}, pairs.filter(([, value]) => value).flatMap(([label, value]) => [el("dt", {}, label), el("dd", {}, value)]));
}

export function toast(message, kind = "dark") {
  let container = $(".toast-container");
  if (!container) {
    container = el("div.toast-container.position-fixed.bottom-0.end-0.p-3", { role: "status", "aria-live": "polite" });
    document.body.append(container);
  }
  const node = el(
    `div.toast.text-bg-${kind}.border-0`,
    {},
    el("div.d-flex", {}, el("div.toast-body", {}, message), el("button.btn-close.btn-close-white.me-2.m-auto", { type: "button", "data-bs-dismiss": "toast", "aria-label": "Close" }))
  );
  container.append(node);
  node.addEventListener("hidden.bs.toast", () => node.remove());
  new bootstrap.Toast(node, { delay: 6000 }).show();
}
export const showError = (error) => toast(error.message, "danger");

export async function copyText(text, done = "Copied") {
  try {
    await navigator.clipboard.writeText(text);
  } catch {
    // The clipboard API is missing on plain-http addresses other than localhost.
    const field = el("textarea", { readonly: true });
    field.value = text;
    document.body.append(field);
    field.select();
    document.execCommand("copy");
    field.remove();
  }
  toast(done);
}

/**
 * Wire a form: disables the button while sending and shows the API's messages beside their fields.
 * `submit` receives the FormData.
 */
export function handleForm(form, submit) {
  form.noValidate = true;
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    clearErrors(form);
    if (!form.checkValidity()) {
      for (const field of form.elements) if (field.willValidate && !field.checkValidity()) fieldError(form, field.name, field.validationMessage);
      $(".is-invalid", form)?.focus();
      return;
    }
    const button = event.submitter ?? $("[type=submit]", form);
    button.disabled = true;
    try {
      await submit(new FormData(form), form);
    } catch (error) {
      showFormErrors(form, error);
    } finally {
      button.disabled = false;
    }
  });
}

function clearErrors(form) {
  form.querySelectorAll(".is-invalid").forEach((field) => field.classList.remove("is-invalid"));
  form.querySelectorAll(".invalid-feedback, .form-alert").forEach((node) => node.remove());
}

function fieldError(form, name, message) {
  const field = form.elements[name];
  const target = field instanceof RadioNodeList ? field[0] : field;
  if (!target?.classList) return false;
  const id = `error-${name}`;
  target.classList.add("is-invalid");
  target.setAttribute("aria-describedby", id);
  const holder = target.closest(".lookup") ?? target;
  holder.after(el("div.invalid-feedback.d-block", { id }, message));
  return true;
}

function showFormErrors(form, error) {
  const other = [];
  if (error.status === 400 && error.data) {
    for (const [name, messages] of Object.entries(error.data)) {
      const text = [messages].flat().join(" ");
      if (!fieldError(form, name, text)) other.push(text);
    }
  } else other.push(error.message);
  if (!(error instanceof Error && "status" in error)) console.error(error);
  if (other.length) form.prepend(el("div.alert.alert-danger.form-alert", { role: "alert" }, other.join(" ")));
  $(".is-invalid", form)?.focus();
}

export { fieldError };

/** Previous / next controls for a paginated API answer. */
export function pager(data, page, size, go) {
  const pages = Math.max(1, Math.ceil(data.count / size));
  if (pages === 1) return "";
  const button = (label, target, enabled) =>
    el("button.btn.btn-sm.btn-outline-primary", { type: "button", disabled: !enabled, onclick: () => go(target) }, label);
  return el(
    "nav.d-flex.justify-content-between.align-items-center.p-3.border-top",
    { "aria-label": "Pages" },
    button("Previous", page - 1, page > 1),
    el("span.muted", {}, `Page ${page} of ${pages}`),
    button("Next", page + 1, page < pages)
  );
}

export function debounce(callback, delay = 250) {
  let timer;
  return (...args) => {
    clearTimeout(timer);
    timer = setTimeout(() => callback(...args), delay);
  };
}

/** Wraps a request so that `show` only receives the newest answer, even if an older one arrives later. */
export function latestOnly(request, show) {
  let latest = 0;
  return async (...args) => {
    const number = ++latest;
    try {
      const data = await request(...args);
      if (number === latest) show(data, ...args);
    } catch (error) {
      if (number === latest) showError(error);
    }
  };
}
