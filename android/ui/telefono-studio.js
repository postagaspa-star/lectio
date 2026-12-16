/*
 * Lectio per il telefono: i gesti dello studio. Quello che sul computer si fa con la rotella o passando sopra col mouse
 * qui si fa con le dita: pizzico sulle mappe e sulle foto, un tocco su un pezzo dello schema per "Non ho capito",
 * "Scatta una foto" nelle verifiche. Il resto è di pc/ui; parole-studio.json aggancia i punti che servono qui
 * (svg.lectioVista, A.mappaAllInizio e A.mappaSopraPannello in mappe.js, A.fotoPerRisposta in simulate.js).
 */
(function () {
  'use strict';

  const A = window.LectioApp;
  const { L, S, h, svuota, icona } = A;

  /** Punto di mezzo e distanza fra le prime due dita. */
  function pizzico(dita) {
    const [a, b] = Array.from(dita.values());
    return { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2, d: Math.max(1, Math.hypot(a.x - b.x, a.y - b.y)) };
  }

  // --- §33.5 Un tocco su un pezzo dello schema apre la riga con "Non ho capito" --------------------------------------

  document.addEventListener('click', (e) => {
    const t = e.target;
    if (!t.closest || t.closest('button, a, input, textarea')) return;
    const blocco = t.closest('.sch-blocco.chiaribile');
    if (!blocco || String(window.getSelection() || '')) return;
    const aperto = blocco.classList.contains('tocco');
    document.querySelectorAll('.sch-blocco.tocco').forEach((x) => x.classList.remove('tocco'));
    blocco.classList.toggle('tocco', !aperto);
  });

  // --- §44.1 Un pulsante spento dice perché: sul computer lo fa il suggerimento del mouse, qui un tocco ---------------

  document.addEventListener('pointerup', (e) => {
    const b = e.target.closest && e.target.closest('button[data-perche]:disabled');
    if (b) A.avviso(b.getAttribute('data-perche'));
  });

  // --- §33.6 La foto a tutto schermo: due dita ingrandiscono, un dito sposta, doppio tocco avvicina ------------------

  A.apriFoto = function (indirizzo, descrizione) {
    const MASSIMO = 5;
    const st = { k: 1, x: 0, y: 0 };
    const dita = new Map();
    let prima = null;
    let mosso = false;
    let ultimo = null; // l'ultimo tocco fermo, per il doppio tocco
    const img = h('img', { src: indirizzo, alt: descrizione || '', draggable: 'false' });
    const zona = h('div', { class: 'zona' }, img);

    const centro = () => { const r = zona.getBoundingClientRect(); return { x: r.left + r.width / 2, y: r.top + r.height / 2, w: r.width, h: r.height }; };
    function applica() {
      const c = centro();
      const fuoriX = Math.max(0, (img.offsetWidth * st.k - c.w) / 2);
      const fuoriY = Math.max(0, (img.offsetHeight * st.k - c.h) / 2);
      st.x = L.limita(st.x, -fuoriX, fuoriX);
      st.y = L.limita(st.y, -fuoriY, fuoriY);
      img.style.transform = 'translate(' + st.x + 'px, ' + st.y + 'px) scale(' + st.k + ')';
    }
    function zoom(f, x, y) {
      const c = centro();
      const k = L.limita(st.k * f, 1, MASSIMO);
      st.x = x - c.x - (x - c.x - st.x) * (k / st.k);
      st.y = y - c.y - (y - c.y - st.y) * (k / st.k);
      st.k = k;
    }

    zona.addEventListener('pointerdown', (e) => {
      dita.set(e.pointerId, { x: e.clientX, y: e.clientY });
      zona.setPointerCapture(e.pointerId);
      img.classList.remove('torna');
      if (dita.size === 1) mosso = false;
      prima = dita.size === 2 ? pizzico(dita) : null;
    });
    zona.addEventListener('pointermove', (e) => {
      const d = dita.get(e.pointerId);
      if (!d) return;
      const dx = e.clientX - d.x;
      const dy = e.clientY - d.y;
      if (!mosso && dita.size === 1 && Math.hypot(dx, dy) < 6) return;
      mosso = true;
      d.x = e.clientX;
      d.y = e.clientY;
      if (dita.size === 1) { st.x += dx; st.y += dy; } else if (prima) {
        const ora = pizzico(dita);
        st.x += ora.x - prima.x;
        st.y += ora.y - prima.y;
        zoom(ora.d / prima.d, ora.x, ora.y);
        prima = ora;
      }
      applica();
    });
    const su = (e) => {
      if (!dita.delete(e.pointerId)) return;
      prima = dita.size === 2 ? pizzico(dita) : null;
      if (dita.size || mosso || e.type !== 'pointerup') { if (mosso) ultimo = null; return; }
      const doppio = ultimo && e.timeStamp - ultimo.t < 320 && Math.hypot(e.clientX - ultimo.x, e.clientY - ultimo.y) < 40;
      ultimo = doppio ? null : { t: e.timeStamp, x: e.clientX, y: e.clientY };
      if (!doppio) return;
      img.classList.add('torna');
      if (st.k > 1) Object.assign(st, { k: 1, x: 0, y: 0 }); else zoom(2.5, e.clientX, e.clientY);
      applica();
    };
    zona.addEventListener('pointerup', su);
    zona.addEventListener('pointercancel', su);

    A.apriFinestra({
      classe: 'finestra-foto', etichetta: descrizione || 'Foto',
      disegna: (f, ctl) => svuota(f, h('button', { type: 'button', class: 'tondo', 'aria-label': 'Chiudi', 'data-fuoco': true, onclick: () => ctl.chiudi() }, icona('chiudi')), zona),
    });
  };

  // --- §45.3 Le mappe: un dito sposta (lo fa già mappe.js), due dita ingrandiscono ----------------------------------

  const dita = new Map();
  let tela = null;
  let prima = null;
  let finto = false;
  let finePizzico = -1e9;

  /** Un evento del puntatore fatto da qui per mappe.js (che segue un dito solo). */
  function manda(tipo, id, p) {
    finto = true;
    try { tela.dispatchEvent(new PointerEvent(tipo, { pointerId: id, clientX: p.x, clientY: p.y, button: 0 })); } finally { finto = false; }
  }

  document.addEventListener('pointerdown', (e) => {
    if (finto) return;
    const t = e.target.closest && e.target.closest('.mp-scheda .mp-tela');
    if (!t || !t.lectioVista) return;
    if (tela !== t) { dita.clear(); tela = t; }
    dita.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (dita.size < 2) return;
    e.stopPropagation(); // il secondo dito non comincia uno spostamento suo
    if (dita.size === 2) {
      const [id, p] = dita.entries().next().value;
      manda('pointercancel', id, p);
      prima = pizzico(dita);
    }
  }, true);

  document.addEventListener('pointermove', (e) => {
    const d = !finto && dita.get(e.pointerId);
    if (!d) return;
    d.x = e.clientX;
    d.y = e.clientY;
    if (dita.size < 2 || !prima) return;
    e.stopPropagation();
    const ora = pizzico(dita);
    const r = tela.getBoundingClientRect();
    tela.lectioVista.sposta(ora.x - prima.x, ora.y - prima.y);
    tela.lectioVista.zoom(ora.d / prima.d, ora.x - r.left, ora.y - r.top);
    prima = ora;
  }, true);

  const via = (e) => {
    if (finto || !dita.delete(e.pointerId) || !prima) return;
    finePizzico = performance.now();
    if (dita.size >= 2) { prima = pizzico(dita); return; }
    prima = null;
    // Il dito che resta continua a spostare la mappa.
    if (dita.size === 1) { const [id, p] = dita.entries().next().value; manda('pointerdown', id, p); }
  };
  document.addEventListener('pointerup', via, true);
  document.addEventListener('pointercancel', via, true);

  // Dopo un pizzico il tocco che arriva non apre niente.
  document.addEventListener('click', (e) => {
    if (performance.now() - finePizzico < 350 && e.target.closest && e.target.closest('.mp-tela')) e.stopPropagation();
  }, true);

  /** A riquadri si parte con una colonna intera in mezzo, non con due a metà. */
  A.mappaAllInizio = function (svg) {
    const t = svg.getBoundingClientRect();
    const mezzo = t.left + t.width / 2;
    const scarti = Array.from(svg.querySelectorAll('.mp-colonna'), (c) => { const r = c.getBoundingClientRect(); return mezzo - (r.left + r.width / 2); });
    if (scarti.length) svg.lectioVista.sposta(scarti.reduce((a, b) => (Math.abs(b) < Math.abs(a) ? b : a)), 0);
  };

  /** La spiegazione sale dal basso: il pezzo scelto si sposta quel tanto che basta per restare in vista. */
  A.mappaSopraPannello = function (pannello) {
    requestAnimationFrame(() => {
      const svg = pannello.parentElement && pannello.parentElement.querySelector('.mp-tela');
      const g = svg && svg.querySelector('.scelto');
      if (!g || !svg.lectioVista) return;
      const t = svg.getBoundingClientRect();
      const r = g.getBoundingClientRect();
      const m = 12;
      const dentro = (da, a, min, max) => (da < min || a - da > max - min ? min - da : a > max ? max - a : 0);
      svg.lectioVista.sposta(dentro(r.left, r.right, t.left + m, t.right - m),
        dentro(r.top, r.bottom, Math.max(t.top, 0) + m, Math.min(t.bottom, window.innerHeight - pannello.offsetHeight) - m));
    });
  };

  // --- §36.5 Verifica: "Scatta una foto" accanto a "Foto o file" -----------------------------------------------------

  /** `dopo(file)` riceve la foto appena scattata, con un nome che si capisce. */
  A.fotoPerRisposta = function (dopo) {
    const scelta = h('input', {
      type: 'file', class: 'sr', accept: 'image/*', capture: 'environment', tabindex: '-1', 'aria-hidden': 'true',
      onchange: async () => {
        const f = scelta.files && scelta.files[0];
        scelta.value = '';
        if (!f) return;
        const ora = new Date();
        const nome = 'Foto ' + ora.getHours() + '.' + String(ora.getMinutes()).padStart(2, '0') + '.' + String(ora.getSeconds()).padStart(2, '0');
        await dopo(new File([f], nome + (f.type === 'image/png' ? '.png' : f.type === 'image/webp' ? '.webp' : '.jpg'), { type: f.type || 'image/jpeg' }));
      },
    });
    return [h('button', { type: 'button', class: 'pulsante tenue piccolo sim-scatta', 'data-azione': 'scatta-foto', onclick: () => scelta.click() }, icona('foto'), 'Scatta una foto'), scelta];
  };

  // --- Mentre si scrive con la barra della matematica: il campo resta sopra la barra ---------------------------------

  function campoInVista() {
    const c = document.activeElement;
    if (!document.documentElement.classList.contains('tastiera') || !c || !c.matches('.sim-risposta, .sim-risultato')) return;
    const barra = c.closest('.sim-domanda').querySelector('.barra-formule');
    const ferma = document.querySelector('.sim-barra-stretta');
    const sotto = (barra ? barra.getBoundingClientRect().top : window.innerHeight) - 10;
    const sopra = (ferma ? ferma.getBoundingClientRect().bottom : 0) + 10;
    const r = c.getBoundingClientRect();
    if (r.bottom <= sotto) return;
    // Un campo più alto dello spazio: si segue il fondo solo se si sta scrivendo lì.
    const inFondo = c.selectionEnd == null || c.selectionEnd >= c.value.length - 1;
    const quanto = r.bottom - sotto;
    S.dom.scorre.scrollBy({ top: inFondo ? quanto : Math.min(quanto, Math.max(0, r.top - sopra)), behavior: 'instant' });
  }
  window.addEventListener('resize', () => requestAnimationFrame(campoInVista));
  document.addEventListener('focusin', () => setTimeout(campoInVista, 60));
  document.addEventListener('input', () => requestAnimationFrame(campoInVista));
})();
