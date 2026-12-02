(() => {
  const modal = document.getElementById('translation-modal');
  if (!modal) return;
  const draft = document.getElementById('translation-modal-text');
  const status = document.getElementById('translation-modal-status');
  const copy = document.getElementById('translation-modal-copy');
  const close = document.getElementById('translation-modal-close');
  const csrf = modal.querySelector('[name="csrfmiddlewaretoken"]').value;
  const requests = new Map();
  let current = 0;
  let opener;

  function showStatus(message) {
    status.textContent = message;
    status.hidden = !message;
  }

  function load(url) {
    if (!requests.has(url)) {
      const request = fetch(url, {
        method: 'POST', credentials: 'same-origin',
        headers: { Accept: 'application/json', 'X-CSRFToken': csrf },
        body: new URLSearchParams({ engine: 'offline' }),
      }).then(async response => {
        if (!(response.headers.get('content-type') || '').includes('application/json')) {
          throw new Error('เซสชันหมดอายุหรือบริการไม่พร้อม กรุณาโหลดหน้าใหม่');
        }
        const result = await response.json();
        if (!response.ok || !result.text) throw new Error(result.error || 'ยังสร้างคำแปลไม่ได้');
        return result;
      }).catch(error => {
        requests.delete(url);
        throw error;
      });
      requests.set(url, request);
    }
    return requests.get(url);
  }

  document.addEventListener('click', async event => {
    const trigger = event.target.closest('[data-translation-url]');
    if (!trigger) return;
    event.preventDefault();
    opener = trigger;
    const token = ++current;
    draft.textContent = '';
    copy.disabled = true;
    copy.textContent = 'คัดลอกคำแปล';
    showStatus('กำลังเรียบเรียงคำแปล กรุณารอสักครู่…');
    if (!modal.open) modal.showModal();
    try {
      const result = await load(trigger.dataset.translationUrl);
      if (token !== current || !modal.open) return;
      draft.textContent = result.text;
      copy.disabled = !result.copy_allowed;
      showStatus(result.copy_allowed ? '' : result.message || 'คำแปลยังไม่ครบ กรุณาตรวจต้นฉบับก่อนคัดลอก');
    } catch (error) {
      if (token === current && modal.open) showStatus(`แปลไม่สำเร็จ: ${error.message}`);
    }
  });

  close.addEventListener('click', () => modal.close());
  modal.addEventListener('click', event => {
    if (event.target !== modal) return;
    const rect = modal.getBoundingClientRect();
    if (event.clientX < rect.left || event.clientX > rect.right || event.clientY < rect.top || event.clientY > rect.bottom) modal.close();
  });
  modal.addEventListener('close', () => {
    current++;
    opener?.focus();
  });
  copy.addEventListener('click', async () => {
    if (copy.disabled) return;
    const token = current;
    try {
      await navigator.clipboard.writeText(draft.textContent.trim());
      if (token === current && modal.open) copy.textContent = 'คัดลอกแล้ว';
    } catch {
      if (token === current && modal.open) copy.textContent = 'คัดลอกไม่สำเร็จ';
    }
  });
})();
