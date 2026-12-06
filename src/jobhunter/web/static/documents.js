// Documents: select several packages and delete them in one go (specs/28 §11).
(function () {
  const root = document.getElementById('docs');
  const toggle = document.getElementById('select-toggle');
  if (!root || !toggle) return;
  const bar = document.getElementById('sel-bar');
  const count = document.getElementById('sel-count');
  const del = document.getElementById('sel-delete');
  const boxes = () => Array.from(root.querySelectorAll('[data-pick]'));
  const picked = () => boxes().filter((b) => b.checked);

  function sync() {
    const n = picked().length;
    count.textContent = window.t('js.docs.selected', { count: n });
    del.disabled = n === 0;
  }
  function mode(on) {
    root.classList.toggle('selecting', on);
    toggle.setAttribute('aria-pressed', String(on));
    bar.hidden = !on;
    toggle.hidden = on;
    if (!on) boxes().forEach((b) => { b.checked = false; });
    sync();
  }
  toggle.addEventListener('click', () => mode(!root.classList.contains('selecting')));
  document.getElementById('sel-done').addEventListener('click', () => mode(false));
  document.getElementById('sel-all').addEventListener('click', () => {
    const every = boxes().every((b) => b.checked);
    boxes().forEach((b) => { b.checked = !every; });
    sync();
  });
  root.addEventListener('change', (ev) => { if (ev.target.matches('[data-pick]')) sync(); });
  del.addEventListener('click', async () => {
    const ids = picked().map((b) => Number(b.dataset.pick));
    if (!ids.length || !confirm(window.t('js.docs.confirm', { count: ids.length }))) return;
    del.disabled = true;
    try {
      const res = await fetch('/api/packages/delete', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ job_ids: ids }),
      });
      if (!res.ok) throw new Error('failed');
      location.reload();
    } catch (err) {
      count.textContent = window.t('js.docs.failed');
      del.disabled = false;
    }
  });
})();
