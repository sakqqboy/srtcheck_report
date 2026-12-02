const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {test} = require('node:test');
const vm = require('node:vm');
const path = require('node:path');
const script = readFileSync(path.join(__dirname, '..', 'app/static/monthly_word.js'), 'utf8');
const settle = () => new Promise(resolve => setImmediate(resolve));

function page() {
  const el = () => ({events: {}, disabled: false, textContent: '', innerHTML: 'initial', attrs: {},
    classList: {add() {}, remove() {}}, addEventListener(name, fn) {this.events[name] = fn;},
    setAttribute(name, value) {this.attrs[name] = value;}});
  const form = el(), preview = el(), status = el(), generate = el(), refresh = el();
  form.dataset = {previewUrl: '/reports/monthly/word/preview'};
  const requests = [];
  vm.runInNewContext(script, {document: {getElementById(id) {return {'word-form':form, 'word-detail-preview':preview,
    'word-preview-status':status, 'word-generate':generate, 'word-preview-refresh':refresh}[id];}},
    FormData: class {}, fetch: () => new Promise((resolve,reject) => requests.push({resolve,reject}))});
  return {form, preview, status, generate, refresh, requests,
    change() {form.events.change({target: {matches: () => true}});},
    answer(n, html) {requests[n].resolve({ok:true,json:async()=>({html})});}};
}

test('latest selected shift wins and export waits until that preview succeeds', async () => {
  const p = page(); p.change(); p.change();
  assert.equal(p.generate.disabled, true);
  let blocked=false; p.form.events.submit({preventDefault(){blocked=true;}});
  assert.equal(blocked,true);
  p.answer(1,'latest shift'); await settle();
  assert.equal(p.preview.innerHTML,'latest shift'); assert.equal(p.generate.disabled,false);
  p.answer(0,'old shift'); await settle();
  assert.equal(p.preview.innerHTML,'latest shift');
  blocked=false; p.form.events.submit({preventDefault(){blocked=true;}}); assert.equal(blocked,false);
});

test('failed preview blocks export until a manual refresh succeeds', async () => {
  const p=page(); p.change(); p.requests[0].reject(new Error('network unavailable')); await settle();
  assert.equal(p.generate.disabled,true); assert.match(p.status.textContent,/network unavailable/);
  assert.equal(p.preview.innerHTML,'initial');
  p.refresh.events.click(); p.answer(1,'recovered'); await settle();
  assert.equal(p.preview.innerHTML,'recovered'); assert.equal(p.generate.disabled,false);
  assert.equal(p.preview.attrs['aria-busy'],'false');
});
