/* DomI, the guide of this page: says in plain words what a control does when it is used, with the figures of the map on
 * screen, and walks a new visitor through the page. Every text is written here: no AI model, nothing leaves the page.
 * Loaded after the page's own script, whose S, US and shown it reads. See docs/PLAYGROUND.md, "DomI". */
'use strict';
(function () {
  const FACE = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><g class="dav-body"><g class="dav-bust"><path d="M10 64c2-12 10-17 22-17s20 5 22 17z" fill="#4278dc" stroke="#0d1526" stroke-width="2.5" stroke-linejoin="round" /><path d="M26 47l6 9 6-9z" fill="#ffffff" stroke="#0d1526" stroke-width="2" stroke-linejoin="round" /></g><g class="dav-head" ><rect x="27" y="40" width="10" height="9" rx="3" fill="#f1c6a6" stroke="#0d1526" stroke-width="2" /><ellipse cx="32" cy="28" rx="15" ry="16" fill="#f6d2b6" stroke="#0d1526" stroke-width="2.5" /><path d="M16 26c-1-11 7-17 17-17 9 0 15 5 15 13-4-5-10-6-15-4-6 2-12 3-17 8z" fill="#6b4226" stroke="#0d1526" stroke-width="2.5" stroke-linejoin="round" /><g class="dav-eyes"><ellipse class="dav-eye" cx="26" cy="29" rx="2.2" ry="2.8" fill="#0d1526" /><ellipse class="dav-eye" cx="38" cy="29" rx="2.2" ry="2.8" fill="#0d1526" /></g><path d="M23 24.5q3-2 6 0M35 24.5q3-2 6 0" fill="none" stroke="#4a2d18" stroke-width="1.8" stroke-linecap="round" /><path class="dav-smile" d="M26 36q6 5 12 0" fill="none" stroke="#0d1526" stroke-width="2.2" stroke-linecap="round" /><ellipse class="dav-mouth" opacity="0" cx="32" cy="37" rx="3.5" ry="2.5" fill="#7a2e2e" stroke="#0d1526" stroke-width="1.8" /></g></g></svg>';
  const by = id => document.getElementById(id);
  const make = (tag, text) => { const e = document.createElement(tag); if (text) e.textContent = text; return e; };
  const figure = rule => { const f = document.querySelector('.chip[data-rule="' + rule + '"] .figure strong'); return f && f.textContent ? ' This map: ' + f.textContent + '.' : ''; };
  const RULE = {
    state: ['Keep state lines', () => 'No district crosses a state line. Each state gets its seats first, then its own districts.'],
    county: ['Keep counties whole', () => 'A border inside a county costs the solver much more than one on a county line. A county with more people than one district must still be cut.'],
    city: ['Keep metros whole', () => 'This looks at the 100 biggest metros, each as one stretch of built-up land. City limits do not matter. A metro that would fit in one district should stay whole. Houston is far too big for one, so nobody minds when it is cut.'],
    water: ['Follow major rivers', () => 'Only big rivers count, such as the Mississippi and the Hudson, with lakes and bays. A border on a river earns points, and a border on dry land costs more. Most rivers cannot be used in full, because the people on both sides must still add up to equal districts.'],
    ridge: ['Follow mountain ridges', () => 'A border on a mountain ridge earns points, and any other border costs more. Ridges are the divides between river basins inside the mountain ranges, so flat states have none.'],
    compact: ['Smooth shapes', () => 'Every kilometer of border costs a little, so shapes get rounder. A circle would score 100.'],
    social: ['Friendships', () => 'Counties with many Facebook friends in common are pulled into the same district.'],
    flow: ['Commuting', () => 'Counties that share many commuters are pulled into the same district.']
  };
  // Which control, its title, and what to say about it.
  const TOPICS = [
    ['#go', 'Another map', () => 'Same rules, other starting point. There are countless maps that keep the same rules about equally well.'],
    ['#hold', 'The real map', () => 'This lays today’s districts over yours, so you can compare. Press it again to go back.'],
    ['#sizes', 'What the solver sees', () => 'One layer for each thing that shapes a district: people, rivers and ridges, lines, ties, and all your rules together. Faint lines belong to a rule that is off. The last layer shows the borders that came out: tap one and it says which of your rules it keeps.'],
    ['[data-states=today]', 'Today’s states', () => 'Districts stay inside the 50 states, as the law asks.'],
    ['[data-states=none]', 'No states', () => 'State lines do not count at all. All districts in the country then hold almost the same number of people.'],
    ['[data-states=own], #ownBox', 'States of your own', () => 'First the country is cut into new states, then each new state is cut into districts. New states can grow around the biggest cities, around the capitals, or out of counties whose people know and work with each other.'],
    ['#toStates', 'Make these my states', () => 'The pieces on the map become states with names of their own. Tap one to draw its districts. A state built around one metro takes the name of its city. Others get the name of a state once proposed, a region, a Native nation or a president from there, or a blend of today’s names. An open state says what its name stands for.'],
    ['#house', 'Size of the House', () => 'More seats mean fewer people for each member. The Wyoming rule makes a district as small as the smallest state. The last button goes back to the people per seat of 1930.'],
    ['#k, #kReal', 'How many districts', () => 'You can cut the country or a state into any number from 2 to 1,200. Only the real number can be compared with the real map.'],
    ['#today', 'Close to the real map', () => 'This pulls your map toward today’s districts. It needs the real number of districts.'],
    ['[data-size]', 'Equal people or equal land', () => 'The House counts people. With equal land, a city is swallowed by one large district.'],
    ['#algos', 'How the map is drawn', () => 'These are different ways to start. The state solver joins two neighbors and cuts them again, thousands of times, and keeps what serves the rules better.'],
    ['#strengthFold', 'Strength of a rule', () => 'Rules pull against each other. Here you decide which one gives way.'],
    ['#area, #find', 'Pick a place', () => 'One state is drawn in a second or two. Type a town to see which district it falls in.'],
    ['#versus', 'All the figures', () => 'Your map and today’s map side by side. No single figure says which map is better.'],
    ['#votes, #lead', 'Who would win?', () => 'This counts real votes on the new lines: president 2024 and Congress 2026. New states change the electors and the Senate, new districts change the House. The solver never reads a vote.'],
    ['#notesCard', 'Fine print', () => 'Everything the solver could not keep, in plain words.'],
    ['#share, #save', 'Keep your map', () => 'The link opens the same map for anyone. Nothing is stored about you.'],
    ['#undo', 'Undo', () => 'One step back. The Back button of the browser does the same.'],
    ['#map', 'The map', () => S.area ? 'Tap a district to see why it has its shape. Colors only tell neighbors apart.' : 'Tap a state to draw it alone. Colors only tell neighbors apart.']
  ];
  const QUESTIONS = [
    ['How does it draw a map?', () => 'It starts with a rough map of ' + (shown ? shown.k : 435) + ' pieces. Then it joins two neighbors and cuts them again in a new place, thousands of times. A new cut stays when the people are still equal and your rules are served better.'],
    ['Is this map fair?', () => 'The page cannot tell. It knows nothing about race, parties or the Voting Rights Act, and the law asks for more than these rules. It shows what each rule gives and what it costs.'],
    ['Why not follow every river?', () => 'A border must leave equal people on both sides. A river often runs through a city or splits the people unevenly, so the border has to leave it. Small rivers do not count at all.' + figure('water')],
    ['Why are districts not exactly equal?', () => 'The map is built from about 35,000 small census areas that are never cut. The solver stays within about 2 percent. Real plans cut down to single blocks.']
  ];
  const TOUR = [
    ['#map', 'This is the country, cut into districts with equal people. Tap a state to draw it alone.'],
    ['#chips', 'Switch rules on and off here. The bar shows how your map does against the real one.'],
    ['#sizes', 'This shows the map before any district is drawn: where districts must be wide, and which borders your rules make cheap.'],
    ['#whose', 'Keep today’s states, drop them, or make your own and draw districts inside. The size of the House is here too.'],
    ['#go', 'Press this for another map with the same rules. That is all. Touch any control and DomI says what it does.']
  ];

  const box = make('div'), say = make('div'), face = make('button');
  box.id = 'domi'; say.id = 'domiSay'; face.id = 'domiFace'; face.type = 'button';
  say.setAttribute('role', 'status'); say.hidden = true;
  face.append(document.importNode(new DOMParser().parseFromString(FACE, 'image/svg+xml').documentElement, true));
  box.append(say, face); document.body.append(box);
  let step = -1, marked = null;
  const remember = v => { try { localStorage.setItem('domi', v); } catch (e) { /* private window */ } };
  const mark = e => { if (marked) marked.classList.remove('domi-here'); marked = e || null; if (e) e.classList.add('domi-here'); };
  function show(title, text, buttons) {
    const row = make('div'); row.className = 'row';
    for (const [label, run] of buttons) { const b = make('button', label); b.type = 'button'; b.onclick = run; row.append(b); }
    say.replaceChildren(make('h2', title), ...(text ? [make('p', text)] : []), row);
    say.hidden = false; label();
  }
  const label = () => { face.setAttribute('aria-label', say.hidden ? 'Ask DomI how this page works' : 'Close DomI'); face.setAttribute('aria-expanded', !say.hidden); };
  function close() { say.hidden = true; step = -1; mark(); remember('seen'); label(); }
  function menu() {
    step = -1; mark();
    show('What would you like to know?', '', QUESTIONS.map(([q, a]) => [q, () => show(q, a(), [['More questions', menu], ['Close', close]])]).concat([['Show me around', () => tour(0)], ['Close', close]]));
  }
  function tour(i) {
    if (i >= TOUR.length) { close(); return; }
    step = i;
    const [where, text] = TOUR[i], e = document.querySelector(where);
    mark(e);
    if (e) e.scrollIntoView({ block: 'center', behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
    show((i + 1) + ' of ' + TOUR.length, text, [[i + 1 < TOUR.length ? 'Next' : 'Done', () => tour(i + 1)], ['Stop', close]]);
  }
  face.onclick = () => { if (say.hidden) { remember('seen'); menu(); } else close(); };
  function topic(target) {
    const chip = target.closest('.chip');
    if (chip && RULE[chip.dataset.rule]) { const [title, text] = RULE[chip.dataset.rule]; return [title, () => text() + figure(chip.dataset.rule)]; }
    const hit = TOPICS.find(([where]) => target.closest(where));
    return hit && [hit[1], hit[2]];
  }
  // While the bubble is open, it follows what the visitor uses. Closed, it stays closed.
  let told = null;
  const follow = ev => {
    if (say.hidden || step >= 0 || box.contains(ev.target)) return;
    const hit = topic(ev.target);
    told = hit || null;
    if (hit) show(hit[0], hit[1](), [['Questions', menu], ['Close', close]]);
  };
  document.addEventListener('click', follow);
  document.addEventListener('change', follow);
  // The figures in the text are those of the finished map.
  new MutationObserver(() => { if (told && !say.hidden && step < 0 && say.querySelector('h2').textContent === told[0]) say.querySelector('p').textContent = told[1](); })
    .observe(by('chips'), { childList: true, subtree: true, characterData: true });
  addEventListener('keydown', ev => { if (ev.key === 'Escape' && !say.hidden) close(); });
  label();
  let seen = null;
  try { seen = localStorage.getItem('domi'); } catch (e) { seen = 'seen'; }
  if (!seen) {
    show('New here?', '', [['Show me around', () => tour(0)], ['No thanks', close]]);
    // The greeting must not lie on a control: it leaves as soon as someone scrolls or uses the page.
    const mine = say.firstChild, leave = ev => {
      if (ev.type === 'pointerdown' && box.contains(ev.target)) return;
      for (const name of ['scroll', 'pointerdown']) removeEventListener(name, leave, true);
      if (!say.hidden && say.firstChild === mine) close();
    };
    for (const name of ['scroll', 'pointerdown']) addEventListener(name, leave, { capture: true, passive: true });
  }
  window.DomI = { topics: TOPICS.map(t => t[0]), rules: Object.keys(RULE), tour: TOUR.map(t => t[0]) };
})();
