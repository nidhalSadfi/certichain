// Header, footer and the signed-in shell shared by every page.
import { api, post } from "./api.js";
import { $, el, icon, showError } from "./dom.js";

const MENUS = {
  UNIVERSITY: [
    ["/university", "speedometer2", "Dashboard"],
    ["/university/issue", "file-earmark-plus", "Issue certificate"],
    ["/university/certificates", "files", "Certificates"],
    ["/university/students", "people", "Students"],
    ["/university/history", "clock-history", "History"],
    ["/profile", "gear", "Profile"],
  ],
  STUDENT: [
    ["/student", "mortarboard", "My certificates"],
    ["/profile", "gear", "Profile"],
  ],
};

export function homeOf(user) {
  return { UNIVERSITY: "/university", STUDENT: "/student" }[user.role] ?? "/admin/";
}

export const currentUser = async () => (await api("auth/session/")).user;

async function signOut() {
  try {
    await post("auth/logout/");
    location.assign("/");
  } catch (error) {
    showError(error);
  }
}

function header(user) {
  const link = (href, text) =>
    el("li.nav-item", {}, el("a.nav-link", { href, "aria-current": location.pathname === href ? "page" : null }, text));
  const account = user
    ? [link(homeOf(user), "Dashboard"), el("li.nav-item", {}, el("button.nav-link", { type: "button", onclick: signOut }, "Sign out"))]
    : [link("/login", "Sign in"), el("li.nav-item.ms-lg-2", {}, el("a.btn.btn-primary", { href: "/register" }, "Register a university"))];
  return el(
    "header.site-header",
    {},
    el(
      "nav.navbar.navbar-expand-lg.container-fluid.px-3.px-lg-4",
      { "aria-label": "Main" },
      el("a.brand", { href: "/" }, el("img", { src: "/assets/img/logo.svg", alt: "" }), "CertiChain"),
      el(
        "button.navbar-toggler",
        { type: "button", "data-bs-toggle": "collapse", "data-bs-target": "#main-menu", "aria-controls": "main-menu", "aria-expanded": "false", "aria-label": "Menu" },
        el("span.navbar-toggler-icon")
      ),
      el("div.collapse.navbar-collapse", { id: "main-menu" }, el("ul.navbar-nav.ms-auto.align-items-lg-center.gap-lg-2", {}, link("/verify", "Verify a certificate"), ...account))
    )
  );
}

function footer() {
  const dot = el("span.network-dot");
  const text = el("span", {}, "Checking the blockchain network…");
  api("blockchain/status/")
    .then((network) => {
      dot.classList.add("on");
      text.textContent = `Blockchain connected, block ${network.block_number}, ${network.total_certificates} ${network.total_certificates === 1 ? "certificate" : "certificates"} registered`;
    })
    .catch(() => {
      dot.classList.add("off");
      text.textContent = "Blockchain unreachable: certificates cannot be issued or verified right now";
    });
  return el(
    "footer.site-footer.py-3",
    {},
    el("div.container-fluid.px-3.px-lg-4.d-flex.flex-wrap.justify-content-between.gap-2", {}, el("span", {}, "CertiChain. Trust every certificate. Verify everything."), el("span", {}, dot, text))
  );
}

/** Public pages: header and footer around the existing <main>. */
export async function publicPage() {
  const user = await currentUser().catch(() => null);
  document.body.prepend(header(user));
  document.body.append(footer());
  return user;
}

/** Signed-in pages: sends visitors to the login page and people with another role to their own dashboard. */
export async function privatePage(...roles) {
  let user;
  try {
    user = await currentUser();
  } catch (error) {
    showError(error);
    return new Promise(() => {});
  }
  if (!user) location.replace(`/login?next=${encodeURIComponent(location.pathname)}`);
  else if (roles.length && !roles.includes(user.role)) location.replace(homeOf(user));
  else {
    const main = $("main");
    const menu = el(
      "nav.shell-nav",
      { "aria-label": "Workspace" },
      (MENUS[user.role] ?? []).map(([href, iconName, text]) =>
        el("a", { href, "aria-current": location.pathname === href ? "page" : null }, icon(iconName), text)
      )
    );
    const shell = el("div.shell");
    main.before(shell);
    shell.append(menu, main);
    shell.before(header(user));
    document.body.append(footer());
    main.hidden = false;
    return user;
  }
  return new Promise(() => {}); // leaving the page: never continue rendering it
}

/** Replaces the page content with an explanation while the university is not approved. */
export function blockUnlessApproved(user) {
  const { status } = user.university;
  if (status === "APPROVED") return false;
  $("main").replaceChildren(
    el(
      "div.panel.measure",
      {},
      el("h1", {}, status === "PENDING" ? "Your university is awaiting approval" : "Your university is suspended"),
      el(
        "p.mb-0",
        {},
        status === "PENDING"
          ? "The platform operator checks each university before authorizing its wallet on the blockchain. You can register students and issue certificates as soon as that is done."
          : "Issuing and revoking are switched off. Certificates you already issued can still be verified. Contact the platform operator for details."
      )
    )
  );
  return true;
}
