// opens the rendered chip at the top of the home page, by itself or as you scroll, and plays the project previews below it
// everything after the chip scrolls the ordinary way
'use strict';

(() => {
  const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
  const ease = x => x * x * (3 - 2 * x);

  // ---------- the chip ----------

  const REST = 50;               // frames 0 to 50 play once by themselves: light finds the chip
  const LAST = 202;              // scrolling runs from REST to here, where the layers hang open
  const KEEP = 16;               // decoded frames held at once, about 240 MB at full size
  const VERSION = 2;             // raise this when the frames are rendered again

  // the page leaves the js class off for reduced motion, which shows a still picture instead
  if (document.documentElement.classList.contains('js')) openChip();

  function openChip() {
    const film = document.getElementById('film');
    const stage = film.querySelector('.stage');
    const canvas = film.querySelector('canvas');
    const hero = film.querySelector('.hero');
    const skills = film.querySelector('.skills');
    const rows = [...film.querySelectorAll('[data-lit]')];

    // two renders exist: a wide one, and a tall one framed for phones
    let set = '';
    let files = [];              // compressed frames
    let decoded = new Map();     // the few ready to draw
    let decoding = new Set();
    let now = scrollY < 10 ? 0 : REST;
    let intro = scrollY < 10;
    let drawn = -1, seen = -1, last = 0, dirty = true;
    const began = performance.now();

    // left alone, the chip opens and closes by itself. scrolling takes over at once
    const PATIENCE = 1200;       // milliseconds without scrolling before it starts
    const PACE = 28;             // frames a second, averaged over one opening or closing
    let moved = began, lastY = scrollY, leg = null;

    function idle(t) {
      if (!leg || t > leg.start + leg.time + leg.hold) {
        // open first, unless it is already open
        const to = leg ? (leg.to === LAST ? REST : LAST) : (now > LAST - 10 ? REST : LAST);
        leg = { from: now, to, start: t, time: Math.abs(to - now) / PACE * 1000, hold: to === LAST ? 1200 : 2600 };
      }
      return leg.from + (leg.to - leg.from) * ease(clamp((t - leg.start) / Math.max(1, leg.time)));
    }

    function order() {
      const list = new Set();
      if (intro) for (let i = 0; i <= REST; i++) list.add(i);
      // coarse to fine, so any scroll position soon has something close to show
      for (const step of navigator.connection?.saveData ? [16, 8] : [16, 8, 4, 2, 1]) {
        for (let i = REST - REST % step; i <= LAST; i += step) if (i >= REST) list.add(i);
      }
      return [...list.add(LAST)];
    }

    async function load() {
      const mine = set, queue = order();
      const worker = async () => {
        while (queue.length && mine === set) {
          const i = queue.shift();
          try {
            const r = await fetch(`chip/${mine}/${String(i).padStart(4, '0')}.webp?v=${VERSION}`);
            if (r.ok && mine === set) { files[i] = await r.blob(); dirty = true; }
          } catch { /* a missed frame is covered by its neighbours */ }
        }
      };
      await Promise.all(Array.from({ length: 8 }, worker));
    }

    function nearest(i, has) {
      for (let d = 0; d <= LAST; d++) {
        if (has(i - d)) return i - d;
        if (has(i + d)) return i + d;
      }
      return -1;
    }

    function decode(i) {
      if (!files[i] || decoded.has(i) || decoding.has(i)) return;
      const mine = set;
      decoding.add(i);
      createImageBitmap(files[i]).then(b => {
        if (mine !== set) return b.close();
        decoding.delete(i);
        decoded.set(i, b);
        dirty = true;
        while (decoded.size > KEEP) {
          // drop whichever frame is furthest from where we are
          const far = [...decoded.keys()].reduce((a, k) => Math.abs(k - now) > Math.abs(a - now) ? k : a);
          decoded.get(far).close();
          decoded.delete(far);
        }
      }, () => decoding.delete(i));
    }

    function paint() {
      const k = nearest(Math.round(now), x => decoded.has(x));
      if (k < 0 || k === drawn) return;
      const b = decoded.get(k);
      const s = Math.max(canvas.width / b.width, canvas.height / b.height);
      const w = b.width * s, h = b.height * s;
      // when the sides are cropped, keep the right of the picture, where the chip is. site.css crops the still the same way
      const x = (canvas.width - w) * (set === 'wide' ? 0.68 : 0.5);
      canvas.getContext('2d', { alpha: false }).drawImage(b, x, (canvas.height - h) / 2, w, h);
      drawn = k;
    }

    function tick(t) {
      requestAnimationFrame(tick);
      const dt = Math.min(0.05, (t - last) / 1000);
      last = t;
      const length = film.offsetHeight - innerHeight;
      if (scrollY > length + innerHeight) return;
      const p = clamp(scrollY / length);

      if (intro) {
        // wait for the opening frames, then play them at 30 a second. never hold the page up for them
        if (files[Math.min(REST, Math.floor(now) + 3)]) now += dt * 30;
        if (now >= REST || scrollY > 20 || t - began > 3500) { intro = false; now = Math.max(now, REST); }
        dirty = true;
      }
      if (scrollY !== lastY || intro) { moved = t; lastY = scrollY; leg = null; }
      const alone = t - moved > PATIENCE;
      const goal = REST + (LAST - REST) * p;
      const before = now;
      if (alone) now = idle(t);
      else if (!intro) {
        now += (goal - now) * (1 - Math.exp(-dt * 16));
        if (Math.abs(goal - now) < 0.05) now = goal;
      }
      if (now === before && p === seen && !dirty) return;
      seen = p;
      dirty = false;

      const i = Math.round(now), way = now < before ? -1 : 1;
      decode(nearest(i, x => files[x]));
      for (let d = 1; d <= 8; d++) decode(i + d * way);
      paint();
      // at rest the sharper still takes over from the film
      stage.classList.toggle('resting', !intro && now === REST);

      // one set of words is always fully up, wherever the scrolling stops
      hero.classList.toggle('up', p < 0.22);
      skills.classList.toggle('up', p >= 0.22);
      for (const row of rows) row.classList.toggle('lit', p >= +row.dataset.lit);
      // the open chip reaches behind the words, so their side gets darker with it
      stage.style.setProperty('--shade', ease(clamp((now - 66) / 30)).toFixed(3));
    }

    let width = 0, height = 0;
    function resize() {
      // phone browsers resize the window as their toolbar hides, which must not disturb the picture
      if (innerWidth === width && Math.abs(innerHeight - height) < 120) return;
      width = innerWidth;
      height = innerHeight;
      const box = canvas.getBoundingClientRect();
      const ratio = Math.min(devicePixelRatio || 1, 2560 / box.width);
      canvas.width = Math.round(box.width * ratio);
      canvas.height = Math.round(box.height * ratio);
      drawn = -1;
      dirty = true;
      const next = innerWidth / innerHeight < 0.85 ? 'tall' : 'wide';
      if (next === set) return;
      set = next;
      files = [];
      decoded.forEach(b => b.close());
      decoded = new Map();
      decoding = new Set();
      load();
    }
    addEventListener('resize', resize);
    resize();
    requestAnimationFrame(tick);
  }

  // ---------- project previews ----------

  // a preview loads and plays only while it is on screen
  const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const watch = new IntersectionObserver(entries => {
    for (const { target, isIntersecting } of entries) {
      if (isIntersecting) target.play().catch(() => { /* the poster stays up if the browser says no */ });
      else target.pause();
    }
  }, { threshold: 0.35 });
  if (!calm) document.querySelectorAll('.shot video').forEach(v => watch.observe(v));

  // clicking one opens it large, with controls
  const dialog = document.getElementById('demo');
  const body = dialog.querySelector('.demo-body');
  document.querySelectorAll('.shot').forEach(btn => btn.addEventListener('click', () => {
    const small = btn.querySelector('video');
    const big = document.createElement('video');
    Object.assign(big, { controls: true, autoplay: true, muted: true, loop: true, playsInline: true, src: small.src, poster: small.poster });
    dialog.setAttribute('aria-label', btn.getAttribute('aria-label'));
    body.replaceChildren(big);
    dialog.showModal();
  }));
  document.getElementById('demo-close').addEventListener('click', () => dialog.close());
  dialog.addEventListener('click', e => { if (e.target === dialog) dialog.close(); });
  // the close event arrives late, so another demo may already be open by then
  dialog.addEventListener('close', () => { if (!dialog.open) body.replaceChildren(); });
})();
