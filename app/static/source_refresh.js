(() => {
  const form = document.getElementById("source-refresh-form");
  const status = document.getElementById("source-refresh-status");
  if (!form || !status) return;
  const translationModal = document.getElementById("translation-modal");
  let pendingReload = false;
  translationModal?.addEventListener("close", () => {
    if (pendingReload) window.location.reload();
  });

  let inFlight = false;
  async function refresh() {
    if (inFlight || translationModal?.open) return;
    inFlight = true;
    status.textContent = "กำลังตรวจข้อมูลใหม่จาก Google Sheets…";
    try {
      const response = await fetch(form.action, {
        method: "POST",
        body: new FormData(form),
        headers: { Accept: "application/json" },
        credentials: "same-origin",
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || "ดึงข้อมูลไม่สำเร็จ");
      if (result.updated || result.reload || result.today !== form.dataset.today) {
        if (translationModal?.open) pendingReload = true;
        else window.location.reload();
        return;
      }
      status.textContent = result.accepted
        ? `บันทึกหรืออัปเดต ${result.accepted} รายการแล้ว · ตรวจอีกใน 3 นาที`
        : "ตรวจข้อมูลล่าสุดแล้ว ยังไม่มีรายการใหม่ · ตรวจอีกใน 3 นาที";
    } catch (error) {
      status.textContent = `รีเฟรชไม่สำเร็จ: ${error.message} · จะลองอีกครั้งใน 3 นาที`;
    } finally {
      inFlight = false;
    }
  }

  window.setInterval(refresh, 3 * 60 * 1000);
  document.addEventListener("visibilitychange", () => {
    if (!document.hidden) refresh();
  });
  refresh();
})();
