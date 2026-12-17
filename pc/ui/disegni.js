/*
 * Lectio per il computer e il telefono: i disegni degli schemi (contratto §18.2, docs/aspetto.md §51).
 * Dove va ogni linea e ogni scritta lo decide il server (server/app/tavole.py), che manda due tavole: "larga" e "stretta".
 * Qui si trasformano in SVG con le classi del tema; quale delle due si vede lo decide la larghezza del riquadro (stile.css).
 */
(function () {
  'use strict';

  const A = window.LectioApp;
  const { h } = A;
  const SVG = 'http://www.w3.org/2000/svg';
  const ANCORE = { i: 'start', m: 'middle', f: 'end' };

  function s(tag, attributi, testo) {
    const el = document.createElementNS(SVG, tag);
    for (const [k, v] of Object.entries(attributi)) el.setAttribute(k, String(v));
    if (testo != null) el.textContent = testo;
    return el;
  }

  const classe = (c) => 'dis-' + String(c || '').replace(/[^\w-]/g, '');

  /** [x, y, x, y…] → "x,y x,y". */
  function punti(v) {
    const n = (Array.isArray(v) ? v : []).map(Number);
    const fuori = [];
    for (let i = 0; i + 1 < n.length; i += 2) fuori.push(n[i] + ',' + n[i + 1]);
    return fuori.join(' ');
  }

  /** Un segno della tavola, o null se non si conosce (una tavola di un server più nuovo). */
  function segno(x) {
    if (!Array.isArray(x)) return null;
    const c = { class: classe(x[x.length - 1]) };
    switch (x[0]) {
      case 'l': return s('line', { ...c, x1: x[1], y1: x[2], x2: x[3], y2: x[4] });
      case 'p': return s('polyline', { ...c, points: punti(x[1]) });
      case 'g': return s('polygon', { ...c, points: punti(x[1]) });
      case 'r': return s('rect', { ...c, x: x[1], y: x[2], width: x[3], height: x[4], rx: x[5] });
      case 'c': return s('circle', { ...c, cx: x[1], cy: x[2], r: x[3] });
      case 't': return s('text', { ...c, x: x[1], y: x[2], 'text-anchor': ANCORE[x[4]] || 'start', 'font-size': x[5], 'font-weight': x[6] }, x[3]);
      default: return null;
    }
  }

  function tavola(t, nome) {
    if (!t || !Array.isArray(t.segni)) return null;
    const el = s('svg', { class: 'dis-tavola dis-' + nome, viewBox: '0 0 ' + t.w + ' ' + t.h, 'aria-hidden': 'true', 'data-tavola': nome });
    el.append(...t.segni.map(segno).filter(Boolean));
    return el;
  }

  /** La figura di un blocco "disegno" (senza titolo), oppure null se le tavole non ci sono. */
  A.disegno = function (b) {
    const t = (b && b.tavole) || {};
    const fatte = [tavola(t.larga, 'larga'), tavola(t.stretta, 'stretta')].filter(Boolean);
    if (!fatte.length) return null;
    return h('div', { class: 'sch-disegno', role: 'img', 'aria-label': b.parole || b.titolo || 'Disegno', 'data-disegno': String(b.n == null ? '' : b.n) }, fatte);
  };
})();
