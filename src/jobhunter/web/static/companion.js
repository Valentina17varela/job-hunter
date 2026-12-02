// Seeker outside Home (specs/28 §1): he sits in the bottom-left corner reading a map. He walks
// there from the stage when you leave Home, and walks back when you press Home or the wordmark.
(function () {
  const box = document.getElementById('companion');
  const el = document.getElementById('companion-seeker');
  if (!box || !el) return;
  const manifest = JSON.parse(el.dataset.clips);
  const base = el.dataset.base;
  const motion = document.documentElement.dataset.motion === '1';
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const url = (name) => base + manifest.clips[name].file + '?v=' + el.dataset.v;
  const say = document.getElementById('companion-say');
  say.hidden = !say.textContent.trim();
  let token = 0;

  function show(clip, i) {
    const c = manifest.clips[clip];
    el.style.backgroundImage = 'url(' + url(clip) + ')';
    el.style.backgroundSize = c.frames * 100 + '% 100%';
    el.style.backgroundPosition = c.frames > 1 ? (i * 100) / (c.frames - 1) + '% 0' : '0 0';
  }
  async function play(clip, loops) {
    const mine = ++token;
    const c = manifest.clips[clip];
    for (let n = 0; loops === 0 || n < loops; n++) {
      for (let k = 0; k < c.frames; k++) {
        if (mine !== token) return false;
        show(clip, k);
        await wait(1000 / c.fps);
      }
    }
    return mine === token;
  }
  const remember = (value) => { try { sessionStorage.setItem('jh_from', value); } catch (e) { /* ignore */ } };
  const recall = () => { try { return sessionStorage.getItem('jh_from'); } catch (e) { return null; } };

  async function arrive() {
    const from = recall();
    remember('page');
    if (!motion) { show('sit', 0); return; }
    ['walk', 'sit-down', 'sit', 'sit-up'].forEach((n) => { new Image().src = url(n); });
    if (from === 'stage') {
      box.classList.add('from-stage');
      el.classList.add('flip');
      play('walk', 0);
      await wait(60);
      box.classList.add('go');
      await wait(1600);
      el.classList.remove('flip');
      box.classList.remove('from-stage', 'go');
      await play('sit-down', 1);
    }
    play('sit', 0);
  }

  async function leave(href) {
    if (!motion) { location.href = href; return; }
    await play('sit-up', 1);
    box.classList.add('to-stage');
    play('walk', 0);
    await wait(1350);
    remember('companion');
    location.href = href;
  }
  document.addEventListener('click', (ev) => {
    const a = ev.target.closest && ev.target.closest('a[href="/"]');
    if (!a || ev.metaKey || ev.ctrlKey || ev.shiftKey || ev.altKey || ev.button) return;
    ev.preventDefault();
    leave(a.href);
  });
  arrive();
})();
