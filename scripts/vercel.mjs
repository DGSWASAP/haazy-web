import { copyFile } from "node:fs/promises";
import { resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { build } from "vite";

const root = fileURLToPath(new URL("../", import.meta.url));
const output = resolve(root, ".vercel/output");

await build({
  root,
  mode: "vercel",
  configFile: false,
  envDir: false,
  build: {
    outDir: resolve(output, "static"),
    emptyOutDir: true,
    sourcemap: false,
  },
});
await copyFile(resolve(root, "deploy/vercel-output.json"), resolve(output, "config.json"));
