// Build: inline Lucide icons, fill links from site.config.json, copy assets,
// export the Telugu strings for proofreading, and make a single-file preview.
// Run with: npm run build
import { readFileSync, writeFileSync, mkdirSync, copyFileSync, readdirSync, existsSync, rmSync } from "node:fs";
import { execFileSync } from "node:child_process";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const src = join(root, "src");
const dist = join(root, "dist");
const iconDir = join(root, "node_modules/lucide-static/icons");
const config = JSON.parse(readFileSync(join(root, "site.config.json"), "utf8"));

// Fonts come from the Fontsource packages (npm install); only the files the CSS uses are copied
const fonts = [
  ["@fontsource-variable/manrope", ["latin", "latin-ext"].map((s) => `manrope-${s}-wght-normal.woff2`)],
  ["@fontsource-variable/noto-sans-telugu", ["noto-sans-telugu-telugu-wght-normal.woff2"]],
];
// Check the font packages before touching dist/, so a missing npm install never leaves dist/ half-built
const missingFonts = fonts.flatMap(([pkg, files]) => files.map((f) => join(root, "node_modules", pkg, "files", f))).filter((f) => !existsSync(f));
if (missingFonts.length) throw new Error(`Font packages are missing (${missingFonts.length} files). Run npm install, then build again. dist/ was left as it was.`);

// Fonts and images are rebuilt from scratch each time, so files from earlier designs do not linger
rmSync(join(dist, "assets/fonts"), { recursive: true, force: true });
rmSync(join(dist, "assets/img"), { recursive: true, force: true });
mkdirSync(join(dist, "assets/css"), { recursive: true });
mkdirSync(join(dist, "assets/js"), { recursive: true });
mkdirSync(join(dist, "assets/fonts"), { recursive: true });

const missing = new Set();
function inlineIcons(html) {
  // <i data-icon="name" class="..." data-any></i>  ->  inline Lucide SVG keeping class and any other attributes
  return html.replace(/<i data-icon="([a-z0-9-]+)"([^>]*)><\/i>/g, (_, name, attrs) => {
    const file = join(iconDir, `${name}.svg`);
    if (!existsSync(file)) {
      missing.add(name);
      return "";
    }
    const cls = (attrs.match(/\sclass="([^"]*)"/) || [, ""])[1];
    const extra = attrs.replace(/\sclass="[^"]*"/, "").trim();
    let svg = readFileSync(file, "utf8").replace(/<!--[\s\S]*?-->\s*/g, "").trim();
    svg = svg
      .replace(/\s*\n\s*/g, " ")
      .replace(/class="[^"]*"/, `class="lucide shrink-0 ${cls}"`)
      .replace(/\swidth="24"\s+height="24"/, "")
      .replace(/stroke-width="2"/, 'stroke-width="1.5"')
      .replace("<svg ", `<svg aria-hidden="true" focusable="false" ${extra ? extra + " " : ""}`)
      .replace(/\s+>/g, ">")
      .replace(/ \/>/g, "/>");
    return svg;
  });
}

function fillConfig(html) {
  return html.replace(/\{\{([A-Z_]+)\}\}/g, (_, key) => {
    if (!(key in config)) throw new Error(`site.config.json has no ${key}`);
    return config[key];
  });
}

// Every element carrying data-te must hold text only, or the switch would wipe its children.
function checkTextOnly(html, file) {
  const re = /<([a-z0-9]+)\b[^>]*\sdata-te="[^"]*"[^>]*>([\s\S]*?)<\/\1>/g;
  let m;
  while ((m = re.exec(html))) {
    if (/<[a-z]/i.test(m[2])) throw new Error(`${file}: data-te element has child elements: ${m[0].slice(0, 120)}`);
  }
}

