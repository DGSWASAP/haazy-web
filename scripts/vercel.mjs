import { writeShell } from "./shell.mjs";
import { createHash } from "node:crypto";
import { copyFile, readFile, writeFile } from "node:fs/promises";
import { resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { build } from "vite";

const root = fileURLToPath(new URL("../", import.meta.url));
const output = resolve(root, ".vercel/output");
const assets = resolve(output, "static");

await build({
  root,
  mode: "vercel",
  configFile: false,
  envDir: false,
  // Keep HTTP requests same-origin even when the shell exports VITE_API_ORIGIN.
  envPrefix: [],
  build: {
    outDir: assets,
    emptyOutDir: true,
    sourcemap: false,
  },
});

// Vite includes content-hashed script and stylesheet paths in the built HTML.
// Rebuilding identical files must not prompt an already up-to-date tab.
const index = resolve(assets, "index.html");
const html = await readFile(index, "utf8");
const version = createHash("sha256").update(html).digest("hex");
await writeFile(index, html.replace("</head>", `  <meta name="haazy-version" content="${version}">\n  </head>`));
await writeFile(resolve(assets, "version.json"), JSON.stringify({ version }));
await copyFile(resolve(root, "deploy/vercel-output.json"), resolve(output, "config.json"));
await writeShell(assets);
