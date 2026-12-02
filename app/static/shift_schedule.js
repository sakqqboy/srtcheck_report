"use strict";
(() => {
  const form = document.getElementById("shift-grid-form");
  if (!form) return;
  const cells = [...form.querySelectorAll("[data-shift-cell]")];
  let dirty = false;
  const update = () => {
    const count = cells.filter(cell => /^[0-4]$/.test(cell.value)).length;
    const filled = document.getElementById("shift-filled");
    if (filled && cells.length) filled.textContent = `กรอกแล้ว ${count}/${cells.length} ช่อง`;
  };
  for (const cell of cells) {
    cell.addEventListener("focus", () => cell.select());
    cell.addEventListener("beforeinput", event => {
      if (event.data == null || !event.inputType.startsWith("insert")) return;
      const next = cell.value.slice(0, cell.selectionStart) + event.data + cell.value.slice(cell.selectionEnd);
      if (!/^[0-4]?$/.test(next)) event.preventDefault();
    });
    cell.addEventListener("paste", event => {
      if (!/^[0-4]$/.test(event.clipboardData.getData("text"))) event.preventDefault();
    });
    cell.addEventListener("input", event => {
      cell.setCustomValidity(/^[0-4]$/.test(cell.value) ? "" : "กรอกเลข 0–4 เพียงหนึ่งตัว");
      cell.parentElement.dataset.shift = cell.value;
      cell.removeAttribute("aria-invalid");
      dirty = true;
      document.getElementById("shift-dirty").textContent = "มีการแก้ไขที่ยังไม่บันทึก";
      const confirm = document.getElementById("shift-confirm");
      if (confirm) confirm.remove();
      const warning = document.getElementById("coverage-warning");
      if (warning) warning.hidden = true;
      update();
      if (/^[0-4]$/.test(cell.value) && !event.isComposing) {
        cells[cells.indexOf(cell) + 1]?.focus();
      }
    });
    cell.addEventListener("keydown", event => {
      const row = cell.closest("tr");
      const columns = row.querySelectorAll("[data-shift-cell]").length;
      const index = cells.indexOf(cell);
      if ((event.key === "Backspace" || event.key === "Delete") && !event.shiftKey && !event.ctrlKey && !event.altKey && !event.metaKey && !event.isComposing) {
        event.preventDefault();
        // One press clears this cell OR moves left, never both. Holding the
        // key must not erase neighbouring shifts through repeated keydowns.
        if (event.repeat) return;
        if (cell.value !== "") {
          cell.value = "";
          cell.dispatchEvent(new Event("input", {bubbles: true}));
        } else if (index % columns > 0) {
          cells[index - 1].focus();
        }
        return;
      }
      const delta = {ArrowRight: 1, ArrowLeft: -1, ArrowDown: columns, ArrowUp: -columns, Enter: 1}[event.key];
      if (delta !== undefined && !event.shiftKey && !event.ctrlKey && !event.altKey) {
        event.preventDefault();
        cells[index + delta]?.focus();
      }
    });
  }
  form.addEventListener("submit", () => { dirty = false; });
  window.addEventListener("beforeunload", event => {
    if (dirty) { event.preventDefault(); event.returnValue = ""; }
  });
  document.getElementById("coverage-warning")?.focus();
})();
