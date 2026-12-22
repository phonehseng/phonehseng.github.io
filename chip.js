// draws the rendered chip on the home page and keeps it in step with the scroll position
'use strict';

(() => {
  const FRAMES = 521;
  const INTRO_END = 50;          // frames 0 to 50 play once by themselves: light finds the chip
  const DIE = [215, 468];        // while the camera is over the die, the project names show
  const KEEP = 30;               // decoded frames held at once, about 250 MB at full size
  const VERSION = 1;             // raise this when the frames are rendered again

  const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const saving = navigator.connection?.saveData;
  const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
  const ease = x => x * x * (3 - 2 * x);

  // ---------- frames ----------

  // two renders exist: a wide one, and a tall one framed for phones
  let set = '';
  let files = [];                // compressed frames
  let decoded = new Map();       // the few ready to draw, oldest first
  let decoding = new Set();

  const url = i => `chip/${set}/${String(i).padStart(4, '0')}.webp?v=${VERSION}`;

  // frames after the opening exist only in even numbers, see render/encode.py
  function pickSet() {
    const next = innerWidth / innerHeight < 0.85 ? 'tall' : 'wide';
    if (next === set) return;
    set = next;
    files = new Array(FRAMES);
    decoded.forEach(b => b.close());
    decoded = new Map();
    decoding = new Set();
    load(set);
  }

  // the opening first, then every 16th frame, then the gaps, so any scroll position has something close to show
  function order() {
    const seen = new Set();
    const add = i => i >= 0 && i < FRAMES && seen.add(i);
    if (still) return stills();
    if (scrollY < 10) for (let i = 0; i <= INTRO_END; i++) add(i);
    for (const step of saving ? [16, 4] : [16, 8, 4, 2]) for (let i = 0; i < FRAMES; i += step) add(i);
    return [...seen];
  }

  async function load(mine) {
    const queue = order();
    const worker = async () => {
      while (queue.length && mine === set) {
        const i = queue.shift();
        try {
          const r = await fetch(url(i));
          if (!r.ok) continue;
          const blob = await r.blob();
          if (mine !== set) return;
          files[i] = blob;
          dirty = true;
        } catch { /* a missed frame is covered by its neighbours */ }
      }
    };
    await Promise.all(Array.from({ length: 8 }, worker));
  }

  function nearest(i, has) {
    for (let d = 0; d < FRAMES; d++) {
      if (has(i - d)) return i - d;
      if (has(i + d)) return i + d;
    }
    return -1;
  }

  function decode(i) {
    if (i < 0 || i >= FRAMES || !files[i] || decoded.has(i) || decoding.has(i)) return;
    const mine = set;
    decoding.add(i);
    createImageBitmap(files[i]).then(b => {
      if (mine !== set) return b.close();
      decoding.delete(i);
      decoded.set(i, b);
      dirty = true;
      while (decoded.size > KEEP) {
        // drop whichever frame is furthest from where we are
        let far = -1, worst = -1;
        for (const k of decoded.keys()) if (Math.abs(k - now) > worst) { worst = Math.abs(k - now); far = k; }
        decoded.get(far).close();
        decoded.delete(far);
      }
    }, () => decoding.delete(i));
  }

  // ---------- where the scroll is ----------

  const films = [...document.querySelectorAll('.film')].map(el => ({
    el,
    canvas: el.querySelector('canvas'),
    scrim: el.querySelector('.scrim'),
    beats: [...el.querySelectorAll('.beat')].map(b => ({
      el: b,
      words: b.querySelector('.words'),
      from: +b.dataset.from,
      to: +b.dataset.to,
      show: (b.dataset.show || '0.1 0.86').split(' ').map(Number),
      lit: [...b.querySelectorAll('[data-lit]')],
      project: b.dataset.name,
    })),
    drawn: -1,
  }));
  const main = films[0];

  function stills() {
    // reduced motion: one settled picture for each part, no scrubbing
    return films.flatMap(f => f.beats.map(restFrame));
  }
  const restFrame = b => b === main.beats[0] ? INTRO_END : 2 * Math.round((b.from + (b.to - b.from) * (b.project ? 0.4 : 0.8)) / 2);

  function measure() {
    for (const f of films) {
      f.top = f.el.getBoundingClientRect().top + scrollY;
      f.bottom = f.top + f.el.offsetHeight;
      for (const b of f.beats) {
        b.top = b.el.getBoundingClientRect().top + scrollY;
        b.height = b.el.offsetHeight;
      }
      // the last part ends when the film starts to leave the screen
      f.beats[f.beats.length - 1].height -= innerHeight;
      const ratio = Math.min(devicePixelRatio || 1, 2);
      const w = Math.round(innerWidth * ratio), h = Math.round(f.canvas.clientHeight * ratio);
      if (f.canvas.width !== w || f.canvas.height !== h) { f.canvas.width = w; f.canvas.height = h; }
      f.drawn = -1;
    }
    dirty = true;
  }

  // ---------- drawing ----------

  let now = 0;                   // the frame on screen, which glides towards the one the scroll asks for
  let intro = !still && scrollY < 10 ? 0 : INTRO_END;
  let introDone = still || scrollY >= 10;
  let active = null;
  let dirty = true;
  let last = 0;

  function paint(film, i) {
    const k = nearest(i, x => decoded.has(x));
    if (k < 0 || film.drawn === k) return;
    const b = decoded.get(k), c = film.canvas, ctx = c.getContext('2d', { alpha: false });
    const s = Math.max(c.width / b.width, c.height / b.height);
    const w = b.width * s, h = b.height * s;
    // when the sides are cropped, keep the right of the picture, where the chip is
    const x = (c.width - w) * (set === 'wide' ? 0.68 : 0.5);
    ctx.drawImage(b, x, (c.height - h) / 2, w, h);
    film.drawn = k;
  }

  function words(film) {
    for (const b of film.beats) {
      const p = (scrollY - b.top) / b.height;
      const [a, z] = b.show;
      let o = ease(clamp((p - a) / 0.14)) * ease(clamp((z - p) / 0.14));
      if (still) o = p > -0.4 && p < 0.9 ? 1 : 0;
      if (!introDone && b === main.beats[0]) o *= ease(clamp((intro - 16) / 26));
      b.words.style.opacity = o.toFixed(3);
      b.words.style.transform = still ? '' : `translateY(${((1 - o) * (p > (a + z) / 2 ? -18 : 18)).toFixed(1)}px)`;
      b.words.classList.toggle('on', o > 0.3);
      for (const row of b.lit) row.classList.toggle('lit', still || now >= +row.dataset.lit);
    }
  }

  function tick(t) {
    requestAnimationFrame(tick);
    const dt = Math.min(0.05, (t - last) / 1000);
    last = t;
    const y = scrollY;
    const film = films.find(f => y + innerHeight > f.top && y < f.bottom);
    if (!film) {
      // the words are fixed to the screen, so they have to be cleared once the film is gone
      if (active) films.forEach(words);
      active = null;
      rail.classList.remove('on');
      return;
    }

    const beat = film.beats.findLast(b => y >= b.top) || film.beats[0];
    let goal = beat.from + (beat.to - beat.from) * clamp((y - beat.top) / beat.height);
    if (still) goal = restFrame(film.beats.findLast(b => y >= b.top - innerHeight * 0.4) || film.beats[0]);

    if (!introDone && film === main) {
      // wait for the opening frames, then play them at 30 a second
      if (files[Math.min(INTRO_END, Math.floor(intro) + 3)]) intro += dt * 30;
      if (y > 40) intro = INTRO_END;
      if (intro >= INTRO_END) introDone = true;
      goal = now = Math.min(intro, INTRO_END);
      dirty = true;
    }

    // arriving at a film from elsewhere jumps straight to its frame, scrolling within it glides
    const jump = film !== active || still || Math.abs(goal - now) > 90;
    if (film !== active) dirty = true;   // coming back to the same spot still has to show its words again
    active = film;
    const before = now;
    now = jump ? goal : now + (goal - now) * (1 - Math.exp(-dt * 11));
    if (Math.abs(goal - now) < 0.05) now = goal;
    if (now === before && !dirty && y === film.y) return;
    film.y = y;
    dirty = false;

    const i = Math.round(now);
    const way = goal < now ? -1 : 1;
    decode(nearest(i, x => files[x]));
    for (let d = 1; d <= 9; d++) decode(i + d * way);
    decode(i - way);
    paint(film, i);
    films.forEach(words);

    // close-ups fill the screen with gold, so the side behind the words gets darker
    const shade = film === main ? ease(clamp((now - 68) / 26)) * (1 - ease(clamp((now - 470) / 25))) : 0;
    film.scrim.style.setProperty('--shade', shade.toFixed(3));
    rail.classList.toggle('on', film === main && now > DIE[0] && now < DIE[1]);
    for (const [b, btn] of tabs) {
      if (b === beat && !btn.hasAttribute('aria-current')) {
        // on phones the row of names is wider than the screen
        rail.scrollTo({ left: btn.offsetLeft - 60, behavior: 'smooth' });
      }
      btn.toggleAttribute('aria-current', b === beat);
    }
  }

  // ---------- controls ----------

  const rail = document.getElementById('rail');
  const tabs = main.beats.filter(b => b.project).map(b => {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.textContent = b.project;
    btn.addEventListener('click', () => goTo(b));
    rail.append(btn);
    return [b, btn];
  });
  // the settled middle of a part, where its words are fully shown
  const goTo = b => scrollTo({ top: b.top + b.height * 0.4, behavior: still ? 'auto' : 'smooth' });

  document.querySelector('a[href="#work"]').addEventListener('click', e => {
    e.preventDefault();
    goTo(tabs[0][0]);
  });
  document.querySelector('a[href="#contact"]').addEventListener('click', e => {
    e.preventDefault();
    scrollTo({ top: films[1].bottom, behavior: 'auto' });
  });
  // tabbing to a link inside a hidden part brings that part on screen
  for (const f of films) for (const b of f.beats) {
    b.words.addEventListener('focusin', e => {
      if (!b.words.classList.contains('on') && e.target.matches(':focus-visible')) {
        scrollTo({ top: b.top + b.height * (b === main.beats[0] ? 0 : 0.5), behavior: 'auto' });
      }
    });
  }

  const dialog = document.getElementById('demo');
  const body = dialog.querySelector('.demo-body');
  document.querySelectorAll('[data-demo]').forEach(btn => btn.addEventListener('click', () => {
    const src = btn.dataset.demo;
    const el = document.createElement(src.endsWith('.mp4') ? 'video' : 'img');
    if (el.tagName === 'VIDEO') Object.assign(el, { controls: true, autoplay: true, muted: true, loop: true, playsInline: true });
    else el.alt = btn.dataset.title;
    el.src = src;
    dialog.setAttribute('aria-label', btn.dataset.title);
    body.replaceChildren(el);
    dialog.showModal();
  }));
  document.getElementById('demo-close').addEventListener('click', () => dialog.close());
  dialog.addEventListener('click', e => { if (e.target === dialog) dialog.close(); });
  // the close event arrives late, so another demo may already be open by then
  dialog.addEventListener('close', () => { if (!dialog.open) body.replaceChildren(); });

  // phone browsers resize the window as their toolbar hides, which must not disturb the picture
  let width = 0, height = 0;
  function resize() {
    if (innerWidth === width && Math.abs(innerHeight - height) < 120) return;
    width = innerWidth;
    height = innerHeight;
    pickSet();
    measure();
  }
  addEventListener('resize', resize);
  addEventListener('load', measure);
  document.fonts?.ready.then(measure);
  resize();
  requestAnimationFrame(tick);
})();
