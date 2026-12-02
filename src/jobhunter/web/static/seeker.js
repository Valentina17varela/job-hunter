// The guide on the stage (specs/27): plays Seeker's sprite strips and reveals the options.
(function () {
  const el = document.getElementById('seeker');
  if (!el) return;
  const stage = el.closest('.guide');
  const wrap = document.getElementById('seeker-wrap');
  const manifest = JSON.parse(el.dataset.clips);
  const base = el.dataset.base;
  const url = (name) => base + manifest.clips[name].file + '?v=' + el.dataset.v;
  const form = document.getElementById('answer');
  const options = form || document.getElementById('guide-options');
  const bubble = document.getElementById('bubble');
  const ask = document.getElementById('say-ask');
  const motion = document.documentElement.dataset.motion === '1';
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  let token = 0;

  el.style.aspectRatio = manifest.width + ' / ' + manifest.height;

  function show(clip, i) {
    const c = manifest.clips[clip];
    el.style.backgroundImage = 'url(' + url(clip) + ')';
    el.style.backgroundSize = c.frames * 100 + '% 100%';
    el.style.backgroundPosition = c.frames > 1 ? (i * 100) / (c.frames - 1) + '% 0' : '0 0';
  }

  // Plays a clip `loops` times (or forever when loops is 0); a newer play() stops the older one.
  async function play(clip, { loops = 1, reverse = false, from = 0, onFrame } = {}) {
    const mine = ++token;
    const c = manifest.clips[clip];
    const gap = 1000 / c.fps;
    for (let n = 0; loops === 0 || n < loops; n++) {
      for (let k = from; k < c.frames; k++) {
        if (mine !== token) return false;
        const i = reverse ? c.frames - 1 - k : k;
        show(clip, i);
        if (onFrame) onFrame(i);
        await wait(gap);
      }
    }
    return mine === token;
  }

  const reveal = (node) => node && node.classList.add('show');

  function preload(names) {
    names.forEach((name) => { const img = new Image(); img.src = url(name); });
  }

  async function run() {
    const done = stage.dataset.setup === 'done' && !form;
    if (!motion) {
      show('idle', 0);
      [bubble, ask, options].forEach(reveal);
      return;
    }
    preload(done ? ['idle', 'walk', 'greet', 'options'] : ['idle', 'walk', 'greet', 'talk']);
    show('walk', 0);
    wrap.classList.add('entering');
    play('walk', { loops: 0 });
    await wait(60);
    wrap.classList.add('arrived');
    await wait(1100);
    reveal(bubble);
    await play('greet', { loops: 2 });
    reveal(ask);
    if (done) {
      let shown = false;
      await play('options', { onFrame: (i) => { if (i >= 5 && !shown) { shown = true; reveal(options); } } });
      reveal(options);
      await wait(2600);
      await play('options', { reverse: true });
    } else {
      await play('talk', { loops: 2 });
      reveal(options);
    }
    play('idle', { loops: 0 });
  }

  // Setup conversation (specs/27 §13): the clip follows what is happening. He talks while he
  // asks, takes notes while the person types, celebrates a saved answer, and is confused by an
  // answer he cannot read.
  function converse() {
    const text = document.getElementById('answer-text');
    const hint = document.getElementById('answer-hint');
    const skip = document.getElementById('answer-skip');
    const line = document.getElementById('say-greet');
    const askLine = document.getElementById('say-ask');
    let question = askLine.textContent;  // the question on screen, shown under an error message
    const said = document.getElementById('said');
    let idleTimer = 0;
    let busy = false;

    const post = async (url, body) => {
      const res = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
      return res.json();
    };
    const settle = () => { if (motion) play('idle', { loops: 0 }); };

    text.addEventListener('input', () => {
      said.replaceChildren();
      if (!motion || busy) return;
      if (!idleTimer) play('notes', { loops: 0 });
      clearTimeout(idleTimer);
      idleTimer = setTimeout(() => { idleTimer = 0; settle(); }, 1500);
    });
    text.addEventListener('keydown', (ev) => {
      if (ev.key === 'Enter' && !ev.shiftKey) { ev.preventDefault(); form.requestSubmit(); }
    });

    const stopTyping = () => { clearTimeout(idleTimer); idleTimer = 0; };

    async function confused(reason, example) {
      said.replaceChildren();
      line.textContent = reason;
      askLine.textContent = question;
      askLine.hidden = false;
      hint.textContent = example ? 'Example: ' + example : '';
      if (motion) { await play('confused'); settle(); }
    }

    function chips(list, question, removable) {
      said.replaceChildren();
      if (!removable) return;
      list.forEach((label) => {
        const li = document.createElement('li');
        const b = document.createElement('button');
        b.type = 'button';
        b.setAttribute('aria-label', 'Remove ' + label);
        b.textContent = '×';
        li.append(label + ' ', b);
        b.addEventListener('click', async () => {
          const r = await post('/api/guide/chip', { question, remove: label });
          if (r.ok) li.remove(); else confused(r.reason, r.example);
        });
        said.append(li);
      });
    }

    async function ask(next) {
      if (!next) { location.reload(); return; }
      // a new question is a new dialogue: the previous reply and chips are gone
      said.replaceChildren();
      question = next.ask;
      line.textContent = next.ask;
      askLine.hidden = true;
      form.dataset.question = next.key;
      text.placeholder = next.example;
      hint.textContent = 'Example: ' + next.example;
      skip.hidden = !next.skippable;
      text.value = '';
      text.focus({ preventScroll: true });
      if (motion) { await play('talk'); settle(); }
    }

    form.addEventListener('submit', async (ev) => {
      ev.preventDefault();
      const value = text.value.trim();
      if (!value || busy) return;
      busy = true;
      stopTyping();
      const r = await post('/api/guide/answer', { question: form.dataset.question, text: value });
      if (!r.ok) { await confused(r.reason, r.example); busy = false; return; }
      line.textContent = r.reply;
      askLine.hidden = true;
      chips(r.chips, r.question, r.removable && r.chips.length > 0);
      if (motion) await play('celebrate');
      await wait(1200);
      await ask(r.next);
      busy = false;
    });

    skip.addEventListener('click', async () => {
      if (busy) return;
      busy = true;
      stopTyping();
      const r = await post('/api/guide/skip', { question: form.dataset.question });
      if (r.ok) { said.replaceChildren(); await ask(r.next); } else await confused(r.reason, r.example);
      busy = false;
    });
  }

  const resume = document.getElementById('resume');
  if (resume) {
    resume.addEventListener('click', async () => {
      await fetch('/api/guide/resume', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
      location.reload();
    });
  }
  if (form) converse();

  // Carousel of options: arrows, keys and the card nearest the centre gets the spotlight.
  const track = document.getElementById('car-track');
  if (track) {
    const cards = Array.from(track.querySelectorAll('.option'));
    const prev = options.querySelector('.prev');
    const next = options.querySelector('.next');
    const step = () => (cards[1] ? cards[1].parentElement.offsetLeft - cards[0].parentElement.offsetLeft : track.clientWidth);
    const mark = () => {
      const mid = track.scrollLeft + track.clientWidth / 2;
      let best = cards[0];
      cards.forEach((c) => {
        const li = c.parentElement;
        if (Math.abs(li.offsetLeft + li.offsetWidth / 2 - mid) < Math.abs(best.parentElement.offsetLeft + best.parentElement.offsetWidth / 2 - mid)) best = c;
      });
      cards.forEach((c) => c.classList.toggle('is-active', c === best));
      prev.disabled = track.scrollLeft <= 4;
      next.disabled = track.scrollLeft + track.clientWidth >= track.scrollWidth - 4;
    };
    const go = (dir) => track.scrollBy({ left: dir * step(), behavior: motion ? 'smooth' : 'auto' });
    prev.addEventListener('click', () => go(-1));
    next.addEventListener('click', () => go(1));
    track.addEventListener('scroll', () => requestAnimationFrame(mark), { passive: true });
    window.addEventListener('resize', mark);
    options.addEventListener('keydown', (ev) => {
      if (ev.key !== 'ArrowRight' && ev.key !== 'ArrowLeft') return;
      const i = cards.indexOf(document.activeElement);
      if (i < 0) return;
      const j = Math.min(cards.length - 1, Math.max(0, i + (ev.key === 'ArrowRight' ? 1 : -1)));
      cards[j].focus();
      ev.preventDefault();
    });
    cards.forEach((c) => c.addEventListener('focus', () => c.scrollIntoView({ inline: 'center', block: 'nearest', behavior: motion ? 'smooth' : 'auto' })));
    mark();
  }

  run();
})();
