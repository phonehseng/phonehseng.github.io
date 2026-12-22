// the small editor on the home page: pick or write a C program, press run, and pycc explains what went wrong
'use strict';

(() => {
  const box = document.getElementById('try');
  const code = box.querySelector('textarea');
  const lines = box.querySelector('.lines');
  const out = box.querySelector('output');
  const run = box.querySelector('.run');
  const picks = [...box.querySelectorAll('[data-program]')];
  const LIMIT = 20000;           // milliseconds one program may take before it is stopped

  // each has one classic beginner's mistake. they are shorter versions of the examples in the pycc repo
  const PROGRAMS = {
    'off_by_one.c': `#include <stdio.h>

int main(void) {
    int scores[5] = {90, 85, 77, 68, 99};
    int total = 0;
    for (int i = 0; i <= 5; i++) {
        total += scores[i];
    }
    printf("total = %d\\n", total);
    return 0;
}`,
    'use_after_free.c': `#include <stdio.h>
#include <stdlib.h>

int main(void) {
    int *score = malloc(sizeof *score);
    *score = 42;
    free(score);
    printf("%d\\n", *score);
    return 0;
}`,
    'leak.c': `#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(void) {
    char *name = malloc(10);
    strcpy(name, "forgotten");
    printf("%s\\n", name);
    return 0;
}`,
  };

  let name = 'off_by_one.c';
  let worker = null, warm = false, timer = 0;

  function number(bad = 0) {
    lines.replaceChildren(...code.value.split('\n').map((_, i) => {
      const n = document.createElement('span');
      n.textContent = i + 1;
      if (i + 1 === bad) n.className = 'bad';
      return n;
    }));
    // the editor grows with the program, so only sideways scrolling is ever needed
    code.rows = code.value.split('\n').length;
  }

  function say(text, kind = '') {
    out.className = kind;
    out.textContent = text;
  }

  function finish() {
    clearTimeout(timer);
    run.disabled = false;
    run.textContent = 'Run';
  }

  function stop() {
    worker?.terminate();
    worker = null;
    warm = false;
    finish();
  }

  function report({ text, status }) {
    const command = document.createElement('span');
    command.className = 'command';
    command.textContent = `$ pycc run ${name}\n`;
    out.className = '';
    out.replaceChildren(command);
    let bad = 0;
    for (const line of text.trimEnd().split('\n')) {
      const el = document.createElement('span');
      const found = line.match(/:(\d+):\d+: (error|warning):/);
      if (found) { el.className = found[2]; bad ||= +found[1]; }
      else if (line.startsWith('  ')) el.className = 'why';
      el.textContent = line.trim() + '\n';
      out.append(el);
    }
    if (status === 0 && !bad) {
      const fine = document.createElement('span');
      fine.className = 'fine';
      fine.textContent = 'No mistakes found.';
      out.append(fine);
    }
    number(bad);
  }

  function start() {
    worker = new Worker('compiler/worker.js?v=5c72f6ef');
    worker.onerror = () => { stop(); say('The compiler could not start here. The code is on GitHub.', 'note'); };
    worker.onmessage = ({ data }) => {
      if (data.ready) {
        warm = true;
        arm();
        return;
      }
      if (data.failed) { stop(); say('The compiler could not start here. The code is on GitHub.', 'note'); return; }
      finish();
      report(data);
    };
  }

  // the clock starts once the compiler has loaded, so a slow connection is not mistaken for a stuck program
  function arm() {
    clearTimeout(timer);
    timer = setTimeout(() => { stop(); say('That ran for too long, so it was stopped. Is there a loop that never ends?', 'note'); }, LIMIT);
  }

  run.addEventListener('click', () => {
    if (!worker) start();
    run.disabled = true;
    run.textContent = 'Running';
    number();
    if (warm) arm();
    else say('Loading the compiler. This takes a few seconds the first time.', 'note');
    worker.postMessage({ name, code: code.value });
  });

  code.addEventListener('input', () => number());
  code.addEventListener('scroll', () => { lines.scrollTop = code.scrollTop; });
  for (const b of picks) b.addEventListener('click', () => {
    name = b.dataset.program;
    code.value = PROGRAMS[name];
    picks.forEach(x => x.setAttribute('aria-pressed', x === b));
    number();
    say('Press Run to find the bug.', 'note');
  });

  code.value = PROGRAMS[name];
  number();
})();
