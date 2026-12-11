// Local server for the landing page.
//   npm run dev    build, serve dist/ at http://localhost:5173, rebuild and reload the browser when src/ changes
//   npm start      build once and serve, no watching
// No extra packages: uses Node's own http and fs modules. Works on Windows, macOS and Linux.
import { createServer } from "node:http";
import { readFile, stat } from "node:fs/promises";
import { watch } from "node:fs";
import { spawn } from "node:child_process";
import { dirname, extname, join, normalize, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const dist = join(root, "dist");
const watching = !process.argv.includes("--no-watch");
const firstPort = Number(process.env.PORT) || 5173;

const types = {
  ".html": "text/html; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".mjs": "text/javascript; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".svg": "image/svg+xml",
  ".woff2": "font/woff2",
  ".png": "image/png",
  ".webp": "image/webp",
  ".jpg": "image/jpeg",
  ".csv": "text/csv; charset=utf-8",
  ".ico": "image/x-icon",
};

// ---------- Build ----------
let building = false;
let queued = false;

function build() {
  if (building) {
    queued = true;
    return Promise.resolve(false);
  }
  building = true;
  const started = Date.now();
  return new Promise((done) => {
    const child = spawn(process.execPath, [join(root, "scripts", "build.mjs")], { cwd: root, stdio: ["ignore", "pipe", "pipe"] });
    let output = "";
    child.stdout.on("data", (d) => (output += d));
    child.stderr.on("data", (d) => (output += d));
    child.on("close", (code) => {
      building = false;
      if (code === 0) {
        console.log(`  Built in ${Date.now() - started} ms`);
      } else {
        console.error("\n  Build failed. The last good build is still being served.\n");
        console.error(output.trim().split("\n").map((l) => "    " + l).join("\n") + "\n");
      }
      if (queued) {
        queued = false;
        build().then(done);
      } else {
        done(code === 0);
      }
    });
  });
}

// ---------- Live reload (Server-Sent Events) ----------
const clients = new Set();
const reloadSnippet = `<script>(function(){var s=new EventSource("/__reload");s.onmessage=function(){location.reload()};})();</script>`;

function reloadBrowsers() {
  for (const res of clients) res.write("data: reload\n\n");
}

// ---------- Server ----------
function notFound(res, path) {
  const isDemo = path === "/login" || path.startsWith("/login?");
  res.writeHead(404, { "Content-Type": "text/html; charset=utf-8" });
  res.end(`<!doctype html><meta charset="utf-8"><title>Not found</title>
<body style="font-family:system-ui,sans-serif;max-width:40rem;margin:4rem auto;padding:0 1.5rem;color:#15233f;line-height:1.6">
<h1 style="font-size:1.5rem">${isDemo ? "This is where the app's sign-in page opens" : "Page not found"}</h1>
<p>${
    isDemo
      ? `"See the demo" leads to <code>${path}</code>, which is not part of the landing page. When the page runs inside the app, this opens the app's sign-in page. To point it somewhere else, change <code>DEMO_URL</code> in <code>site.config.json</code>.`
      : `Nothing is served at <code>${path}</code>.`
  }</p>
<p><a href="/">Back to the landing page</a></p>
${watching ? reloadSnippet : ""}</body>`);
}

const server = createServer(async (req, res) => {
  const url = new URL(req.url, "http://localhost");
  let path = decodeURIComponent(url.pathname);

  if (path === "/__reload") {
    res.writeHead(200, { "Content-Type": "text/event-stream", "Cache-Control": "no-cache", Connection: "keep-alive" });
    res.write(": connected\n\n");
    clients.add(res);
    req.on("close", () => clients.delete(res));
    return;
  }

  if (path.endsWith("/")) path += "index.html";
  const file = resolve(dist, "." + normalize(path));
  if (file !== dist && !file.startsWith(dist + sep)) return notFound(res, url.pathname);

  try {
    const info = await stat(file);
    if (!info.isFile()) return notFound(res, url.pathname + url.search);
    const type = types[extname(file).toLowerCase()] || "application/octet-stream";
    let body = await readFile(file);
    if (watching && type.startsWith("text/html")) {
      body = Buffer.from(body.toString("utf8").replace("</body>", reloadSnippet + "</body>"));
    }
    res.writeHead(200, { "Content-Type": type, "Cache-Control": "no-store" });
    res.end(body);
  } catch {
    notFound(res, url.pathname + url.search);
  }
});

function listen(port, triesLeft = 10) {
  server.once("error", (err) => {
    if (err.code === "EADDRINUSE" && triesLeft > 0) {
      listen(port + 1, triesLeft - 1);
    } else {
      console.error(err.message);
      process.exit(1);
    }
  });
  server.listen(port, () => {
    console.log(`\n  u-FIR landing page`);
    console.log(`  Page:            http://localhost:${port}/`);
    console.log(`  Telugu:          http://localhost:${port}/?lang=te`);
    console.log(`  Component sheet: http://localhost:${port}/components.html`);
    console.log(watching ? `\n  Watching src/ and site.config.json. Press Ctrl+C to stop.\n` : `\n  Press Ctrl+C to stop.\n`);
  });
}

// ---------- Start ----------
const ok = await build();
if (!ok) {
  try {
    await stat(join(dist, "index.html"));
  } catch {
    console.error("  There is no earlier build to serve. Fix the error above, then run the command again.");
    process.exit(1);
  }
}
listen(firstPort);

if (watching) {
  let timer;
  const onChange = (_event, name) => {
    if (name && /(^|[\\/])\.|~$/.test(String(name))) return; // editor temp files
    clearTimeout(timer);
    timer = setTimeout(async () => {
      console.log(`  Changed: ${name || "files"}`);
      if (await build()) reloadBrowsers();
    }, 150);
  };
  watch(join(root, "src"), onChange); // src/ is flat; a plain folder watch also catches editors that save by swapping files
  watch(root, (event, name) => {
    if (String(name) === "site.config.json") onChange(event, name);
  });
}
