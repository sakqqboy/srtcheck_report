"use strict";
document.getElementById("word-month")?.addEventListener("change", () => {
  document.getElementById("word-filter").requestSubmit();
});

(() => {
  const form = document.getElementById("word-form");
  if (!form) return;
  const preview = document.getElementById("word-detail-preview");
  const status = document.getElementById("word-preview-status");
  const generate = document.getElementById("word-generate");
  let sequence = 0;
  let ready = !generate.disabled;
  async function refreshPreview() {
    const current = ++sequence;
    ready = false;
    generate.disabled = true;
    preview.setAttribute("aria-busy", "true");
    status.textContent = "กำลังอัปเดตตัวอย่างตามผลัดที่เลือก…";
    status.classList.remove("mw-error");
    try {
      const response = await fetch(form.dataset.previewUrl, {
        method: "POST", body: new FormData(form), credentials: "same-origin",
      });
      const result = await response.json();
      if (current !== sequence) return;
      if (!response.ok || typeof result.html !== "string") throw new Error(result.error || "อัปเดตตัวอย่างไม่สำเร็จ");
      preview.innerHTML = result.html;
      status.textContent = "ตัวอย่างอัปเดตแล้ว · ใช้ผลัดและข้อมูลเดียวกับไฟล์ส่งออก";
      ready = true;
    } catch (error) {
      if (current !== sequence) return;
      status.textContent = `${error.message || "อัปเดตตัวอย่างไม่สำเร็จ"} กรุณากดอัปเดตตัวอย่างอีกครั้งก่อนสร้างรายงาน`;
      status.classList.add("mw-error");
    } finally {
      if (current === sequence) {
        preview.setAttribute("aria-busy", "false");
        generate.disabled = !ready;
      }
    }
  }
  form.addEventListener("change", event => {
    if (event.target.matches('select[name^="shift_"], select[name^="record_"]')) refreshPreview();
  });
  document.getElementById("word-preview-refresh").addEventListener("click", refreshPreview);
  form.addEventListener("submit", event => { if (!ready) event.preventDefault(); });
})();
