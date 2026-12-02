// Interface language (specs/27 §15): window.t(key, vars) reads the strings the page embeds in
// <script id="i18n">, and the ES | EN buttons remember the choice in a cookie and reload.
(function () {
  let dict = {};
  try { dict = JSON.parse(document.getElementById('i18n').textContent); } catch (e) { /* no strings: keys show */ }
  window.t = function (key, vars) {
    vars = vars || {};
    if ('count' in vars) {
      const form = key + (vars.count === 1 ? '.one' : '.other');
      if (dict[form] !== undefined) key = form;
    }
    const text = dict[key] === undefined ? key : dict[key];
    return text.replace(/\{(\w+)\}/g, (m, name) => (name in vars ? vars[name] : m));
  };
  document.querySelectorAll('[data-lang]').forEach((button) => {
    button.addEventListener('click', () => {
      document.cookie = 'jh_lang=' + button.dataset.lang + '; path=/; max-age=31536000; SameSite=Lax';
      location.reload();
    });
  });
})();