const pages = readdirSync(src).filter((f) => f.endsWith(".html"));
const pairs = [];
for (const page of pages) {
  let html = readFileSync(join(src, page), "utf8");
  checkTextOnly(html, page);
  html = fillConfig(inlineIcons(html));
  writeFileSync(join(dist, page), html);
  if (page === "index.html") {
    const re = /<[a-z0-9]+\b[^>]*\sdata-te(?:-(aria-label|content))?="([^"]*)"[^>]*>([^<]*)/g;
    let m;
    while ((m = re.exec(html))) {
      const tag = m[0];
      let en = m[3].trim();
      if (m[1]) {
        const a = tag.match(new RegExp(`\\s${m[1]}="([^"]*)"`));
        en = a ? a[1] : "";
      }
      pairs.push([en.replace(/&amp;/g, "&"), m[2]]);
    }
  }
}
if (missing.size) throw new Error(`Unknown Lucide icons: ${[...missing].join(", ")}`);

copyFileSync(join(src, "site.js"), join(dist, "assets/js/site.js"));
copyFileSync(join(src, "favicon.svg"), join(dist, "assets/favicon.svg"));
for (const [pkg, files] of fonts)
  for (const f of files) copyFileSync(join(root, "node_modules", pkg, "files", f), join(dist, "assets/fonts", f));

// Images: the WebP files in src/img ship; the original PNG screenshot stays in src only
mkdirSync(join(dist, "assets/img"), { recursive: true });
// only the images the pages actually reference are copied, so old or source images never ship
const usedImages = new Set();
for (const page of readdirSync(src).filter((f) => f.endsWith(".html"))) {
  for (const m of readFileSync(join(src, page), "utf8").matchAll(/assets\/img\/([a-z0-9-]+\.webp)/g)) usedImages.add(m[1]);
}
for (const f of usedImages) {
  if (!existsSync(join(src, "img", f))) throw new Error(`Image not found: src/img/${f}`);
  copyFileSync(join(src, "img", f), join(dist, "assets/img", f));
}

// Run the Tailwind CLI with this same Node, straight from node_modules (no npx lookup; same on Windows and macOS)
const tailwindCli = join(root, "node_modules/@tailwindcss/cli/dist/index.mjs");
if (!existsSync(tailwindCli)) throw new Error("Tailwind CLI not found. Run npm install first.");
execFileSync(process.execPath, [tailwindCli, "-i", join(src, "input.css"), "-o", join(dist, "assets/css/site.css"), "--minify"], { stdio: "inherit", cwd: root });

// Telugu strings for a Telugu speaker to proofread (UTF-8 with BOM so Excel opens it correctly)
const seen = new Set();
const csv = ["english,telugu"];
for (const [en, te] of pairs) {
  const key = en + "\u0000" + te;
  if (seen.has(key)) continue;
  seen.add(key);
  csv.push([en, te].map((v) => `"${v.replace(/"/g, '""')}"`).join(","));
}
writeFileSync(join(dist, "telugu-strings.csv"), "﻿" + csv.join("\n") + "\n");

// Single-file preview: CSS, JS, fonts and favicon inlined (for sharing a quick look; ship dist/ itself)
const css = readFileSync(join(dist, "assets/css/site.css"), "utf8").replace(/url\(\.\.\/fonts\/([^)]+)\)/g, (_, f) => {
  const b64 = readFileSync(join(dist, "assets/fonts", f)).toString("base64");
  return `url(data:font/woff2;base64,${b64})`;
});
const js = readFileSync(join(dist, "assets/js/site.js"), "utf8");
const fav = Buffer.from(readFileSync(join(dist, "assets/favicon.svg"))).toString("base64");
for (const page of pages) {
  let html = readFileSync(join(dist, page), "utf8");
  html = html
    .replace(/<link rel="preload"[^>]*>\s*/g, "")
    .replace('<link rel="stylesheet" href="assets/css/site.css">', () => `<style>${css}</style>`)
    .replace('<script src="assets/js/site.js" defer></script>', () => `<script>${js}</script>`)
    .replace('href="assets/favicon.svg"', `href="data:image/svg+xml;base64,${fav}"`)
    .replace(/assets\/img\/([a-z0-9-]+\.webp)/g, (_, f) => `data:image/webp;base64,${readFileSync(join(dist, "assets/img", f)).toString("base64")}`);
  mkdirSync(join(root, "preview"), { recursive: true });
  writeFileSync(join(root, "preview", page.replace(".html", "-preview.html")), html);
}
console.log(`Built ${pages.join(", ")}; ${seen.size} Telugu strings exported.`);
