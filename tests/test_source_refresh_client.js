const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const path = require("node:path");
const { test } = require("node:test");
const vm = require("node:vm");

const script = readFileSync(path.join(__dirname, "..", "app", "static", "source_refresh.js"), "utf8");

function startPage(today, responseToday, reload = false) {
  const form = { action: "/sources/import/", dataset: { today } };
  const status = { textContent: "" };
  const modal = { open: false, addEventListener(name, callback) { this[name] = callback; } };
  const listeners = {};
  const requests = [];
  let reloads = 0;
  let interval;
  const document = {
    hidden: false,
    getElementById(id) {
      return { "source-refresh-form": form, "source-refresh-status": status, "translation-modal": modal }[id];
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
      return { ok: true, json: async () => ({ updated: false, accepted: 0, today: responseToday, reload }) };
    },
  });
  return { document, interval, listeners, requests, status, modal, get reloads() { return reloads; } };
}

const settle = () => new Promise(resolve => setImmediate(resolve));

test("opening and returning to the page checks today's source immediately", async () => {
  const page = startPage("2026-10-21", "2026-10-21");
  await settle();
  assert.equal(page.requests.length, 1);
  assert.equal(page.requests[0].options.method, "POST");
  assert.equal(page.status.textContent, "");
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

test("a batch imported in another session reloads the stale page", async () => {
  const page = startPage("2026-11-09", "2026-11-09", true);
  await settle();
  assert.equal(page.reloads, 1);
});

test("refresh waits until a translation modal closes before reloading", async () => {
  const page = startPage("2026-11-17", "2026-11-17", true);
  page.modal.open = true;
  await settle();
  assert.equal(page.reloads, 0);
  page.interval.callback();
  assert.equal(page.requests.length, 1);
  page.modal.open = false;
  page.modal.close();
  assert.equal(page.reloads, 1);
});
