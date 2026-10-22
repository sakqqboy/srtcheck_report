const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const path = require("node:path");
const { test } = require("node:test");
const vm = require("node:vm");

const script = readFileSync(path.join(__dirname, "..", "app", "static", "source_refresh.js"), "utf8");

function startPage(today, responseToday) {
  const form = { action: "/sources/import/", dataset: { today } };
  const status = { textContent: "" };
  const listeners = {};
  const requests = [];
  let reloads = 0;
  let interval;
  const document = {
    hidden: false,
    getElementById(id) {
      return { "source-refresh-form": form, "source-refresh-status": status }[id];
    },
    addEventListener(name, callback) { listeners[name] = callback; },
  };
  const window = {
    location: { reload() { reloads++; } },
    setInterval(callback, delay) { interval = { callback, delay }; },
  };
  vm.runInNewContext(script, {
    document, window, FormData: class {},
    fetch: async (url, options) => {
      requests.push({ url, options });
      return { ok: true, json: async () => ({ updated: false, accepted: 0, today: responseToday }) };
    },
  });
  return { document, interval, listeners, requests, status, get reloads() { return reloads; } };
}

const settle = () => new Promise(resolve => setImmediate(resolve));

test("opening and returning to the page checks today's source immediately", async () => {
  const page = startPage("2026-10-21", "2026-10-21");
  await settle();
  assert.equal(page.requests.length, 1);
  assert.equal(page.requests[0].options.method, "POST");
  assert.equal(page.interval.delay, 3 * 60 * 1000);
  page.document.hidden = true;
  page.listeners.visibilitychange();
  await settle();
  assert.equal(page.requests.length, 1);
  page.document.hidden = false;
  page.listeners.visibilitychange();
  await settle();
  assert.equal(page.requests.length, 2);
});

test("a date change reported by the server reloads the stale page", async () => {
  const page = startPage("2026-10-20", "2026-10-21");
  await settle();
  assert.equal(page.reloads, 1);
});
