// The Search screen (specs/28 §12): Seeker looks through the jungle with his binoculars while
// the companies being found float up around him, then he shows the result and sends you to
// your matches. It starts the
// `find` run (search + score), reads its progress lines (`@jh {...}`) and shows them.
(function () {
  const root = document.getElementById('hunt');
  if (!root) return;
  const el = document.getElementById('hunt-seeker');
  const manifest = JSON.parse(el.dataset.clips);
  const base = el.dataset.base;
  const motion = document.documentElement.dataset.motion === '1';
  const title = document.getElementById('hunt-title');
  const status = document.getElementById('hunt-status');
  const bar = document.getElementById('hunt-bar');
  const fill = document.getElementById('hunt-fill');
  const go = document.getElementById('hunt-go');
  const fail = document.getElementById('hunt-fail');
  const chips = document.getElementById('hunt-chips');
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const url = (name) => base + manifest.clips[name].file + '?v=' + el.dataset.v;
  let token = 0;

  function show(clip, i) {
    const c = manifest.clips[clip];
    el.style.backgroundImage = 'url(' + url(clip) + ')';
    el.style.backgroundSize = c.frames * 100 + '% 100%';
    el.style.backgroundPosition = c.frames > 1 ? (i * 100) / (c.frames - 1) + '% 0' : '0 0';
  }
  // `slow` stretches every frame: this screen is meant to feel calm and unhurried
  const SLOW = 1.9;
  async function play(clip, loops) {
    const mine = ++token;
    const c = manifest.clips[clip];
    for (let n = 0; loops === 0 || n < loops; n++) {
      for (let k = 0; k < c.frames; k++) {
        if (mine !== token) return false;
        show(clip, k);
        await wait((1000 / c.fps) * SLOW);
      }
    }
    return mine === token;
  }
  const post = async (path, body) => {
    const res = await fetch(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
    return { status: res.status, data: await res.json() };
  };

  // --- the companies that float around him (positions are % of the scene, away from Seeker)
  const SLOTS = [[10, 10], [28, 6], [46, 5], [64, 7], [82, 10], [6, 38], [16, 58], [26, 30], [74, 34], [84, 56], [92, 30], [12, 80], [86, 80]];
  const queue = [];
  const seen = new Set();
  const busy = new Set();
  let spawnTimer = 0;

  function enqueue(names) {
    (names || []).forEach((name) => {
      if (!name || seen.has(name)) return;
      seen.add(name);
      queue.push(name);
      if (queue.length > 40) queue.shift();
    });
  }
  function initials(name) {
    const words = name.replace(/[^\p{L}\p{N} ]/gu, ' ').split(/\s+/).filter(Boolean);
    return ((words[0] || '?')[0] + (words[1] ? words[1][0] : '')).toUpperCase();
  }
  function spawn() {
    if (!queue.length || busy.size >= 8) return;
    const free = SLOTS.map((_, i) => i).filter((i) => !busy.has(i));
    if (!free.length) return;
    const slot = free[Math.floor(Math.random() * free.length)];
    const name = queue.shift();
    const chip = document.createElement('div');
    chip.className = 'hunt-chip hc-' + (name.length % 4);
    chip.style.left = SLOTS[slot][0] + '%';
    chip.style.top = SLOTS[slot][1] + '%';
    const av = document.createElement('span');
    av.className = 'hc-av';
    av.textContent = initials(name);
    const label = document.createElement('span');
    label.className = 'hc-name';
    label.textContent = name.length > 22 ? name.slice(0, 21) + '…' : name;
    chip.append(av, label);
    chips.append(chip);
    busy.add(slot);
    setTimeout(() => { chip.remove(); busy.delete(slot); }, 3000);
  }
  function startChips() { if (motion && !spawnTimer) spawnTimer = setInterval(spawn, 380); }
  function stopChips() { clearInterval(spawnTimer); spawnTimer = 0; }

  // --- the run
  const stats = { checked: 0, total: 0, found: 0 };
  const plain = [];
  let next = 0;
  let runId = null;
  let startedAt = Date.now() / 1000;
  let finished = false;

  const progress = (pct, indeterminate) => {
    bar.hidden = false;
    bar.classList.toggle('indet', !!indeterminate);
    fill.style.width = indeterminate ? '' : Math.min(100, pct) + '%';
  };
  function counts() {
    status.textContent = window.t('js.search.counts', { checked: stats.checked, total: stats.total || stats.checked, found: stats.found });
  }
  function handle(event) {
    if (event.k === 'plan') { stats.total = event.sources; counts(); }
    else if (event.k === 'source') {
      stats.checked += 1;
      stats.found += event.n || 0;
      enqueue(event.c);
      counts();
      progress(stats.total ? (stats.checked / stats.total) * 60 : 10, false);
    } else if (event.k === 'phase' && event.name === 'filter') {
      title.textContent = window.t('js.search.filtering');
      status.textContent = window.t('js.search.filtering_text');
      progress(66, false);
    } else if (event.k === 'phase' && event.name === 'score') {
      title.textContent = window.t('js.search.scoring');
      status.textContent = window.t('js.search.scoring_n', { count: event.n || 0 });
      enqueue(event.c);
      progress(0, true);
    }
  }
  function eat(log) {
    log.split('\n').forEach((line) => {
      if (!line) return;
      if (line.startsWith('@jh ')) {
        try { handle(JSON.parse(line.slice(4))); } catch (e) { /* a half line: ignore */ }
      } else plain.push(line);
    });
  }
  const grab = (re) => { for (const l of plain) { const m = l.match(re); if (m) return m; } return null; };

  async function finish(ok) {
    finished = true;
    stopChips();
    progress(100, false);
    setTimeout(() => { bar.hidden = true; }, 700);
    if (ok) {
      const fetched = grab(/fetched \d+ postings from \d+ sources \(\d+ failed\) · new (\d+)/);
      const passed = grab(/(\d+) postings currently pass your criteria/);
      const scored = grab(/scored (\d+) postings/);
      const skipped = grab(/score skipped: (.*)/);
      const parts = [];
      if (fetched) parts.push(window.t('js.search.sum_new', { count: fetched[1] }));
      if (passed) parts.push(window.t('js.search.sum_passed', { count: passed[1] }));
      if (scored) parts.push(window.t('js.search.sum_scored', { count: scored[1] }));
      title.textContent = window.t('js.search.done');
      status.textContent = (parts.length ? parts.join(' · ') : window.t('js.search.nothing')) + (skipped ? '. ' + window.t('js.search.skipped', { reason: skipped[1] }) : '');
      if (motion) { await play('celebrate', 1); play('idle', 0); } else show('idle', 0);
      await wait(motion ? 2200 : 3500);  // time to read the summary, then on to the matches
      // only what this search found: the postings that were not here before it started
      location.href = '/jobs?status=best&new=' + encodeURIComponent(new Date(startedAt * 1000).toISOString());
      return;
    } else {
      const error = plain.slice().reverse().find((l) => l.startsWith('error:'));
      title.textContent = window.t('js.search.fail_title');
      status.textContent = error ? error.replace(/^error:\s*/, '') : window.t('js.search.fail_text');
      if (motion) { await play('confused', 1); play('idle', 0); } else show('idle', 0);
    }
    fail.hidden = false;
  }
  async function poll() {
    if (finished) return;
    try {
      const res = await fetch('/api/runs/' + runId + '?since=' + next);
      if (!res.ok) throw new Error('lost');
      const data = await res.json();
      next = data.next;
      if (data.started_at) startedAt = data.started_at;
      eat(data.log || '');
      if (data.status !== 'running') { await finish(data.status === 'ok'); return; }
    } catch (err) { /* try again */ }
    setTimeout(poll, 700);
  }
  function hunting() {
    go.hidden = true;
    fail.hidden = true;
    title.textContent = window.t('js.search.looking');
    status.textContent = '';
    progress(4, false);
    if (motion) play('search', 0); else show('idle', 0);
    startChips();
  }
  async function attach(id, note) {
    runId = id;
    hunting();
    if (note) status.textContent = note;
    poll();
  }
  async function begin() {
    const first = await post('/api/runs', { id: 'find' });
    if (first.status === 200) { history.replaceState(null, '', '/search'); attach(first.data.id); return; }
    if (first.status === 409) {
      const active = await (await fetch('/api/runs/active')).json();
      if (active.id) { history.replaceState(null, '', '/search'); attach(active.id, window.t('js.search.joined')); return; }
    }
    go.hidden = false;
    title.textContent = window.t('js.search.fail_title');
    status.textContent = (first.data && first.data.error) || window.t('js.search.fail_text');
  }

  ['search', 'idle', 'celebrate', 'confused'].forEach((n) => { new Image().src = url(n); });
  show('idle', 0);
  go.addEventListener('click', begin);
  if (root.dataset.start === '1') begin();
  else {
    // a plain visit: join a search that is running, otherwise wait for the button
    fetch('/api/runs/active').then((r) => r.json()).then((a) => { if (a.id) attach(a.id); }).catch(() => {});
  }
})();
