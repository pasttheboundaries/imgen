// Live cost estimate on the generate form: ask the server (reuses pricing logic).
(function () {
  const form = document.querySelector(".genform");
  if (!form) return;
  const url = form.dataset.estimateUrl;
  const out = document.getElementById("estimate");
  const fields = ["f-model", "f-size", "f-quality", "f-n"].map((id) => document.getElementById(id));

  async function refresh() {
    const [model, size, quality, n] = fields.map((f) => (f ? f.value : ""));
    const q = new URLSearchParams({ model, size, quality, n });
    try {
      const resp = await fetch(`${url}?${q.toString()}`, { credentials: "same-origin" });
      const data = await resp.json();
      out.textContent = data.cost === null ? "nieznany (brak ceny w tabeli)" : `~$${Number(data.cost).toFixed(4)}`;
    } catch (e) {
      out.textContent = "—";
    }
  }

  fields.forEach((f) => f && f.addEventListener("input", refresh));
  refresh();
})();

// Copy a card's prompt to the clipboard (event delegation; works for lazy cards too).
document.addEventListener("click", async (e) => {
  const btn = e.target.closest(".copy-prompt");
  if (!btn) return;
  try {
    await navigator.clipboard.writeText(btn.dataset.prompt || "");
    const original = btn.textContent;
    btn.textContent = "Skopiowano";
    setTimeout(() => { btn.textContent = original; }, 1500);
  } catch (err) {
    btn.textContent = "Błąd kopiowania";
  }
});
