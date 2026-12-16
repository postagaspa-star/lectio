/*
 * Lectio per il telefono: quello che nella struttura non si fa col solo stile (telefono.css).
 * Si carica dopo tutti i file del computer e prima di avvio.js: avvolge le loro funzioni, non le riscrive.
 *
 *  - html[data-vista], la striscia dietro la barra di stato, la freccia Indietro dove sul computer c'è il menu;
 *  - Oggi: marchio, ingranaggio (Impostazioni) e la spesa del mese in fondo (docs/aspetto.md §3);
 *  - Aggiungi: Scatta una foto al posto di cartelle e trascinamento; "Condividi → Lectio";
 *  - dita al posto del mouse: niente stili "hover", menu con i puntini che si chiudono toccando fuori, la tastiera
 *    non salta su da sola quando si apre un foglio.
 */
(function () {
  'use strict';

  const A = window.LectioApp;
  const { L, S, h, svuota, icona } = A;
  const radice = document.documentElement;

  // --- Niente "hover": dopo un tocco resterebbe acceso ---------------------------------------------------

  function senzaHover(regole) {
    for (let i = regole.cssRules.length - 1; i >= 0; i--) {
      const r = regole.cssRules[i];
      if (r.selectorText === undefined) { if (r.cssRules) senzaHover(r); continue; }
      if (!r.selectorText.includes(':hover')) continue;
      const restano = r.selectorText.split(',').filter((x) => !x.includes(':hover'));
      if (restano.length) r.selectorText = restano.join(',');
      else regole.deleteRule(i);
    }
  }
  for (const foglio of document.styleSheets) {
    try { senzaHover(foglio); } catch (e) { /* uno stile che non si legge resta com'è */ }
  }

  // --- La tastiera si apre quando si tocca un campo, non quando si apre un foglio -------------------------

  const CAMPI = 'textarea, input:not([type="checkbox"]):not([type="radio"])';
  const fuoco = HTMLElement.prototype.focus;
  HTMLElement.prototype.focus = function (opzioni) {
    if (this.matches(CAMPI) && this.id !== 'cartella-nome') {
      const velo = this.closest('.velo');
      if (this.id === 'nl-argomento' || (velo && Date.now() - (velo._aperto || 0) < 1500)) return;
    }
    fuoco.call(this, opzioni);
  };
  for (const nome of ['apriFoglio', 'apriFinestra']) {
    const prima = A[nome];
    A[nome] = function (o) {
      const ctl = prima(o);
      ctl.el._aperto = Date.now();
      return ctl;
    };
  }

  // --- Menu con i puntini: si chiudono toccando fuori, senza toccare quello che c'è sotto -------------------

  document.addEventListener('click', (e) => {
    if (!e.target.classList || !e.target.classList.contains('tendina')) return;
    e.stopPropagation();
    document.body.dispatchEvent(new MouseEvent('mousedown', { bubbles: true }));
  }, true);

  /** Indietro con un menu aperto chiude il menu (ponte.js manda Esc, come sul computer). */
  document.addEventListener('keydown', (e) => {
    if (e.key !== 'Escape' || !document.querySelector('.tendina')) return;
    e.preventDefault();
    e.stopImmediatePropagation();
    document.body.dispatchEvent(new MouseEvent('mousedown', { bubbles: true }));
  }, true);

  // --- Struttura: la vista, la striscia in alto ------------------------------------------------------------

  const struttura = A.disegnaStruttura;
  A.disegnaStruttura = function () {
    struttura();
    S.dom.striscia = h('div', { class: 'striscia', 'aria-hidden': 'true' });
    S.dom.stato.before(S.dom.striscia);
  };

  const disegna = A.disegna;
  A.disegna = function () {
    radice.setAttribute('data-vista', L.leggiRotta(location.hash).vista);
    if (S.dom.striscia) S.dom.striscia.className = 'striscia';
    disegna();
  };
  const abbinamento = A.mostraAbbinamento;
  if (abbinamento) A.mostraAbbinamento = function () { radice.removeAttribute('data-vista'); abbinamento(); };

  /** Appena nella pagina c'è quel pezzo (subito, o quando arrivano i dati). */
  function quando(box, selettore, fai) {
    const ora = box.querySelector(selettore);
    if (ora) { fai(ora); return; }
    const o = new MutationObserver(() => {
      const el = box.querySelector(selettore);
      if (el) { o.disconnect(); fai(el); }
    });
    o.observe(box, { childList: true, subtree: true });
  }

  /** Dopo che una pagina ha messo giù i suoi pezzi fissi (prima dei dati). */
  function dopoPagina(vista, fai) {
    const prima = A.pagine[vista];
    A.pagine[vista] = function (box, rotta, vivo) {
      const esito = prima(box, rotta, vivo);
      fai(box, rotta, vivo);
      return esito;
    };
  }

  const COLORE = /(?:^|\s)(m-[a-z]+)(?=\s|$)/;
  for (const vista of ['materia', 'cartella', 'prof']) {
    dopoPagina(vista, (box, rotta, vivo) => quando(box, '.testata-materia', (testata) => {
      if (!vivo()) return;
      const colore = COLORE.exec(testata.className);
      if (S.dom.striscia && colore) S.dom.striscia.className = 'striscia ' + colore[1];
      if (vista !== 'materia') return;
      // Come nella cartella: in alto la freccia e, a destra, Modifica materia.
      const comandi = testata.querySelector('.comandi');
      testata.querySelector('.dentro').prepend(h('div', { class: 'comandi-materia' },
        A.frecciaIndietro(() => (S.storia.length > 1 ? A.indietro() : A.vai('#materie'))), h('span', { class: 'spazio' }), comandi));
    }));
  }
  for (const vista of ['impostazioni', 'racconta', 'lezione']) {
    dopoPagina(vista, (box) => box.prepend(h('div', { class: 'testa-telefono' }, A.frecciaIndietro(() => A.indietro()))));
  }

  // --- Oggi: marchio e Impostazioni in alto, la spesa del mese in fondo ---------------------------------------

  function rigaSpesa() {
    const spesa = S.spesa;
    if (!spesa) return null;
    const avviso = L.spesaInAvviso(spesa);
    return h('button', { type: 'button', class: 'spesa-menu' + (avviso ? ' avviso' : ''), onclick: () => A.vaiAlTetto(), 'aria-label': 'Spesa del mese: cambia il tetto' },
      h('span', { class: 'riga-spesa' }, 'Questo mese ' + L.euro(spesa.speso_eur) + ' di ' + L.euroTondo(spesa.tetto_eur)),
      A.barra(L.percentuale(spesa.speso_eur, spesa.tetto_eur), 'media'),
      avviso ? h('span', { class: 'riga-spesa' }, L.siAzzera(spesa.si_azzera_il)) : null);
  }
  let spesaOggi = null;
  dopoPagina('oggi', (box) => {
    const pag = box.querySelector('.pagina');
    if (!pag) return;
    spesaOggi = h('div', { class: 'spesa-oggi' }, rigaSpesa());
    pag.prepend(h('div', { class: 'marchio-oggi' }, A.simbolo(), h('span', { class: 'nome' }, 'Lectio'),
      h('button', { type: 'button', class: 'tondo', 'aria-label': 'Impostazioni', 'data-azione': 'impostazioni', onclick: () => A.vai('#impostazioni') }, icona('impostazioni'))));
    pag.append(spesaOggi);
  });
  const menu = A.disegnaMenu;
  A.disegnaMenu = function () {
    menu();
    // Le Impostazioni si aprono da Oggi: nella barra in basso resta acceso Oggi.
    if (S.rotta && S.rotta.vista === 'impostazioni') { const v = S.dom.menu && S.dom.menu.querySelector('[data-vista="oggi"]'); if (v) v.classList.add('attiva'); }
    if (spesaOggi && spesaOggi.isConnected) svuota(spesaOggi, rigaSpesa());
  };

  // --- Visita guidata: sul telefono il pezzo da mostrare può essere più in basso (la chiama visita.js, parole.json) ---

  const margine = (nome) => 12 + (parseFloat(getComputedStyle(radice).getPropertyValue(nome)) || 0);
  const altoFumetto = () => (S.visita && S.visita.fumetto.offsetHeight) || 170;

  /** Porta in vista i pezzi di un passo, lasciando il posto al fumetto sopra o sotto. */
  A.visitaInVista = function (passo) {
    const pezzi = (passo.bersaglio || []).map((s) => document.querySelector(s)).filter((el) => el && el.getBoundingClientRect().height > 0);
    if (!pezzi.length) return;
    let c = pezzi[0].parentElement;
    while (c && !(c.scrollHeight > c.clientHeight + 1 && /auto|scroll/.test(getComputedStyle(c).overflowY))) c = c.parentElement;
    if (!c) return;
    const r = pezzi.map((el) => el.getBoundingClientRect());
    let su = Math.min(...r.map((x) => x.top)) - 8;
    let giu = Math.max(...r.map((x) => x.bottom)) + 8;
    const vista = c.getBoundingClientRect();
    if (su < vista.top || giu > vista.bottom) {
      const di = su - vista.top - Math.max(8, (vista.height - (giu - su)) / 2);
      c.scrollTop += di;
      su -= di;
      giu -= di;
    }
    const serve = altoFumetto() + 16;
    const fondo = window.innerHeight - margine('--sotto');
    if (giu + serve <= fondo || su - serve >= margine('--sopra')) return;
    // Non ci sta né sopra né sotto: se basta si sale un po', altrimenti si guarda la fine del pezzo (vedi visitaRitaglia).
    const sali = giu + serve - fondo;
    c.scrollTop += su - sali >= vista.top ? sali : giu - Math.min(vista.bottom, fondo);
  };

  /** Il buco attorno al pezzo: se è troppo alto per il fumetto se ne mostra solo la parte che resta libera. */
  A.visitaRitaglia = function (r) {
    const serve = altoFumetto() + 16;
    const su = margine('--sopra');
    const fondo = window.innerHeight - margine('--sotto');
    if (r.y + r.h + serve <= fondo || r.y - serve >= su) return r;
    const sotto = Math.min(r.y + r.h, window.innerHeight - 4);
    if (r.y - su > fondo - r.y - r.h || r.y + r.h > fondo - 40) return { x: r.x, y: su + serve, w: r.w, h: sotto - su - serve };
    return { x: r.x, y: r.y, w: r.w, h: fondo - serve - r.y };
  };

  // --- Aggiungi: la fotocamera, niente cartelle né trascinamento -----------------------------------------------

  const FOTO = /\.(jpe?g|png|webp|heic|heif)$/i;

  /**
   * Scatta una foto e apre il foglio di caricamento; da lì "Scatta un'altra" aggiunge una pagina alla volta
   * (`prima` = le foto già fatte; quello che si era scelto nel foglio resta).
   */
  function scatta(m, opzioni, prima) {
    const gia = prima || [];
    const input = h('input', { type: 'file', accept: 'image/*', capture: 'environment', class: 'sr' });
    input.addEventListener('change', async () => {
      const f = (input.files || [])[0];
      input.remove();
      if (!f) return;
      const ext = (FOTO.exec(f.name) || ['.jpg'])[0].toLowerCase();
      const foto = gia.concat([new File([f], 'Foto ' + (gia.length + 1) + ext, { type: f.type || 'image/jpeg' })]);
      const sopra = S.velo[S.velo.length - 1];
      if (sopra && sopra.foto) sopra.chiudi(true);
      const ctl = await A.flussoFile(foto, opzioni);
      if (!ctl) return;
      ctl.foto = foto;
      if (opzioni.data) { const d = ctl.corpo.querySelector('input[type="date"]'); if (d) d.value = opzioni.data; }
      const altra = h('button', { type: 'button', class: 'pulsante tenue altra-foto', 'data-azione': 'altra-foto', onclick: () => {
        const c = ctl.corpo;
        const tipo = c.querySelector('[data-tipo-materiale][aria-pressed="true"]');
        const cartella = c.querySelector('[data-cartella-scelta][aria-pressed="true"]');
        const data = c.querySelector('input[type="date"]');
        const dove = cartella ? Number(cartella.dataset.cartellaScelta) : NaN;
        scatta(m, Object.assign({}, opzioni, { tipo: tipo ? tipo.dataset.tipoMateriale : opzioni.tipo, cartellaId: cartella ? (dove || undefined) : opzioni.cartellaId, data: data ? data.value : '' }), foto);
      } }, icona('foto'), 'Scatta un\'altra');
      const nomi = ctl.corpo.querySelector('[data-campo="nomi-file"]');
      if (nomi) nomi.after(altra);
      // Partito l'invio le foto non si cambiano più.
      const manda = ctl.corpo.querySelector('[data-azione="aggiungi-file"]');
      if (manda) manda.addEventListener('click', () => altra.remove());
    });
    document.body.append(input);
    input.click();
  }
  A.scattaFoto = scatta;

  const aggiungi = A.apriAggiungi;
  A.apriAggiungi = function (m, opzioni) {
    const o = opzioni || {};
    const ctl = aggiungi(m, o);
    const c = ctl.corpo;
    const zona = c.querySelector('[data-visita="trascina-foglio"]');
    const cartella = c.querySelector('[data-riga="cartella-pc"]');
    const file = c.querySelector('[data-riga="file"]');
    const foto = c.querySelector('[data-riga="foto"]');
    if (zona) zona.remove();
    if (cartella) cartella.remove();
    if (file && foto) {
      // Prima le foto: sul telefono è la cosa che si fa di più.
      const nuova = h('button', { type: 'button', class: 'riga-foglio', 'data-riga': 'scatta', onclick: () => scatta(m, { materia: m, tipo: o.tipo, cartellaId: o.cartellaId }) }, icona('foto'),
        h('span', { class: 'testi' }, h('span', null, 'Scatta una foto'), h('span', { class: 'secondario' }, 'circa 0,4 cent a foto')));
      file.before(nuova, foto);
      foto.querySelector('.testi > span').textContent = 'Galleria';
      file.setAttribute('data-visita', 'trascina-foglio');
    }
    return ctl;
  };

  // Scelto un file, il foglio "Aggiungi" lascia il posto a quello di caricamento (così Indietro non ci ripassa).
  const flusso = A.flussoFile;
  A.flussoFile = async function (elementi, opzioni) {
    const sotto = S.velo.find((v) => v.corpo && v.corpo.querySelector('[data-riga="file"]'));
    const ctl = await flusso(elementi, opzioni);
    if (ctl && sotto && !sotto.chiuso) sotto.chiudi(true);
    return ctl;
  };

  // --- "Condividi → Lectio" da un'altra app ------------------------------------------------------------------

  /** I file (o il testo, che diventa un file) arrivati da un'altra app: prima la materia, poi il foglio di sempre. */
  A.riceviCondivisi = function (files, testo) {
    const file = Array.from(files || []);
    if (!file.length && testo && testo.trim()) file.push(new File([testo.trim()], 'Testo condiviso.txt', { type: 'text/plain' }));
    if (!file.length) { A.avviso('Non è arrivato niente da aggiungere.'); return; }
    const materie = S.materie || [];
    if (!materie.length) { A.avviso('Prima aggiungi una materia.'); return; }
    A.chiudiTuttiIVeli();
    A.apriFoglio({
      titolo: 'In quale materia?',
      corpo: (c, ctl) => svuota(c, h('div', { 'data-condivisi': String(file.length) }, materie.map((m) => h('button', {
        type: 'button', class: 'riga-foglio ' + A.classeMateria(m.colore), 'data-materia': String(m.id), onclick: () => { ctl.chiudi(true); A.flussoFile(file, { materia: m }); },
      }, h('span', { class: 'piastrella iniziale', 'aria-hidden': 'true' }, (m.nome || '?').trim().charAt(0).toUpperCase()), m.nome)))),
    });
  };
})();
