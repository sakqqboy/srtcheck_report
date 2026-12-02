(() => {
  "use strict";
  const save = document.getElementById("forecast-save");
  const refresh = document.getElementById("monthly-refresh");
  async function submit(form, status, onSuccess) {
    const button = form.querySelector("button");
    if (button.disabled) return;
    button.disabled = true;
    status.textContent = form === refresh ? "กำลังอ่านข้อมูลจาก Google Sheets…" : "กำลังเก็บประมาณการและประเมินผล…";
    try {
      const response = await fetch(form.action, {method: "POST", body: new FormData(form), credentials: "same-origin", headers: {"Accept": "application/json"}});
      const data = await response.json();
      if (!response.ok || data.error) throw new Error(data.error || "บันทึกไม่สำเร็จ");
      onSuccess(data);
    } catch (error) {
      status.textContent = "ยังไม่สำเร็จ: " + error.message + " — กดปุ่มเพื่อลองอีกครั้ง";
    } finally { button.disabled = false; }
  }
  if (save) {
    const status = document.getElementById("forecast-status");
    const run = () => submit(save, status, data => {
      status.textContent = data.saved ? `เก็บประมาณการ${data.retrospective ? 'ย้อนหลัง' : ''}แล้ว ${data.issued_at} น. · รหัส ${data.id.slice(0, 8)}` : "ข้อมูลยังไม่พอสำหรับบันทึกประมาณการ";
      if (data.evaluated_months) status.textContent += ` · ประเมินแล้ว ${data.evaluated_months} เดือน`;
      const history = document.getElementById("accuracy");
      if (history && data.history_html) history.outerHTML = data.history_html;
    });
    save.addEventListener("submit", event => { event.preventDefault(); run(); });
    run();
  }
  if (refresh) refresh.addEventListener("submit", event => {
    event.preventDefault();
    submit(refresh, document.getElementById("refresh-status"), () => window.location.reload());
  });
})();
