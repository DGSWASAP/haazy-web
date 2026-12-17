import { createHash } from "node:crypto";
import { readFile, readdir, writeFile } from "node:fs/promises";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";

export async function writeShell(root) {
  const assets = (await readdir(resolve(root, "assets"))).sort()
    .filter(name => /^[\w.-]+\.(js|css)$/.test(name)).map(name => "/assets/" + name);
  const paths = ["/index.html", "/brand/logo.webp", ...assets];
  const source = await readFile(new URL("./worker.js", import.meta.url), "utf8");
  const version = createHash("sha256").update(source).update(JSON.stringify(paths))
    .update(await readFile(resolve(root, "index.html"))).digest("hex");
  await writeFile(resolve(root, "chat-shell.js"),
    `const version = "${version}";\nconst paths = ${JSON.stringify(paths)};\n` + source);
}

if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href)
  await writeShell(resolve("dist"));
