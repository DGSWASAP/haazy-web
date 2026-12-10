import test from "node:test";
import assert from "node:assert/strict";
import { connectedConfig, localOrigin, publicApi } from "../scripts/connected.mjs";

test("connected profile pins the loopback listener and HTTPS/WSS upstream", () => {
  const config = connectedConfig();
  assert.equal(config.envDir, false);
  assert.equal(config.configFile, false);
  assert.equal(config.preview.host, "127.0.0.1");
  assert.equal(config.preview.port, 3000);
  assert.equal(config.preview.strictPort, true);
  assert.equal(localOrigin, "http://127.0.0.1:3000");
  assert.equal(publicApi, "https://haazy-aws.duckdns.org");
  for (const route of Object.values(config.preview.proxy)) {
    assert.equal(route.target, publicApi);
    assert.equal(route.secure, true);
    assert.equal(route.followRedirects, false);
  }
  assert.equal(config.preview.proxy["^/ws$"].ws, true);
});
test("app routes and binary API paths remain distinct", () => {
  const routes = Object.keys(connectedConfig().preview.proxy).map(key => new RegExp(key));
  for (const path of ["/auth/user/login","/api/users/me","/community/posts/1/photos/2","/lost/items/4/photos/1","/ws"]) {
    assert.equal(routes.filter(pattern => pattern.test(path)).length, 1, path);
  }
  for (const path of ["/login","/community/1","/lost/4","/chats/5","/brand/logo.webp"]) {
    assert.equal(routes.some(pattern => pattern.test(path)), false, path);
  }
});
