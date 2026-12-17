import { writeShell } from "./shell.mjs";
// Local entry point for the packaged web client. No database driver or credentials.
import { existsSync } from "node:fs";
import { resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { build, preview } from "vite";

export const publicApi = "https://haazy-aws.duckdns.org";
export const localOrigin = "http://127.0.0.1:3000";
const root = fileURLToPath(new URL("../", import.meta.url));
const localHost = new URL(localOrigin).host;
const dist = "dist-connected";

const common = {
  root,
  configFile: false,
  envDir: false,
  mode: "connected",
  // Keep this build's authenticated HTTP and WebSocket traffic on the loopback origin.
  define: { "import.meta.env.VITE_API_ORIGIN": JSON.stringify("") },
  build: { outDir: dist },
};

function localRequest(req) {
  if (req.headers.host !== localHost) return false;
  const site = req.headers["sec-fetch-site"];
  if (site && !["none", "same-origin"].includes(site)) return false;
  const origin = req.headers.origin;
  if (origin !== undefined) return origin === localOrigin;
  return !req.headers.upgrade && ["GET", "HEAD"].includes(req.method);
}

function allowProxy(req) {
  if (!localRequest(req) || !["GET", "HEAD", "PUT", "POST", "PATCH", "DELETE", "OPTIONS"].includes(req.method)) return false;
  const path = req.url.split("?")[0];
  if (path.includes("\\") || path.includes("//") || /%(?:2f|5c|2e)/i.test(path) ||
      path.split("/").some(segment => segment === "." || segment === "..")) return false;
  // Only the application's explicit Bearer header authenticates upstream HTTP.
  for (const name of Object.keys(req.headers)) {
    if (["cookie", "proxy-authorization", "forwarded"].includes(name) || name.startsWith("x-forwarded-")) {
      delete req.headers[name];
    }
  }
  return undefined;
}

export function connectedConfig() {
  const relay = {
    target: publicApi,
    changeOrigin: true,
    secure: true,
    followRedirects: false,
    bypass: allowProxy,
    configure(proxy) {
      proxy.on("proxyRes", response => { delete response.headers["set-cookie"]; });
    },
  };
  return {
    ...common,
    logLevel: "silent",
    preview: {
      host: "127.0.0.1", port: 3000, strictPort: true, cors: false,
      headers: { "Referrer-Policy": "no-referrer", "X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY" },
      proxy: {
        "^/(?:api|auth|community/posts|lost/items)(?:/|\\?|$)": relay,
        "^/ws$": { ...relay, ws: true },
      },
    },
    plugins: [{
      name: "loopback-host",
      configurePreviewServer(server) {
        server.middlewares.use((req, res, next) => {
          if (req.headers.host === localHost) return next();
          res.writeHead(403).end();
        });
      },
    }],
  };
}

if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) {
  if (process.argv[2] === "--build" && process.argv.length === 3) {
    await build(common);
    await writeShell(resolve(root, dist));
  } else if (process.argv.length !== 2) {
    throw new Error("npm run connected 로 실행해주세요.");
  } else {
    if (!existsSync(resolve(root, dist, "index.html"))) throw new Error("먼저 npm run build:connected 를 실행해주세요.");
    await preview(connectedConfig());
    console.log("Haazy 운영 API 연동 · " + localOrigin + "/login  (종료: Ctrl+C)");
  }
}
