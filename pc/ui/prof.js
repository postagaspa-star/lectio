/*
 * Lectio per il computer: Cosa chiede il prof (docs/aspetto.md §46, contratto §5 e §5.1).
 * Tre livelli, ognuno col suo compito:
 *   1. nella materia una scheda con gli argomenti principali e le percentuali, tutta cliccabile (A.schedaProf);
 *   2. i dettagli, da leggere (#materia/1/prof), con il pulsante per caricare le verifiche corrette;
 *   3. la Modifica (#materia/1/scheda), per correggere quello che ha raccolto l'AI.
 */
(function () {
  'use strict';

  const A = window.LectioApp;
  const { L, S, T, h, svuota, icona } = A;

  const DEL_PROF = ['verifica', 'interrogazione'];
  const MASSIMO_VOCI = 6; // argomenti e fonti: i primi sei, poi "Vedi tutti"
  const percorso = (m) => '/server/api/materie/' + m.id + '/scheda';

  /** Torna alla pagina di prima se è quella, altrimenti ci va (così Indietro non gira in tondo). */
  function tornaA(chiave) {
    if (S.storia.length > 1 && S.storia[S.storia.length - 2] === chiave) history.back();
    else A.vai(chiave);
  }

  A.tornaA = tornaA;

  async function materiaDellaRotta(rotta, vivo) {
    const m = A.materiaDi(rotta.id) || (await A.caricaMaterie(), A.materiaDi(rotta.id));
    if (vivo() && !m) A.vai('#materie');
    return vivo() ? m : null;
  }

  async function rifai(m) {
    const r = await A.api.post(percorso(m) + '/aggiorna', {});
    if (!r.ok) A.avviso(r.errore);
    return r.ok;
  }

  /** La barra divisa con le percentuali e la sua legenda ("Aperte 60%"). null senza tipi. */
  A.barraTipi = function (sc) {
    const tipi = L.tipiInOrdine(sc);
    if (!tipi.length) return null;
    const divisa = h('span', { class: 'divisa', 'aria-hidden': 'true' }, tipi.map(() => h('span', { stile: { width: '0%' } })));
    requestAnimationFrame(() => tipi.forEach((t, i) => { divisa.children[i].style.width = t.percentuale + '%'; }));
    return h('span', { class: 'tipi-domanda' }, divisa, h('span', { class: 'legenda' }, tipi.map((t) => h('span', null, t.nome + ' ' + t.percentuale + '%'))));
  };

  // ================================================================== 1. La scheda nella materia

  /** { el, carica }: si tiene aggiornata da sola mentre il server la riscrive. */
  A.schedaProf = function (m, vivo) {
    const el = h('section', { class: 'prof-breve ' + A.classeMateria(m.colore), 'data-visita': 'scheda-prof' }, A.segnaposto(1));
    let timer = null;
    async function carica() {
      clearTimeout(timer);
      const r = await A.api.get(percorso(m));
      if (!vivo()) return;
      if (!r.ok) { svuota(el, A.erroreConRiprova(r, carica)); return; }
      const sc = r.dati || {};
      const lavora = sc.stato === 'in_aggiornamento';
      const argomenti = (sc.argomenti || []).slice(0, MASSIMO_VOCI);
      const stato = lavora ? 'La sto aggiornando' : sc.stato === 'errore' ? 'Non si è aggiornata' : L.schedaPiena(sc) ? null : 'Ancora vuota';
      svuota(el, h('button', { type: 'button', class: 'scheda prof-apri', 'data-azione': 'apri-prof', onclick: () => A.vai('#materia/' + m.id + '/prof') },
        h('span', { class: 'prof-capo' }, h('span', { class: 'titolo-sezione' }, 'Cosa chiede il prof'),
          stato ? h('span', { class: 'prof-stato' + (lavora ? ' lavora' : sc.stato === 'errore' ? ' err' : '') }, stato) : null, icona('freccia', 'freccia-riga')),
        argomenti.length ? h('span', { class: 'pillole' }, argomenti.map((a) => h('span', { class: 'pillola argomento' }, a.nome + (a.volte > 1 ? ' · ' + a.volte : '')))) : null,
        A.barraTipi(sc)));
      if (lavora) timer = setTimeout(() => { if (vivo()) carica(); }, T.lettura);
      if (A.visitaDopoDisegno) A.visitaDopoDisegno();
    }
    return { el, carica };
  };

  // ================================================================== 2. I dettagli

  A.pagine.prof = async function (box, rotta, vivo) {
    const m = await materiaDellaRotta(rotta, vivo);
    if (!m) return;
    const cm = A.classeMateria(m.colore);
    const sotto = h('span', { class: 'sotto' }, m.nome);
    const caricaVerifica = () => A.scegliFile(m, A.ACCETTA_FILE, 'verifica');
    const testata = h('div', { class: 'testata-materia testata-cartella ' + cm },
      h('div', { class: 'dentro' },
        h('div', { class: 'comandi-cartella' }, A.frecciaIndietro(() => tornaA('#materia/' + m.id)), h('span', { class: 'spazio' }),
          h('button', { type: 'button', class: 'pulsante bianco prof-comando', 'data-azione': 'modifica-scheda', onclick: () => A.vai('#materia/' + m.id + '/scheda') }, icona('matita'), 'Modifica'),
          h('button', { type: 'button', class: 'pulsante pieno prof-comando', 'data-azione': 'carica-verifica', onclick: caricaVerifica }, icona('carica'), 'Carica verifica')),
        h('div', { class: 'nomi' }, h('h1', null, 'Cosa chiede il prof'), sotto)));
    const stato = h('div', { class: 'prof-avviso', 'aria-live': 'polite' });
    const corpo = h('div', { class: 'prof-corpo ' + cm }, A.segnaposto(4));
    svuota(box, testata, h('div', { class: 'pagina' }, stato, corpo));

    // Cosa è aperto resta aperto quando la pagina si aggiorna da sola.
    const aperti = new Set();
    const tutti = { argomenti: false, andate: false, fonti: false };
    let dati = null;
    let disegnati = '';
    let timer = null;

    async function carica() {
      clearTimeout(timer);
      const [r, rm, re] = await Promise.all([A.api.get(percorso(m)), A.api.get('/server/api/materie/' + m.id + '/materiale'), A.api.get('/server/api/eventi?da=2020-01-01&materia_id=' + m.id)]);
      if (!vivo()) return;
      if (!r.ok) { svuota(stato); svuota(corpo, A.erroreConRiprova(r, carica)); disegnati = ''; return; }
      const prima = dati;
      dati = {
        sc: r.dati || {},
        file: rm.ok ? (rm.dati || []).filter((x) => DEL_PROF.includes(x.tipo)) : [],
        racconti: re.ok ? (re.dati || []).filter((e) => e.materia_id === m.id && e.esito).sort((a, b) => b.data.localeCompare(a.data)) : [],
      };
      const firma = JSON.stringify(dati);
      if (firma !== disegnati) { disegnati = firma; disegna(); }
      if (prima && prima.sc.stato === 'in_aggiornamento' && dati.sc.stato === 'pronta') A.avviso('Scheda aggiornata.');
      // Prima si legge il file, poi il server riscrive la scheda: si continua a chiedere finché non ha finito tutto.
      if (dati.sc.stato === 'in_aggiornamento' || dati.file.some((x) => x.stato === 'in_lettura')) timer = setTimeout(() => { if (vivo()) carica(); }, T.lettura);
      if (A.visitaDopoDisegno) A.visitaDopoDisegno();
    }

    function disegna() {
      const { sc, file, racconti } = dati;
      sotto.textContent = [m.nome, L.basataSu(sc.basata_su), L.aggiornataIl(sc.aggiornata_il)].filter(Boolean).join(' · ');
      const leggo = file.filter((x) => x.stato === 'in_lettura').length;
      svuota(stato,
        leggo ? A.messaggio('info', leggo === 1 ? 'Sto leggendo la verifica nuova.' : 'Sto leggendo ' + leggo + ' file nuovi.')
          : sc.stato === 'in_aggiornamento' ? A.messaggio('info', 'Sto aggiornando la scheda.') : null,
        sc.stato === 'errore' ? A.messaggio('errore', sc.errore || 'La scheda non si è aggiornata.', [h('button', { type: 'button', class: 'pulsante bianco', 'data-azione': 'riprova-scheda', onclick: async () => { if (await rifai(m)) carica(); } }, 'Riprova')]) : null);
      const fonti = schedaFonti(file);
      const andate = schedaAndate(racconti);
      if (!L.schedaPiena(sc)) {
        // Mentre legge la prima verifica lo dice già la riga sopra.
        const lavora = leggo || sc.stato === 'in_aggiornamento';
        svuota(corpo, lavora ? null : h('div', { class: 'scheda vuoto' }, h('p', null, 'Ancora vuota: la scrivo io quando carichi una verifica o un\'interrogazione.')), andate, fonti);
        return;
      }
      const moduli = [parteModulo(sc, 'verifiche', 'Come fa le verifiche'), parteModulo(sc, 'interrogazioni', 'Come interroga')].filter(Boolean);
      // 1.6.1 (Andrea, 16/12): prima di tutto le percentuali e gli argomenti, come fuori nella materia. Poi i dettagli.
      const cima = [schedaDomande(sc), schedaArgomenti(sc)].filter(Boolean);
      const lato = [schedaRisposte(sc), schedaNote(sc), fonti].filter(Boolean);
      svuota(corpo, cima.length === 2 ? h('div', { class: 'prof-cima' }, cima) : cima, andate,
        moduli.length && lato.length
          ? h('div', { class: 'prof-griglia' }, h('div', { class: 'colonna' }, moduli), h('div', { class: 'colonna' }, lato))
          : h('div', { class: 'colonna' }, moduli, lato));
    }

    const scheda = (titolo, dettagli, ...figli) => h('section', Object.assign({ class: 'scheda' }, dettagli), h('h2', { class: 'titolo-sezione' }, titolo), figli);

    /** Le voci di un campo: una frase, un elenco, oppure le consegne copiate dai documenti. */
    function valori(r) {
      if (r.citazioni) return r.voci.map((v) => h('p', { class: 'citazione' }, v));
      const v = L.modulo(dati.sc).verifiche;
      const numeri = r.chiave === 'punti' && (v.punti_totali != null || v.sufficienza != null);
      const voci = numeri ? r.voci.slice(1) : r.voci;
      return [
        numeri ? h('p', { class: 'prof-numeri' }, r.voci[0]) : null,
        voci.length === 1 ? h('p', null, voci[0])
          : voci.length ? h('ul', { class: 'prof-lista' }, voci.map((x) => h('li', { class: /^\d+[).]/.test(x) ? 'numerata' : null }, x))) : null,
      ];
    }

    /** §5.1 Il modulo: nome a sinistra, valore a destra; solo i campi pieni, una parte tutta vuota non si vede. */
    function parteModulo(sc, parte, titolo) {
      const righe = L.righeModulo(sc, parte);
      if (!righe.length) return null;
      return scheda(titolo, { 'data-modulo': parte }, h('dl', { class: 'prof-voci' }, righe.map((r) => h('div', { 'data-campo-modulo': r.chiave },
        h('dt', { class: 'etichetta' }, r.nome), h('dd', null, valori(r))))));
    }

    function schedaDomande(sc) {
      const tipi = L.tipiInOrdine(sc);
      if (!tipi.length) return null;
      const divisa = h('div', { class: 'divisa', 'aria-hidden': 'true' }, tipi.map(() => h('span', { stile: { width: '0%' } })));
      requestAnimationFrame(() => tipi.forEach((t, i) => { divisa.children[i].style.width = t.percentuale + '%'; }));
      return scheda('Domande', { 'data-parte': 'domande' }, h('div', { class: 'tipi-domanda' }, divisa,
        h('ul', { class: 'prof-tipi' }, tipi.map((t) => h('li', null, h('i', { 'aria-hidden': 'true' }), h('span', null, t.nome), h('b', null, t.percentuale + '%'))))));
    }

    /** I primi `MASSIMO_VOCI`, poi "Vedi tutti (11)". */
    function conTutti(chiave, righe, testo) {
      const visibili = tutti[chiave] ? righe : righe.slice(0, MASSIMO_VOCI);
      return [visibili, visibili.length < righe.length
        ? h('button', { type: 'button', class: 'pulsante testo prof-tutti', 'data-tutti': chiave, onclick: () => { tutti[chiave] = true; disegna(); } }, testo + ' (' + righe.length + ')') : null];
    }

    function schedaArgomenti(sc) {
      const lista = sc.argomenti || [];
      if (!lista.length) return null;
      const righe = lista.map((a) => {
        const esempio = L.esempioArgomento(a);
        const nome = [h('span', { class: 'n' }, a.nome), a.volte > 1 ? h('span', { class: 'v' }, a.volte + ' volte') : null];
        if (!esempio) return h('div', { class: 'prof-argomento' }, h('div', { class: 'capo' }, nome));
        const aperto = aperti.has(a.nome);
        const testo = h('p', { class: 'citazione', hidden: !aperto }, '«' + esempio.replace(/^[«"“]+|[»"”]+$/g, '') + '»');
        const capo = h('button', { type: 'button', class: 'capo', 'aria-expanded': aperto ? 'true' : 'false', onclick: () => {
          const ora = !aperti.has(a.nome);
          if (ora) aperti.add(a.nome); else aperti.delete(a.nome);
          capo.setAttribute('aria-expanded', ora ? 'true' : 'false');
          testo.hidden = !ora;
        } }, nome, icona('giu'));
        return h('div', { class: 'prof-argomento' }, capo, testo);
      });
      return scheda('Argomenti', { 'data-parte': 'argomenti' }, h('div', { class: 'prof-argomenti' }, conTutti('argomenti', righe, 'Vedi tutti')));
    }

    function schedaRisposte(sc) {
      const gruppi = [['Quanto scrivere', sc.lunghezza_risposte ? [sc.lunghezza_risposte] : []], ['Cosa corregge', sc.cosa_corregge || []], ['Cosa premia', sc.cosa_premia || []], ['Consigli', sc.consigli || []]]
        .filter(([, voci]) => voci.length);
      if (!gruppi.length) return null;
      return scheda('Come rispondere', { 'data-parte': 'risposte' }, gruppi.map(([nome, voci]) => h('div', { class: 'prof-gruppo' }, h('span', { class: 'etichetta' }, nome),
        voci.length === 1 ? h('p', null, voci[0]) : h('ul', { class: 'prof-lista' }, voci.map((v) => h('li', null, v))))));
    }

    function schedaNote(sc) {
      const note = String(sc.note_mie || '').trim();
      return note ? scheda('Le tue note', { 'data-parte': 'note' }, h('div', { class: 'note-mie' }, note)) : null;
    }

    /** Com'è andata: le verifiche e le interrogazioni raccontate. Un clic riapre le risposte, da correggere (17/12). */
    function schedaAndate(racconti) {
      if (!racconti.length) return null;
      return scheda('Com\'è andata', { 'data-parte': 'andate' }, h('div', { class: 'prof-fonti prof-andate' }, conTutti('andate', racconti.map((e) => h('button', { type: 'button', class: 'riga', 'data-racconto': String(e.id), onclick: () => A.vai('#racconta/' + e.id) },
        icona(e.tipo === 'orale' ? 'interrogazione' : 'verifica', 'icona-tipo'),
        h('span', { class: 'testi' }, h('span', { class: 'forte' }, A.titoloEvento(e, m)),
          h('span', { class: 'secondario' }, L.dataBreve(e.data) + (e.esito.voto ? ' · voto ' + e.esito.voto : ''))),
        icona('freccia', 'freccia-riga'))), 'Vedi tutte')));
    }

    /** Da dove viene tutto questo: i file letti, dai più recenti. */
    function schedaFonti(file) {
      if (!file.length) return null;
      const righe = file.slice().sort((a, b) => (b.data || '').localeCompare(a.data || '')).map((x) => A.rigaMateriale(x, m, carica));
      return scheda('Da dove viene', { 'data-parte': 'fonti' }, h('div', { class: 'prof-fonti' }, conTutti('fonti', righe, 'Vedi tutti')));
    }

    S.aggiornaPagina = carica;
    await carica();
  };

  // ================================================================== 3. La Modifica

  A.pagine.scheda = async function (box, rotta, vivo) {
    const m = await materiaDellaRotta(rotta, vivo);
    if (!m) return;
    const dettagli = '#materia/' + m.id + '/prof';
    const pag = h('div', { class: 'pagina prof-modifica ' + A.classeMateria(m.colore) }, A.segnaposto(5));
    svuota(box, pag);
    const r = await A.api.get(percorso(m));
    if (!vivo()) return;
    if (!r.ok) { svuota(pag, A.erroreConRiprova(r, () => A.disegna())); return; }
    const sc = r.dati || {};
    // Elenchi su più righe; le note sono un testo (anche vuoto: '' non ha join).
    const area = (valore, id, righe) => h('textarea', { class: 'campo', id, rows: String(righe || 4) }, Array.isArray(valore) ? valore.join('\n') : valore || '');
    const argomenti = area((sc.argomenti || []).map((a) => a.nome), 'sc-argomenti');
    const corregge = area(sc.cosa_corregge, 'sc-corregge');
    const premia = area(sc.cosa_premia, 'sc-premia');
    const lunghezza = h('input', { class: 'campo', id: 'sc-lunghezza', value: sc.lunghezza_risposte || '', maxlength: '200' });
    const consigli = area(sc.consigli, 'sc-consigli', 3);
    const note = area(sc.note_mie || '', 'sc-note', 4);
    // §5.1 Il modulo delle verifiche: un campo per voce, con gli stessi nomi dei dettagli.
    const testiModulo = L.campiModulo(sc);
    const campiModulo = { verifiche: {}, interrogazioni: {} };
    const campoModulo = (parte, c) => {
      const id = 'sc-' + (parte === 'verifiche' ? 'v' : 'i') + '-' + c.chiave.replace(/_/g, '-');
      const el = c.forma === 'righe'
        ? h('textarea', { class: 'campo', id, rows: '4', maxlength: String(c.max) }, testiModulo[parte][c.chiave])
        : area(testiModulo[parte][c.chiave], id, 3);
      campiModulo[parte][c.chiave] = el;
      return el;
    };
    const numeroModulo = (chiave, id) => {
      const el = h('input', { class: 'campo', id, inputmode: 'decimal', autocomplete: 'off', value: testiModulo.verifiche[chiave], maxlength: '6' });
      campiModulo.verifiche[chiave] = el;
      return el;
    };
    const valoriModulo = (parte) => Object.fromEntries(Object.entries(campiModulo[parte]).map(([k, el]) => [k, el.value]));
    const scritto = () => L.schedaDaMandare(sc, {
      argomenti: argomenti.value, corregge: corregge.value, premia: premia.value,
      lunghezza: lunghezza.value, consigli: consigli.value, note: note.value,
      verifiche: valoriModulo('verifiche'), interrogazioni: valoriModulo('interrogazioni'),
    });
    const esito = h('div', { class: 'prof-esito' });
    const salva = h('button', { type: 'button', class: 'pulsante pieno medio', 'data-azione': 'salva-scheda' }, 'Salva');
    salva.addEventListener('click', async () => {
      const corpo = scritto();
      const problema = L.controllaScheda(corpo);
      if (problema) { svuota(esito, A.messaggio('errore', problema)); return; }
      svuota(esito);
      salva.disabled = true;
      const r2 = await A.api.put(percorso(m), corpo);
      salva.disabled = false;
      if (!r2.ok) { svuota(esito, A.messaggio('errore', r2.errore)); return; }
      A.avviso('Salvato.');
      if (!vivo()) return;
      S.guardia = null;
      tornaA(dettagli);
    });
    const campo = (etichetta, el) => h('label', { class: 'campo-gruppo' }, h('span', { class: 'etichetta' }, etichetta), el);
    const campiDi = (parte, campi) => campi.map((c) => (c.chiave === 'punti'
      ? h('div', { class: 'campo-gruppo' }, campo('Punti', campoModulo(parte, c)),
        h('div', { class: 'campi-punti' }, campo('Punti in tutto', numeroModulo('punti_totali', 'sc-v-punti-totali')), campo('Sufficienza', numeroModulo('sufficienza', 'sc-v-sufficienza'))))
      : campo(c.nome, campoModulo(parte, c))));
    const dueColonne = (pezzi) => {
      const meta = Math.ceil(pezzi.length / 2);
      return h('div', { class: 'griglia-materia' }, h('div', { class: 'colonna' }, pezzi.slice(0, meta)), h('div', { class: 'colonna' }, pezzi.slice(meta)));
    };
    const gruppo = (titolo, chiave, pezzi) => h('section', { class: 'scheda', 'data-modulo-modifica': chiave }, h('h2', { class: 'titolo-sezione' }, titolo), dueColonne(pezzi));
    svuota(pag,
      h('div', { class: 'prof-testa' }, A.frecciaIndietro(() => tornaA(dettagli)),
        h('div', null, h('h1', { class: 'titolo-pagina' }, 'Modifica'), h('span', { class: 'sottotitolo' }, m.nome + ' · Cosa chiede il prof')),
        h('button', { type: 'button', class: 'pulsante testo', 'data-azione': 'rifai-scheda', onclick: async () => {
          if (await A.puoiUscire() && await rifai(m) && vivo()) tornaA(dettagli);
        } }, 'Rifalla dalle verifiche')),
      gruppo('In generale', 'generale', [campo('Argomenti', argomenti), campo('Quanto scrivere', lunghezza), campo('Consigli', consigli),
        campo('Cosa corregge', corregge), campo('Cosa premia', premia), campo('Le tue note', note)]),
      gruppo('Come fa le verifiche', 'verifiche', campiDi('verifiche', L.CAMPI_VERIFICHE)),
      gruppo('Come interroga', 'interrogazioni', campiDi('interrogazioni', L.CAMPI_INTERROGAZIONI)),
      h('div', { class: 'prof-piede' }, esito, h('div', { class: 'azioni' },
        h('button', { type: 'button', class: 'pulsante grigio', 'data-azione': 'annulla-scheda', onclick: () => tornaA(dettagli) }, 'Annulla'), salva)));
    // Uscire con qualcosa di scritto e non salvato: si chiede, come per le correzioni a mano (§44.4).
    const originale = JSON.stringify(scritto());
    S.guardia = { hash: location.hash, chiedi: async () => JSON.stringify(scritto()) === originale || A.conferma({ titolo: 'Lasciare le modifiche?', si: 'Lascia', no: 'Continua', pericolo: true }) };
  };
})();
