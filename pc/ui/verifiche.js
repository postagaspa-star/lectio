/*
 * Lectio per il computer: le verifiche e le interrogazioni (docs/aspetto.md §8 e §47, contratto §7).
 *   - A.apriVerifica: il foglio per aggiungere una data, cambiarla (nome, giorno, tipo) o eliminarla;
 *   - A.pagine.racconta: Com'è andata. Si spunta quello che Lectio aveva preparato oppure, se non c'era niente, le
 *     opzioni che propone; si allegano i file della verifica corretta, che partono quando si salva. Di ogni domanda
 *     aggiunta a mano si dice il tipo. Riaperta da Cosa chiede il prof ha dentro le risposte salvate, da correggere.
 */
(function () {
  'use strict';

  const A = window.LectioApp;
  const { L, S, h, svuota, icona } = A;

  const MASSIMO_FILE = 10;

  // ================================================================== Aggiungere, cambiare, eliminare una verifica

  /**
   * Il foglio di una verifica. `ev` null = una data nuova nella materia `m`. `dopo(eliminata, nuova)` si chiama
   * quando è cambiata; senza, si aggiorna la pagina aperta.
   */
  A.apriVerifica = function (ev, m, dopo) {
    const finito = (eliminata, nuova) => {
      if (dopo) dopo(eliminata, nuova);
      else if (S.aggiornaPagina) S.aggiornaPagina();
    };
    return A.apriFoglio({
      titolo: !ev ? 'Aggiungi data' : ev.tipo === 'orale' ? 'Modifica interrogazione' : 'Modifica verifica',
      corpo: (c, ctl) => {
        let tipo = ev ? ev.tipo : 'scritta';
        const seg = h('div', { class: 'segmenti', stile: { '--n': '2' } });
        const dis = () => svuota(seg, [['scritta', 'Verifica scritta'], ['orale', 'Interrogazione']].map(([k, n]) => h('button', { type: 'button', 'data-tipo-verifica': k, 'aria-pressed': tipo === k ? 'true' : 'false', onclick: () => { tipo = k; dis(); } }, n)));
        seg.style.setProperty('--n', '2');
        dis();
        const arg = h('input', { class: 'campo', id: 'verifica-argomento', maxlength: '120', autocomplete: 'off', value: ev ? ev.argomento || '' : '', placeholder: 'Per esempio L\'Impero romano', 'data-fuoco': true });
        const data = h('input', { class: 'campo', id: 'verifica-data', type: 'date', value: ev ? ev.data : L.iso(new Date(Date.now() + 2 * 86400000)) });
        const esito = h('div');
        const salva = h('button', { type: 'button', class: 'pulsante pieno largo', 'data-azione': 'salva-verifica' }, ev ? 'Salva' : 'Aggiungi');
        salva.addEventListener('click', async () => {
          if (!data.value) { svuota(esito, A.messaggio('errore', 'Scegli il giorno.')); return; }
          const corpo = { tipo, argomento: arg.value.trim(), data: data.value };
          if (ev && corpo.tipo === ev.tipo && corpo.argomento === (ev.argomento || '') && corpo.data === ev.data) { ctl.chiudi(); return; }
          salva.disabled = true;
          const r = ev ? await A.api.patch('/server/api/eventi/' + ev.id, corpo) : await A.api.post('/server/api/materie/' + m.id + '/eventi', corpo);
          salva.disabled = false;
          if (!r.ok) { svuota(esito, A.messaggio('errore', r.errore)); return; }
          ctl.chiudi();
          finito(false, r.dati);
        });
        const elimina = ev ? h('button', { type: 'button', class: 'pulsante testo elimina elimina-verifica', 'data-azione': 'elimina-verifica', onclick: async () => {
          const si = await A.conferma({
            titolo: 'Eliminare «' + A.titoloEvento(ev, m) + '»?', si: 'Elimina', pericolo: true,
            testo: ev.esito ? 'Si perde anche com\'è andata. Schemi, lezioni e file restano.' : 'Schemi, lezioni e file restano.',
          });
          if (!si) return;
          const r = await A.api.elimina('/server/api/eventi/' + ev.id);
          if (!r.ok && r.stato !== 404) { svuota(esito, A.messaggio('errore', r.errore)); return; }
          ctl.chiudi();
          A.avviso('Eliminata.');
          finito(true);
        } }, 'Elimina') : null;
        svuota(c, seg, h('label', { class: 'campo-gruppo', for: 'verifica-argomento' }, h('span', { class: 'etichetta' }, 'Argomento'), arg),
          h('label', { class: 'campo-gruppo', for: 'verifica-data' }, h('span', { class: 'etichetta' }, 'Quando'), data), esito, salva, elimina);
      },
    });
  };

  // ================================================================== Com'è andata (§8)

  const NOMI = { lezione: 'Le domande della lezione', simulata: 'Gli argomenti delle verifiche di prova', schema: 'Le parti dello schema' };
  const USCITA = { simulata: 'È uscito' };

  A.pagine.racconta = async function (box, rotta, vivo) {
    const pag = h('div', { class: 'pagina' }, A.segnaposto(4));
    A.fileRacconto = null;
    svuota(box, pag);
    const re = await A.api.get('/server/api/eventi?da=2020-01-01');
    if (!vivo()) return;
    const ev = re.ok ? (re.dati || []).find((e) => e.id === rotta.id) : null;
    if (!ev) { svuota(pag, re.ok ? A.messaggio('errore', 'Questa verifica non c\'è più.') : A.erroreConRiprova(re, () => A.disegna())); return; }
    if (!S.materie) await A.caricaMaterie();
    const m = A.materiaDi(ev.materia_id) || { nome: '', colore: 'ambra', id: ev.materia_id };
    // 1.3.13: da spuntare c'è quello che Lectio aveva preparato: domande della lezione o della simulata, parti dello schema.
    const rp = await A.api.get('/server/api/eventi/' + ev.id + '/previste');
    if (!vivo()) return;
    if (!rp.ok) { svuota(pag, A.erroreConRiprova(rp, () => A.disegna())); return; }
    const gruppi = ((rp.dati && rp.dati.gruppi) || []).filter((g) => (g.voci || []).length);
    // 1.5.2: dalle verifiche di prova arrivano gli argomenti (il prof non ripete gli esercizi), come le parti dello schema.
    const soloArgomenti = gruppi.length > 0 && gruppi.every((g) => g.fonte !== 'lezione');
    const orale = ev.tipo === 'orale';
    const cosa = orale ? 'l\'interrogazione' : 'la verifica';
    const titolo = 'Com\'è andata ' + cosa + ' di ' + m.nome + '?';
    const dettagli = '#materia/' + m.id + '/prof';
    // Già raccontata: si riapre con le risposte di allora (Andrea, 17/12). I tipi di domanda sono delle verifiche scritte.
    const prima = (rp.dati && rp.dati.racconto) || null;
    const scelte = prima ? (prima.scelte || []).filter((v) => !(orale && /^tipo:/.test(v.chiave))) : [];
    const uscite = new Set(scelte.map((v) => v.chiave));
    if (prima) { S.materiaAperta = m.id; A.disegnaMenu(); }
    const sotto = h('span', { class: 'sottotitolo' });
    const disegnaSotto = () => { sotto.textContent = [ev.argomento, L.dataLunga(ev.data)].filter(Boolean).join(' · '); };
    /** Corretta da qui: quello che è già spuntato, scritto e allegato resta. Cambiano solo le opzioni, se cambia l'argomento. */
    function cambiata(eliminata, nuova) {
      if (eliminata || (nuova && nuova.data > L.iso())) { S.guardia = null; A.vai(prima ? dettagli : '#oggi'); return; }
      if (!nuova || nuova.tipo !== ev.tipo) { A.disegna(); return; }
      const altroArgomento = (nuova.argomento || '') !== (ev.argomento || '');
      Object.assign(ev, nuova);
      disegnaSotto();
      if (altroArgomento && !gruppi.length) {
        const salvate = new Set(scelte.map((v) => v.chiave));
        for (const k of Array.from(uscite)) if (!salvate.has(k)) uscite.delete(k);
        proponi();
      }
    }

    // --- Senza niente di preparato: le opzioni proposte da Lectio -------------------------------------------------

    const opzioni = h('div', { class: 'sezione opzioni-esito', 'aria-live': 'polite' });
    /** Una fila di pillole da spuntare: se ne possono scegliere quante se ne vuole. */
    const pillole = (nome, chiave, voci) => (voci && voci.length ? h('div', { class: 'sezione', 'data-opzioni': chiave },
      h('span', { class: 'etichetta' }, nome),
      h('div', { class: 'pillole-esito', role: 'group', 'aria-label': nome }, voci.map((v) => {
        const b = h('button', { type: 'button', class: 'nl-pillola', 'aria-pressed': uscite.has(v.chiave) ? 'true' : 'false', 'data-opzione': v.chiave, onclick: () => {
          const ora = !uscite.has(v.chiave);
          if (ora) uscite.add(v.chiave); else uscite.delete(v.chiave);
          b.setAttribute('aria-pressed', ora ? 'true' : 'false');
        } }, v.testo);
        return b;
      }))) : null);
    /** Le opzioni di adesso, più quelle già spuntate che non ci sono più. */
    const conSalvate = (voci, quali) => {
      const ora = voci || [];
      const ci = new Set(ora.map((v) => v.chiave));
      return ora.concat(scelte.filter((v) => quali.test(v.chiave) && !ci.has(v.chiave)));
    };
    const nome = orale ? 'Cosa ti ha chiesto' : 'Cosa è uscito';
    const mostraOpzioni = (voci, tipi) => svuota(opzioni, pillole(nome, 'argomenti', conSalvate(voci, /^proposta:/)), pillole('Tipo di domande', 'tipi', conSalvate(tipi, /^tipo:/)));
    async function proponi() {
      svuota(opzioni, h('div', { class: 'sezione' }, h('span', { class: 'etichetta' }, nome),
        h('div', { class: 'pillole-esito', 'aria-busy': 'true' }, [120, 168, 96, 148, 190, 110].map((l) => h('span', { class: 'segnaposto pillola-finta', stile: { width: l + 'px' } }))),
        h('span', { class: 'sr' }, 'Preparo le opzioni')));
      const r = await A.api.post('/server/api/eventi/' + ev.id + '/proposte', {});
      if (!vivo()) return;
      if (!r.ok) { svuota(opzioni, A.erroreConRiprova(r, proponi)); return; }
      mostraOpzioni(r.dati && r.dati.voci, r.dati && r.dati.tipi);
    }

    // --- Le domande scritte a mano --------------------------------------------------------------------------------

    // 1.5.2: le domande che Lectio non proponeva si aggiungono una alla volta e restano in elenco (si possono togliere).
    // 17/12: di ognuna, nelle scritte, si dice com'era: crocette, vero o falso, risposta multipla, aperta.
    const altreTesti = prima ? (prima.altre || []).map((d) => ({ testo: d.testo, tipo: d.tipo || null })) : []; // { testo, tipo }
    const NOMI_TIPO = Object.fromEntries(L.TIPI_ALTRE);
    let tipoNuova = null; // resta scelto per la domanda dopo: di solito sono di seguito
    /** I quattro tipi, uno solo alla volta. `cambia(tipo)`; senza togliere il fuoco al campo, così la tastiera resta su. */
    function pilloleTipo(scelto, cambia) {
      let ora = scelto;
      const g = h('div', { class: 'tipi-altra', role: 'group', 'aria-label': 'Tipo di domanda' });
      const dis = () => { for (const b of g.children) b.setAttribute('aria-pressed', b.dataset.tipoAltra === ora ? 'true' : 'false'); };
      for (const [k, n] of L.TIPI_ALTRE) {
        g.append(h('button', { type: 'button', class: 'nl-pillola', 'data-tipo-altra': k, onmousedown: (e) => e.preventDefault(), onclick: () => { ora = ora === k ? null : k; dis(); cambia(ora); } }, n));
      }
      dis();
      return g;
    }
    const elencoAltre = h('div', { class: 'elenco altre-domande', hidden: true });
    const altre = h('input', { class: 'campo', id: 'altre-domande', type: 'text', maxlength: '300', autocomplete: 'off', enterkeyhint: 'done', placeholder: 'Scrivi una domanda che ti ha fatto' });
    const aggiungi = h('button', { type: 'button', class: 'pulsante tenue', 'data-azione': 'aggiungi-domanda', onmousedown: (e) => e.preventDefault() }, 'Aggiungi');
    function disegnaAltre() {
      svuota(elencoAltre, altreTesti.map((d, i) => h('div', { class: 'riga' },
        h('button', { type: 'button', class: 'testi apri-domanda', 'data-azione': 'apri-domanda', onclick: () => apriDomanda(d) }, h('span', { class: 'forte', stile: { fontSize: '15px' } }, d.testo),
          orale ? null : h('span', { class: 'secondario' }, NOMI_TIPO[d.tipo] || 'Senza tipo')),
        h('button', { type: 'button', class: 'tondo togli-domanda', 'aria-label': 'Togli', title: 'Togli', 'data-azione': 'togli-domanda', onclick: () => { altreTesti.splice(i, 1); disegnaAltre(); } }, icona('chiudi')))));
      elencoAltre.hidden = !altreTesti.length;
    }
    const pulita = (t) => String(t || '').trim().replace(/\s+/g, ' ');
    function aggiungiAltre(testo) {
      for (const r of String(testo || '').split(/\r?\n/)) if (r.trim()) altreTesti.push({ testo: pulita(r), tipo: orale ? null : tipoNuova });
      disegnaAltre();
    }
    /** Una domanda già in elenco: si corregge il testo e si cambia il tipo. */
    function apriDomanda(d) {
      A.apriFoglio({
        titolo: 'Domanda',
        corpo: (c, ctl) => {
          let tipo = d.tipo;
          const testo = h('textarea', { class: 'campo', id: 'domanda-testo', rows: '3', 'aria-label': 'Domanda', value: d.testo });
          svuota(c, testo, orale ? null : pilloleTipo(tipo, (k) => { tipo = k; }),
            h('button', { type: 'button', class: 'pulsante pieno largo', 'data-azione': 'salva-domanda', onclick: () => {
              if (pulita(testo.value)) Object.assign(d, { testo: pulita(testo.value), tipo });
              else altreTesti.splice(altreTesti.indexOf(d), 1);
              ctl.chiudi();
              disegnaAltre();
            } }, 'Fatto'));
        },
      });
    }
    aggiungi.addEventListener('click', () => {
      aggiungiAltre(altre.value);
      altre.value = '';
      altre.focus();
      if (aggiungi.scrollIntoView) aggiungi.scrollIntoView({ block: 'nearest' }); // l'elenco cresce: Aggiungi non finisce sotto la tastiera
    });
    altre.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); aggiungi.click(); } });
    // Più righe incollate insieme diventano più domande.
    altre.addEventListener('paste', (e) => {
      const t = e.clipboardData ? e.clipboardData.getData('text') : '';
      if (/\n/.test(t.trim())) { e.preventDefault(); aggiungiAltre(t); }
    });

    // --- I file della verifica corretta: si scelgono adesso, partono con Salva -------------------------------------

    // { nome, foto, origine, stato: 'scelto' | 'mando' | 'arrivato' | 'errore', id, errore }; `salvato` = già nel racconto di prima.
    const file = prima ? (prima.materiali || []).map((x) => ({ nome: x.titolo, foto: x.origine === 'foto', id: x.id, stato: 'scelto', salvato: true })) : [];
    let invio = false;
    const boxFile = h('div', { class: 'sezione file-esito', 'data-parte': 'file' });
    function disegnaFile() {
      const foto = file.filter((f) => f.foto && !f.salvato).length;
      svuota(boxFile,
        h('div', { class: 'testa-sezione' }, h('span', { class: 'etichetta' }, 'Verifica corretta'),
          h('button', { type: 'button', class: 'pulsante tenue piccolo', 'data-azione': 'allega-verifica', disabled: invio || file.length >= MASSIMO_FILE ? true : null, onclick: scegli }, icona('piu'), 'Allega file')),
        file.length ? h('div', { class: 'elenco' }, file.map((f) => h('div', { class: 'riga riga-file', 'data-file-stato': f.stato },
          icona(f.foto ? 'foto' : 'file', 'icona-tipo'),
          h('span', { class: 'testi' }, h('span', { class: 'forte nome-file' }, f.nome),
            f.stato === 'scelto' ? null : h('span', { class: f.stato === 'errore' ? 'errore-campo' : 'secondario' }, f.stato === 'mando' ? 'Lo mando…' : f.stato === 'arrivato' ? 'Arrivato' : f.errore)),
          h('button', { type: 'button', class: 'tondo togli-domanda', 'aria-label': 'Togli ' + f.nome, title: 'Togli', 'data-azione': 'togli-file', disabled: invio ? true : null, onclick: () => togli(f) }, icona('chiudi'))))) : null,
        foto ? h('span', { class: 'moltotenue' }, 'Le foto si leggono a pagamento: circa 0,4 cent a foto.') : null);
    }
    function scegli() {
      const input = h('input', { type: 'file', accept: A.ACCETTA_FILE, multiple: true, class: 'sr' });
      input.addEventListener('change', () => {
        const scelti = Array.from(input.files || []);
        input.remove();
        if (scelti.length) aggiungiFile(scelti);
      });
      document.body.append(input);
      input.click();
    }
    async function aggiungiFile(elementi) {
      if (invio) return;
      let es;
      try {
        es = await window.LectioArchivi.espandi(Array.from(elementi || []));
      } catch (e) {
        A.avviso('Non riesco ad aprire questi file dal computer.');
        return;
      }
      if (!vivo()) return;
      if (!es.buoni.length) { A.avviso(window.LectioArchivi.fraseNiente(es)); return; }
      const avvisi = window.LectioArchivi.frasiSaltati(es.saltati);
      const posto = MASSIMO_FILE - file.length;
      if (es.buoni.length > posto) avvisi.push('Al massimo ' + MASSIMO_FILE + ' file: gli altri non li ho aggiunti.');
      if (avvisi.length) A.avviso(avvisi.join(' '));
      file.push(...es.buoni.slice(0, posto).map((f) => ({ nome: f.name, foto: L.eImmagine(f.name), origine: f, stato: 'scelto' })));
      disegnaFile();
    }
    function togli(f) {
      file.splice(file.indexOf(f), 1);
      // Un file mandato adesso si elimina; uno che c'era già si stacca dal racconto e resta nella materia.
      if (f.id && !f.salvato) A.api.elimina('/server/api/materiale/' + f.id).then((r) => { if (!r.ok && r.stato !== 404) A.avviso('Non sono riuscito a togliere un file: toglilo dalla materia.'); });
      disegnaFile();
    }
    /** Manda i file non ancora arrivati, uno alla volta. true se sono arrivati tutti. */
    async function mandaFile() {
      const daMandare = file.filter((f) => !f.id);
      for (const [i, f] of daMandare.entries()) {
        salva.textContent = daMandare.length > 1 ? 'Mando ' + (i + 1) + ' di ' + daMandare.length + '…' : 'Mando il file…';
        f.stato = 'mando';
        disegnaFile();
        let byte;
        try { byte = await f.origine.leggi(); } catch (e) { byte = null; }
        const r = byte ? await A.api.carica(byte, { materia_id: m.id, tipo: 'verifica', data: ev.data, nome: f.nome }) : null;
        if (r && r.ok && r.dati) Object.assign(f, { id: r.dati.id, stato: 'arrivato', errore: null });
        else Object.assign(f, { stato: 'errore', errore: r ? r.errore || 'Non è arrivato.' : 'Non riesco a leggerlo dal computer.' });
        disegnaFile();
      }
      return file.every((f) => f.id);
    }

    // --- Salva ----------------------------------------------------------------------------------------------------

    // Il voto si può mettere anche il giorno stesso (Andrea, 16/12), ed è facoltativo.
    const voto = h('input', { class: 'campo', id: 'voto', maxlength: '10', autocomplete: 'off', value: (prima && prima.voto) || '', stile: { width: '140px' } });
    const esito = h('div');
    const salva = h('button', { type: 'button', class: 'pulsante pieno', 'data-azione': 'salva-esito' }, 'Salva');
    salva.addEventListener('click', async () => {
      // Anche la domanda scritta e non ancora aggiunta conta.
      const tutte = altreTesti.concat(altre.value.trim() ? [{ testo: pulita(altre.value), tipo: orale ? null : tipoNuova }] : []);
      if (prima && risposte() === inizio) { S.guardia = null; A.tornaA(dettagli); return; }
      if (!gruppi.length && !uscite.size && !tutte.length && !voto.value.trim() && !file.length) {
        svuota(esito, A.messaggio('errore', orale ? 'Spunta cosa ti ha chiesto.' : 'Spunta cosa è uscito o allega la verifica.'));
        return;
      }
      svuota(esito);
      salva.disabled = true;
      invio = true;
      // Prima i file: se uno non arriva, quello che hai spuntato resta qui e si riprova.
      const arrivati = await mandaFile();
      let r = null;
      if (arrivati) {
        salva.textContent = 'Salva';
        r = await A.api.post('/server/api/eventi/' + ev.id + '/esito', { voci_uscite: Array.from(uscite), altre: tutte, voto: voto.value.trim() || null, materiali: file.map((f) => f.id) });
      }
      invio = false;
      salva.disabled = false;
      salva.textContent = 'Salva';
      if (!vivo()) return;
      disegnaFile();
      if (!arrivati) { svuota(esito, A.messaggio('errore', 'Non tutti i file sono arrivati: tocca Salva per riprovare, o toglili.')); return; }
      if (!r.ok) { svuota(esito, A.messaggio('errore', r.errore)); return; }
      A.fileRacconto = null;
      if (prima) { S.guardia = null; A.avviso('Salvato.'); A.tornaA(dettagli); return; }
      risultato(r.dati || {});
    });

    function risultato(d) {
      const giro = 2 * Math.PI * 58;
      const pieno = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
      const fondo = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
      for (const c of [fondo, pieno]) { c.setAttribute('cx', '70'); c.setAttribute('cy', '70'); c.setAttribute('r', '58'); }
      fondo.setAttribute('class', 'fondo-anello');
      pieno.setAttribute('class', 'pieno-anello');
      pieno.setAttribute('stroke-dasharray', String(giro));
      pieno.setAttribute('stroke-dashoffset', String(giro));
      const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
      svg.setAttribute('viewBox', '0 0 140 140');
      svg.append(fondo, pieno);
      const pct = d.totale_vere ? d.previste_uscite / d.totale_vere : 0;
      requestAnimationFrame(() => requestAnimationFrame(() => pieno.setAttribute('stroke-dashoffset', String(giro * (1 - pct)))));
      // Con la verifica già allegata si va a vedere la scheda; senza, la si può caricare quando il prof la restituisce.
      const avanti = file.length || orale
        ? h('button', { type: 'button', class: 'pulsante tenue', 'data-azione': 'vedi-scheda', onclick: () => A.vai(dettagli) }, 'Cosa chiede il prof')
        : h('button', { type: 'button', class: 'pulsante tenue', onclick: () => { A.vai(dettagli); setTimeout(() => { const mm = A.materiaDi(m.id); if (mm) A.apriAggiungi(mm, { tipo: 'verifica' }); }, 120); } }, 'Carica la verifica corretta');
      svuota(pag,
        h('h1', { class: 'titolo-pagina' }, titolo),
        h('div', { class: 'scheda rilievo', stile: { alignItems: 'center', textAlign: 'center', maxWidth: '520px' } },
          // Senza niente di preparato non c'è un "0 di 3 previste" da mostrare.
          gruppi.length ? h('div', { class: 'anello' }, svg, h('div', { class: 'numero' }, (d.previste_uscite || 0) + ' di ' + (d.totale_vere || 0), h('span', null, soloArgomenti ? 'argomenti previsti' : 'domande previste'))) : null,
          h('p', { class: 'forte' }, file.length ? 'Leggo la verifica e aggiorno la scheda del prof.' : 'Ho aggiornato la scheda del prof.'),
          avanti));
    }

    svuota(pag,
      h('div', { class: 'testa-pagina testa-esito' }, prima ? A.frecciaIndietro(() => A.tornaA(dettagli)) : null, h('div', null, h('h1', { class: 'titolo-pagina' }, titolo), sotto),
        h('button', { type: 'button', class: 'pulsante testo', 'data-azione': 'modifica-verifica', onclick: () => A.apriVerifica(ev, m, cambiata) }, icona('matita'), prima ? 'Nome e data' : 'Modifica')),
      gruppi.map((g) => h('div', { class: 'sezione' }, h('span', { class: 'etichetta' }, NOMI[g.fonte] || 'Preparato da Lectio'),
        h('div', { class: 'elenco domande-esito', 'data-fonte': g.fonte }, g.voci.map((v) => {
          const id = 'uscita-' + String(v.chiave).replace(/[^a-z0-9]+/gi, '-');
          const input = h('input', { type: 'checkbox', id, checked: uscite.has(v.chiave), onchange: () => { if (input.checked) uscite.add(v.chiave); else uscite.delete(v.chiave); } });
          return h('label', { class: 'riga interruttore', for: id }, h('span', { class: 'testi' }, h('span', { class: 'forte', stile: { fontSize: '15px' } }, v.testo), h('span', { class: 'secondario' }, USCITA[g.fonte] || 'È uscita')), input, h('span', { class: 'binario', 'aria-hidden': 'true' }));
        })))),
      h('div', { class: 'su-fondo corpo-esito' },
        gruppi.length && !scelte.some((v) => /^(proposta|tipo):/.test(v.chiave)) ? null : opzioni,
        h('div', { class: 'sezione' },
          h('label', { class: 'etichetta', for: 'altre-domande' }, gruppi.length ? 'Domande in più' : 'Altro'),
          elencoAltre,
          orale ? h('div', { class: 'aggiungi-domanda' }, altre, aggiungi)
            : h('div', { class: 'aggiungi-domanda con-tipo' }, altre, pilloleTipo(null, (k) => { tipoNuova = k; }), aggiungi)),
        orale ? null : boxFile,
        h('label', { class: 'campo-gruppo', for: 'voto' }, h('span', { class: 'etichetta' }, 'Voto'), voto)),
      esito,
      h('div', { class: prima ? 'azioni' : null }, prima ? h('button', { type: 'button', class: 'pulsante grigio', 'data-azione': 'annulla-esito', onclick: () => A.tornaA(dettagli) }, 'Annulla') : null, salva));
    disegnaSotto();
    disegnaAltre();
    disegnaFile();
    // Uscire con qualcosa di cambiato e non salvato: si chiede, come nella Modifica della scheda.
    function risposte() {
      return JSON.stringify([Array.from(uscite).sort(), altreTesti, altre.value.trim(), voto.value.trim(), file.map((f) => f.id || f.nome)]);
    }
    const inizio = risposte();
    if (prima) S.guardia = { hash: location.hash, chiedi: async () => risposte() === inizio || A.conferma({ titolo: 'Lasciare le modifiche?', si: 'Lascia', no: 'Continua', pericolo: true }) };
    // I file trascinati nella pagina diventano allegati (base.js chiede prima se la pagina li vuole).
    if (!orale) A.fileRacconto = (elementi) => { if (vivo()) aggiungiFile(elementi); };
    if (gruppi.length) mostraOpzioni([], []);
    else await proponi();
  };
})();
