// plays the chip video at the top of the home page and the project previews below it
// they are ordinary videos, so the browser keeps them moving while someone scrolls
'use strict';

(() => {
  // ---------- the chip ----------

  // the page leaves the js class off for visitors who get a still picture instead
  if (document.documentElement.classList.contains('js')) playChip();

  function playChip() {
    // seconds into the video when the open chip reaches behind the words. render/film.py sets the pace
    const SHADE_FROM = 2.2, SHADE_TO = 11.3;

    const stage = document.querySelector('.stage');
    const video = stage.querySelector('video');
    const play = () => video.play().catch(() => { /* the still picture stays up if the browser says no */ });

    // two renders exist: a wide one, and a tall one framed for phones
    const tall = matchMedia('(max-aspect-ratio: 17/20)');
    function choose() {
      stage.classList.remove('playing', 'shaded');
      video.src = tall.matches ? video.dataset.tall : video.dataset.wide;
      play();
    }
    tall.addEventListener('change', choose);

    // the still picture stays underneath until the video is really moving
    video.addEventListener('playing', () => stage.classList.add('playing'));
    video.addEventListener('timeupdate', () => {
      stage.classList.toggle('shaded', video.currentTime > SHADE_FROM && video.currentTime < SHADE_TO);
    });
    // a phone saving battery only starts a video after a touch, and any browser may pause one in the background
    addEventListener('touchend', () => { if (video.paused) play(); }, { passive: true });
    document.addEventListener('visibilitychange', () => { if (!document.hidden && video.paused) play(); });
    choose();
  }

  // ---------- project previews ----------

  // a preview loads as it comes near the screen and plays for as long as any of it shows
  const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const watch = new IntersectionObserver(entries => {
    for (const { target, isIntersecting } of entries) {
      if (isIntersecting) target.play().catch(() => { /* the poster stays up if the browser says no */ });
      else target.pause();
    }
  }, { rootMargin: '200px' });
  if (!calm) document.querySelectorAll('.shot video').forEach(v => watch.observe(v));

  // most previews are bright windows on a black page, so each one fades in once its picture is here and it is on screen
  const reveal = new IntersectionObserver(entries => {
    for (const { target, isIntersecting } of entries) {
      if (!isIntersecting) continue;
      reveal.unobserve(target);
      const picture = new Image();
      picture.onload = picture.onerror = () => target.classList.remove('waiting');
      picture.src = target.querySelector('video').poster;
    }
  }, { threshold: 0.1 });
  if (!calm) document.querySelectorAll('.shot').forEach(shot => {
    // the same picture sits behind the video, so nothing blinks when the video takes over from it
    shot.style.backgroundImage = `url("${shot.querySelector('video').poster}")`;
    shot.classList.add('waiting');
    reveal.observe(shot);
  });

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
