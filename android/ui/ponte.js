/*
 * Lectio per il telefono: quello che sul computer fa WebView2, qui lo fa questo file insieme al programma Android
 * (window.LectioAndroid, in android/app). L'interfaccia è la stessa del computer (pc/ui) e non sa di essere sul telefono.
 *
 * - Le chiamate a /locale/* e /server/*: la WebView di Android non consegna il corpo delle richieste al programma, quindi
 *   passano da qui (chiama → lectioRisposta). Il token resta nel programma: la pagina non lo vede mai.
 * - L'audio: lo suona il programma (notifica, schermo spento, auricolari). Qui c'è un oggetto con le stesse proprietà e gli
 *   stessi eventi di un <audio>, così fermate, domande e punto di ascolto restano quelli di lettore.js.
 * - Margini dello schermo e tastiera (--sopra, --sotto, html.tastiera), tasto Indietro, file condivisi da altre app.
 *
 * Nel browser del computer (prova.mjs) LectioAndroid non c'è: resta solo la classe "telefono".
 */
(function () {
  'use strict';

  const N = window.LectioAndroid || null;
  const radice = document.documentElement;
  radice.classList.add('telefono');

  // --- Margini dello schermo (barra di stato, gesti, tastiera) --------------------------------------

  /** In pixel della pagina. Con la tastiera aperta la pagina è già più corta e sotto non serve margine. */
  window.lectioMargini = function (sopra, sotto, sinistra, destra, tastiera) {
    radice.style.setProperty('--sopra', sopra + 'px');
    radice.style.setProperty('--sotto', (tastiera ? 0 : sotto) + 'px');
    radice.style.setProperty('--sinistra', sinistra + 'px');
    radice.style.setProperty('--destra', destra + 'px');
    radice.classList.toggle('tastiera', !!tastiera);
  };

  // --- Tasto Indietro -----------------------------------------------------------------------------

  /** true = la pagina ha fatto qualcosa; false = siamo all'inizio, Lectio va in sottofondo. */
  window.lectioIndietro = function () {
    const A = window.LectioApp;
    if (!A || !A.S.dom.scorre) return false;
    // Come Esc sul computer: finestre, visita guidata, correzioni a mano, domanda del lettore.
    const esc = new KeyboardEvent('keydown', { key: 'Escape', bubbles: true, cancelable: true });
    if (!document.dispatchEvent(esc)) return true;
    if (A.S.storia.length > 1) { A.indietro(); return true; }
    if (location.hash !== '#oggi') { A.vai('#oggi'); return true; }
    return false;
  };

  if (!N) return;
  window.lectioMargini.apply(null, JSON.parse(N.margini()));

  // --- Chiamate al programma ------------------------------------------------------------------------

  const fetchVero = window.fetch.bind(window);
  const attese = new Map();
  const PEZZO = 768 * 1024; // multiplo di 3: i pezzi in base64 si attaccano senza riempitivi in mezzo
  let ultima = 0;

  window.lectioRisposta = function (id, stato, memoria, corpo) {
    const a = attese.get(id);
    if (!a) return;
    attese.delete(id);
    const testate = { 'Content-Type': 'application/json; charset=utf-8' };
    if (memoria) testate['X-Lectio-Memoria'] = memoria;
    a.ok(new Response(stato === 204 || stato === 304 ? null : corpo, { status: stato, headers: testate }));
  };

  function inBase64(byte) {
    return new Promise((ok, no) => {
      const l = new FileReader();
      l.onload = () => ok(String(l.result).slice(String(l.result).indexOf(',') + 1));
      l.onerror = () => no(l.error);
      l.readAsDataURL(new Blob([byte]));
    });
  }

  window.fetch = function (percorso, richiesta) {
    if (typeof percorso !== 'string' || !/^\/(locale|server)\//.test(percorso)) return fetchVero(percorso, richiesta);
    const r = richiesta || {};
    const id = ++ultima;
    return new Promise((ok, no) => {
      attese.set(id, { ok, no });
      const ferma = () => {
        if (!attese.delete(id)) return;
        N.annulla(id);
        no(new DOMException('Interrotta', 'AbortError'));
      };
      if (r.signal) {
        if (r.signal.aborted) { ferma(); return; }
        r.signal.addEventListener('abort', ferma, { once: true });
      }
      const corpo = r.body;
      const metodo = (r.method || 'GET').toUpperCase();
      if (corpo === undefined || corpo === null || typeof corpo === 'string') {
        N.chiama(id, metodo, percorso, corpo == null ? null : corpo);
        return;
      }
      (async () => {
        for (let i = 0; i < corpo.byteLength; i += PEZZO) {
          const pezzo = await inBase64(corpo.slice(i, i + PEZZO));
          if (!attese.has(id)) return;
          N.pezzo(id, pezzo);
        }
        if (attese.has(id)) N.chiama(id, metodo, percorso, null);
      })().catch((e) => { if (attese.delete(id)) no(e); });
    });
  };

  // --- Audio ----------------------------------------------------------------------------------------

  let aperto = null;
  let giri = 0;

  /**
   * L'audio di una lezione, suonato dal programma. Il tempo arriva dal programma cinque volte al secondo (anche a schermo
   * spento) e in mezzo si stima. Ogni salto ha un numero: un tempo letto prima del salto si butta.
   */
  class AudioNativo {
    constructor(url, durata) {
      this.giro = ++giri;
      this.duration = Number(durata) || NaN;
      this.paused = true;
      this.ended = false;
      this.readyState = 0;
      this.error = null;
      this._t = 0;
      this._quando = performance.now();
      this._velocita = 1;
      this._salto = 0;
      this._comando = 0;
      this._ascolto = {};
      aperto = this;
      const A = window.LectioApp;
      const l = A && A.lettore && A.lettore.lezione;
      const m = l && A.materiaDi(l.materia_id);
      N.audioApri(this.giro, url, (l && l.argomento) || 'Lectio', (m && m.nome) || '');
    }

    addEventListener(tipo, f) { (this._ascolto[tipo] = this._ascolto[tipo] || []).push(f); }
    removeEventListener(tipo, f) { this._ascolto[tipo] = (this._ascolto[tipo] || []).filter((x) => x !== f); }
    _lancia(tipo) { (this._ascolto[tipo] || []).slice().forEach((f) => f({ type: tipo, target: this })); }

    get currentTime() {
      const passati = this.paused ? 0 : Math.min(1, (performance.now() - this._quando) / 1000) * this._velocita;
      return Math.min(Number.isFinite(this.duration) ? this.duration : Infinity, this._t + passati);
    }
    set currentTime(t) {
      this._segna(Math.max(0, Number(t) || 0));
      this.ended = false;
      N.audioVai(this.giro, ++this._salto, this._t);
    }
    _segna(t) { this._t = t; this._quando = performance.now(); }

    get playbackRate() { return this._velocita; }
    set playbackRate(v) {
      this._segna(this.currentTime);
      this._velocita = Number(v) || 1;
      N.audioVelocita(this.giro, this._velocita);
    }

    play() {
      if (this.paused) {
        if (this.ended) this.currentTime = 0;
        this._segna(this._t);
        this.paused = false;
        this.ended = false;
        N.audioSuona(this.giro, ++this._comando);
        Promise.resolve().then(() => { if (!this.paused) this._lancia('play'); });
      }
      return Promise.resolve();
    }

    pause() {
      if (this.paused) return;
      this._segna(this.currentTime);
      this.paused = true;
      N.audioPausa(this.giro, ++this._comando);
      Promise.resolve().then(() => { if (this.paused) this._lancia('pause'); });
    }

    load() {}
    removeAttribute(nome) {
      if (nome !== 'src') return;
      this.paused = true;
      N.audioChiudi(this.giro);
      if (aperto === this) aperto = null;
    }

    /** Dal programma: tempo (passo), pronto, pausa (telefonata, auricolari staccati), fine, errore. */
    _arriva(tipo, salto, comando, t, durata) {
      if (tipo === 'pronto') {
        if (durata > 0) this.duration = durata;
        if (this.readyState < 1) { this.readyState = 4; this._lancia('loadedmetadata'); }
        return;
      }
      if (tipo === 'errore') {
        this.error = { code: 4 };
        const suonava = !this.paused;
        this.paused = true;
        if (suonava) this._lancia('pause');
        this._lancia('error');
        return;
      }
      if (tipo === 'fine') {
        this._segna(Number.isFinite(this.duration) ? this.duration : t);
        this.paused = true;
        this.ended = true;
        this._lancia('pause');
        this._lancia('ended');
        return;
      }
      if (salto === this._salto) this._segna(t);
      if (tipo === 'pausa') {
        if (this.paused || comando !== this._comando) return; // una pausa di prima dell'ultimo play non vale
        this.paused = true;
        this._lancia('pause');
      } else if (!this.paused && salto === this._salto) this._lancia('timeupdate');
    }
  }

  window.LectioCreaAudio = function (url, durata) {
    const A = window.LectioApp;
    if (!url || (A && A.S.esempio)) return new A.AudioFinto(durata);
    return new AudioNativo(url, durata);
  };
  window.lectioAudio = function (giro, tipo, salto, comando, t, durata) {
    if (aperto && aperto.giro === giro) aperto._arriva(tipo, salto, comando, t, durata);
  };

  /** A schermo spento la pagina tiene il cursore nel campo della risposta: per i tasti degli auricolari non sta scrivendo. */
  const fuoco = document.hasFocus.bind(document);
  document.hasFocus = () => !document.hidden && fuoco();

  /** La barra del tempo nella notifica: come toccare la barra nel lettore (con una domanda aperta no). */
  window.lectioVaiA = function (t) {
    const A = window.LectioApp;
    if (A && A.lettore && A.lettore.audio && !A.lettore.domanda) A.lettoreSalto(t, true);
  };

  // --- Si torna in Lectio, torna la rete --------------------------------------------------------------

  /** Riaprendo Lectio dopo un po': la pagina richiede i dati, se non si sta facendo altro. */
  window.lectioTornato = function () {
    const A = window.LectioApp;
    if (!A || !A.S.dom.scorre || A.S.esempio || A.S.velo.length || A.S.guardia || A.staScrivendo()) return;
    A.aggiornaMotore();
    if (A.S.aggiornaPagina) A.S.aggiornaPagina();
  };
  window.lectioRete = function () {
    const A = window.LectioApp;
    if (A && A.S.dom.scorre && A.S.senzaRete && !A.S.esempio) A.api.get('/server/api/salute');
  };

  // --- "Condividi → Lectio" da un'altra app ------------------------------------------------------------

  /** voci: [{ id, nome, tipo }]. I byte si leggono dal programma; poi telefono.js chiede dove metterli. */
  window.lectioCondivisi = async function (voci, testo) {
    const file = [];
    for (const v of voci || []) {
      const r = await fetchVero('/condivisi/' + v.id);
      if (r.ok) file.push(new File([await r.blob()], v.nome, { type: v.tipo || '' }));
    }
    for (let i = 0; i < 100; i++) {
      const A = window.LectioApp;
      if (A && A.riceviCondivisi && A.S.dom.scorre && A.S.materie && !A.S.esempio) { A.riceviCondivisi(file, testo || null); return; }
      await new Promise((f) => setTimeout(f, 200));
    }
  };
})();
