const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const path = require('node:path');
const { test } = require('node:test');
const vm = require('node:vm');
const script = readFileSync(path.join(__dirname, '..', 'app', 'static', 'source_translation.js'), 'utf8');
const settle = () => new Promise(resolve => setImmediate(resolve));

function page() {
  const element = () => ({ textContent: '', hidden: false, disabled: false, events: {},
    addEventListener(name, callback) { this.events[name] = callback; } });
  const modal = element(), draft = element(), status = element(), copy = element(), close = element();
  modal.open = false;
  modal.querySelector = () => ({ value: 'csrf-token' });
  modal.showModal = () => { modal.open = true; };
  modal.close = () => { modal.open = false; modal.events.close(); };
  const requests = [], clipboard = [];
  const document = element();
  document.getElementById = id => ({ 'translation-modal': modal, 'translation-modal-text': draft,
    'translation-modal-status': status, 'translation-modal-copy': copy, 'translation-modal-close': close })[id];
  vm.runInNewContext(script, { document, URLSearchParams, navigator: { clipboard: {
    async writeText(text) { clipboard.push(text); },
  } }, fetch: (url, options) => new Promise(resolve => requests.push({ url, options, resolve })) });
  const trigger = url => ({ dataset: { translationUrl: url }, focused: false, focus() { this.focused = true; } });
  const click = target => document.events.click({ target: { closest: () => target }, preventDefault() {} });
  const respond = (index, result, ok = true) => requests[index].resolve({ ok,
    headers: { get: () => 'application/json' }, json: async () => result });
  return { modal, draft, status, copy, close, requests, clipboard, trigger, click, respond };
}

test('modal opens immediately, copies only the draft, and restores focus on close', async () => {
  const p = page(), opener = p.trigger('/translate/source/one/PID/');
  const pending = p.click(opener);
  assert.equal(p.modal.open, true);
  assert.equal(p.copy.disabled, true);
  assert.equal(p.requests[0].options.headers['X-CSRFToken'], 'csrf-token');
  p.respond(0, { text: 'The special passenger train No. 744.', copy_allowed: true });
  await pending;
  assert.equal(p.status.hidden, true);
  await p.copy.events.click();
  assert.deepEqual(p.clipboard, ['The special passenger train No. 744.']);
  p.close.events.click();
  assert.equal(p.modal.open, false);
  assert.equal(opener.focused, true);
});

test('a late result cannot overwrite another row and reopening reuses its request', async () => {
  const p = page(), first = p.trigger('/one/'), second = p.trigger('/two/');
  const pendingFirst = p.click(first);
  p.modal.close();
  const pendingSecond = p.click(second);
  p.respond(1, { text: 'Second announcement', copy_allowed: true });
  await pendingSecond;
  p.respond(0, { text: 'First announcement', copy_allowed: true });
  await pendingFirst;
  assert.equal(p.draft.textContent, 'Second announcement');
  p.modal.close();
  await p.click(first);
  assert.equal(p.draft.textContent, 'First announcement');
  assert.equal(p.requests.length, 2);
});

test('failure clears the previous draft and unsafe drafts cannot be copied', async () => {
  const p = page(), opener = p.trigger('/one/');
  const failed = p.click(opener);
  p.respond(0, { error: 'Temporarily unavailable' }, false);
  await failed;
  assert.equal(p.copy.disabled, true);
  assert.equal(p.draft.textContent, '');
  assert.match(p.status.textContent, /Temporarily unavailable/);
  p.modal.close();
  const retry = p.click(opener);
  p.respond(1, { text: 'Incomplete draft', copy_allowed: false, message: 'Station name missing' });
  await retry;
  await p.copy.events.click();
  assert.equal(p.status.textContent, 'Station name missing');
  assert.equal(p.copy.disabled, true);
  assert.deepEqual(p.clipboard, []);
});
