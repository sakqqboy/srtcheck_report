(() => {
  const form = document.getElementById('translation-form');
  const input = document.getElementById('id_thai_text');
  const counter = document.getElementById('translation-count');
  if (!form || !input) return;
  const originalText = input.value;
  const markStale = () => {
    const notice = document.getElementById('translation-stale');
    if (!notice || input.value === originalText) return;
    notice.hidden = false;
    const copy = document.querySelector('[data-copy-target="english-draft"]');
    if (copy) copy.disabled = true;
    const preview = document.querySelector('.pid-preview');
    if (preview) preview.hidden = true;
  };
  const updateCount = () => { counter.textContent = Array.from(input.value).length.toLocaleString('en-US'); };
  updateCount();
  input.addEventListener('input', () => { updateCount(); markStale(); });
  form.querySelectorAll('[data-example]').forEach((button) => {
    button.addEventListener('click', () => {
      input.value = button.dataset.example;
      input.focus();
      updateCount();
      markStale();
    });
  });
  form.addEventListener('submit', (event) => {
    if (form.dataset.busy === 'true') { event.preventDefault(); return; }
    // Disabling the submitter drops its name/value from native form submission.
    const engine = document.createElement('input');
    engine.type = 'hidden'; engine.name = 'engine'; engine.value = event.submitter?.value || 'ai';
    form.appendChild(engine);
    form.dataset.busy = 'true';
    form.setAttribute('aria-busy', 'true');
    form.querySelectorAll('button').forEach((button) => { button.disabled = true; });
    document.getElementById('translation-progress').hidden = false;
  });
})();
