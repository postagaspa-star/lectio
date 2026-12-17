/*
 * Lectio per il computer: la modalità esempio (§12). Un server finto IN MEMORIA, con dati finti
 * (Storia del Prof. Rossi, Diritto del Prof. Bianchi…): serve alla visita guidata e alle foto delle pagine.
 * Non fa nessuna chiamata di rete e non salva niente: chiusa la visita, sparisce tutto.
 */
(function (radice, fabbrica) {
  'use strict';
  const E = fabbrica();
  if (typeof module === 'object' && module.exports) module.exports = E;
  if (radice) radice.LectioEsempio = E;
})(typeof window !== 'undefined' ? window : null, function () {
  'use strict';

  const OGGI = '2026-10-27';
  const copia = (x) => (x === undefined ? undefined : JSON.parse(JSON.stringify(x)));

  const TESTO_GEMINI = [
    'Trascrivi questa verifica in un file di testo, senza inventare niente. Usa sempre questo schema:',
    'MATERIA: … | PROF: … | DATA: … | TIPO: scritta/orale | VOTO: …',
    'Per ogni domanda:',
    '## Domanda N (punti: …)',
    'TESTO: la domanda parola per parola',
    'MIA RISPOSTA: quello che ho scritto io',
    'CORREZIONI DEL PROF: tutto quello che ha segnato o scritto, anche a penna o a margine, indicando a quale punto si riferisce',
    'PUNTI PRESI: …',
    'Alla fine: COMMENTO DEL PROF: …',
    'Se una parte non si legge scrivi [illeggibile], non indovinare.',
  ].join('\n');

  function materie() {
    return [
      { id: 2, nome: 'Diritto ed economia', prof: 'Bianchi', colore: 'petrolio', conteggi: { verifiche: 3, interrogazioni: 1, appunti: 2, lezioni: 1 }, centratura: { previste_uscite: 7, uscite_totali: 12, percentuale: 58 } },
      { id: 4, nome: 'Inglese', prof: 'Neri', colore: 'verde', conteggi: { verifiche: 2, interrogazioni: 0, appunti: 1, lezioni: 1 }, centratura: { previste_uscite: 3, uscite_totali: 6, percentuale: 50 } },
      { id: 5, nome: 'Matematica', prof: 'Russo', colore: 'blu', conteggi: { verifiche: 1, interrogazioni: 0, appunti: 2, lezioni: 0 }, centratura: null },
      { id: 3, nome: 'Scienze umane', prof: 'Verdi', colore: 'viola', conteggi: { verifiche: 2, interrogazioni: 1, appunti: 1, lezioni: 0 }, centratura: null },
      { id: 1, nome: 'Storia', prof: 'Rossi', colore: 'ambra', conteggi: { verifiche: 2, interrogazioni: 1, appunti: 6, lezioni: 2 }, centratura: { previste_uscite: 10, uscite_totali: 16, percentuale: 63 } },
    ];
  }

  function schede() {
    return {
      1: {
        materia_id: 1, aggiornata_il: '2026-10-24T18:10:00+02:00', basata_su: { verifiche: 2, interrogazioni: 1, esiti: 2 },
        argomenti: [
          { nome: 'Cause e conseguenze', volte: 4, esempio: 'Perché cadde la Repubblica?' },
          { nome: 'Date chiave', volte: 3, esempio: 'In che anno morì Augusto?' },
          { nome: 'Confronti tra imperatori', volte: 2, esempio: 'Confronta Tiberio e Claudio.' },
        ],
        tipi_domanda: [{ tipo: 'aperta', quota: 0.6 }, { tipo: 'definizione', quota: 0.25 }, { tipo: 'date', quota: 0.15 }],
        cosa_corregge: ['Vuole le date precise, non "verso il".', 'Toglie punti se manca il perché di un fatto.'],
        cosa_premia: ['I collegamenti tra fatti', 'Le parole giuste: principato, senato, pretoriani'],
        lunghezza_risposte: '5-8 righe per le domande aperte',
        consigli: ['Parti dalla definizione, poi un esempio'],
        note_mie: 'Chiede quasi sempre di Seiano.',
        stato: 'pronta',
        // §5.1 Il modulo delle verifiche, con le due parti piene.
        verifiche: {
          struttura: '1) Il principato: un brano del libro da leggere con tre domande sotto.\n2) Gli imperatori: tre-cinque domande aperte.',
          contesto: 'Le domande partono da un fatto preciso: una data, un nome, una frase del brano.',
          consegne: ['Leggi il brano e rispondi alle domande. (15 punti)', 'Spiega con parole tue, in 5-8 righe.'],
          punti: 'I punti sono scritti accanto a ogni domanda.', punti_totali: 90, sufficienza: 54,
          regole_punti: ['Mezzo punto in meno per una data sbagliata di poco'],
          difficolta: 'Domande dirette sui fatti; l\'ultima chiede un confronto.',
          approfondimento: 'Vuole il perché dei fatti, non solo il nome.',
          cosa_da: 'Un brano del libro con le domande sotto.',
          richieste: ['Scrivere le date con l\'anno preciso'],
        },
        interrogazioni: {
          inizio: 'Parte con una domanda larga sull\'imperatore e lascia parlare.',
          andamento: 'Rilancia sui nomi che dici: «e chi era Seiano?».',
          durata: 'Circa dieci minuti, quattro-cinque domande.',
          profondita: 'Vuole le cause e le conseguenze.',
          cosa_vuole: ['Le date precise', 'I collegamenti tra imperatori'],
          esempi: ['Perché Tiberio si ritirò a Capri?', 'Che cosa cambiò con Claudio?'],
        },
      },
      2: {
        materia_id: 2, aggiornata_il: '2026-10-20T17:00:00+02:00', basata_su: { verifiche: 3, interrogazioni: 1, esiti: 1 },
        argomenti: [{ nome: 'Gerarchia delle fonti', volte: 3, esempio: 'Che cosa viene prima della legge?' }, { nome: 'Definizioni', volte: 2, esempio: 'Che cos\'è una consuetudine?' }],
        tipi_domanda: [{ tipo: 'definizione', quota: 0.5 }, { tipo: 'aperta', quota: 0.3 }, { tipo: 'vero_falso', quota: 0.2 }],
        cosa_corregge: ['Vuole le parole tecniche giuste.'], cosa_premia: ['Gli esempi presi dalla vita di tutti i giorni'],
        lunghezza_risposte: '3-5 righe', consigli: ['Comincia sempre dalla definizione'], note_mie: '', stato: 'pronta',
        // Solo verifiche: senza interrogazioni la parte "Come interroga" resta vuota e non si vede.
        verifiche: {
          struttura: 'Dieci domande brevi: definizioni e vero o falso.', contesto: '', consegne: ['Indica se è vero o falso e correggi le frasi false.'],
          punti: '', punti_totali: null, sufficienza: null, regole_punti: [], difficolta: '', approfondimento: '', cosa_da: '', richieste: [],
        },
        interrogazioni: { inizio: '', andamento: '', durata: '', profondita: '', cosa_vuole: [], esempi: [] },
      },
    };
  }

  /** Un materiale d'esempio (il testo letto resta qui dentro: nell'elenco non si manda, come nel server). */
  function mat(id, materia, tipo, titolo, data, origine, nomeFile, titoloDa, testo) {
    return {
      id, materia_id: materia, tipo, titolo, data, origine, nome_file: nomeFile, titolo_da: titoloDa, caratteri: testo.length, stato: 'pronto', errore: null,
      avviso: null, costo_eur: origine === 'foto' ? 0.004 : 0, creato_il: data + 'T17:00:00+02:00', testo, cartella_id: null, cartella_da: null,
    };
  }

  /** §42.9: una cartella nella materia d'esempio con due file (uno messo da Andrea, uno messo ora da Lectio). */
  function cartelle() {
    return { 1: [{ id: 1, materia_id: 1, nome: 'La Repubblica', creata_il: '2026-10-20T17:00:00+02:00' }] };
  }
  const IN_CARTELLA = { 10: [1, 'lectio'], 7: [1, 'utente'] };

  function materiale() {
    const tutto = materialeBase();
    for (const x of tutto[1]) if (IN_CARTELLA[x.id]) [x.cartella_id, x.cartella_da] = IN_CARTELLA[x.id];
    return tutto;
  }

  function materialeBase() {
    return {
      1: [
        mat(15, 1, 'appunti', 'Nerone e l\'incendio di Roma', '2026-10-26', 'scritto', null, 'utente',
          'Nerone diventa imperatore a 16 anni, nel 54 dopo Cristo. All\'inizio governa bene, guidato da Seneca.\nNel 64 un incendio distrugge gran parte di Roma: Nerone accusa i cristiani.\nPoi costruisce la Domus Aurea. Nel 68 il senato lo dichiara nemico pubblico e Nerone si uccide.'),
        mat(14, 1, 'appunti', 'Caligola e Claudio', '2026-10-25', 'foto', 'IMG_20261025_1712.jpg', 'lectio',
          'Caligola sale al trono nel 37: all\'inizio è amato, poi governa da padrone assoluto dell\'impero e umilia il senato. I pretoriani lo uccidono nel 41.\nClaudio, suo zio, sembra debole ma organizza bene l\'impero: crea uffici con i liberti e conquista la Britannia nel 43.\nNel principato di Augusto queste cose non sarebbero successe: Augusto teneva buoni i senatori.'),
        mat(13, 1, 'appunti', 'Tiberio, Seiano e i processi', '2026-10-24', 'foto', 'IMG_20261024_1650.jpg', 'lectio',
          'Tiberio è il figlio adottivo di Augusto. Governa con attenzione ai conti dell\'impero.\nI processi per lesa maestà riempiono Roma di paura.\nDal 26 vive a Capri e lascia Roma a Seiano, prefetto del pretorio. Nel 31 scopre la congiura e Seiano viene ucciso.\nAlla morte di Augusto l\'impero era in pace; con Tiberio il senato perde potere.'),
        mat(12, 1, 'libro', 'Libro, capitolo 9: la dinastia giulio-claudia', '2026-10-23', 'file', 'storia-capitolo-9.pdf', 'lectio',
          'Capitolo 9. L\'impero dei Giulio-Claudi.\nCon Augusto nasce il principato: le istituzioni della Repubblica restano, ma il potere vero è del princeps. Augusto riorganizza l\'esercito e le province.\nDopo Augusto regnano Tiberio, Caligola, Claudio e Nerone. Con la morte di Nerone, nel 68, finisce la dinastia e l\'impero entra in un anno di guerra civile.'),
        mat(11, 1, 'appunti', 'Augusto e il principato', '2026-10-22', 'file', 'augusto.docx', 'lectio',
          'Nel 27 avanti Cristo Ottaviano riceve dal senato il nome di Augusto.\nNon si fa chiamare re: si presenta come princeps, il primo cittadino.\nTiene in piedi le istituzioni della Repubblica, ma comanda l\'esercito e sceglie i governatori. Il prof Rossi chiede sempre la differenza tra principato e monarchia.'),
        mat(10, 1, 'appunti', 'La crisi della Repubblica', '2026-10-08', 'foto', 'IMG_20261008_1530.jpg', 'lectio',
          'I Gracchi vogliono dare terre ai poveri e vengono uccisi.\nMario apre l\'esercito ai nullatenenti; Silla marcia su Roma.\nCesare, Pompeo e Crasso fanno il primo triumvirato. Cesare viene ucciso nel 44 avanti Cristo.'),
        mat(8, 1, 'interrogazione', 'Interrogazione su Augusto', '2026-10-20', 'scritto', null, 'utente',
          'COSA MI HA CHIESTO:\nChe differenza c\'è tra principato e monarchia? Perché Augusto non si fa chiamare re?\nCOSA HO RISPOSTO:\nHo confuso il senato con i comizi.\nCOSA HA DETTO IL PROF:\nVuole le date precise: il 27 avanti Cristo.'),
        mat(7, 1, 'verifica', 'Verifica sulla Repubblica', '2026-10-12', 'file', 'verifica-repubblica.txt', 'lectio',
          'MATERIA: Storia | PROF: Rossi | DATA: 12/10 | TIPO: scritta | VOTO: 7\n## Domanda 1 (punti: 2)\nTESTO: Perché cadde la Repubblica?\nMIA RISPOSTA: Per le guerre civili.\nCORREZIONI DEL PROF: Manca il perché: i generali avevano eserciti personali.\nPUNTI PRESI: 1'),
        mat(6, 1, 'verifica', 'Verifica sui Gracchi e Mario', '2026-09-28', 'file', 'verifica-gracchi.txt', 'lectio',
          'MATERIA: Storia | PROF: Rossi | DATA: 28/09 | TIPO: scritta | VOTO: 6,5\n## Domanda 1 (punti: 2)\nTESTO: Che cosa volevano i Gracchi?\nMIA RISPOSTA: Dare le terre ai poveri.\nCORREZIONI DEL PROF: Giusto, ma quali terre? L\'agro pubblico.\nPUNTI PRESI: 1,5'),
      ],
      2: [
        mat(20, 2, 'verifica', 'Verifica sulle fonti', '2026-10-05', 'file', 'fonti.pdf', 'lectio', 'MATERIA: Diritto | PROF: Bianchi | DATA: 05/10 | TIPO: scritta\n## Domanda 1\nTESTO: Che cos\'è una fonte del diritto?'),
      ],
    };
  }

  // --- Suggeriti (contratto §16.2), in piccolo: parole dell'argomento nel titolo (2 punti) o due volte nel testo (1)

  const VUOTE = ['della', 'delle', 'dello', 'degli', 'come', 'sulla', 'sulle', 'nella', 'nelle', 'dalla', 'dalle', 'tutta', 'tutto', 'tutti', 'anche', 'sono', 'questo', 'questa', 'quale', 'quali', 'cosa', 'dopo', 'prima', 'verso', 'senza', 'sopra', 'sotto', 'contro', 'tra', 'fra'];
  const senzaAccenti = (t) => String(t || '').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '');
  const radice = (w) => (w.length > 4 ? w.replace(/[aeiou]+$/, '') : w);
  const parole = (t) => senzaAccenti(t).split(/[^a-z]+/).filter((w) => w.length >= 4 && !VUOTE.includes(w));

  function suggerisci(lista, argomento, cartelle) {
    const chiave = Array.from(new Set(parole(argomento)));
    const punti = {};
    const sugg = [];
    if (!chiave.length) return { argomento: argomento || '', parole: [], suggeriti: [], punti };
    for (const x of lista.filter((y) => y.stato === 'pronto')) {
      // Contratto §27.2: il nome della cartella conta come il titolo di ogni suo file.
      const cartella = (cartelle || []).find((c) => c.id === x.cartella_id);
      const titolo = parole(x.titolo + ' ' + (cartella ? cartella.nome : '')).map(radice);
      const testo = parole(x.testo).map(radice);
      let p = 0;
      for (const w of chiave.map(radice)) {
        if (titolo.includes(w)) p += 2;
        else if (testo.filter((y) => y === w).length >= 2) p += 1;
      }
      if (p) punti[String(x.id)] = p;
      if (p >= (chiave.length === 1 ? 1 : 2)) sugg.push(x.id);
    }
    return { argomento, parole: chiave, suggeriti: sugg, punti };
  }

  const senzaTesto = (x) => { const c = copia(x); delete c.testo; return c; };

  function eventi() {
    const racconta = (scelte, altre, voto, materiali) => ({
      esito: { domande_uscite: [], altre_domande: altre.map((d) => d.testo).join('\n'), voto, tipi: scelte.filter((v) => /^tipo:/.test(v.chiave)).map((v) => v.testo), materiali: materiali.map((x) => x.id), previste_uscite: 0, totale_vere: scelte.filter((v) => /^proposta:/.test(v.chiave)).length + altre.length, percentuale: 0 },
      _racconto: { scelte, altre, voto, materiali },
    });
    return [
      Object.assign({ id: 1, materia_id: 1, tipo: 'scritta', argomento: 'I Gracchi, Mario e Silla', data: '2026-09-28', lezione_id: null }, racconta(
        [{ chiave: 'proposta:1', testo: 'Le cause' }, { chiave: 'proposta:4', testo: 'Le conseguenze' }, { chiave: 'tipo:scelta_multipla', testo: 'Crocette' }],
        [{ testo: 'In che anno muore Tiberio Gracco?', tipo: 'scelta_multipla' }, { testo: 'Mario era un uomo nuovo.', tipo: 'vero_falso' }, { testo: 'Perché Silla marciò su Roma?', tipo: null }],
        '7+', [{ id: 6, titolo: 'Verifica sui Gracchi e Mario', origine: 'file' }])),
      Object.assign({ id: 2, materia_id: 1, tipo: 'orale', argomento: 'Cesare e la fine della Repubblica', data: '2026-10-15', lezione_id: null }, racconta(
        [{ chiave: 'proposta:2', testo: 'I protagonisti' }], [{ testo: 'Chi erano i triumviri?', tipo: null }], '8', [])),
      { id: 4, materia_id: 4, tipo: 'scritta', argomento: 'Present perfect e past simple', data: '2026-10-26', esito: null, lezione_id: 9 },
      { id: 3, materia_id: 1, tipo: 'scritta', argomento: 'Impero romano da Augusto a Nerone', data: '2026-10-29', esito: null, lezione_id: 12 },
      { id: 5, materia_id: 3, tipo: 'orale', argomento: 'Freud e la psicoanalisi', data: '2026-11-02', esito: null, lezione_id: null },
      { id: 6, materia_id: 5, tipo: 'scritta', argomento: 'Equazioni di secondo grado', data: '2026-11-04', esito: null, lezione_id: null },
      { id: 7, materia_id: 2, tipo: 'scritta', argomento: 'Le fonti del diritto', data: '2026-11-09', esito: null, lezione_id: 10 },
    ];
  }

  function capitoliEDomande(durata, titoli, domande, risposte) {
    const n = titoli.length;
    const passo = durata / n;
    const capitoli = titoli.map((t, i) => ({ n: i + 1, titolo: t, inizio_s: Math.round(i * passo * 10) / 10, fine_s: Math.round((i + 1) * passo * 10) / 10 }));
    const dom = [];
    let id = 100;
    capitoli.forEach((c, i) => {
      if (i < n - 1) {
        const fine = c.fine_s;
        dom.push({ id: id++, tipo: 'blocco', testo: domande[i], risposta: risposte[i], inizio_s: fine - 20.6, fine_domanda_s: fine - 14.1, inizio_risposta_s: fine - 11.6, fine_s: fine });
      }
    });
    return { capitoli, domande: dom };
  }

  function lezioni() {
    const l12 = {
      id: 12, materia_id: 1, evento_id: 3, argomento: 'L\'Impero romano da Augusto a Nerone', durata_min: 20, durata_s: 1187, voce: 'mistral:voice_482', domande_saltabili: false,
      stato: 'pronta', avanzamento: { fase: null, fatto: 7, totale: 7, frase: null }, costo_eur: 0.24, creata_il: '2026-10-27T18:02:00+01:00', pronta_il: '2026-10-27T18:09:00+01:00',
      errore: null, nota: null, ascolto: { posizione_s: 0, finita: false, aggiornato_il: '2026-10-27T18:09:00+01:00' }, audio: { byte: 9496000, sha256: 'a'.repeat(64) },
      capitoli: [
        { n: 1, titolo: 'Augusto e il principato', inizio_s: 0, fine_s: 301 },
        { n: 2, titolo: 'Tiberio e i processi', inizio_s: 301, fine_s: 589 },
        { n: 3, titolo: 'Caligola e Claudio', inizio_s: 589, fine_s: 901 },
        { n: 4, titolo: 'Interrogazione', inizio_s: 901, fine_s: 1187 },
      ],
      domande: [
        { id: 31, tipo: 'blocco', n: 1, di: 6, testo: 'Perché Augusto non si fece mai chiamare re?', risposta: 'Perché a Roma la parola re ricordava la tirannia: Augusto preferì presentarsi come il primo cittadino, il princeps.', inizio_s: 280.4, fine_domanda_s: 286.9, inizio_risposta_s: 289.4, fine_s: 301.0 },
        { id: 32, tipo: 'blocco', n: 2, di: 6, testo: 'Perché Tiberio passò gli ultimi anni a Capri, lontano da Roma?', risposta: 'Perché non si fidava del senato e temeva le congiure: lasciò Roma a Seiano, il capo dei pretoriani, che però tramò contro di lui.', inizio_s: 566.0, fine_domanda_s: 572.8, inizio_risposta_s: 575.3, fine_s: 589.0 },
        { id: 33, tipo: 'blocco', n: 3, di: 6, testo: 'Che cosa fece Claudio per la Britannia?', risposta: 'La conquistò in parte nel 43 dopo Cristo e ne fece una provincia romana.', inizio_s: 878.0, fine_domanda_s: 884.0, inizio_risposta_s: 886.5, fine_s: 901.0 },
        { id: 34, tipo: 'interrogazione', n: 4, di: 6, testo: 'Che differenza c\'è tra principato e monarchia?', risposta: 'Nel principato le istituzioni della Repubblica restano in piedi, ma il potere vero è nelle mani del princeps.', inizio_s: 925.0, fine_domanda_s: 931.0, inizio_risposta_s: 933.5, fine_s: 985.0 },
        { id: 35, tipo: 'interrogazione', n: 5, di: 6, testo: 'Chi era Seiano e perché cadde?', risposta: 'Era il prefetto del pretorio di Tiberio. Cadde nel 31 dopo Cristo, quando Tiberio scoprì che voleva prendere il potere.', inizio_s: 995.0, fine_domanda_s: 1001.0, inizio_risposta_s: 1003.5, fine_s: 1060.0 },
        { id: 36, tipo: 'interrogazione', n: 6, di: 6, testo: 'Quali errori di Caligola gli costarono la vita?', risposta: 'Governò da padrone assoluto, umiliò il senato e svuotò le casse: i pretoriani lo uccisero nel 41.', inizio_s: 1070.0, fine_domanda_s: 1076.0, inizio_risposta_s: 1078.5, fine_s: 1140.0 },
      ],
      testo: [
        { capitolo: 1, paragrafi: ['Oggi vediamo come Roma passa dalla Repubblica all\'Impero, e perché il prof Rossi lo chiede quasi sempre: è una storia di cause e conseguenze.', 'Nel 27 avanti Cristo Ottaviano riceve dal senato il nome di Augusto. Non si fa chiamare re: si presenta come il primo cittadino.', 'Occhio: questo lo chiede quasi sempre. Il principato tiene in piedi le istituzioni della Repubblica, ma il potere vero è suo.'] },
        { capitolo: 2, paragrafi: ['Immagina un imperatore che non si fida di nessuno. È Tiberio, il figlio adottivo di Augusto.', 'Tiberio governa con attenzione ai conti, ma i processi per lesa maestà riempiono Roma di paura.', 'Dal 26 dopo Cristo vive a Capri e lascia Roma a Seiano, il capo dei pretoriani.'] },
        { capitolo: 3, paragrafi: ['Caligola parte bene e finisce malissimo: governa da padrone assoluto e umilia il senato.', 'Claudio, suo zio, sembra debole ma organizza bene lo Stato e conquista la Britannia nel 43.'] },
        { capitolo: 4, paragrafi: ['Adesso ti interrogo come farebbe il prof Rossi. Rispondi a voce, poi senti la risposta.', 'Tre errori da non fare con il prof Rossi: date vaghe, fatti senza il perché, imperatori confusi tra loro.'] },
      ],
    };
    const g10 = capitoliEDomande(1150, ['Che cos\'è una fonte', 'La gerarchia', 'La Costituzione', 'Interrogazione'],
      ['Che cos\'è una fonte del diritto?', 'Quale fonte sta più in alto?', 'Quando è entrata in vigore la Costituzione?'],
      ['È un atto o un fatto che crea norme giuridiche.', 'La Costituzione, poi le leggi, poi i regolamenti.', 'Il primo gennaio 1948.']);
    const g9 = capitoliEDomande(905, ['Il present perfect', 'Il past simple', 'Interrogazione'],
      ['Quando si usa il present perfect?', 'Che cosa cambia con yesterday?'],
      ['Per azioni passate legate al presente.', 'Con un tempo finito si usa il past simple.']);
    const g8 = capitoliEDomande(1790, ['I Gracchi', 'Mario e Silla', 'Pompeo e Cesare', 'La fine della Repubblica', 'Interrogazione'],
      ['Che cosa volevano i Gracchi?', 'Che cosa cambiò Mario nell\'esercito?', 'Che cos\'era il primo triumvirato?', 'Perché Cesare fu ucciso?'],
      ['Dare terre ai poveri.', 'Aprì l\'esercito ai nullatenenti.', 'Un accordo privato tra Cesare, Pompeo e Crasso.', 'Perché i senatori temevano che diventasse re.']);
    const testoDi = (caps) => caps.map((c) => ({ capitolo: c.n, paragrafi: ['Testo d\'esempio del capitolo "' + c.titolo + '".'] }));
    return [
      l12,
      Object.assign({
        id: 10, materia_id: 2, evento_id: 7, argomento: 'Le fonti del diritto', durata_min: 20, durata_s: 1150, voce: 'nas:giovanni', stato: 'pronta', domande_saltabili: true,
        avanzamento: { fase: null, fatto: 0, totale: 0, frase: null }, costo_eur: 0.02, creata_il: '2026-10-25T17:00:00+02:00', pronta_il: '2026-10-25T17:06:00+02:00', errore: null, nota: 'Gli appunti bastavano per circa 12 minuti: ho aggiunto esempi e domande.',
        ascolto: { posizione_s: 667, finita: false, aggiornato_il: '2026-10-26T08:10:00+01:00' }, audio: { byte: 9200000, sha256: 'b'.repeat(64) },
      }, g10, { testo: testoDi(g10.capitoli) }),
      Object.assign({
        id: 9, materia_id: 4, evento_id: 4, argomento: 'Present perfect e past simple', durata_min: 15, durata_s: 905, voce: 'mistral:voice_482', stato: 'pronta',
        avanzamento: { fase: null, fatto: 0, totale: 0, frase: null }, costo_eur: 0.20, creata_il: '2026-10-24T17:00:00+02:00', pronta_il: '2026-10-24T17:05:00+02:00', errore: null, nota: null,
        ascolto: { posizione_s: 905, finita: true, aggiornato_il: '2026-10-26T20:00:00+01:00' }, audio: { byte: 7200000, sha256: 'c'.repeat(64) },
      }, g9, { testo: testoDi(g9.capitoli) }),
      Object.assign({
        id: 8, materia_id: 1, evento_id: null, argomento: 'La crisi della Repubblica', durata_min: 30, durata_s: 1790, voce: 'mistral:voice_482', stato: 'pronta',
        avanzamento: { fase: null, fatto: 0, totale: 0, frase: null }, costo_eur: 0.36, creata_il: '2026-10-10T17:00:00+02:00', pronta_il: '2026-10-10T17:09:00+02:00', errore: null, nota: null,
        ascolto: { posizione_s: 1790, finita: true, aggiornato_il: '2026-10-11T20:00:00+02:00' }, audio: { byte: 14300000, sha256: 'd'.repeat(64) },
      }, g8, { testo: testoDi(g8.capitoli) }),
    ];
  }

  const VOCI = [
    { id: 'mistral:voice_482', nome: 'Lorenzo', tipo: 'espressiva', fornitore: 'mistral', euro_al_minuto: 0.0126, disponibile: true },
    // §16.5: le voci gratis del NAS, più lente (minuti di lavoro per minuto di lezione).
    { id: 'nas:giovanni', nome: 'Giovanni', tipo: 'gratis', fornitore: 'nas', euro_al_minuto: 0, disponibile: true, minuti_per_minuto: 0.6 },
    { id: 'nas:giovanni_grande', nome: 'Giovanni grande', tipo: 'gratis', fornitore: 'nas', euro_al_minuto: 0, disponibile: true, minuti_per_minuto: 1.3 },
    { id: 'nas:supertonic', nome: 'Supertonic', tipo: 'gratis', fornitore: 'nas', euro_al_minuto: 0, disponibile: true, minuti_per_minuto: 1.1 },
  ];

  // --- Schemi, riassunti, ripasso lampo e verifiche simulate (contratto §18-21, §26) -----------------------------

  const FONTI = {
    B1: { materiale_id: 12, titolo: 'Libro, capitolo 9: la dinastia giulio-claudia', tipo: 'libro', pagina: 142, etichetta: 'Libro, pag. 142' },
    B2: { materiale_id: 12, titolo: 'Libro, capitolo 9: la dinastia giulio-claudia', tipo: 'libro', pagina: 145, etichetta: 'Libro, pag. 145' },
    V1: { materiale_id: 7, titolo: 'Verifica sulla Repubblica', tipo: 'verifica', pagina: null, etichetta: 'Verifica del 12/10' },
    I1: { materiale_id: 8, titolo: 'Interrogazione su Augusto', tipo: 'interrogazione', pagina: null, etichetta: 'Interrogazione del 20/10' },
    A1: { materiale_id: 11, titolo: 'Augusto e il principato', tipo: 'appunti', pagina: null, etichetta: 'Appunti del 22/10' },
    A2: { materiale_id: 13, titolo: 'Tiberio, Seiano e i processi', tipo: 'appunti', pagina: null, etichetta: 'Appunti del 24/10' },
    A3: { materiale_id: 14, titolo: 'Caligola e Claudio', tipo: 'appunti', pagina: null, etichetta: 'Appunti del 25/10' },
    A4: { materiale_id: 15, titolo: 'Nerone e l\'incendio di Roma', tipo: 'appunti', pagina: null, etichetta: 'Appunti del 26/10' },
  };

  /** Le foto d'esempio: disegni semplici, così le schermate si provano senza il server. */
  function immagine(n, versione) {
    const v = Number(versione) || 0;
    const fondi = [['#E9DCC0', '#B9883E'], ['#CFE0E8', '#4E7C92'], ['#DCD5EA', '#6A58A0']];
    const [chiaro, scuro] = fondi[(Number(n) + v - 1) % fondi.length];
    const disegno = (Number(n) + v) % 2
      ? '<circle cx="400" cy="225" r="150" fill="' + scuro + '"/><circle cx="400" cy="225" r="122" fill="' + chiaro + '"/><path d="M340 300c0-42 16-60 34-70-14-12-22-30-20-50 4-34 34-54 66-48 28 6 48 32 44 62-2 16-10 28-20 36 22 12 36 34 38 70z" fill="' + scuro + '"/>'
      : '<path d="M0 330 140 210l90 70 130-130 150 120 90-60 200 130v110H0z" fill="' + scuro + '"/><circle cx="640" cy="110" r="46" fill="' + scuro + '" opacity=".55"/>';
    const svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 450"><rect width="800" height="450" fill="' + chiaro + '"/>' + disegno + '</svg>';
    return 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg);
  }

  function contenutoStoria() {
    return {
      forma: 'capitoli',
      sezioni: [
        {
          n: 1, titolo: 'Augusto e la nascita del principato', campi: [],
          blocchi: [
            { tipo: 'paragrafo', titolo: null, testo: 'Nel 27 avanti Cristo Ottaviano riceve dal senato il nome di **Augusto**. Non si fa chiamare re: a Roma quella parola ricorda la tirannia. Si presenta come **princeps**, il primo cittadino.', fonti: ['B1'] },
            { tipo: 'paragrafo', titolo: null, testo: 'Le istituzioni della Repubblica restano in piedi, ma il potere vero è suo: comanda l\'esercito e sceglie i governatori delle province.', fonti: ['B1'] },
            { tipo: 'immagine', n: 1, didascalia: 'Moneta con il ritratto di Augusto', credito: 'Disegno d\'esempio' },
            { tipo: 'definizione', termine: 'principato', testo: 'Forma di governo in cui le istituzioni della Repubblica restano, ma il potere è nelle mani di un solo uomo.', fonti: ['A1'] },
            { tipo: 'prof', testo: 'Chiesto nell\'interrogazione del 20/10: la differenza tra principato e monarchia. Vuole la data precisa, il 27 avanti Cristo.', fonti: ['I1'] },
          ],
        },
        {
          n: 2, titolo: 'Tiberio e i processi', campi: [],
          blocchi: [
            { tipo: 'punti', titolo: 'Il governo di Tiberio', voci: ['È il **figlio adottivo** di Augusto.', 'Tiene sotto controllo i **conti** dell\'impero.', 'I processi per **lesa maestà** riempiono Roma di paura.'], fonti: ['A2'] },
            { tipo: 'passaggi', titolo: null, voci: ['Tiberio non si fida del senato', 'Nel 26 si ritira a Capri', 'Roma resta in mano a Seiano', 'Nel 31 scopre la congiura e Seiano viene ucciso'], fonti: ['A2', 'B2'] },
            {"tipo": "disegno", "n": 1, "fonti": ["A2"], "titolo": "Come Tiberio perde Roma", "didascalia": "Due cose spingono Tiberio lontano da Roma. Quando lui non c'è, il potere passa a Seiano.", "disegno": {"forma": "flusso", "nodi": [{"id": "a", "testo": "Non si fida del senato"}, {"id": "b", "testo": "Teme le congiure"}, {"id": "c", "testo": "Si ritira a Capri"}, {"id": "d", "testo": "Roma resta in mano a Seiano"}], "frecce": [{"da": "a", "a": "c", "testo": null}, {"da": "b", "a": "c", "testo": null}, {"da": "c", "a": "d", "testo": "dal 26"}]}, "tavole": {"larga": {"w": 640, "h": 235.8, "segni": [["r", 59, 0, 250, 39.9, 12, "scheda"], ["t", 184, 24.9, "Non si fida del senato", "m", 14, 600, "scheda-t"], ["r", 331, 0, 250, 39.9, 12, "scheda"], ["t", 456, 24.9, "Teme le congiure", "m", 14, 600, "scheda-t"], ["r", 195, 97.9, 250, 39.9, 12, "scheda"], ["t", 320, 122.8, "Si ritira a Capri", "m", 14, 600, "scheda-t"], ["r", 195, 195.8, 250, 39.9, 12, "scheda"], ["t", 320, 220.7, "Roma resta in mano a Seiano", "m", 14, 600, "scheda-t"], ["p", [184, 39.9, 185.1, 44.8, 188.2, 49.1, 193.1, 52.9, 199.5, 56.1, 207.2, 59.1, 215.9, 61.7, 225.3, 64, 235.3, 66.3, 245.5, 68.4, 255.7, 70.6, 265.7, 72.8, 275.1, 75.2, 283.8, 77.8, 291.5, 80.7, 297.9, 84, 302.8, 87.7, 303.7, 89.7], "freccia"], ["g", [307, 96.9, 299.7, 91.5, 307.7, 87.8], "freccia-punta"], ["p", [456, 39.9, 454.9, 44.8, 451.8, 49.1, 446.9, 52.9, 440.5, 56.1, 432.8, 59.1, 424.1, 61.7, 414.7, 64, 404.7, 66.3, 394.5, 68.4, 384.3, 70.6, 374.3, 72.8, 364.9, 75.2, 356.2, 77.8, 348.5, 80.7, 342.1, 84, 337.2, 87.7, 336.3, 89.7], "freccia"], ["g", [333, 96.9, 332.3, 87.8, 340.3, 91.5], "freccia-punta"], ["p", [320, 137.8, 320, 186.8], "freccia"], ["g", [320, 194.8, 315.6, 186.8, 324.4, 186.8], "freccia-punta"], ["r", 297.7, 157.3, 44.6, 18, 4, "lastra"], ["t", 320, 170.7, "dal 26", "m", 12.5, 600, "tenue"]]}, "stretta": {"w": 340, "h": 231.9, "segni": [["r", 0, 0, 164, 38.6, 12, "scheda"], ["t", 82, 23.9, "Non si fida del senato", "m", 13, 600, "scheda-t"], ["r", 176, 0, 164, 38.6, 12, "scheda"], ["t", 258, 23.9, "Teme le congiure", "m", 13, 600, "scheda-t"], ["r", 45, 96.6, 250, 38.6, 12, "scheda"], ["t", 170, 120.5, "Si ritira a Capri", "m", 13, 600, "scheda-t"], ["r", 45, 193.3, 250, 38.6, 12, "scheda"], ["t", 170, 217.2, "Roma resta in mano a Seiano", "m", 13, 600, "scheda-t"], ["p", [82, 38.6, 82.7, 43.5, 84.6, 47.8, 87.6, 51.6, 91.5, 54.9, 96.1, 57.8, 101.4, 60.4, 107.2, 62.8, 113.3, 65, 119.5, 67.1, 125.7, 69.3, 131.8, 71.5, 137.6, 73.9, 142.9, 76.5, 147.5, 79.4, 151.4, 82.7, 154.4, 86.5, 154.8, 87.9], "freccia"], ["g", [157, 95.6, 150.6, 89.1, 159.1, 86.7], "freccia-punta"], ["p", [258, 38.6, 257.3, 43.5, 255.4, 47.8, 252.4, 51.6, 248.5, 54.9, 243.9, 57.8, 238.6, 60.4, 232.8, 62.8, 226.7, 65, 220.5, 67.1, 214.3, 69.3, 208.2, 71.5, 202.4, 73.9, 197.1, 76.5, 192.5, 79.4, 188.6, 82.7, 185.6, 86.5, 185.2, 87.9], "freccia"], ["g", [183, 95.6, 180.9, 86.7, 189.4, 89.1], "freccia-punta"], ["p", [170, 135.3, 170, 184.3], "freccia"], ["g", [170, 192.3, 165.6, 184.3, 174.4, 184.3], "freccia-punta"], ["r", 147.7, 154.8, 44.6, 18, 4, "lastra"], ["t", 170, 168.2, "dal 26", "m", 12.5, 600, "tenue"]]}}, "parole": "Non si fida del senato → Si ritira a Capri. Teme le congiure → Si ritira a Capri. Si ritira a Capri → Roma resta in mano a Seiano (dal 26). Due cose spingono Tiberio lontano da Roma. Quando lui non c'è, il potere passa a Seiano."},
            { tipo: 'grafico', titolo: 'Un tipo di blocco che le app non conoscono ancora' },
          ],
        },
        {
          n: 3, titolo: 'Caligola e Claudio', campi: [],
          blocchi: [
            { tipo: 'tabella', titolo: 'I due imperatori a confronto', intestazione: ['Imperatore', 'Anni', 'Cosa fa', 'Come finisce'], righe: [['Caligola', '37-41', 'Governa da padrone assoluto e umilia il senato', 'Ucciso dai pretoriani'], ['Claudio', '41-54', 'Crea uffici con i liberti e conquista la Britannia', 'Muore nel 54']], fonti: ['A3'] },
            { tipo: 'paragrafo', titolo: 'Perché Claudio sorprende', testo: 'Tutti lo credono debole. Invece organizza bene lo Stato e nel 43 conquista la **Britannia**.', fonti: ['A3', 'B2', 'V1'] },
          ],
        },
        {
          n: 4, titolo: 'Nerone', campi: [],
          blocchi: [
            { tipo: 'paragrafo', titolo: null, testo: 'Nerone diventa imperatore a sedici anni, nel 54. All\'inizio governa bene, guidato da **Seneca**.', fonti: ['A4'] },
            { tipo: 'paragrafo', titolo: null, testo: 'Nel 64 un incendio distrugge gran parte di Roma: Nerone accusa i cristiani e poi costruisce la Domus Aurea.', fonti: ['A4'] },
            { tipo: 'immagine', n: 2, didascalia: 'Roma vista dai colli', credito: 'Disegno d\'esempio' },
            {"tipo": "disegno", "n": 2, "fonti": ["A4"], "titolo": "Il potere di Nerone nel tempo", "didascalia": "All'inizio il consenso cresce, poi cala sempre più in fretta. Nel 64 c'è l'incendio di Roma.", "disegno": {"forma": "curve", "asse_x": {"sigla": null, "nome": "anni di governo"}, "asse_y": {"sigla": null, "nome": "consenso"}, "curve": [{"nome": "Consenso", "andamento": "sale e poi scende"}], "segni": [{"curva": "Consenso", "x": 7.0, "sigla_x": "64", "sigla_y": null, "nome": "Incendio di Roma"}], "incroci": [], "gradini": false}, "tavole": {"larga": {"w": 640, "h": 362, "segni": [["l", 381.4, 113.4, 381.4, 310, "guida"], ["p", [28, 310, 545.9, 310], "asse"], ["g", [554.9, 310, 545.9, 314.9, 545.9, 305.1], "asse-punta"], ["p", [28, 310, 28, 39], "asse"], ["g", [28, 30, 33, 39, 23.1, 39], "asse-punta"], ["p", [28, 310, 33, 300.7, 38.1, 291.6, 43.1, 282.8, 48.2, 274, 53.2, 265.5, 58.3, 257.2, 63.3, 249, 68.4, 241.1, 73.4, 233.3, 78.5, 225.7, 83.5, 218.3, 88.6, 211.1, 93.6, 204.1, 98.7, 197.3, 103.7, 190.6, 108.8, 184.2, 113.8, 177.9, 118.9, 171.8, 123.9, 165.9, 129, 160.2, 134, 154.7, 139.1, 149.3, 144.1, 144.2, 149.2, 139.2, 154.2, 134.4, 159.3, 129.9, 164.3, 125.5, 169.4, 121.2, 174.4, 117.2, 179.5, 113.4, 184.5, 109.7, 189.6, 106.3, 194.6, 103, 199.7, 99.9, 204.7, 97, 209.8, 94.3, 214.8, 91.7, 219.9, 89.4, 224.9, 87.2, 229.9, 85.3, 235, 83.5, 240, 81.9, 245.1, 80.5, 250.1, 79.3, 255.2, 78.3, 260.2, 77.4, 265.3, 76.8, 270.3, 76.3, 275.4, 76, 280.4, 75.9, 285.5, 76, 290.5, 76.3, 295.6, 76.8, 300.6, 77.4, 305.7, 78.3, 310.7, 79.3, 315.8, 80.5, 320.8, 81.9, 325.9, 83.5, 330.9, 85.3, 336, 87.2, 341, 89.4, 346.1, 91.7, 351.1, 94.3, 356.2, 97, 361.2, 99.9, 366.3, 103, 371.3, 106.3, 376.4, 109.7, 381.4, 113.4, 386.5, 117.2, 391.5, 121.2, 396.6, 125.5, 401.6, 129.9, 406.7, 134.4, 411.7, 139.2, 416.8, 144.2, 421.8, 149.3, 426.9, 154.7, 431.9, 160.2, 436.9, 165.9, 442, 171.8, 447, 177.9, 452.1, 184.2, 457.1, 190.6, 462.2, 197.3, 467.2, 204.1, 472.3, 211.1, 477.3, 218.3, 482.4, 225.7, 487.4, 233.3, 492.5, 241.1, 497.5, 249, 502.6, 257.2, 507.6, 265.5, 512.7, 274, 517.7, 282.8, 522.8, 291.6, 527.8, 300.7, 532.9, 310], "linea-0"], ["c", 381.4, 113.4, 5, "punto"], ["t", 381.4, 329, "64", "m", 15, 700, "sigla"], ["t", 393.4, 110, "Incendio di Roma", "i", 14, 700, "testo"], ["t", 507.6, 253.5, "Consenso", "i", 14, 700, "nome-0"], ["t", 20, 327, "0", "f", 12.5, 600, "tenue"], ["t", 0, 14, "consenso", "i", 14, 600, "tenue"], ["t", 459.7, 354, "anni di governo", "i", 14, 600, "tenue"]]}, "stretta": {"w": 340, "h": 336, "segni": [["l", 217, 100.3, 217, 260, "guida"], ["p", [28, 260, 311, 260], "asse"], ["g", [320, 260, 311, 264.9, 311, 255.1], "asse-punta"], ["p", [28, 260, 28, 39], "asse"], ["g", [28, 30, 33, 39, 23.1, 39], "asse-punta"], ["p", [28, 260, 30.7, 252.5, 33.4, 245.1, 36.1, 237.9, 38.8, 230.8, 41.5, 223.9, 44.2, 217.1, 46.9, 210.5, 49.6, 204, 52.3, 197.7, 55, 191.6, 57.7, 185.6, 60.4, 179.7, 63.1, 174, 65.8, 168.5, 68.5, 163.1, 71.2, 157.8, 73.9, 152.7, 76.6, 147.8, 79.3, 143, 82, 138.3, 84.7, 133.9, 87.4, 129.5, 90.1, 125.3, 92.8, 121.3, 95.5, 117.4, 98.2, 113.7, 100.9, 110.1, 103.6, 106.7, 106.3, 103.5, 109, 100.3, 111.7, 97.4, 114.4, 94.6, 117.1, 91.9, 119.8, 89.4, 122.5, 87, 125.2, 84.8, 127.9, 82.8, 130.6, 80.9, 133.3, 79.1, 136, 77.5, 138.7, 76.1, 141.4, 74.8, 144.1, 73.6, 146.8, 72.7, 149.5, 71.8, 152.2, 71.1, 154.9, 70.6, 157.6, 70.2, 160.3, 70, 163, 69.9, 165.7, 70, 168.4, 70.2, 171.1, 70.6, 173.8, 71.1, 176.5, 71.8, 179.2, 72.7, 181.9, 73.6, 184.6, 74.8, 187.3, 76.1, 190, 77.5, 192.7, 79.1, 195.4, 80.9, 198.1, 82.8, 200.8, 84.8, 203.5, 87, 206.2, 89.4, 208.9, 91.9, 211.6, 94.6, 214.3, 97.4, 217, 100.3, 219.7, 103.5, 222.4, 106.7, 225.1, 110.1, 227.8, 113.7, 230.5, 117.4, 233.2, 121.3, 235.9, 125.3, 238.6, 129.5, 241.3, 133.9, 244, 138.3, 246.7, 143, 249.4, 147.8, 252.1, 152.7, 254.8, 157.8, 257.5, 163.1, 260.2, 168.5, 262.9, 174, 265.6, 179.7, 268.3, 185.6, 271, 191.6, 273.7, 197.7, 276.4, 204, 279.1, 210.5, 281.8, 217.1, 284.5, 223.9, 287.2, 230.8, 289.9, 237.9, 292.6, 245.1, 295.3, 252.5, 298, 260], "linea-0"], ["c", 217, 100.3, 5, "punto"], ["t", 217, 279, "64", "m", 15, 700, "sigla"], ["t", 284.5, 245.9, "Consenso", "f", 14, 700, "nome-0"], ["t", 20, 277, "0", "f", 12.5, 600, "tenue"], ["t", 0, 14, "consenso", "i", 13, 600, "tenue"], ["t", 247.9, 304, "anni di governo", "i", 13, 600, "tenue"], ["c", 36, 324, 5, "punto"], ["t", 53, 328, "Incendio di Roma", "i", 13, 600, "testo"]]}}, "parole": "Grafico con due assi: in orizzontale anni di governo, in verticale consenso. La curva «Consenso»: sale e poi scende. Punto segnato: Incendio di Roma, 64. All'inizio il consenso cresce, poi cala sempre più in fretta. Nel 64 c'è l'incendio di Roma."},
          ],
        },
        {
          n: 5, titolo: 'La fine della dinastia', campi: [],
          blocchi: [
            { tipo: 'paragrafo', titolo: null, testo: 'Nel 68 il senato dichiara Nerone **nemico pubblico** e lui si uccide. Finisce la dinastia giulio-claudia e l\'impero entra in un anno di guerra civile.', fonti: ['B1'] },
            { tipo: 'prof', testo: 'Il prof toglie punti se confondi gli imperatori tra loro.', fonti: ['V1'] },
          ],
        },
      ],
      fonti: copia(FONTI),
      copertura: { concetti: 42, coperti: 41, mancanti: ['Le riforme dell\'esercito fatte da Augusto'] },
      avvisi: ['Per la parte 3 non ho trovato una foto giusta.'],
    };
  }

  function contenutoOpere() {
    return {
      forma: 'schede',
      sezioni: [
        {
          n: 1, titolo: 'L\'Augusto di Prima Porta',
          campi: [{ nome: 'Autore', valore: 'Non si conosce' }, { nome: 'Datazione', valore: 'Primi anni del principato' }, { nome: 'Luogo', valore: 'Musei Vaticani, Roma' }],
          blocchi: [
            { tipo: 'immagine', n: 1, didascalia: 'La statua vista di fronte', credito: 'Disegno d\'esempio' },
            { tipo: 'paragrafo', titolo: 'Descrizione', testo: 'Augusto è in piedi, con il braccio alzato, come quando un generale parla ai soldati.', fonti: ['B1'] },
            { tipo: 'paragrafo', titolo: 'Analisi', testo: 'Il corpo è perfetto come quello di un eroe: serve a far vedere il **potere** dell\'imperatore.', fonti: ['B1'] },
          ],
        },
      ],
      fonti: copia(FONTI),
      copertura: { concetti: 6, coperti: 6, mancanti: [] },
      avvisi: [],
    };
  }

  function schemi() {
    const base = { materia_id: 1, evento_id: null, indicazioni: '', materiali: [12, 11, 13, 14, 15], stima_eur: 0.08, creato_il: '2026-10-26T17:00:00+01:00', pronto_il: '2026-10-26T17:05:00+01:00', errore: null, nota: null, fase: null, fatto: 0, totale: 0, frase: null, carte: 0, contenuto: null };
    return [
      Object.assign({}, base, { id: 6, argomento: 'La crisi della Repubblica', titolo: 'La crisi della Repubblica', forma: 'auto', livello: 'completo', stato: 'errore', errore: 'Il servizio che scrive i testi non ha risposto. Riprova tra poco.', pronto_il: null, materiali: [10, 7] }),
      Object.assign({}, base, { id: 5, argomento: 'Augusto e il Senato', titolo: 'Augusto e il Senato', forma: 'capitoli', livello: 'essenziale', stato: 'in_preparazione', fase: 'scrittura', fatto: 2, totale: 8, frase: 'Scrivo la parte 2 di 8', pronto_il: null, materiali: [11, 12] }),
      Object.assign({}, base, { id: 4, argomento: 'I ritratti degli imperatori', titolo: 'I ritratti degli imperatori', forma: 'schede', livello: 'essenziale', stato: 'pronto', carte: 0, materiali: [12], contenuto: contenutoOpere() }),
      Object.assign({}, base, {
        id: 3, evento_id: 3, argomento: 'L\'Impero romano da Augusto a Nerone', titolo: 'L\'Impero romano da Augusto a Nerone', forma: 'capitoli', livello: 'completo', stato: 'pronto', carte: 12,
        nota: 'Su Claudio e la Britannia i tuoi documenti dicono poco: quella parte è più corta.', contenuto: contenutoStoria(),
        creato_il: '2026-10-23T17:00:00+01:00', pronto_il: '2026-10-23T17:05:00+01:00',
        // §44.8: lo schema d'esempio è già stato modificato una volta ("Aggiungi le date"): Torna a prima c'è.
        _vdp: { ruolo: 'prima', perche: 'modifica', richiesta: 'Aggiungi le date', quando: '2026-10-24T17:30:00+01:00' },
        _prima: { titolo: 'L\'Impero romano da Augusto a Nerone', contenuto: storiaSenzaDate(), carte: 12 },
      }),
    ];
  }

  /** La versione di prima dello schema d'esempio: nei passaggi di Tiberio non c'erano gli anni. */
  function storiaSenzaDate() {
    const c = contenutoStoria();
    const b = c.sezioni[1].blocchi.find((x) => x.tipo === 'passaggi');
    b.voci = ['Tiberio non si fida del senato', 'Si ritira a Capri', 'Roma resta in mano a Seiano', 'Scopre la congiura e Seiano viene ucciso'];
    return c;
  }

  /** Le modifiche già fatte (contratto §28): quella dello schema 3, finita da qualche giorno. */
  function modificheIniziali() {
    return [{
      id: 1, tipo: 'schema', oggetto_id: 3, materia_id: 1, richiesta: 'Aggiungi le date', parti: [2], stato: 'pronta', fase: null, fatto: 1, totale: 1, frase: null,
      errore: null, nota: null, cambiate: [2], stima_eur: 0.02, creata_il: '2026-10-24T17:25:00+01:00', pronta_il: '2026-10-24T17:30:00+01:00',
    }];
  }

  function riassunti() {
    const base = { schema_id: 3, materia_id: 1, titolo: 'L\'Impero romano da Augusto a Nerone', frase: null, errore: null, nota: null, stima_eur: 0.01, creato_il: '2026-10-26T18:00:00+01:00', pronto_il: '2026-10-26T18:01:00+01:00' };
    return [
      Object.assign({}, base, {
        id: 4, forma: 'misto', stato: 'pronto', parole: 212, nota: 'Su Claudio i tuoi documenti dicono poco.', schema_cambiato: false,
        contenuto: { parti: [
          { titolo: 'Da Augusto a Tiberio', paragrafi: ['Nel 27 avanti Cristo Ottaviano diventa **Augusto**. Non si fa chiamare re e tiene in piedi le istituzioni della Repubblica, ma il potere vero è suo.', 'Tiberio, il figlio adottivo, controlla bene i conti. Dal 26 vive a Capri e lascia Roma a Seiano.'], punti: ['Principato: istituzioni repubblicane, potere di uno solo.', 'I processi per **lesa maestà** riempiono Roma di paura.', 'Nel 31 Tiberio scopre la congiura di Seiano.'] },
          { titolo: 'Caligola e Claudio', paragrafi: ['Caligola umilia il senato e viene ucciso dai pretoriani nel 41. Claudio sembra debole, ma organizza bene lo Stato.'], punti: ['Claudio crea uffici con i liberti.', 'Nel 43 conquista la **Britannia**.'] },
          { titolo: 'Nerone', paragrafi: ['Nerone parte bene con Seneca. Dopo l\'incendio del 64 accusa i cristiani. Nel 68 il senato lo dichiara nemico pubblico e lui si uccide.'], punti: ['Con lui finisce la dinastia giulio-claudia.'] },
        ] },
      }),
      // Scritto prima che lo schema cambiasse (§44.6): "Lo schema è cambiato dopo questo riassunto."
      Object.assign({}, base, {
        id: 5, forma: 'punti', stato: 'pronto', parole: 96, schema_cambiato: true, creato_il: '2026-10-24T09:00:00+01:00', pronto_il: '2026-10-24T09:01:00+01:00',
        contenuto: { parti: [
          { titolo: 'Augusto', paragrafi: [], punti: ['27 avanti Cristo: Ottaviano diventa **Augusto**.', 'Si presenta come princeps, non come re.', 'Comanda l\'esercito e sceglie i governatori.'] },
          { titolo: 'Dopo Augusto', paragrafi: [], punti: ['Tiberio: conti in ordine, processi, Capri, Seiano.', 'Caligola: padrone assoluto, ucciso nel 41.', 'Claudio: uffici con i liberti, Britannia nel 43.', 'Nerone: incendio del 64, si uccide nel 68.'] },
        ] },
      }),
    ];
  }

  /** §45 Le due mappe dello schema 3: i concetti (a riquadri) e le date (linea del tempo). */
  function mappe() {
    const base = { schema_id: 3, materia_id: 1, titolo: 'L\'Impero romano da Augusto a Nerone', frase: null, errore: null, nota: null, stima_eur: 0.01, creato_il: '2026-10-26T18:10:00+01:00', pronto_il: '2026-10-26T18:11:00+01:00', schema_cambiato: false };
    const c = (id, testo, genitore, verbo, sezione, frase, spiegazione) => ({ id, testo, genitore, verbo, frase, sezione, spiegazione });
    const concetti = [
      c(1, 'L\'Impero da Augusto a Nerone', null, null, null, null, 'Cento anni in cui Roma passa dalla Repubblica al governo di un solo uomo, sempre della stessa famiglia.'),
      c(2, 'Augusto', 1, null, 1, 'Nel 27 a.C. il senato dà a Ottaviano il titolo di Augusto.', 'Comincia la dinastia giulio-claudia: il potere passa ai suoi eredi.'),
      c(3, 'Tiberio', 1, null, 2, 'Il figlio adottivo di Augusto tiene in ordine i conti dello Stato.', 'Negli ultimi anni si chiude a Capri e governa da lontano.'),
      c(4, 'Caligola', 1, null, 3, 'Governa da padrone assoluto e umilia il senato.', 'Regna solo quattro anni, dal 37 al 41.'),
      c(5, 'Claudio', 1, null, 3, 'Sembra debole, ma organizza bene lo Stato e lo allarga.', 'Lo mettono sul trono i pretoriani dopo la morte di Caligola.'),
      c(6, 'Nerone', 1, null, 4, 'L\'ultimo imperatore della dinastia giulio-claudia.', 'All\'inizio governa bene, guidato dal filosofo Seneca.'),
      c(7, 'Principato', 2, null, 1, 'Augusto è il primo cittadino, non un re.', 'Un modo di governare che tiene la forma della Repubblica.'),
      c(8, 'Seiano', 3, null, 2, 'Il prefetto del pretorio governa mentre Tiberio sta a Capri.', 'Nel 31 Tiberio scopre la sua congiura e lo fa uccidere.'),
      c(9, 'Processi per lesa maestà', 3, null, 2, 'Processi contro chi offende l\'imperatore riempiono Roma di paura.', ''),
      c(10, 'Pretoriani', 4, null, 3, 'La guardia dell\'imperatore uccide Caligola nel 41.', ''),
      c(11, 'Uffici con i liberti', 5, null, 3, 'Claudio affida gli uffici dello Stato a ex schiavi di fiducia.', ''),
      c(12, 'Britannia', 5, null, 3, 'Nel 43 una parte dell\'isola diventa provincia romana.', ''),
      c(13, 'Incendio di Roma', 6, null, 4, 'Nel 64 Roma brucia per giorni.', ''),
      c(14, 'Istituzioni della Repubblica', 7, 'tiene in piedi le', 1, 'Senato e magistrati restano, almeno di nome.', ''),
      c(15, 'Potere di uno solo', 7, null, 1, 'Esercito, province e leggi dipendono da Augusto.', ''),
      c(16, 'Cristiani', 13, 'fa accusare i', 4, 'Nerone dà a loro la colpa dell\'incendio.', 'Molti sono uccisi nelle persecuzioni del 64.'),
    ];
    const e = (id, data, anno, ac, fine, cosa, sezione, spiegazione) => ({ id, data, anno, ac, fine, fine_ac: fine ? false : null, x: ac ? 1 - anno : anno, x_fine: fine || null, circa: false, mese: null, cosa, sezione, spiegazione });
    const eventi = [
      e(1, '27 a.C.', 27, true, null, 'Ottaviano diventa Augusto', 1, 'Il senato gli dà il titolo di Augusto: comincia il principato.'),
      e(2, '26', 26, false, null, 'Tiberio si ritira a Capri', 2, 'Da lì governa poco: Roma resta nelle mani di Seiano.'),
      e(3, '31', 31, false, null, 'Cade Seiano', 2, 'Tiberio scopre la congiura e lo fa uccidere.'),
      e(4, '37-41', 37, false, 41, 'Caligola imperatore', 3, null),
      e(5, '41-54', 41, false, 54, 'Claudio imperatore', 3, 'I pretoriani lo mettono sul trono dopo aver ucciso Caligola.'),
      e(6, '43', 43, false, null, 'Claudio conquista la Britannia', 3, null),
      e(7, '54', 54, false, null, 'Nerone diventa imperatore', 4, 'All\'inizio governa bene, guidato da Seneca.'),
      e(8, '64', 64, false, null, 'Incendio di Roma', 4, 'Nerone accusa i cristiani.'),
      e(9, '68', 68, false, null, 'Nerone si uccide', 5, 'Il senato lo dichiara nemico pubblico: finisce la dinastia giulio-claudia.'),
    ];
    return [
      Object.assign({}, base, { id: 7, tipo: 'concetti', stato: 'pronta', elementi: 16, contenuto: { forma: 'riquadri', domanda: 'Come passa il potere da Augusto a Nerone?', concetti, collegamenti: [] } }),
      Object.assign({}, base, { id: 8, tipo: 'date', stato: 'pronta', elementi: 9, nota: 'Di Tiberio i tuoi documenti non dicono quando diventa imperatore.', contenuto: { eventi } }),
    ];
  }

  function carteLampo() {
    const carta = (id, materia_id, materia, colore, domanda, risposta, fonti, scatola) => ({ id, materia_id, materia, colore, domanda, risposta, fonti: fonti.map((k) => copia(FONTI[k])), scatola, per_verifica: [1, 2].includes(materia_id) });
    return [
      carta(1, 1, 'Storia', 'ambra', 'Perché Augusto non si fece mai chiamare re?', 'Perché a Roma la parola re ricordava la tirannia. Si presentò come princeps, il primo cittadino.', ['B1'], 2),
      carta(2, 1, 'Storia', 'ambra', 'Che differenza c\'è tra principato e monarchia?', 'Nel principato le istituzioni della Repubblica restano in piedi, ma il potere vero è di un solo uomo.', ['A1', 'I1'], 1),
      carta(3, 1, 'Storia', 'ambra', 'Chi era Seiano?', 'Il prefetto del pretorio: governò Roma mentre Tiberio stava a Capri. Fu ucciso nel 31 dopo la congiura.', ['A2'], 1),
      carta(4, 2, 'Diritto ed economia', 'petrolio', 'Quale fonte del diritto sta più in alto?', 'La Costituzione, poi le leggi, poi i regolamenti.', [], 3),
      carta(5, 1, 'Storia', 'ambra', 'Che cosa fece Claudio per la Britannia?', 'La conquistò in parte nel 43 e ne fece una provincia.', ['A3'], 2),
      carta(6, 4, 'Inglese', 'verde', 'Quando si usa il present perfect?', 'Per azioni passate legate al presente.', [], 2),
      carta(7, 1, 'Storia', 'ambra', 'Perché nel 68 finisce la dinastia giulio-claudia?', 'Il senato dichiara Nerone nemico pubblico e lui si uccide: non restano eredi.', ['B1'], 1),
      carta(8, 5, 'Matematica', 'blu', 'Quante soluzioni ha un\'equazione di secondo grado con delta negativo?', 'Nessuna soluzione reale.', [], 2),
    ];
  }

  // §21.2 Un testo da leggere per le prime due domande (lo stesso brano: si vede una volta sola).
  const BRANO_AUGUSTO = {
    testo: 'Augusto non volle mai il titolo di re: a Roma quella parola ricordava la tirannia di Tarquinio il Superbo.\nSi fece chiamare princeps, cioè primo cittadino, e lasciò al loro posto il senato e i magistrati della Repubblica.\nIl potere vero, però, restava nelle sue mani: comandava l\'esercito e sceglieva i governatori delle province più importanti.',
    fonte: 'Storia antica, pag. 212',
  };

  function domandeSimulata() {
    return [
      { n: 1, argomento: 'Il principato di Augusto', tipo: 'aperta', testo: 'Perché Augusto non si fece mai chiamare re?', punti: 15, sezione: 'Prima parte: il principato', brano: copia(BRANO_AUGUSTO) },
      { n: 2, argomento: 'Il principato di Augusto', tipo: 'definizione', testo: 'Che cos\'è il principato?', punti: 10, sezione: 'Prima parte: il principato', brano: copia(BRANO_AUGUSTO) },
      { n: 3, argomento: 'I poteri di Augusto', tipo: 'aperta', testo: 'Quali poteri tenne per sé Augusto?', punti: 15, sezione: 'Prima parte: il principato' },
      { n: 4, argomento: 'Tiberio', tipo: 'date', testo: 'In che anno Tiberio si ritirò a Capri?', punti: 10, sezione: 'Seconda parte: gli imperatori' },
      { n: 5, argomento: 'Seiano', tipo: 'aperta', testo: 'Chi era Seiano e perché cadde?', punti: 15, sezione: 'Seconda parte: gli imperatori' },
      { n: 6, argomento: 'Gli imperatori giulio-claudi', tipo: 'esercizio', testo: 'Sulla linea del tempo segna gli anni di governo di ogni imperatore.', punti: 10, sezione: 'Seconda parte: gli imperatori' },
      { n: 7, argomento: 'Caligola e Claudio', tipo: 'aperta', testo: 'Confronta Caligola e Claudio.', punti: 15, sezione: 'Seconda parte: gli imperatori' },
      { n: 8, argomento: 'La fine dei giulio-claudi', tipo: 'aperta', testo: 'Perché nel 68 finisce la dinastia giulio-claudia?', punti: 10, sezione: 'Seconda parte: gli imperatori' },
    ];
  }

  function esitoSimulata() {
    const f = (k) => copia(FONTI[k]);
    return {
      punti: 62, punti_totali: 90, voto_stimato: 6.5, soglia: 54, da_rifare: 4,
      domande: [
        { n: 1, esito: 'giusta', punti: 15, commento: 'Esatto: hai detto perché la parola re faceva paura.', mancava: [], risposta_attesa: 'Perché a Roma la parola re ricordava la tirannia.', fonti: [f('B1')] },
        { n: 2, esito: 'giusta', punti: 9, commento: 'Chiaro. Potevi dire che il potere è di un solo uomo.', mancava: [], risposta_attesa: 'Forma di governo in cui le istituzioni restano, ma il potere è di un solo uomo.', fonti: [f('A1')] },
        { n: 3, esito: 'parziale', punti: 9, commento: 'Hai detto dell\'esercito, ma manca chi sceglieva i governatori.', mancava: ['governatori delle province'], risposta_attesa: 'Comanda l\'esercito e sceglie i governatori delle province.', fonti: [f('B1')] },
        { n: 4, esito: 'sbagliata', punti: 0, commento: 'Non è il 31: quello è l\'anno della congiura di Seiano.', mancava: ['26 dopo Cristo'], risposta_attesa: 'Nel 26 dopo Cristo.', fonti: [f('A2')] },
        { n: 5, esito: 'parziale', punti: 10, commento: 'Bene chi era. Spiega meglio perché cadde.', mancava: ['la congiura', 'il 31'], risposta_attesa: 'Era il prefetto del pretorio. Cadde nel 31, quando Tiberio scoprì la congiura.', fonti: [f('A2'), f('B2')] },
        { n: 6, esito: 'non_corretta', punti: 0, commento: null, mancava: [], risposta_attesa: null, fonti: [] },
        { n: 7, esito: 'giusta', punti: 14, commento: 'Confronto chiaro, con i fatti giusti.', mancava: [], risposta_attesa: 'Caligola governa da padrone assoluto; Claudio organizza bene lo Stato.', fonti: [f('A3')] },
        { n: 8, esito: 'parziale', punti: 5, commento: 'Giusto il senato, ma manca che Nerone si uccide.', mancava: ['Nerone si uccide'], risposta_attesa: 'Il senato lo dichiara nemico pubblico e Nerone si uccide.', fonti: [f('B1')] },
      ],
    };
  }

  // §21.1 Una verifica di prova con i numeri (Matematica): formule, conti con tabella e grafici.
  function domandeConti() {
    return [
      { n: 1, tipo: 'aperta', forma: 'formule', testo: 'Spiega come si calcola la semidispersione massima di una serie di misure.', punti: 2, sezione: null, tabella: null, grafico: null },
      {
        n: 2, tipo: 'esercizio', forma: 'conti', testo: 'Calcola il valore medio e la semidispersione massima delle misure in tabella. Arrotonda la semidispersione a due cifre decimali.', punti: 4, sezione: null,
        risultati: ['Valore medio', 'Semidispersione massima'],
        tabella: { titolo: null, colonne: ['Misura', 'x (cm)'], valori: [['1', '1,72'], ['2', '1,68'], ['3', '1,75'], ['4', '1,70'], ['5', '1,58']] }, grafico: null,
      },
      { n: 3, tipo: 'esercizio', forma: 'conti', testo: 'Risolvi l\'equazione 3(x - 2) = x + 4.', punti: 3, sezione: null, risultati: ['Soluzione'], tabella: null, grafico: null },
      {
        n: 4, tipo: 'aperta', forma: 'formule', testo: 'Il grafico mostra la retta r. Scrivi la sua equazione.', punti: 3, sezione: null, tabella: null,
        grafico: { tipo: 'linee', titolo: null, asse_x: 'x', asse_y: 'y', serie: [{ nome: 'r', punti: [[-2, -5], [-1, -3], [0, -1], [1, 1], [2, 3], [3, 5]] }] },
      },
      {
        n: 5, tipo: 'esercizio', forma: 'conti', testo: 'Il grafico mostra la posizione di un carrello nel tempo. Calcola la velocità media tra 0 s e 4 s.', punti: 3, sezione: null,
        risultati: ['Velocità media'], tabella: null,
        grafico: { tipo: 'punti', titolo: null, asse_x: 't (s)', asse_y: 's (m)', serie: [{ nome: null, punti: [[0, 0], [1, 1.2], [2, 2.5], [3, 3.6], [4, 5]] }] },
      },
    ];
  }

  function esitoConti() {
    return {
      punti: 11.5, punti_totali: 15, voto_stimato: 7.5, soglia: 9, da_rifare: 3,
      domande: [
        { n: 1, esito: 'giusta', punti: 2, commento: 'Giusto: la misura più grande meno la più piccola, diviso 2.', mancava: [], risposta_attesa: 'Si sottrae la misura più piccola dalla più grande e si divide per 2: Δx = (xmax - xmin) / 2.', fonti: [] },
        {
          n: 2, esito: 'parziale', punti: 3.5, commento: 'Il valore medio è giusto. La semidispersione andava arrotondata a due cifre decimali, come chiede il testo.', mancava: [],
          risposta_attesa: 'Valore medio: (1,72 + 1,68 + 1,75 + 1,70 + 1,58) / 5 = 1,686 cm. Semidispersione massima: (1,75 - 1,58) / 2 = 0,085 cm, arrotondata 0,09 cm.', fonti: [],
          controllo: [{ cosa: 'Valore medio', scritto: '1,686 cm', atteso: '1,686 cm', esito: 'giusto' }, { cosa: 'Semidispersione massima', scritto: '0,085 cm', atteso: '0,09 cm', esito: 'non_arrotondato' }],
        },
        {
          n: 3, esito: 'giusta', punti: 3, commento: 'Passaggi giusti e soluzione giusta.', mancava: [], risposta_attesa: '3x - 6 = x + 4, quindi 2x = 10. Soluzione: x = 5.', fonti: [],
          controllo: [{ cosa: 'Soluzione', scritto: 'x = 5', atteso: 'x = 5', esito: 'giusto' }],
        },
        { n: 4, esito: 'parziale', punti: 1.5, commento: 'L\'intercetta -1 è giusta, ma la pendenza è 2, non 1: la retta sale di 2 a ogni passo verso destra.', mancava: ['Pendenza'], risposta_attesa: 'y = 2x - 1', fonti: [] },
        {
          n: 5, esito: 'parziale', punti: 1.5, commento: 'Il metodo è giusto, ma 5 / 4 fa 1,25, non 12,5.', mancava: [], risposta_attesa: 'v = Δs / Δt = (5 - 0) / (4 - 0) = 1,25 m/s.', fonti: [],
          controllo: [{ cosa: 'Velocità media', scritto: '12,5', atteso: '1,25 m/s', esito: 'sbagliato' }],
        },
      ],
    };
  }

  function simulateConti() {
    const base = { materia_id: 5, evento_id: null, argomento: 'Misure, equazioni e grafici', titolo: 'Verifica su misure, equazioni e grafici', minuti: 30, materiali: [], indicazioni: '', fase: null, fatto: 0, totale: 0, frase: null, errore: null, nota: null, stima_eur: 0.02, creata_il: '2026-10-26T18:00:00+01:00', iniziata_il: null, consegnata_il: null, domande: [], risposte: {}, risultati: {}, allegati: {}, esito: null };
    const risposte = { 1: 'Si fa la misura più grande meno la più piccola, diviso 2: Δx = (x_max - x_min)/2', 2: '(1,72+1,68+1,75+1,70+1,58)/5 = 8,43/5\n(1,75-1,58)/2 = 0,17/2', 3: '3x - 6 = x + 4\n2x = 10', 4: 'y = x - 1', 5: 'v = Δs/Δt = 5/4' };
    const risultati = { 2: ['1,686 cm', '0,085 cm'], 3: ['x = 5'], 5: ['12,5'] };
    return [
      Object.assign({}, base, { id: 9, stato: 'corretta', iniziata_il: '2026-10-26T18:10:00+01:00', consegnata_il: '2026-10-26T18:38:00+01:00', domande: domandeConti(), risposte, risultati, allegati: { 3: [{ id: 'fq8Lm2xA', nome: 'equazione.jpg', tipo: 'foto' }] }, esito: esitoConti() }),
      Object.assign({}, base, { id: 8, stato: 'in_corso', iniziata_il: '2026-10-27T09:45:00+01:00', domande: domandeConti(), risposte: { 1: risposte[1], 2: risposte[2] }, risultati: { 2: ['1,686 cm', ''] }, allegati: {} }),
      Object.assign({}, base, { id: 7, stato: 'pronta', domande: domandeConti() }),
    ];
  }

  function simulate() {
    const base = { materia_id: 1, evento_id: 3, argomento: 'L\'Impero romano da Augusto a Nerone', titolo: 'Verifica sull\'Impero romano', minuti: 50, materiali: [12, 11, 13, 14, 15], indicazioni: '', fase: null, fatto: 0, totale: 0, frase: null, errore: null, nota: null, stima_eur: 0.03, creata_il: '2026-10-26T17:00:00+01:00', iniziata_il: null, consegnata_il: null, domande: [], risposte: {}, esito: null };
    const risposte = { 1: 'Perché a Roma la parola re faceva pensare alla tirannia, quindi si presenta come primo cittadino.', 2: 'È un governo dove restano le istituzioni della Repubblica.', 3: 'Il comando dell\'esercito.', 4: 'Nel 31.', 5: 'Era il capo dei pretoriani di Tiberio.', 7: 'Caligola governa da padrone e umilia il senato. Claudio sembra debole ma organizza bene lo Stato.', 8: 'Perché il senato si mette contro Nerone.' };
    return [
      Object.assign({}, base, { id: 6, titolo: 'Verifica su Augusto', argomento: 'Augusto', stato: 'in_preparazione', fase: 'scrittura', frase: 'Scrivo le domande', fatto: 1, totale: 2, evento_id: null }),
      Object.assign({}, base, { id: 5, titolo: 'Verifica sulla Repubblica', argomento: 'La crisi della Repubblica', stato: 'errore', errore: 'Il servizio che scrive i testi non ha risposto. Riprova tra poco.', evento_id: null }),
      Object.assign({}, base, { id: 4, stato: 'corretta', iniziata_il: '2026-10-25T15:00:00+01:00', consegnata_il: '2026-10-25T15:56:00+01:00', domande: domandeSimulata(), risposte, esito: esitoSimulata() }),
      Object.assign({}, base, { id: 3, stato: 'in_corso', iniziata_il: '2026-10-27T09:40:00+01:00', minuti: 30, domande: domandeSimulata(), risposte: { 1: risposte[1], 2: risposte[2], 3: risposte[3], 5: risposte[5], 7: risposte[7] } }),
      Object.assign({}, base, { id: 2, stato: 'pronta', nota: 'Ho preso il formato dalle tue 2 verifiche di Storia.', domande: domandeSimulata() }),
    ].concat(simulateConti());
  }

  const iso = (d) => d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');

  /** Ogni data "AAAA-MM-GG…" dentro x spostata di `giorni` (l'ora e il resto restano com'erano). */
  function spostaDate(x, giorni) {
    if (!giorni || x == null) return x;
    if (typeof x === 'string') {
      const m = /^(\d{4})-(\d{2})-(\d{2})(.*)$/.exec(x);
      if (!m) return x;
      const d = new Date(Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3]) + giorni));
      return d.getUTCFullYear() + '-' + String(d.getUTCMonth() + 1).padStart(2, '0') + '-' + String(d.getUTCDate()).padStart(2, '0') + m[4];
    }
    if (Array.isArray(x)) return x.map((v) => spostaDate(v, giorni));
    if (typeof x === 'object') return Object.fromEntries(Object.entries(x).map(([k, v]) => [k, spostaDate(v, giorni)]));
    return x;
  }

  /** Un server finto nuovo, coi dati di partenza. `opzioni.vuoto` = primo uso (nessuna materia); `opzioni.oggi` = il giorno dei test. */
  function crea(opzioni) {
    const o = opzioni || {};
    // I dati sono scritti per il 27 ottobre: si spostano a oggi, così la visita guidata ha sempre verifiche in arrivo.
    const oggiVero = o.oggi || iso(new Date());
    const giorni = Math.round((Date.parse(oggiVero + 'T00:00:00Z') - Date.parse(OGGI + 'T00:00:00Z')) / 86400000);
    const [anno, mese] = oggiVero.split('-').map(Number);
    const s = {
      oggi: oggiVero,
      materie: o.vuoto ? [] : materie(),
      schede: o.vuoto ? {} : schede(),
      materiale: o.vuoto ? {} : materiale(),
      cartelle: o.vuoto ? {} : cartelle(),
      // I file messi da Lectio "nelle ultime 24 ore" (contratto §27: messi_da_lectio).
      messiOra: o.vuoto ? [] : [10],
      eventi: o.vuoto ? [] : eventi(),
      lezioni: o.vuoto ? [] : lezioni(),
      impostazioni: { tetto_eur: 2.0, voce_predefinita: 'mistral:voice_482', durata_predefinita: 20, fermati_alle_domande: true, risposte_scritte: true, domande_saltabili: false, velocita: 1.0, nome: 'Andrea' },
      ripassare: o.vuoto ? [] : [
        { domanda_id: 32, lezione_id: 12, lezione: 'L\'Impero romano da Augusto a Nerone', testo: 'Perché Tiberio passò gli ultimi anni a Capri, lontano da Roma?', esito: 'parziale', commento: 'Giusto: non si fidava del senato. Manca chi governava Roma al posto suo.', quando: '2026-10-26T18:30:00+01:00' },
        { domanda_id: 35, lezione_id: 12, lezione: 'L\'Impero romano da Augusto a Nerone', testo: 'Chi era Seiano e perché cadde?', esito: 'sbagliata', commento: 'Seiano non era un senatore: era il capo dei pretoriani.', quando: '2026-10-26T18:40:00+01:00' },
        { domanda_id: 33, lezione_id: 12, lezione: 'L\'Impero romano da Augusto a Nerone', testo: 'Che cosa fece Claudio per la Britannia?', esito: 'saltata', commento: null, quando: '2026-10-26T18:35:00+01:00' },
      ],
      spesa: { mese: oggiVero.slice(0, 7), speso_eur: o.speso != null ? o.speso : 0.8, tetto_eur: 2.0, si_azzera_il: iso(new Date(anno, mese, 1)), voce_gratis: { caratteri_usati: 88000, caratteri_mese: 500000 }, voci: [] },
      schemi: o.vuoto ? [] : schemi(),
      riassunti: o.vuoto ? [] : riassunti(),
      mappe: o.vuoto ? [] : mappe(),
      simulate: o.vuoto ? [] : simulate(),
      lampo: o.vuoto ? [] : carteLampo(),
      lampo_domani: o.vuoto ? 0 : 3,
      chiarimenti: [],
      modifiche: o.vuoto ? [] : modificheIniziali(),
      prossimoId: 200,
      chiamate: [],
    };
    for (const k of ['schede', 'materiale', 'eventi', 'lezioni', 'ripassare', 'schemi', 'riassunti', 'mappe', 'simulate', 'modifiche']) s[k] = spostaDate(s[k], giorni);
    // §44.8: una modifica finta lavora 2 secondi, poi è pronta (i test la accorciano).
    const durataModifica = o.tempoModifica != null ? o.tempoModifica : 2000;

    const materia = (id) => s.materie.find((m) => m.id === Number(id)) || null;
    const breve = (m) => (m ? { id: m.id, nome: m.nome, colore: m.colore } : null);
    const listaLezione = (l) => {
      const c = copia(l);
      delete c.capitoli; delete c.domande; delete c.testo; delete c._prima; delete c._vdp;
      return c;
    };
    const avanza = (l) => {
      // In esempio una lezione chiesta avanza da sola, una fase ogni pochi secondi.
      if (!l._t0 || (l.stato !== 'in_coda' && l.stato !== 'in_preparazione')) return;
      const passati = (Date.now() - l._t0) / 1000;
      const fasi = [['in_coda', null, 0, 0], ['in_preparazione', 'lettura', 0, 0], ['in_preparazione', 'scrittura', 0, 0], ['in_preparazione', 'voce', 3, 7], ['in_preparazione', 'voce', 6, 7], ['in_preparazione', 'montaggio', 0, 0]];
      const i = Math.floor(passati / 2.5);
      if (i >= fasi.length) {
        Object.assign(l, lezioni()[0], { id: l.id, materia_id: l.materia_id, evento_id: l.evento_id, argomento: l.argomento, durata_min: l.durata_min, tipo: l.tipo, indicazioni: l.indicazioni, materiali: l.materiali, stato: 'pronta', ascolto: { posizione_s: 0, finita: false, aggiornato_il: new Date().toISOString() } });
        delete l._t0;
        return;
      }
      const [stato, fase, fatto, totale] = fasi[i];
      l.stato = stato;
      l.avanzamento = { fase, fatto, totale, frase: fase === 'voce' ? 'Registro la voce · ' + fatto + ' di ' + totale : null };
    };
    const spesa = () => {
      const p = Math.round(s.spesa.speso_eur / s.spesa.tetto_eur * 100);
      return Object.assign(copia(s.spesa), { percentuale: p });
    };
    /** Le regole del server su materiali e indicazioni (§15.5, §16.1): null se va bene, altrimenti [stato, errore]. */
    const controllaLezione = (corpo) => {
      if (Array.isArray(corpo.materiali) && !corpo.materiali.length) return [422, { errore: 'Scegli almeno un appunto o una verifica', codice: 'non_valido' }];
      if (String(corpo.indicazioni || '').trim().length > 600) return [422, { errore: 'Le indicazioni possono avere al massimo 600 caratteri.', codice: 'non_valido' }];
      if (corpo.tipo != null && !['spiegazione', 'ripasso', 'interrogazione'].includes(corpo.tipo)) return [422, { errore: 'Tipo di lezione sconosciuto.', codice: 'non_valido' }];
      return null;
    };
    const stima = (corpo) => {
      const d = Number(corpo.durata_min) || 20;
      const voce = VOCI.find((v) => v.id === corpo.voce) || VOCI[0];
      const testo = Math.ceil(d / 10) / 100 + (d >= 30 ? 0 : 0.01) * (d < 30 ? 1 : 0);
      const costoTesto = d <= 20 ? 0.02 : d <= 30 ? 0.03 : 0.04;
      const costoVoce = voce.tipo === 'espressiva' ? Math.ceil(d * 1.15) / 100 : 0;
      const costo = Math.round((costoTesto + costoVoce) * 100) / 100;
      const dopo = Math.round((s.spesa.speso_eur + costo) * 100) / 100;
      const consentita = dopo <= s.impostazioni.tetto_eur + 1e-9;
      void testo;
      return {
        caratteri_stimati: Math.round(d * 145 * 6.3), costo_testo_eur: costoTesto, costo_voce_eur: costoVoce, costo_eur: costo,
        spesa_mese_eur: s.spesa.speso_eur, tetto_eur: s.impostazioni.tetto_eur, dopo_eur: dopo, consentita,
        motivo: consentita ? null : 'Sforerebbe il tetto di ' + String(s.impostazioni.tetto_eur).replace('.', ',') + ' €: usa la voce gratis',
        voce_gratis_caratteri_rimasti: 412000, si_azzera_il: s.spesa.si_azzera_il,
        minuti_preparazione: Math.floor(2 + d * (voce.minuti_per_minuto != null ? voce.minuti_per_minuto : 0.1) + 0.5),
      };
    };
    // --- Cartelle (contratto §27) ---
    const cartelleDi = (materiaId) => s.cartelle[materiaId] || (s.cartelle[materiaId] = []);
    const cartellaDi = (id) => Object.values(s.cartelle).flat().find((c) => c.id === Number(id)) || null;
    const cartellaDellaMateria = (materiaId, id) => cartelleDi(materiaId).find((c) => c.id === Number(id)) || null;
    const ERRORE_CARTELLA = [422, { errore: 'Questa cartella non c\'è nella materia.', codice: 'non_valido', campo: 'cartella_id' }];
    const cartellaPerApi = (c) => {
      const dentro = (s.materiale[c.materia_id] || []).filter((x) => x.cartella_id === c.id);
      return Object.assign(copia(c), { file: dentro.length, messi_da_lectio: dentro.filter((x) => x.cartella_da === 'lectio' && s.messiOra.includes(x.id)).length });
    };
    const nomeCartella = (n) => String(n == null ? '' : n).replace(/\s+/g, ' ').trim();
    const controllaNome = (materiaId, nome, escluso) => {
      if (!nome || nome.length > 40) return [422, { errore: 'Il nome della cartella non può essere vuoto né più lungo di 40 caratteri.', codice: 'non_valido', campo: 'nome' }];
      if (cartelleDi(materiaId).some((c) => c.id !== escluso && c.nome.toLowerCase() === nome.toLowerCase())) return [409, { errore: 'C\'è già una cartella con questo nome in questa materia.', codice: 'conflitto' }];
      return null;
    };
    const metti = (x, cartellaId) => {
      x.cartella_id = cartellaId == null ? null : Number(cartellaId);
      x.cartella_da = 'utente';
      s.messiOra = s.messiOra.filter((y) => y !== x.id);
    };
    const daRipassare = (materiaId) => copia(s.ripassare.filter((x) => {
      const l = s.lezioni.find((y) => y.id === x.lezione_id);
      return l && l.materia_id === materiaId;
    }));
    /**
     * Il correttore finto dell'esempio (come la modalità prova del server): conta quante parole importanti della
     * risposta giusta ci sono nella risposta scritta.
     */
    const correggi = (d, testo) => {
      const importanti = (t) => String(t || '').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '').split(/[^a-z0-9]+/).filter((w) => w.length >= 5);
      const attese = Array.from(new Set(importanti(d.risposta)));
      const scritte = new Set(importanti(testo));
      const prese = attese.filter((w) => scritte.has(w));
      const quota = attese.length ? prese.length / attese.length : 0;
      const mancanti = attese.filter((w) => !scritte.has(w)).slice(0, 3);
      if (quota >= 0.5) return { esito: 'giusta', commento: 'Esatto: hai detto le cose che contano.', mancava: [] };
      if (quota >= 0.15) return { esito: 'parziale', commento: 'Ci sei in parte. Aggiungi le parole che mancano.', mancava: mancanti };
      return { esito: 'sbagliata', commento: 'Questa volta non ci siamo: ascolta la risposta giusta.', mancava: mancanti };
    };
    // Schemi, verifiche e riassunti chiesti nell'esempio avanzano da soli, come le lezioni.
    const passi = (x) => Math.floor((Date.now() - x._t0) / 1200);
    const avanzaSchema = (x) => {
      if (!x._t0 || (x.stato !== 'in_coda' && x.stato !== 'in_preparazione')) return;
      const i = passi(x);
      if (i >= 5) {
        const base = x.forma === 'schede' ? contenutoOpere() : contenutoStoria();
        Object.assign(x, { stato: 'pronto', fase: null, frase: null, fatto: 0, totale: 0, pronto_il: new Date().toISOString(), carte: 12, contenuto: base });
        delete x._t0;
        return;
      }
      if (i >= 1) Object.assign(x, { stato: 'in_preparazione', fase: 'scrittura', fatto: i, totale: 4, frase: 'Scrivo la parte ' + i + ' di 4' });
    };
    const avanzaRiassunto = (r) => {
      if (!r._t0 || (r.stato !== 'in_coda' && r.stato !== 'in_preparazione')) return;
      const i = passi(r);
      if (i >= 2) {
        const modello = riassunti().find((y) => y.forma === 'misto');
        const parti = modello.contenuto.parti.map((c) => (r.forma === 'punti' ? { titolo: c.titolo, paragrafi: [], punti: c.punti.concat(c.paragrafi) } : r.forma === 'discorsivo' ? { titolo: c.titolo, paragrafi: c.paragrafi.concat([c.punti.join(' ')]), punti: [] } : c));
        Object.assign(r, { stato: 'pronto', frase: null, pronto_il: new Date().toISOString(), parole: 212, contenuto: { parti } });
        delete r._t0;
        return;
      }
      if (i >= 1) Object.assign(r, { stato: 'in_preparazione', frase: 'Scrivo il riassunto' });
    };
    const avanzaMappa = (x) => {
      if (!x._t0 || (x.stato !== 'in_coda' && x.stato !== 'in_preparazione')) return;
      const i = passi(x);
      if (i >= 2) {
        const modello = mappe().find((y) => y.tipo === x.tipo);
        Object.assign(x, { stato: 'pronta', frase: null, pronto_il: new Date().toISOString(), elementi: modello.elementi, nota: null, contenuto: copia(modello.contenuto) });
        delete x._t0;
        return;
      }
      if (i >= 1) Object.assign(x, { stato: 'in_preparazione', frase: x.tipo === 'date' ? 'Cerco le date' : 'Disegno la mappa' });
    };
    const avanzaSimulata = (x) => {
      if (!x._t0) return;
      const i = passi(x);
      if (x.stato === 'in_coda' || x.stato === 'in_preparazione') {
        if (i >= 3) {
          Object.assign(x, { stato: 'pronta', fase: null, frase: null, fatto: 0, totale: 0, domande: domandeSimulata() });
          delete x._t0;
          return;
        }
        if (i >= 1) Object.assign(x, { stato: 'in_preparazione', fase: 'scrittura', fatto: i, totale: 2, frase: 'Scrivo le domande' });
      } else if (x.stato === 'in_correzione' && i >= 2) {
        Object.assign(x, { stato: 'corretta', esito: (x.domande || []).some((d) => d.forma === 'conti') ? esitoConti() : esitoSimulata() });
        delete x._t0;
      }
    };
    const senzaInterni = (x) => {
      const c = copia(x);
      delete c._t0; delete c._prima; delete c._vdp; delete c._file;
      return c;
    };

    // --- Modifiche dopo (contratto §28): modifica finta, versione di prima, correzione a mano ---
    const LISTA = { lezione: 'lezioni', schema: 'schemi', riassunto: 'riassunti', simulata: 'simulate', mappa: 'mappe' };
    const oggettoDi = (tipo, id) => (s[LISTA[tipo]] || []).find((x) => x.id === Number(id)) || null;
    const modificaDi = (tipo, id) => s.modifiche.filter((md) => md.tipo === tipo && md.oggetto_id === Number(id)).reduce((u, md) => (!u || md.id > u.id ? md : u), null);
    const lavora = (md) => !!md && (md.stato === 'in_coda' || md.stato === 'in_preparazione');
    const modificabile = (tipo, x) => !!x && (tipo === 'lezione' || tipo === 'mappa' ? x.stato === 'pronta' : tipo === 'simulata' ? ['pronta', 'in_corso', 'corretta'].includes(x.stato) : x.stato === 'pronto');
    const partiDi = (tipo, x) => (modificabile(tipo, x) ? tutteLeParti(tipo, x) : []);
    const tutteLeParti = (tipo, x) => {
      if (tipo === 'schema') return ((x.contenuto && x.contenuto.sezioni) || []).map((z) => ({ n: z.n, titolo: z.titolo }));
      if (tipo === 'riassunto') return ((x.contenuto && x.contenuto.parti) || []).map((q, i) => ({ n: i + 1, titolo: q.titolo || 'Parte ' + (i + 1) }));
      if (tipo === 'lezione') return (x.capitoli || []).map((c) => ({ n: c.n, titolo: c.titolo }));
      if (tipo === 'mappa') return [{ n: 1, titolo: x.titolo || 'La mappa' }];
      return (x.domande || []).map((d) => ({ n: d.n, titolo: d.testo.length > 60 ? d.testo.slice(0, 57) + '…' : d.testo }));
    };
    const CAMPI_VERSIONE = { schema: ['titolo', 'contenuto', 'carte'], riassunto: ['titolo', 'contenuto', 'parole'], lezione: ['capitoli', 'domande', 'testo', 'durata_s', 'audio'], simulata: ['stato', 'domande', 'risposte', 'esito', 'iniziata_il', 'consegnata_il'], mappa: ['titolo', 'contenuto', 'elementi'] };
    const versioneDi = (tipo, x) => Object.fromEntries(CAMPI_VERSIONE[tipo].map((k) => [k, copia(x[k])]));
    /** Prima di ogni cambiamento la versione di adesso va da parte (§28.2): "Torna a prima". */
    const mettiDaParte = (tipo, x, perche, richiesta) => {
      x._prima = versioneDi(tipo, x);
      x._vdp = { ruolo: 'prima', perche, richiesta: richiesta || null, quando: new Date().toISOString() };
    };
    const scambiaVersione = (tipo, x) => {
      const ora = versioneDi(tipo, x);
      Object.assign(x, copia(x._prima));
      x._prima = ora;
      x._vdp = Object.assign({}, x._vdp, { ruolo: x._vdp.ruolo === 'prima' ? 'dopo' : 'prima', quando: new Date().toISOString() });
    };
    const schemaCambiato = (schemaId) => { for (const r of s.riassunti.concat(s.mappe)) if (r.schema_id === schemaId) r.schema_cambiato = true; };
    const DATE_PARTI = {
      1: ['27 avanti Cristo: Ottaviano diventa **Augusto**.', '14 dopo Cristo: muore Augusto.'],
      2: ['14: Tiberio diventa imperatore.', '26: si ritira a Capri.', '31: cade Seiano.'],
      3: ['37: Caligola sale al trono.', '41: i pretoriani lo uccidono e arriva Claudio.', '43: Claudio conquista la Britannia.'],
      4: ['54: Nerone diventa imperatore.', '64: l\'incendio di Roma.'],
      5: ['68: Nerone si uccide e finisce la dinastia.'],
    };
    /** Il cambiamento finto della parte `n` (in esempio ogni richiesta fa la stessa cosa). */
    const cambiaFinto = (tipo, x, n) => {
      if (tipo === 'schema') {
        const sez = ((x.contenuto && x.contenuto.sezioni) || []).find((z) => z.n === n);
        if (sez) sez.blocchi.push({ tipo: 'punti', titolo: 'Le date', voci: (DATE_PARTI[n] || ['Le date di questa parte sono nei tuoi appunti.']).slice(), fonti: ['B1'] });
        schemaCambiato(x.id);
      } else if (tipo === 'riassunto') {
        const parte = ((x.contenuto && x.contenuto.parti) || [])[n - 1];
        if (parte) parte.punti = (parte.punti || []).concat(['Le date da sapere: 14, 26, 31, 41, 54, 68.']);
        x.parole = (Number(x.parole) || 0) + 9;
      } else if (tipo === 'mappa') {
        // In esempio la mappa cambiata prende un pezzo in più: un concetto sotto Tiberio, oppure il 14 d.C.
        const c = x.contenuto || {};
        if (x.tipo === 'concetti') {
          const id = (c.concetti || []).reduce((mx, q) => Math.max(mx, q.id), 0) + 1;
          c.concetti = (c.concetti || []).concat([{ id, testo: 'Capri', genitore: 3, verbo: null, frase: 'Dal 26 Tiberio vive sull\'isola e governa da lontano.', sezione: 2, spiegazione: '' }]);
        } else if (!(c.eventi || []).some((q) => q.data === '14')) {
          c.eventi = [{ data: '14', anno: 14, ac: false, fine: null, fine_ac: null, x: 14, x_fine: null, circa: false, mese: null, cosa: 'Muore Augusto', sezione: 1, spiegazione: 'Tiberio diventa imperatore.' }]
            .concat(c.eventi || []).sort((a, b) => a.x - b.x).map((q, i) => Object.assign(q, { id: i + 1 }));
        }
        x.elementi = (c.concetti || c.eventi || []).length;
      } else if (tipo === 'lezione') {
        const t = (x.testo || []).find((z) => z.capitolo === n);
        if (t) t.paragrafi = ['Riprendiamo questo capitolo con calma, un passo alla volta.'].concat(t.paragrafi || []);
        x.audio = Object.assign({}, x.audio || {}, { sha256: (Date.now().toString(16) + '0'.repeat(64)).slice(0, 64) });
        // Il punto di ascolto (§28.1): resta dov'era, ma se era nel capitolo cambiato va al suo inizio.
        const c = (x.capitoli || []).find((z) => z.n === n);
        const pos = x.ascolto ? Number(x.ascolto.posizione_s) || 0 : 0;
        if (c && pos >= c.inizio_s && pos < c.fine_s) x.ascolto = Object.assign({}, x.ascolto, { posizione_s: c.inizio_s, aggiornato_il: new Date().toISOString() });
      } else {
        const d = (x.domande || []).find((z) => z.n === n);
        if (d) d.testo = d.testo.replace(/[?.]\s*$/, '') + ': spiegalo con un esempio.';
        if (x.stato === 'corretta') Object.assign(x, { stato: 'pronta', risposte: {}, esito: null, iniziata_il: null, consegnata_il: null });
        else if (x.risposte) delete x.risposte[String(n)];
      }
    };
    const finisciModifica = (md) => {
      delete md._t0;
      const x = oggettoDi(md.tipo, md.oggetto_id);
      const parti = partiDi(md.tipo, x);
      if (!parti.length) { Object.assign(md, { stato: 'errore', fase: null, frase: null, errore: 'Adesso non si può modificare.' }); return; }
      // "Tutto": Lectio sceglie da solo; nell'esempio sceglie la parte 2.
      const n = md.parti.length ? md.parti[0] : (parti.some((q) => q.n === 2) ? 2 : parti[0].n);
      mettiDaParte(md.tipo, x, 'modifica', md.richiesta);
      cambiaFinto(md.tipo, x, n);
      const nota = /crociat/i.test(md.richiesta) ? 'I tuoi documenti non parlano delle crociate: quelle non le ho aggiunte.' : null;
      Object.assign(md, { stato: 'pronta', fase: null, fatto: md.totale, frase: null, cambiate: [n], nota, pronta_il: new Date().toISOString() });
    };
    const avanzaModifica = (md) => {
      if (!md || !md._t0 || !lavora(md)) return;
      const passati = Date.now() - md._t0;
      if (passati >= durataModifica) { finisciModifica(md); return; }
      const totale = Math.max(1, md.parti.length);
      const fatto = Math.min(totale - 1, Math.floor(passati / durataModifica * totale));
      Object.assign(md, { stato: 'in_preparazione', fase: 'scrittura', fatto, totale, frase: 'Riscrivo la parte ' + (md.parti[fatto] || 2) });
    };
    const avanzaModificheDi = (tipo, x) => { const md = x && modificaDi(tipo, x.id); if (md) avanzaModifica(md); };
    /** §28.5 Le parti a cui è legato un file: quelle cambiate, oppure (finché la modifica lavora) quelle chieste. */
    const partiLegate = (md, x) => {
      const titoli = new Map(tutteLeParti(md.tipo, x).map((q) => [q.n, q.titolo]));
      return (md.stato === 'pronta' ? md.cambiate : md.parti).map((n) => ({ n, titolo: titoli.get(n) || null }));
    };
    const fileDelle = (tipo, x) => {
      const tutti = Object.values(s.materiale).flat();
      const uscita = [];
      s.modifiche.filter((md) => md.tipo === tipo && md.oggetto_id === x.id && md.stato !== 'annullata').forEach((md) => (md._file || []).forEach((id) => {
        const f = tutti.find((y) => y.id === id);
        if (f) uscita.push({ materiale_id: id, titolo: f.titolo, modifica_id: md.id, stato: md.stato, parti: partiLegate(md, x) });
      }));
      return uscita;
    };
    /** §28.5 Le cose che un file ha cambiato. */
    const usatoPer = (id) => s.modifiche.filter((md) => md.stato !== 'annullata' && (md._file || []).includes(id)).map((md) => {
      const x = oggettoDi(md.tipo, md.oggetto_id);
      return x ? { tipo: md.tipo, id: x.id, titolo: x.titolo || x.argomento || 'Senza titolo', modifica_id: md.id, stato: md.stato, parti: partiLegate(md, x) } : null;
    }).filter(Boolean);
    const conUsato = (c) => Object.assign(c, { usato_per: usatoPer(c.id) });
    /** I campi in più di §28.3: l'ultima modifica, la versione da parte, le parti che si possono cambiare (e §28.5 i file). */
    const conModifiche = (tipo, x, c) => {
      const md = modificaDi(tipo, x.id);
      return Object.assign(c, { modifica: md ? senzaInterni(md) : null, versione_da_parte: x._vdp ? copia(x._vdp) : null, parti_modificabili: partiDi(tipo, x), file_delle_modifiche: fileDelle(tipo, x) });
    };
    const COSTO_PARTE = { lezione: 0.03, schema: 0.02, riassunto: 0.01, simulata: 0.01, mappa: 0.01 };
    /** Le regole di POST /api/modifiche e della stima: un errore [stato, dati] oppure quello che serve. */
    const leggiModifica = (c) => {
      const tipo = String(c.tipo || '');
      if (!LISTA[tipo]) return [422, { errore: 'Tipo sconosciuto.', codice: 'non_valido', campo: 'tipo' }];
      const x = oggettoDi(tipo, c.id);
      if (!x) return [404, { errore: 'Non c\'è più.', codice: 'non_trovato' }];
      avanzaModificheDi(tipo, x);
      const richiesta = String(c.richiesta || '').trim();
      if (!richiesta || richiesta.length > 600) return [422, { errore: 'Scrivi cosa vuoi cambiare, al massimo 600 caratteri.', codice: 'non_valido', campo: 'richiesta' }];
      const tutte = partiDi(tipo, x).map((q) => q.n);
      const parti = Array.isArray(c.parti) ? c.parti.map(Number) : [];
      if (parti.some((n) => !tutte.includes(n))) return [422, { errore: 'Scegli le parti tra quelle che ci sono.', codice: 'non_valido', campo: 'parti' }];
      const quante = parti.length || tutte.length || 1;
      // §28.5 I file aggiunti: materiale della stessa materia, non in errore.
      const ids = Array.from(new Set(Array.isArray(c.materiali) ? c.materiali.map(Number) : []));
      const suoi = s.materiale[x.materia_id] || [];
      if (ids.some((id) => !suoi.some((y) => y.id === id))) return [422, { errore: 'Uno dei file aggiunti non c\'è più: aggiungilo di nuovo.', codice: 'non_valido', campo: 'materiali' }];
      if (ids.some((id) => suoi.find((y) => y.id === id).stato === 'errore')) return [422, { errore: 'Uno dei file aggiunti non si è potuto leggere: toglilo e riprova.', codice: 'non_valido', campo: 'materiali' }];
      const conFile = ids.length ? 0.005 * ids.length : 0;
      const st = Object.assign(stimaStudio(Math.round((COSTO_PARTE[tipo] * quante + conFile) * 1000) / 1000, {}, 1 + Math.ceil(quante / 2), null), { fino_a: !parti.length });
      return { tipo, x, richiesta, parti, st, materiali: ids };
    };
    const pulisci = (t) => String(t == null ? '' : t).trim();
    /** §28.4: dal contenuto mandato contano solo i testi; le voci vuote si tolgono, un blocco senza testo sparisce. */
    const testiSchema = (orig, nuovo) => {
      const vecchie = (orig && orig.sezioni) || [];
      if (!nuovo || !Array.isArray(nuovo.sezioni) || nuovo.sezioni.length !== vecchie.length) return null;
      const fuori = copia(orig);
      fuori.sezioni.forEach((z, i) => {
        const nz = nuovo.sezioni[i] || {};
        if (typeof z.titolo === 'string' && typeof nz.titolo === 'string') z.titolo = pulisci(nz.titolo);
        (z.campi || []).forEach((k, j) => { const nk = (nz.campi || [])[j]; if (k && nk && typeof nk.valore === 'string') k.valore = pulisci(nk.valore); });
        z.blocchi = (z.blocchi || []).map((b, j) => {
          const nb = (nz.blocchi || [])[j];
          if (!nb || nb.tipo !== b.tipo) return b;
          for (const k of ['titolo', 'testo', 'termine', 'didascalia']) if (typeof b[k] === 'string' && typeof nb[k] === 'string') b[k] = pulisci(nb[k]);
          if (Array.isArray(b.voci) && Array.isArray(nb.voci)) b.voci = nb.voci.map(pulisci).filter(Boolean);
          if (Array.isArray(b.intestazione) && Array.isArray(nb.intestazione)) b.intestazione = b.intestazione.map((v, k) => (typeof nb.intestazione[k] === 'string' ? pulisci(nb.intestazione[k]) : v));
          if (Array.isArray(b.righe) && Array.isArray(nb.righe)) b.righe = b.righe.map((r, ri) => r.map((v, ci) => { const t = (nb.righe[ri] || [])[ci]; return typeof t === 'string' ? pulisci(t) : v; }));
          return b;
        }).filter((b) => {
          if (b.tipo === 'paragrafo' || b.tipo === 'prof') return !!pulisci(b.testo);
          if (b.tipo === 'punti' || b.tipo === 'passaggi') return (b.voci || []).length > 0;
          if (b.tipo === 'definizione') return !!(pulisci(b.termine) || pulisci(b.testo));
          return true;
        });
      });
      return fuori;
    };
    const contaParole = (c) => ((c && c.parti) || []).reduce((n, q) => n + (q.paragrafi || []).concat(q.punti || []).join(' ').split(/\s+/).filter(Boolean).length, 0);
    const titoloValido = (t) => { const x = String(t || '').replace(/\s+/g, ' ').trim(); return x && x.length <= 120 ? x : null; };
    const ERRORE_TITOLO = [422, { errore: 'Il titolo deve avere da 1 a 120 caratteri.', codice: 'non_valido', campo: 'titolo' }];

    const riassuntiDi = (x) => (x.stato === 'pronto' ? { stima_eur: 0.01, fatti: s.riassunti.filter((r) => r.schema_id === x.id).map((r) => ({ id: r.id, forma: r.forma, stato: r.stato })) } : null);
    const mappeDi = (x) => (x.stato === 'pronto' ? { stima_eur: 0.01, date_possibili: true, fatte: s.mappe.filter((r) => r.schema_id === x.id).map((r) => ({ id: r.id, tipo: r.tipo, stato: r.stato })) } : null);
    const schemaPerApi = (x) => conModifiche('schema', x, Object.assign(senzaInterni(x), { riassunti: riassuntiDi(x), mappe: mappeDi(x) }));
    const schemaInLista = (x) => Object.assign(senzaInterni(x), { contenuto: null, riassunti: null, mappe: null });
    const mappaPerApi = (r) => conModifiche('mappa', r, Object.assign(senzaInterni(r), { schema_cambiato: !!r.schema_cambiato }));
    const riassuntoPerApi = (r) => conModifiche('riassunto', r, Object.assign(senzaInterni(r), { schema_cambiato: !!r.schema_cambiato }));
    /** Le risposte attese e le correzioni si vedono solo a verifica corretta (contratto §21). */
    const simulataPerApi = (x) => conModifiche('simulata', x, senzaInterni(x));
    const lezionePerApi = (l) => conModifiche('lezione', l, senzaInterni(l));
    const perApi = { schema: schemaPerApi, riassunto: riassuntoPerApi, simulata: simulataPerApi, lezione: lezionePerApi, mappa: mappaPerApi };
    const simulataInLista = (x) => {
      const c = senzaInterni(x);
      delete c.domande;
      delete c.risposte;
      delete c.risultati;
      delete c.allegati;
      if (c.esito) c.esito = { punti: c.esito.punti, punti_totali: c.esito.punti_totali, voto_stimato: c.esito.voto_stimato, soglia: c.esito.soglia, da_rifare: c.esito.da_rifare };
      return c;
    };
    const bloccoImmagine = (x, n) => {
      for (const sez of (x.contenuto && x.contenuto.sezioni) || []) for (const b of sez.blocchi) if (b.tipo === 'immagine' && b.n === n) return b;
      return null;
    };
    const immaginiPer = (c) => ({ essenziale: 2, completo: 3, approfondito: 5 }[c.livello] || 3) + (/immagini/.test(String(c.indicazioni || '')) ? 8 : 0);
    const controllaStudio = (c) => {
      if (!Array.isArray(c.materiali) || !c.materiali.length) return [422, { errore: 'Scegli almeno un appunto o una verifica', codice: 'non_valido' }];
      if (String(c.indicazioni || '').trim().length > 600) return [422, { errore: 'Le indicazioni possono avere al massimo 600 caratteri.', codice: 'non_valido' }];
      return null;
    };
    const stimaStudio = (costo, c, minuti, immagini) => {
      const dopo = Math.round((s.spesa.speso_eur + costo) * 100) / 100;
      const consentita = dopo <= s.impostazioni.tetto_eur + 1e-9;
      const fuori = { costo_eur: costo, spesa_mese_eur: s.spesa.speso_eur, impegnato_eur: 0, tetto_eur: s.impostazioni.tetto_eur, dopo_eur: dopo, consentita, motivo: consentita ? null : 'Questo lavoro sforerebbe il tetto di ' + String(s.impostazioni.tetto_eur).replace('.', ',') + ' €.', si_azzera_il: s.spesa.si_azzera_il, minuti_preparazione: minuti };
      if (immagini != null) fuori.immagini = immagini;
      return fuori;
    };
    const tra = (data) => Math.round((new Date(data + 'T00:00:00') - new Date(s.oggi + 'T00:00:00')) / 86400000);
    const oggi = () => {
      const futuri = s.eventi.filter((e) => tra(e.data) >= 0).sort((a, b) => a.data.localeCompare(b.data));
      const lezioneDi = (e) => {
        const l = e && e.lezione_id ? s.lezioni.find((x) => x.id === e.lezione_id) : null;
        if (l) avanza(l);
        return l ? listaLezione(l) : null;
      };
      const schemaDi = (e) => {
        const tutti = e ? s.schemi.filter((x) => x.evento_id === e.id && x.stato !== 'annullato') : [];
        tutti.forEach(avanzaSchema);
        const x = tutti.filter((y) => y.stato === 'pronto').sort((a, b) => b.id - a.id)[0] || tutti.sort((a, b) => b.id - a.id)[0];
        return x ? schemaInLista(x) : null;
      };
      // Come il server 1.6.5: "Dopo la verifica" per una settimana, e fino a 30 giorni se Lectio aveva preparato qualcosa.
      const preparato = (e) => !!e.lezione_id || s.schemi.some((x) => x.evento_id === e.id && x.stato === 'pronto')
        || s.simulate.some((x) => x.evento_id === e.id && ['pronta', 'in_corso', 'in_correzione', 'corretta'].includes(x.stato));
      const ascoltate = s.lezioni.filter((l) => l.stato === 'pronta' && l.ascolto && l.ascolto.posizione_s > 0 && !l.ascolto.finita)
        .sort((a, b) => String(b.ascolto.aggiornato_il).localeCompare(String(a.ascolto.aggiornato_il)));
      // Come il server 1.11.0: tutte quelle del primo giorno con verifiche.
      const prossime = futuri.filter((e) => e.data === futuri[0].data)
        .map((p) => ({ evento: copia(p), materia: breve(materia(p.materia_id)), lezione: lezioneDi(p), schema: schemaDi(p), tra_giorni: tra(p.data) }));
      return {
        oggi: s.oggi,
        prossima: prossime[0] || null,
        prossime,
        riprendi: ascoltate[0] ? listaLezione(ascoltate[0]) : null,
        da_raccontare: s.eventi.filter((e) => tra(e.data) < 0 && tra(e.data) >= -30 && !e.esito && !e._nascosto && (tra(e.data) >= -7 || preparato(e))).map((e) => ({ evento: copia(e), materia: breve(materia(e.materia_id)) })),
        piu_avanti: futuri.slice(1, prossime.length + 4).map((e) => ({ evento: copia(e), materia: breve(materia(e.materia_id)), tra_giorni: tra(e.data) })),
        spesa: Object.assign(spesa(), { avviso: s.spesa.speso_eur >= 0.8 * s.spesa.tetto_eur }),
        lampo: { da_fare: s.lampo.filter((c) => c.per_verifica).length, minuti: Math.ceil(s.lampo.filter((c) => c.per_verifica).length * 20 / 60) },
        modalita_prova: false,
      };
    };

    function rotta(metodo, percorso, corpo) {
      const [p, q] = percorso.split('?');
      const qs = new URLSearchParams(q || '');
      let m;
      if (p === '/server/api/oggi') return [200, oggi()];
      if (p === '/server/api/salute') return [200, { ok: true, versione: '1.0.0', modalita_prova: false, testo: { stato: 'pronto', fornitore: 'mistral' }, voce_espressiva: { stato: 'pronta', fornitore: 'mistral' }, voce_gratis: { stato: 'pronta', fornitore: 'azure' }, mancano: [], coda: { lezioni_in_preparazione: 0 } }];
      if (p === '/server/api/materie' && metodo === 'GET') {
        return [200, copia(s.materie).sort((a, b) => a.nome.localeCompare(b.nome)).map((x) => {
          x.conteggi = Object.assign({}, x.conteggi, { schemi: s.schemi.filter((y) => y.materia_id === x.id).length, lampo: s.lampo.filter((y) => y.materia_id === x.id).length, simulate: s.simulate.filter((y) => y.materia_id === x.id).length });
          return Object.assign(x, { da_ripassare: daRipassare(x.id).length });
        })];
      }
      if ((m = /^\/server\/api\/materie\/(\d+)\/da_ripassare$/.exec(p))) return [200, daRipassare(Number(m[1]))];
      if ((m = /^\/server\/api\/lezioni\/(\d+)\/domande\/(\d+)\/risposta$/.exec(p)) && metodo === 'POST') {
        const l = s.lezioni.find((x) => x.id === Number(m[1]));
        const d = l && (l.domande || []).find((x) => x.id === Number(m[2]));
        if (!d) return [404, { errore: 'Questa domanda non c\'è più.', codice: 'non_trovato' }];
        const esito = corpo.saltata ? { esito: 'saltata', commento: null, mancava: [] } : correggi(d, corpo.testo);
        const r = Object.assign({ id: s.prossimoId++, domanda_id: d.id, punteggio: esito.esito === 'giusta' ? 1 : esito.esito === 'parziale' ? 0.5 : 0, risposta_attesa: d.risposta, costo_eur: 0, quando: new Date().toISOString() }, esito);
        d.mia_risposta = { testo: corpo.testo || '', esito: r.esito, commento: r.commento, mancava: r.mancava };
        s.ripassare = s.ripassare.filter((x) => !(x.lezione_id === l.id && x.domanda_id === d.id));
        if (r.esito !== 'giusta') s.ripassare.unshift({ domanda_id: d.id, lezione_id: l.id, lezione: l.argomento, testo: d.testo, esito: r.esito, commento: r.commento, quando: r.quando });
        return [200, r];
      }
      if (p === '/server/api/materie' && metodo === 'POST') {
        const nome = String(corpo.nome || '').trim();
        if (!nome) return [422, { errore: 'Scrivi il nome della materia.', codice: 'non_valido' }];
        if (s.materie.some((x) => x.nome.toLowerCase() === nome.toLowerCase())) return [409, { errore: 'C\'è già una materia con questo nome.', codice: 'conflitto' }];
        const nuova = { id: s.prossimoId++, nome, prof: corpo.prof || '', colore: corpo.colore || 'ambra', conteggi: { verifiche: 0, interrogazioni: 0, appunti: 0, lezioni: 0 }, centratura: null };
        s.materie.push(nuova);
        return [201, copia(nuova)];
      }
      if ((m = /^\/server\/api\/materie\/(\d+)$/.exec(p))) {
        const x = materia(m[1]);
        if (!x) return [404, { errore: 'Questa materia non c\'è più.', codice: 'non_trovato' }];
        if (metodo === 'PATCH') { Object.assign(x, corpo); return [200, copia(x)]; }
        if (metodo === 'DELETE') { s.materie = s.materie.filter((y) => y !== x); delete s.cartelle[x.id]; return [200, { ok: true }]; }
        return [200, copia(x)];
      }
      if ((m = /^\/server\/api\/materie\/(\d+)\/cartelle$/.exec(p))) {
        if (!materia(m[1])) return [404, { errore: 'Questa materia non c\'è più.', codice: 'non_trovato' }];
        if (metodo === 'POST') {
          const nome = nomeCartella(corpo.nome);
          const no = controllaNome(m[1], nome, null);
          if (no) return no;
          const c = { id: s.prossimoId++, materia_id: Number(m[1]), nome, creata_il: new Date().toISOString() };
          cartelleDi(m[1]).push(c);
          return [201, cartellaPerApi(c)];
        }
        return [200, cartelleDi(m[1]).slice().sort((a, b) => a.nome.localeCompare(b.nome, 'it', { sensitivity: 'base' })).map(cartellaPerApi)];
      }
      if ((m = /^\/server\/api\/cartelle\/(\d+)\/proposti$/.exec(p))) {
        const c = cartellaDi(m[1]);
        if (!c) return [404, { errore: 'Cartella non trovata.', codice: 'non_trovato' }];
        // In piccolo: il materiale pronto fuori dalle cartelle con una parola del nome della cartella nel titolo.
        const chiave = parole(c.nome).map(radice);
        const proposti = (s.materiale[c.materia_id] || []).filter((x) => x.stato === 'pronto' && x.cartella_id == null && chiave.some((w) => parole(x.titolo).map(radice).includes(w))).map((x) => x.id);
        return [200, { proposti }];
      }
      if ((m = /^\/server\/api\/cartelle\/(\d+)$/.exec(p))) {
        const c = cartellaDi(m[1]);
        if (!c) return [404, { errore: 'Cartella non trovata.', codice: 'non_trovato' }];
        if (metodo === 'PATCH') {
          const nome = nomeCartella(corpo.nome);
          const no = controllaNome(c.materia_id, nome, c.id);
          if (no) return no;
          c.nome = nome;
          return [200, cartellaPerApi(c)];
        }
        if (metodo === 'DELETE') {
          if (!corpo || corpo.conferma !== true) return [422, { errore: 'Per eliminare la cartella serve la conferma.', codice: 'non_valido', campo: 'conferma' }];
          const lista = s.materiale[c.materia_id] || [];
          const dentro = lista.filter((x) => x.cartella_id === c.id);
          if (corpo.con_i_file) s.materiale[c.materia_id] = lista.filter((x) => x.cartella_id !== c.id);
          else dentro.forEach((x) => metti(x, null));
          s.cartelle[c.materia_id] = cartelleDi(c.materia_id).filter((y) => y !== c);
          return [200, { ok: true, file_eliminati: corpo.con_i_file ? dentro.length : 0 }];
        }
        return [200, cartellaPerApi(c)];
      }
      if ((m = /^\/server\/api\/materie\/(\d+)\/sposta$/.exec(p)) && metodo === 'POST') {
        const lista = s.materiale[m[1]] || [];
        const ids = Array.isArray(corpo.materiali) ? corpo.materiali : [];
        if (!ids.length || ids.length > 500 || ids.some((i) => !lista.some((x) => x.id === i))) return [422, { errore: 'Scegli il materiale di questa materia.', codice: 'non_valido', campo: 'materiali' }];
        if (corpo.cartella_id != null && !cartellaDellaMateria(m[1], corpo.cartella_id)) return ERRORE_CARTELLA;
        for (const x of lista) if (ids.includes(x.id)) metti(x, corpo.cartella_id);
        return [200, { spostati: ids.length }];
      }
      if ((m = /^\/server\/api\/materie\/(\d+)\/scheda$/.exec(p))) {
        const sc = s.schede[m[1]] || {
          materia_id: Number(m[1]), aggiornata_il: null, basata_su: { verifiche: 0, interrogazioni: 0, esiti: 0 }, argomenti: [], tipi_domanda: [], cosa_corregge: [], cosa_premia: [], lunghezza_risposte: '', consigli: [], note_mie: '', stato: 'vuota',
          verifiche: { struttura: '', contesto: '', consegne: [], punti: '', punti_totali: null, sufficienza: null, regole_punti: [], difficolta: '', approfondimento: '', cosa_da: '', richieste: [] },
          interrogazioni: { inizio: '', andamento: '', durata: '', profondita: '', cosa_vuole: [], esempi: [] },
        };
        if (metodo === 'PUT') { s.schede[m[1]] = Object.assign(sc, corpo, { stato: sc.stato === 'vuota' ? 'pronta' : sc.stato }); return [200, copia(s.schede[m[1]])]; }
        return [200, copia(sc)];
      }
      if ((m = /^\/server\/api\/materie\/(\d+)\/scheda\/aggiorna$/.exec(p))) return [200, { ok: true }];
      if ((m = /^\/server\/api\/materie\/(\d+)\/materiale$/.exec(p))) {
        const lista = s.materiale[m[1]] || (s.materiale[m[1]] = []);
        if (metodo === 'POST') {
          // §27: con la cartella scelta da Andrea il file va lì; una cartella di un'altra materia → 422.
          if (corpo.cartella_id != null && !cartellaDellaMateria(m[1], corpo.cartella_id)) return ERRORE_CARTELLA;
          // §16.3: un titolo scritto da Andrea vale "utente"; senza titolo (o uguale al nome del file) vale "file".
          const nomeFile = corpo.nome_file || null;
          const daFile = nomeFile ? String(nomeFile).replace(/\.[^.]+$/, '').replace(/[_-]+/g, ' ').replace(/\s+/g, ' ').trim() : null;
          const scritto = String(corpo.titolo || '').replace(/\s+/g, ' ').trim();
          const titolo = scritto || daFile || (corpo.tipo === 'interrogazione' ? 'Interrogazione' : 'Appunti');
          const titoloDa = scritto && scritto !== daFile ? 'utente' : 'file';
          const nuovo = mat(s.prossimoId++, Number(m[1]), corpo.tipo || 'appunti', titolo.slice(0, 120), corpo.data || s.oggi, corpo.origine || (nomeFile ? 'file' : 'scritto'), nomeFile, titoloDa, String(corpo.testo || ''));
          nuovo.creato_il = new Date().toISOString();
          if (corpo.cartella_id != null) metti(nuovo, corpo.cartella_id);
          lista.unshift(nuovo);
          return [201, senzaTesto(nuovo)];
        }
        return [200, lista.map((y) => conUsato(senzaTesto(y)))];
      }
      if ((m = /^\/server\/api\/materie\/(\d+)\/suggeriti$/.exec(p))) return [200, suggerisci(s.materiale[m[1]] || [], qs.get('argomento') || '', s.cartelle[m[1]] || [])];
      if ((m = /^\/server\/api\/materiale\/(\d+)$/.exec(p))) {
        const tutti = Object.values(s.materiale).flat();
        const x = tutti.find((y) => y.id === Number(m[1]));
        if (!x) return [404, { errore: 'Questo materiale non c\'è più.', codice: 'non_trovato' }];
        if (metodo === 'DELETE') { s.materiale[x.materia_id] = s.materiale[x.materia_id].filter((y) => y !== x); return [200, { ok: true }]; }
        if (metodo === 'PATCH') {
          // §27: cartella_id (numero, o null = fuori) lo sposta; se il campo manca non cambia niente.
          const cambiaCartella = Object.prototype.hasOwnProperty.call(corpo, 'cartella_id');
          if (cambiaCartella && corpo.cartella_id != null && !cartellaDellaMateria(x.materia_id, corpo.cartella_id)) return ERRORE_CARTELLA;
          // §16.3: titolo 1-120 caratteri (spazi in più tolti), tipo tra quelli del contratto; il titolo diventa di Andrea.
          if (corpo.titolo != null) {
            const t = String(corpo.titolo).replace(/\s+/g, ' ').trim();
            if (!t || t.length > 120) return [422, { errore: 'Il titolo deve avere da 1 a 120 caratteri.', codice: 'non_valido', campo: 'titolo' }];
            x.titolo = t;
            x.titolo_da = 'utente';
          }
          if (corpo.tipo != null) {
            if (!['verifica', 'interrogazione', 'appunti', 'libro', 'altro'].includes(corpo.tipo)) return [422, { errore: 'Tipo di materiale sconosciuto.', codice: 'non_valido', campo: 'tipo' }];
            x.tipo = corpo.tipo;
          }
          if (cambiaCartella) metti(x, corpo.cartella_id);
          return [200, conUsato(senzaTesto(x))];
        }
        return [200, conUsato(Object.assign(copia(x), { testo: x.testo || 'Testo d\'esempio letto dal server per "' + x.titolo + '".' }))];
      }
      if (p === '/server/api/eventi' && metodo === 'GET') return [200, copia(s.eventi)];
      if ((m = /^\/server\/api\/materie\/(\d+)\/eventi$/.exec(p)) && metodo === 'POST') {
        const e = { id: s.prossimoId++, materia_id: Number(m[1]), tipo: corpo.tipo || 'scritta', argomento: corpo.argomento || '', data: corpo.data, esito: null, lezione_id: null };
        s.eventi.push(e);
        return [201, copia(e)];
      }
      if ((m = /^\/server\/api\/eventi\/(\d+)\/nascondi-racconto$/.exec(p)) && metodo === 'POST') {
        const e = s.eventi.find((x) => x.id === Number(m[1]));
        if (!e) return [404, { errore: 'Verifica o interrogazione non trovata.', codice: 'non_trovato' }];
        e._nascosto = true;
        return [200, { ok: true }];
      }
      // Come il server 1.4.6: quello che Lectio aveva preparato per la verifica, da spuntare in "Com'è andata".
      const previsteDi = (e) => {
        const gruppi = [];
        const l = e.lezione_id ? s.lezioni.find((x) => x.id === e.lezione_id) : null;
        const dl = l ? (l.domande || []).filter((d) => !d.tolta) : [];
        if (dl.length) gruppi.push({ fonte: 'lezione', id: l.id, voci: dl.map((d) => ({ chiave: 'domanda:' + d.id, testo: d.testo })) });
        // Come il server 1.6.3: gli argomenti di tutte le verifiche di prova, dalla più recente, ognuno una volta sola.
        const visti = new Set();
        const vs = [];
        let ultima = null;
        for (const x of s.simulate.filter((y) => y.evento_id === e.id && ['pronta', 'in_corso', 'in_correzione', 'corretta'].includes(y.stato)).sort((a, b) => b.id - a.id)) {
          ultima = ultima || x.id;
          for (const d of x.domande || []) {
            const t = String(d.argomento || String(d.testo || '').split(/(?<=[.?!:])\s/)[0]).trim();
            if (!t || visti.has(t.toLowerCase())) continue;
            visti.add(t.toLowerCase());
            vs.push({ chiave: 'simulata:' + x.id + ':' + d.n, testo: t });
          }
        }
        if (vs.length) gruppi.push({ fonte: 'simulata', id: ultima, voci: vs });
        const sc = s.schemi.filter((y) => y.evento_id === e.id && y.stato === 'pronto' && y.contenuto).sort((a, b) => b.id - a.id)[0];
        if (sc) {
          const sez = sc.contenuto.sezioni || [];
          const quadro = (z, i) => i === sez.length - 1 && sez.length > 1 && (z.blocchi || []).length === 1 && z.blocchi[0].tipo === 'tabella';
          const voci = sez.map((z, i) => (z.titolo && !quadro(z, i) ? { chiave: 'schema:' + sc.id + ':' + (i + 1), testo: z.titolo } : null)).filter(Boolean);
          if (voci.length) gruppi.push({ fonte: 'schema', id: sc.id, voci });
        }
        return gruppi;
      };
      if ((m = /^\/server\/api\/eventi\/(\d+)\/previste$/.exec(p)) && metodo === 'GET') {
        const e = s.eventi.find((x) => x.id === Number(m[1]));
        if (!e) return [404, { errore: 'Verifica o interrogazione non trovata.', codice: 'non_trovato' }];
        return [200, { gruppi: previsteDi(e), racconto: copia(e._racconto || null) }]; // 1.10.0: le risposte già salvate
      }
      // Come il server 1.6.6: senza niente di preparato, gli argomenti possibili e i tipi di domanda da spuntare.
      const TIPI_ESITO = { aperta: 'Domande aperte', definizione: 'Definizioni', date: 'Date', esercizio: 'Esercizi', vero_falso: 'Vero o falso', scelta_multipla: 'Crocette', risposta_multipla: 'Risposta multipla', collegamento: 'Collegamenti tra argomenti', traduzione: 'Traduzioni' };
      if ((m = /^\/server\/api\/eventi\/(\d+)\/proposte$/.exec(p)) && metodo === 'POST') {
        const e = s.eventi.find((x) => x.id === Number(m[1]));
        if (!e) return [404, { errore: 'Verifica o interrogazione non trovata.', codice: 'non_trovato' }];
        if (previsteDi(e).length) return [200, { voci: [], tipi: [] }];
        const lingua = /ingles|tedesc|frances|latin/i.test((materia(e.materia_id) || {}).nome || '');
        e._proposte = e._proposte || (lingua ? ['Present perfect e past simple', 'Verbi irregolari', 'Comparativi e superlativi', 'For e since', 'Vocabolario dei viaggi', 'Lettura e comprensione', 'Scrivere un\'email']
          : ['Le cause', 'I protagonisti', 'Le date principali', 'Le conseguenze', 'Il confronto tra le due parti', 'Le parole chiave']);
        return [200, {
          voci: e._proposte.map((t, i) => ({ chiave: 'proposta:' + (i + 1), testo: t })),
          tipi: e.tipo === 'orale' ? [] : Object.entries(TIPI_ESITO).filter(([k]) => k !== 'traduzione' || lingua).map(([k, t]) => ({ chiave: 'tipo:' + k, testo: t })),
        }];
      }
      if ((m = /^\/server\/api\/eventi\/(\d+)\/esito$/.exec(p))) {
        const e = s.eventi.find((x) => x.id === Number(m[1]));
        const tutte = corpo.voci_uscite || [];
        const proposte = tutte.filter((v) => /^proposta:/.test(v)).length;
        const voci = tutte.filter((v) => !/^(proposta|tipo):/.test(v));
        const valide = e ? new Set(previsteDi(e).flatMap((g) => g.voci.map((v) => v.chiave))) : new Set();
        if (voci.some((v) => !valide.has(v))) return [422, { errore: 'Alcune cose indicate non sono tra quelle preparate per questa verifica. Riapri la pagina e riprova.', codice: 'non_valido' }];
        const uscite = new Set([...(corpo.domande_uscite || []).map((x) => 'domanda:' + x), ...voci]).size;
        const domande = corpo.altre || String(corpo.altre_domande || '').split('\n').filter((r) => r.trim()).map((r) => ({ testo: r.trim(), tipo: null }));
        const altre = proposte + domande.length;
        const esito = { previste_uscite: uscite, totale_vere: uscite + altre, percentuale: uscite + altre ? Math.round(uscite / (uscite + altre) * 100) : 0 };
        if (e) {
          const nomi = new Map([...previsteDi(e).flatMap((g) => g.voci), ...((e._racconto || {}).scelte || [])].map((v) => [v.chiave, v.testo]));
          (e._proposte || []).forEach((t, i) => nomi.set('proposta:' + (i + 1), t));
          for (const [k, t] of Object.entries(TIPI_ESITO)) nomi.set('tipo:' + k, t);
          e._racconto = {
            scelte: tutte.map((v) => ({ chiave: v, testo: nomi.get(v) || v })), altre: domande, voto: corpo.voto || null,
            materiali: (s.materiale[e.materia_id] || []).filter((x) => (corpo.materiali || []).includes(x.id)).map((x) => ({ id: x.id, titolo: x.titolo, origine: x.origine })),
          };
        }
        if (e) e.esito = Object.assign({ voto: corpo.voto || null, tipi: tutte.filter((v) => /^tipo:/.test(v)), materiali: corpo.materiali || [] }, esito);
        return [200, esito];
      }
      if ((m = /^\/server\/api\/eventi\/(\d+)$/.exec(p))) {
        const e = s.eventi.find((x) => x.id === Number(m[1]));
        if (!e) return [404, { errore: 'Questa data non c\'è più.', codice: 'non_trovato' }];
        if (metodo === 'DELETE') { s.eventi = s.eventi.filter((x) => x !== e); return [200, { ok: true }]; }
        if (metodo === 'PATCH') Object.assign(e, corpo);
        return [200, copia(e)];
      }
      if (p === '/server/api/voci') return [200, copia(VOCI)];
      if (p === '/server/api/lezioni/stima') return controllaLezione(corpo || {}) || [200, stima(corpo || {})];
      if (p === '/server/api/spesa') return [200, spesa()];
      if (p === '/server/api/impostazioni') {
        if (metodo === 'PATCH') Object.assign(s.impostazioni, corpo);
        return [200, copia(s.impostazioni)];
      }
      if (p === '/server/api/gemini') return [200, { testo: TESTO_GEMINI, aggiornato_il: '2026-10-01T10:00:00+02:00' }];
      if (p === '/server/api/novita') return [200, []];
      if (p === '/server/api/lezioni' && metodo === 'GET') {
        s.lezioni.forEach(avanza);
        const id = Number(qs.get('materia_id')) || null;
        return [200, s.lezioni.filter((l) => !id || l.materia_id === id).map(listaLezione)];
      }
      if (p === '/server/api/lezioni' && metodo === 'POST') {
        const no = controllaLezione(corpo || {});
        if (no) return no;
        const st = stima(corpo || {});
        if (!st.consentita) return [402, { errore: st.motivo, codice: 'tetto_raggiunto' }];
        const l = {
          id: s.prossimoId++, materia_id: Number(corpo.materia_id), evento_id: corpo.evento_id || null, argomento: corpo.argomento || 'Lezione', durata_min: Number(corpo.durata_min) || 20, durata_s: null,
          voce: corpo.voce, domande_saltabili: corpo.domande_saltabili != null ? !!corpo.domande_saltabili : !!s.impostazioni.domande_saltabili,
          tipo: corpo.tipo || 'spiegazione', indicazioni: String(corpo.indicazioni || '').replace(/[ \t]+/g, ' ').trim(), materiali: Array.isArray(corpo.materiali) ? corpo.materiali.slice() : [], stato: 'in_coda', avanzamento: { fase: null, fatto: 0, totale: 0, frase: null }, costo_eur: 0, creata_il: new Date().toISOString(), pronta_il: null, errore: null, nota: null,
          ascolto: { posizione_s: 0, finita: false, aggiornato_il: null }, audio: null, _t0: Date.now(),
        };
        s.lezioni.unshift(l);
        return [201, listaLezione(l)];
      }
      if ((m = /^\/server\/api\/lezioni\/(\d+)$/.exec(p))) {
        const l = s.lezioni.find((x) => x.id === Number(m[1]));
        if (!l) return [404, { errore: 'Questa lezione non c\'è più.', codice: 'non_trovato' }];
        if (metodo === 'DELETE') { s.lezioni = s.lezioni.filter((x) => x !== l); return [200, { ok: true }]; }
        if (metodo === 'PATCH') { if (corpo.domande_saltabili != null) l.domande_saltabili = !!corpo.domande_saltabili; return [200, listaLezione(l)]; }
        avanza(l);
        avanzaModificheDi('lezione', l);
        return [200, lezionePerApi(l)];
      }
      if ((m = /^\/server\/api\/lezioni\/(\d+)\/ascolto$/.exec(p))) {
        const l = s.lezioni.find((x) => x.id === Number(m[1]));
        if (l) l.ascolto = { posizione_s: corpo.posizione_s, finita: !!corpo.finita, aggiornato_il: corpo.aggiornato_il || new Date().toISOString() };
        return [200, { ok: true }];
      }
      if ((m = /^\/server\/api\/lezioni\/(\d+)\/(annulla|riprova)$/.exec(p))) {
        const l = s.lezioni.find((x) => x.id === Number(m[1]));
        if (l && m[2] === 'annulla') l.stato = 'annullata';
        if (l && m[2] === 'riprova') { l.stato = 'in_coda'; l.errore = null; l._t0 = Date.now(); }
        return [200, l ? listaLezione(l) : {}];
      }
      // --- Schemi (§18) ---
      if (p === '/server/api/schemi/stima' && metodo === 'POST') return controllaStudio(corpo || {}) || [200, stimaStudio(0.08, corpo || {}, 4, immaginiPer(corpo || {}))];
      if (p === '/server/api/schemi' && metodo === 'GET') {
        s.schemi.forEach(avanzaSchema);
        const id = Number(qs.get('materia_id')) || null;
        return [200, s.schemi.filter((x) => !id || x.materia_id === id).map(schemaInLista)];
      }
      if (p === '/server/api/schemi' && metodo === 'POST') {
        const c = corpo || {};
        const no = controllaStudio(c);
        if (no) return no;
        if (!String(c.argomento || '').trim()) return [422, { errore: 'Scrivi l\'argomento.', codice: 'non_valido', campo: 'argomento' }];
        const st = stimaStudio(0.08, c, 4, 0);
        if (!st.consentita) return [402, { errore: st.motivo, codice: 'tetto_raggiunto' }];
        const x = { id: s.prossimoId++, materia_id: Number(c.materia_id), evento_id: c.evento_id || null, argomento: c.argomento, titolo: c.argomento, forma: c.forma || 'auto', livello: c.livello || 'completo', indicazioni: c.indicazioni || '', materiali: c.materiali.slice(), stato: 'in_coda', fase: null, fatto: 0, totale: 0, frase: null, errore: null, nota: null, stima_eur: st.costo_eur, creato_il: new Date().toISOString(), pronto_il: null, carte: 0, contenuto: null, _t0: Date.now() };
        s.schemi.unshift(x);
        return [201, schemaPerApi(x)];
      }
      if ((m = /^\/server\/api\/schemi\/(\d+)\/immagini\/(\d+)\/cambia$/.exec(p)) && metodo === 'POST') {
        const x = s.schemi.find((y) => y.id === Number(m[1]));
        const b = x && bloccoImmagine(x, Number(m[2]));
        if (!b) return [404, { errore: 'Questa immagine non c\'è più.', codice: 'non_trovato' }];
        if (b._cambiata) return [404, { errore: 'Non ne ho trovate altre.', codice: 'non_trovato' }];
        b._cambiata = true;
        b.didascalia = b.didascalia + ', un\'altra foto';
        return [200, schemaPerApi(x)];
      }
      if ((m = /^\/server\/api\/schemi\/(\d+)\/disegni\/(\d+)$/.exec(p)) && metodo === 'DELETE') {
        const x = s.schemi.find((y) => y.id === Number(m[1]));
        if (!x || !x.contenuto) return [404, { errore: 'Questo schema non c\'è più.', codice: 'non_trovato' }];
        for (const sez of x.contenuto.sezioni) sez.blocchi = sez.blocchi.filter((b) => !(b.tipo === 'disegno' && b.n === Number(m[2])));
        return [200, schemaPerApi(x)];
      }
      if ((m = /^\/server\/api\/schemi\/(\d+)\/immagini\/(\d+)$/.exec(p)) && metodo === 'DELETE') {
        const x = s.schemi.find((y) => y.id === Number(m[1]));
        if (!x || !x.contenuto) return [404, { errore: 'Questo schema non c\'è più.', codice: 'non_trovato' }];
        for (const sez of x.contenuto.sezioni) sez.blocchi = sez.blocchi.filter((b) => !(b.tipo === 'immagine' && b.n === Number(m[2])));
        return [200, schemaPerApi(x)];
      }
      if ((m = /^\/server\/api\/schemi\/(\d+)\/(annulla|riprova)$/.exec(p)) && metodo === 'POST') {
        const x = s.schemi.find((y) => y.id === Number(m[1]));
        if (!x) return [404, { errore: 'Questo schema non c\'è più.', codice: 'non_trovato' }];
        if (m[2] === 'annulla') { x.stato = 'annullato'; delete x._t0; } else { x.stato = 'in_coda'; x.errore = null; x._t0 = Date.now(); }
        return [200, schemaPerApi(x)];
      }
      if ((m = /^\/server\/api\/schemi\/(\d+)\/riassunti$/.exec(p))) {
        const x = s.schemi.find((y) => y.id === Number(m[1]));
        if (!x) return [404, { errore: 'Questo schema non c\'è più.', codice: 'non_trovato' }];
        if (metodo === 'GET') { s.riassunti.forEach(avanzaRiassunto); return [200, s.riassunti.filter((r) => r.schema_id === x.id).map(riassuntoPerApi)]; }
        if (x.stato !== 'pronto') return [409, { errore: 'Lo schema non è ancora pronto.', codice: 'conflitto' }];
        const forma = String((corpo || {}).forma || '');
        if (!['punti', 'discorsivo', 'misto'].includes(forma)) return [422, { errore: 'Forma sconosciuta.', codice: 'non_valido' }];
        const c = s.riassunti.find((r) => r.schema_id === x.id && r.forma === forma);
        if (c && c.stato !== 'errore') return [201, riassuntoPerApi(c)];
        const st = stimaStudio(0.01, {}, 1, 0);
        if (!st.consentita) return [402, { errore: st.motivo, codice: 'tetto_raggiunto' }];
        if (c) { c.stato = 'in_coda'; c.errore = null; c._t0 = Date.now(); return [201, riassuntoPerApi(c)]; }
        const r = { id: s.prossimoId++, schema_id: x.id, materia_id: x.materia_id, forma, titolo: x.titolo, stato: 'in_coda', frase: null, errore: null, nota: null, stima_eur: 0.01, creato_il: new Date().toISOString(), pronto_il: null, parole: 0, contenuto: null, _t0: Date.now() };
        s.riassunti.push(r);
        return [201, riassuntoPerApi(r)];
      }
      if ((m = /^\/server\/api\/schemi\/(\d+)$/.exec(p))) {
        const x = s.schemi.find((y) => y.id === Number(m[1]));
        if (!x) return [404, { errore: 'Questo schema non c\'è più.', codice: 'non_trovato' }];
        if (metodo === 'DELETE') { s.schemi = s.schemi.filter((y) => y !== x); return [200, { ok: true }]; }
        avanzaSchema(x);
        avanzaModificheDi('schema', x);
        return [200, schemaPerApi(x)];
      }
      // --- Mappe (§29) ---
      if ((m = /^\/server\/api\/schemi\/(\d+)\/mappe$/.exec(p))) {
        const x = s.schemi.find((y) => y.id === Number(m[1]));
        if (!x) return [404, { errore: 'Questo schema non c\'è più.', codice: 'non_trovato' }];
        if (metodo === 'GET') { s.mappe.forEach(avanzaMappa); return [200, s.mappe.filter((r) => r.schema_id === x.id).map(mappaPerApi)]; }
        if (x.stato !== 'pronto') return [409, { errore: 'Questo schema non è ancora pronto.', codice: 'conflitto' }];
        const tipo = String((corpo || {}).tipo || '');
        if (!['date', 'concetti'].includes(tipo)) return [422, { errore: 'Tipo sconosciuto.', codice: 'non_valido', campo: 'tipo' }];
        const c = s.mappe.find((r) => r.schema_id === x.id && r.tipo === tipo);
        if (c && c.stato !== 'errore') return [201, mappaPerApi(c)];
        const st = stimaStudio(0.01, {}, 1, 0);
        if (!st.consentita) return [402, { errore: st.motivo, codice: 'tetto_raggiunto' }];
        if (c) { c.stato = 'in_coda'; c.errore = null; c._t0 = Date.now(); return [201, mappaPerApi(c)]; }
        const r = { id: s.prossimoId++, schema_id: x.id, materia_id: x.materia_id, tipo, titolo: x.titolo, stato: 'in_coda', frase: null, errore: null, nota: null, stima_eur: 0.01, creato_il: new Date().toISOString(), pronto_il: null, elementi: 0, contenuto: null, _t0: Date.now() };
        s.mappe.push(r);
        return [201, mappaPerApi(r)];
      }
      if ((m = /^\/server\/api\/mappe\/(\d+)\/riprova$/.exec(p)) && metodo === 'POST') {
        const r = s.mappe.find((y) => y.id === Number(m[1]));
        if (!r) return [404, { errore: 'Questa mappa non c\'è più.', codice: 'non_trovato' }];
        r.stato = 'in_coda'; r.errore = null; r._t0 = Date.now();
        return [200, mappaPerApi(r)];
      }
      if ((m = /^\/server\/api\/mappe\/(\d+)$/.exec(p))) {
        const r = s.mappe.find((y) => y.id === Number(m[1]));
        if (!r) return [404, { errore: 'Questa mappa non c\'è più.', codice: 'non_trovato' }];
        if (metodo === 'DELETE') { s.mappe = s.mappe.filter((y) => y !== r); return [200, { ok: true }]; }
        avanzaMappa(r);
        avanzaModificheDi('mappa', r);
        return [200, mappaPerApi(r)];
      }
      if ((m = /^\/server\/api\/mappe\/(\d+)\/testo$/.exec(p)) && metodo === 'PUT') {
        const r = s.mappe.find((y) => y.id === Number(m[1]));
        if (!r) return [404, { errore: 'Questa mappa non c\'è più.', codice: 'non_trovato' }];
        avanzaModificheDi('mappa', r);
        if (r.stato !== 'pronta' || lavora(modificaDi('mappa', r.id))) return [409, { errore: 'Adesso non si può correggere.', codice: 'conflitto' }];
        const titolo = titoloValido((corpo || {}).titolo);
        if (!titolo) return ERRORE_TITOLO;
        const nuovo = (corpo || {}).contenuto || {};
        const chiave = r.tipo === 'date' ? 'eventi' : 'concetti';
        const vecchi = (r.contenuto && r.contenuto[chiave]) || [];
        if (!Array.isArray(nuovo[chiave]) || nuovo[chiave].length !== vecchi.length) return [422, { errore: 'I pezzi della mappa non tornano.', codice: 'non_valido', campo: 'contenuto' }];
        mettiDaParte('mappa', r, 'a_mano', null);
        r.titolo = titolo;
        const c = copia(r.contenuto);
        const campi = r.tipo === 'date' ? ['data', 'cosa', 'spiegazione'] : ['testo', 'frase', 'verbo', 'spiegazione'];
        c[chiave].forEach((v, i) => { const n = nuovo[chiave][i] || {}; for (const k of campi) if (typeof n[k] === 'string' && pulisci(n[k])) v[k] = pulisci(n[k]); });
        (c.collegamenti || []).forEach((v, i) => { const n = (nuovo.collegamenti || [])[i] || {}; if (typeof n.verbo === 'string') v.verbo = pulisci(n.verbo) || null; });
        if (typeof nuovo.domanda === 'string' && 'domanda' in c) c.domanda = pulisci(nuovo.domanda) || null;
        r.contenuto = c;
        return [200, mappaPerApi(r)];
      }
      // --- Riassunti (§26) ---
      if ((m = /^\/server\/api\/riassunti\/(\d+)\/riprova$/.exec(p)) && metodo === 'POST') {
        const r = s.riassunti.find((y) => y.id === Number(m[1]));
        if (!r) return [404, { errore: 'Questo riassunto non c\'è più.', codice: 'non_trovato' }];
        r.stato = 'in_coda'; r.errore = null; r._t0 = Date.now();
        return [200, riassuntoPerApi(r)];
      }
      if ((m = /^\/server\/api\/riassunti\/(\d+)$/.exec(p))) {
        const r = s.riassunti.find((y) => y.id === Number(m[1]));
        if (!r) return [404, { errore: 'Questo riassunto non c\'è più.', codice: 'non_trovato' }];
        if (metodo === 'DELETE') { s.riassunti = s.riassunti.filter((y) => y !== r); return [200, { ok: true }]; }
        avanzaRiassunto(r);
        avanzaModificheDi('riassunto', r);
        return [200, riassuntoPerApi(r)];
      }
      // --- Modifiche dopo (§28) ---
      if (p === '/server/api/modifiche/stima' && metodo === 'POST') {
        const v = leggiModifica(corpo || {});
        return Array.isArray(v) ? v : [200, v.st];
      }
      if (p === '/server/api/modifiche' && metodo === 'POST') {
        const v = leggiModifica(corpo || {});
        if (Array.isArray(v)) return v;
        if (!modificabile(v.tipo, v.x) || lavora(modificaDi(v.tipo, v.x.id))) return [409, { errore: 'Adesso non si può modificare: aspetta che finisca quello che sta facendo.', codice: 'conflitto' }];
        if (!v.st.consentita) return [402, { errore: v.st.motivo, codice: 'tetto_raggiunto' }];
        const md = {
          id: s.prossimoId++, tipo: v.tipo, oggetto_id: v.x.id, materia_id: v.x.materia_id, richiesta: v.richiesta, parti: v.parti, stato: 'in_coda', fase: null, fatto: 0,
          totale: Math.max(1, v.parti.length), frase: null, errore: null, nota: null, cambiate: [], stima_eur: v.st.costo_eur, creata_il: new Date().toISOString(), pronta_il: null, _t0: Date.now(),
          _file: v.materiali,
        };
        s.modifiche.push(md);
        return [201, senzaInterni(md)];
      }
      if (p === '/server/api/modifiche' && metodo === 'GET') {
        s.modifiche.forEach(avanzaModifica);
        const attive = qs.get('attive') === '1';
        return [200, s.modifiche.filter((md) => !attive || lavora(md)).map(senzaInterni)];
      }
      if ((m = /^\/server\/api\/modifiche\/(\d+)\/(annulla|riprova)$/.exec(p)) && metodo === 'POST') {
        const md = s.modifiche.find((y) => y.id === Number(m[1]));
        if (!md) return [404, { errore: 'Questa modifica non c\'è più.', codice: 'non_trovato' }];
        avanzaModifica(md);
        if (m[2] === 'annulla') {
          if (!lavora(md) && md.stato !== 'errore') return [409, { errore: 'Questa modifica è già finita.', codice: 'conflitto' }];
          md.stato = 'annullata';
          delete md._t0;
        } else {
          if (md.stato !== 'errore') return [409, { errore: 'Questa modifica non è ferma.', codice: 'conflitto' }];
          Object.assign(md, { stato: 'in_coda', errore: null, _t0: Date.now() });
        }
        return [200, senzaInterni(md)];
      }
      if ((m = /^\/server\/api\/modifiche\/(\d+)$/.exec(p))) {
        const md = s.modifiche.find((y) => y.id === Number(m[1]));
        if (!md) return [404, { errore: 'Questa modifica non c\'è più.', codice: 'non_trovato' }];
        avanzaModifica(md);
        return [200, senzaInterni(md)];
      }
      if ((m = /^\/server\/api\/(lezioni|schemi|riassunti|simulate|mappe)\/(\d+)\/scambia-versione$/.exec(p)) && metodo === 'POST') {
        const tipo = { lezioni: 'lezione', schemi: 'schema', riassunti: 'riassunto', simulate: 'simulata', mappe: 'mappa' }[m[1]];
        const x = oggettoDi(tipo, m[2]);
        if (!x) return [404, { errore: 'Non c\'è più.', codice: 'non_trovato' }];
        avanzaModificheDi(tipo, x);
        if (!x._vdp || !x._prima) return [409, { errore: 'Non c\'è una versione messa da parte.', codice: 'conflitto' }];
        if (lavora(modificaDi(tipo, x.id))) return [409, { errore: 'Aspetta che finisca la modifica.', codice: 'conflitto' }];
        scambiaVersione(tipo, x);
        if (tipo === 'schema') schemaCambiato(x.id);
        return [200, perApi[tipo](x)];
      }
      if ((m = /^\/server\/api\/schemi\/(\d+)\/testo$/.exec(p)) && metodo === 'PUT') {
        const x = s.schemi.find((y) => y.id === Number(m[1]));
        if (!x) return [404, { errore: 'Questo schema non c\'è più.', codice: 'non_trovato' }];
        avanzaModificheDi('schema', x);
        if (x.stato !== 'pronto' || lavora(modificaDi('schema', x.id))) return [409, { errore: 'Adesso non si può correggere.', codice: 'conflitto' }];
        const titolo = titoloValido((corpo || {}).titolo);
        if (!titolo) return ERRORE_TITOLO;
        const nuovo = testiSchema(x.contenuto, (corpo || {}).contenuto);
        if (!nuovo) return [422, { errore: 'La forma dello schema non torna.', codice: 'non_valido', campo: 'contenuto' }];
        mettiDaParte('schema', x, 'a_mano', null);
        x.titolo = titolo;
        x.contenuto = nuovo;
        schemaCambiato(x.id);
        return [200, schemaPerApi(x)];
      }
      if ((m = /^\/server\/api\/riassunti\/(\d+)\/testo$/.exec(p)) && metodo === 'PUT') {
        const r = s.riassunti.find((y) => y.id === Number(m[1]));
        if (!r) return [404, { errore: 'Questo riassunto non c\'è più.', codice: 'non_trovato' }];
        avanzaModificheDi('riassunto', r);
        if (r.stato !== 'pronto' || lavora(modificaDi('riassunto', r.id))) return [409, { errore: 'Adesso non si può correggere.', codice: 'conflitto' }];
        const titolo = titoloValido((corpo || {}).titolo);
        if (!titolo) return ERRORE_TITOLO;
        const nuove = (corpo || {}).contenuto && corpo.contenuto.parti;
        const vecchie = (r.contenuto && r.contenuto.parti) || [];
        if (!Array.isArray(nuove) || nuove.length !== vecchie.length) return [422, { errore: 'Le parti del riassunto non tornano.', codice: 'non_valido', campo: 'contenuto' }];
        mettiDaParte('riassunto', r, 'a_mano', null);
        r.titolo = titolo;
        r.contenuto = Object.assign({}, r.contenuto, {
          parti: vecchie.map((v, i) => {
            const n = nuove[i] || {};
            return {
              titolo: typeof v.titolo === 'string' && typeof n.titolo === 'string' ? pulisci(n.titolo) : v.titolo,
              paragrafi: (Array.isArray(n.paragrafi) ? n.paragrafi : v.paragrafi || []).map(pulisci).filter(Boolean),
              punti: (Array.isArray(n.punti) ? n.punti : v.punti || []).map(pulisci).filter(Boolean),
            };
          }),
        });
        r.parole = contaParole(r.contenuto);
        return [200, riassuntoPerApi(r)];
      }
      // --- Non ho capito (§19) ---
      if (p === '/server/api/chiarimenti' && metodo === 'POST') {
        const c = corpo || {};
        const domanda = String(c.domanda || '');
        const passaggio = c.passaggio || 'Il principato tiene in piedi le istituzioni della Repubblica, ma il potere vero è suo.';
        const trovato = !/marte|astronomia|pianeti/i.test(domanda);
        const r = {
          id: s.prossimoId++, passaggio, domanda, trovato, costo_eur: 0.002, quando: new Date().toISOString(),
          risposta: trovato ? 'In pratica Augusto lascia in piedi il senato e le altre cariche, così sembra che non sia cambiato niente. Ma decide lui: comanda i soldati e sceglie chi governa le province.' : 'Nei tuoi documenti non si parla di questo. Trovi solo la storia di Roma da Augusto a Nerone.',
          fonti: trovato ? [copia(FONTI.B1), copia(FONTI.A1)] : [],
        };
        s.chiarimenti.unshift(r);
        return [200, copia(r)];
      }
      if (p === '/server/api/chiarimenti') return [200, copia(s.chiarimenti).slice(0, 50)];
      // --- Ripasso lampo (§20) ---
      if (p === '/server/api/lampo' && metodo === 'GET') {
        const id = Number(qs.get('materia_id')) || null;
        const limite = Number(qs.get('limite')) || 12;
        const solo = qs.get('solo_verifiche') === 'true';
        const da = s.lampo.filter((c) => (!id || c.materia_id === id) && (!solo || c.per_verifica));
        return [200, { carte: copia(da).slice(0, limite).map((c) => { delete c.per_verifica; return c; }), da_fare: da.length, domani: s.lampo_domani }];
      }
      if ((m = /^\/server\/api\/lampo\/(\d+)$/.exec(p))) {
        const c = s.lampo.find((y) => y.id === Number(m[1]));
        if (!c) return [404, { errore: 'Questa scheda non c\'è più.', codice: 'non_trovato' }];
        s.lampo = s.lampo.filter((y) => y !== c);
        if (metodo === 'DELETE') return [200, { ok: true }];
        return [200, { scatola: c.scatola + 1, prossima: s.oggi, da_fare: s.lampo.filter((y) => y.materia_id === c.materia_id).length }];
      }
      // --- Verifica simulata (§21) ---
      if (p === '/server/api/simulate/stima' && metodo === 'POST') return controllaStudio(corpo || {}) || [200, stimaStudio(0.03, corpo || {}, 2, null)];
      if (p === '/server/api/simulate' && metodo === 'GET') {
        s.simulate.forEach(avanzaSimulata);
        const id = Number(qs.get('materia_id')) || null;
        return [200, s.simulate.filter((x) => !id || x.materia_id === id).map(simulataInLista)];
      }
      if (p === '/server/api/simulate' && metodo === 'POST') {
        const c = corpo || {};
        const no = controllaStudio(c);
        if (no) return no;
        if (!String(c.argomento || '').trim()) return [422, { errore: 'Scrivi l\'argomento.', codice: 'non_valido', campo: 'argomento' }];
        const st = stimaStudio(0.03, c, 2, null);
        if (!st.consentita) return [402, { errore: st.motivo, codice: 'tetto_raggiunto' }];
        const x = { id: s.prossimoId++, materia_id: Number(c.materia_id), evento_id: c.evento_id || null, argomento: c.argomento, titolo: 'Verifica su ' + c.argomento, minuti: Number(c.minuti) || 50, materiali: c.materiali.slice(), indicazioni: c.indicazioni || '', stato: 'in_coda', fase: null, fatto: 0, totale: 0, frase: null, errore: null, nota: null, stima_eur: st.costo_eur, creata_il: new Date().toISOString(), iniziata_il: null, consegnata_il: null, domande: [], risposte: {}, esito: null, _t0: Date.now() };
        s.simulate.unshift(x);
        return [201, simulataPerApi(x)];
      }
      // §21.1 Foto o file aggiunti a una risposta: 4 per domanda, solo a verifica pronta o in corso.
      if ((m = /^\/server\/api\/simulate\/(\d+)\/allegati(?:\/([A-Za-z0-9_-]+))?$/.exec(p)) && (metodo === 'POST' || metodo === 'DELETE')) {
        const x = s.simulate.find((y) => y.id === Number(m[1]));
        if (!x) return [404, { errore: 'Questa verifica non c\'è più.', codice: 'non_trovato' }];
        if (x.stato !== 'pronta' && x.stato !== 'in_corso') return [409, { errore: 'Questa verifica è già stata consegnata.', codice: 'conflitto' }];
        x.allegati = x.allegati || {};
        if (metodo === 'DELETE') {
          for (const k of Object.keys(x.allegati)) x.allegati[k] = x.allegati[k].filter((a) => a.id !== m[2]);
          return [200, { ok: true }];
        }
        const c = corpo || {};
        const n = String(Number(c.n) || '');
        if (!(x.domande || []).some((d) => String(d.n) === n)) return [422, { errore: 'Questa domanda non c\'è nella verifica.', codice: 'non_valido', campo: 'n' }];
        const nome = String(c.nome || '');
        const est = (nome.match(/\.[^.]+$/) || [''])[0].toLowerCase();
        if (!['.jpg', '.jpeg', '.png', '.webp', '.heic', '.heif', '.pdf'].includes(est)) return [422, { errore: 'Questo tipo di file non lo leggo. Usa una foto JPG, PNG, WEBP o HEIC, oppure un PDF.', codice: 'non_valido', campo: 'file' }];
        const lista = x.allegati[n] || [];
        if (lista.length >= 4) return [422, { errore: 'Al massimo 4 file per domanda.', codice: 'non_valido', campo: 'file' }];
        const nuovo = { id: 'a' + (s.prossimoId++), nome: /\.hei[cf]$/.test(est) ? nome.replace(/\.[^.]+$/, '.jpg') : nome, tipo: est === '.pdf' ? 'pdf' : 'foto' };
        x.allegati[n] = lista.concat(nuovo);
        return [201, nuovo];
      }
      if ((m = /^\/server\/api\/simulate\/(\d+)\/(annulla|riprova|consegna)$/.exec(p)) && metodo === 'POST') {
        const x = s.simulate.find((y) => y.id === Number(m[1]));
        if (!x) return [404, { errore: 'Questa verifica non c\'è più.', codice: 'non_trovato' }];
        if (m[2] === 'annulla') { x.stato = 'annullata'; delete x._t0; }
        if (m[2] === 'riprova') { x.stato = x.consegnata_il ? 'in_correzione' : 'in_coda'; x.errore = null; x._t0 = Date.now(); }
        if (m[2] === 'consegna') {
          if (x.stato !== 'pronta' && x.stato !== 'in_corso') return [409, { errore: 'Questa verifica non si può più consegnare.', codice: 'conflitto' }];
          x.stato = 'in_correzione'; x.consegnata_il = new Date().toISOString(); x._t0 = Date.now();
        }
        return [200, simulataPerApi(x)];
      }
      if ((m = /^\/server\/api\/simulate\/(\d+)$/.exec(p))) {
        const x = s.simulate.find((y) => y.id === Number(m[1]));
        if (!x) return [404, { errore: 'Questa verifica non c\'è più.', codice: 'non_trovato' }];
        if (metodo === 'DELETE') { s.simulate = s.simulate.filter((y) => y !== x); return [200, { ok: true }]; }
        if (metodo === 'PATCH') {
          if (x.stato !== 'pronta' && x.stato !== 'in_corso') return [409, { errore: 'Questa verifica è già stata consegnata.', codice: 'conflitto' }];
          Object.assign(x.risposte, (corpo || {}).risposte || {});
          // §21.1: i campi del risultato, domanda per domanda come le risposte.
          if ((corpo || {}).risultati) x.risultati = Object.assign({}, x.risultati || {}, corpo.risultati);
          if ((corpo || {}).iniziata && x.stato === 'pronta') { x.stato = 'in_corso'; x.iniziata_il = new Date().toISOString(); }
          return [200, simulataPerApi(x)];
        }
        avanzaSimulata(x);
        avanzaModificheDi('simulata', x);
        return [200, simulataPerApi(x)];
      }
      // Il programma, in esempio: niente scaricamenti e niente tasti; il lettore usa un orologio finto.
      if (p === '/locale/stato') return [200, { abbinato: true, server: 'https://lectio.esempio.ts.net', versione: '1.0.0', tutorial_visto: true, tutorial_novita_visto: true, tema: 'sistema', in_preparazione: false, scaricate: [12, 10], byte_scaricate: 18696000, aggiornamento: { attivo: false } }];
      if ((m = /^\/locale\/lezioni\/(\d+)\/scarica$/.exec(p))) return [200, { ok: true, url: null, finto: true, byte: 0 }];
      if ((m = /^\/locale\/lezioni\/(\d+)\/scaricamento$/.exec(p))) return [200, { in_corso: false, percentuale: 100, scaricata: true }];
      if (p === '/locale/lezioni/scaricate') return [200, { lezioni: [{ id: 12, byte: 9496000 }, { id: 10, byte: 9200000 }], byte: 18696000 }];
      if (p === '/locale/salva-pdf' || p === '/locale/stampa-pdf') return [200, { ok: true, id: 1, nome: (corpo || {}).nome || 'Lectio.pdf' }];
      if (p.startsWith('/locale/')) return [200, { ok: true }];
      return [404, { errore: 'Nell\'esempio questa parte non c\'è.', codice: 'non_trovato' }];
    }

    return {
      stato: s,
      richiesta(metodo, percorso, corpo) {
        s.chiamate.push(metodo + ' ' + percorso);
        const [stato, dati] = rotta(metodo, percorso, corpo === undefined ? {} : copia(corpo) || {});
        return { stato, dati: copia(dati) };
      },
    };
  }

  return { crea, OGGI, TESTO_GEMINI, immagine };
});
