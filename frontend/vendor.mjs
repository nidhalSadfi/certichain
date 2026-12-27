// Copies the third-party files the pages use into public/assets/vendor, so the site needs no CDN.
import { cpSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";

const out = new URL("./public/assets/vendor/", import.meta.url);
const modules = new URL("./node_modules/", import.meta.url);
rmSync(out, { recursive: true, force: true });
mkdirSync(new URL("fonts/", out), { recursive: true });

const files = {
  "bootstrap.min.css": "bootstrap/dist/css/bootstrap.min.css",
  "bootstrap.bundle.min.js": "bootstrap/dist/js/bootstrap.bundle.min.js",
  "bootstrap-icons.min.css": "bootstrap-icons/font/bootstrap-icons.min.css",
  "fonts/bootstrap-icons.woff2": "bootstrap-icons/font/fonts/bootstrap-icons.woff2",
  "fonts/bootstrap-icons.woff": "bootstrap-icons/font/fonts/bootstrap-icons.woff",
  "jsQR.js": "jsqr/dist/jsQR.js",
};
for (const [target, source] of Object.entries(files)) {
  if (/\.(css|js)$/.test(target)) {
    const text = readFileSync(new URL(source, modules), "utf8");
    writeFileSync(new URL(target, out), text.replace(/^\/[/*]# sourceMappingURL=.*$/gm, ""));
  } else cpSync(new URL(source, modules), new URL(target, out));
}

const ranges = {
  latin:
    "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD",
  "latin-ext": "U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0",
};
const faces = [];
for (const [family, name, weights] of [
  ["ibm-plex-sans", "IBM Plex Sans", [400, 500, 600]],
  ["ibm-plex-mono", "IBM Plex Mono", [400, 500]],
]) {
  for (const weight of weights) {
    for (const [subset, range] of Object.entries(ranges)) {
      const file = `${family}-${subset}-${weight}-normal.woff2`;
      cpSync(new URL(`@fontsource/${family}/files/${file}`, modules), new URL(`fonts/${file}`, out));
      faces.push(
        `@font-face{font-family:"${name}";font-weight:${weight};font-display:swap;src:url(fonts/${file}) format("woff2");unicode-range:${range}}`
      );
    }
  }
}
writeFileSync(new URL("fonts.css", out), faces.join("\n") + "\n");
console.log("Vendor files copied to public/assets/vendor");
