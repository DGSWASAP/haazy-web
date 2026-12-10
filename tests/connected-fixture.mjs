// Integration test runner: the only backend used here is the isolated Spring fixture.
import { preview } from "vite";
import { connectedConfig } from "../scripts/connected.mjs";

const config = connectedConfig();
for (const route of Object.values(config.preview.proxy)) {
  route.target = "http://127.0.0.1:18494";
}
config.preview.headers["X-Haazy-Isolated-Test"] = "synthetic-spring";
await preview(config);
console.log("Connected-mode fixture on http://127.0.0.1:3000");
