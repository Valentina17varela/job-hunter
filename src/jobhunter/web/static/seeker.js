// The guide on the stage (specs/27): plays Seeker's sprite strips and reveals the options.
(function () {
  const el = document.getElementById('seeker');
  if (!el) return;
  const stage = el.closest('.guide');
  const wrap = document.getElementById('seeker-wrap');
  const manifest = JSON.parse(el.dataset.clips);
  const base = el.dataset.base;
  const options = document.getElementById('guide-options');
  const bubble = document.getElementById('bubble');
  const ask = document.getElementById('say-ask');
  const motion = document.documentElement.dataset.motion === '1';
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  let token = 0;

  el.style.aspectRatio = manifest.width + ' / ' + manifest.height;

  function show(clip, i) {
    const c = manifest.clips[clip];
    el.style.backgroundImage = 'url(' + base + c.file + ')';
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
    names.forEach((name) => { const img = new Image(); img.src = base + manifest.clips[name].file; });
  }

  async function run() {
    const done = stage.dataset.setup === 'done';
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
