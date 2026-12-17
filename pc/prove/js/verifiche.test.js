// Le verifiche (PC 1.6.1, docs/aspetto.md §8 e §47): Com'è andata con le opzioni anche senza niente di preparato, i file
// della verifica corretta insieme al racconto, e le verifiche che si cambiano e si eliminano. Dati solo finti.
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const B = require('./banco.js');

const opz = { skip: B.SENZA_JSDOM };
test.afterEach(() => B.chiudiTutte());

async function apri(hash, prepara) {
  const s = B.server({});
  if (prepara) prepara(s);
  const p = await B.pagina(s, { hash: hash || '#oggi' });
  await p.aspetta(() => p.q('.scorre .pagina'));
  return p;
}
const azione = (p, nome) => p.q('[data-azione="' + nome + '"]');
const query = (c) => new URLSearchParams(c.percorso.split('?')[1]);
/** La verifica di Inglese (id 4) senza lezione né schema, il giorno stesso. */
const niente = (s) => { const e = s.esempio.stato.eventi.find((x) => x.id === 4); e.lezione_id = null; e.data = '2026-10-27'; };
const file = (p, nome, testo) => new p.w.File([testo || 'contenuto'], nome);
const pillola = (p, testo) => p.tutti('.opzioni-esito .nl-pillola').find((b) => b.textContent === testo);

// --- Le opzioni --------------------------------------------------------------------------------------------

test('senza niente di preparato: argomenti e tipi da spuntare, il campo è solo Altro, il voto c\'è anche il giorno stesso', opz, async () => {
  const p = await apri('#racconta/4', niente);
  await p.aspetta(() => pillola(p, 'Verbi irregolari'));
  assert.equal(p.s.chiamate('POST', '/server/api/eventi/4/proposte').length, 1);
  assert.match(p.testo(), /Cosa è uscito/);
  assert.match(p.testo(), /Tipo di domande/);
  assert.ok(pillola(p, 'Traduzioni') && pillola(p, 'Vero o falso'));
  assert.equal(p.q('label[for="altre-domande"]').textContent, 'Altro');
  p.clic(pillola(p, 'Verbi irregolari'));
  p.clic(pillola(p, 'For e since'));
  p.clic(pillola(p, 'For e since')); // ci ha ripensato
  p.clic(pillola(p, 'Vero o falso'));
  assert.equal(pillola(p, 'Verbi irregolari').getAttribute('aria-pressed'), 'true');
  assert.equal(pillola(p, 'For e since').getAttribute('aria-pressed'), 'false');
  p.scrivi(p.q('#voto'), '8');
  p.clic(azione(p, 'salva-esito'));
  await p.aspetta(() => /Ho aggiornato la scheda del prof/.test(p.testo()));
  const corpo = p.s.chiamate('POST', '/server/api/eventi/4/esito')[0].corpo;
  assert.deepEqual(corpo.voci_uscite, ['proposta:2', 'tipo:vero_falso']);
  assert.equal(corpo.voto, '8');
  assert.deepEqual(corpo.materiali, []);
  assert.equal(p.q('.anello'), null); // niente "0 di 2 previste"
});

test('le opzioni non arrivano: si dice e si riprova, intanto il resto della pagina c\'è; Salva a vuoto non parte', opz, async () => {
  let giri = 0;
  const p = await apri('#racconta/4', (s) => {
    niente(s);
    s.risposta = (m, percorso) => (percorso.endsWith('/proposte') && ++giri === 1 ? [504, { errore: 'Il server ci sta mettendo troppo.', codice: 'lento' }] : undefined);
  });
  await p.aspetta(() => /ci sta mettendo troppo/.test(p.testo()));
  assert.ok(p.q('#altre-domande') && azione(p, 'allega-verifica'));
  p.clic(azione(p, 'salva-esito'));
  await p.aspetta(() => /Spunta cosa è uscito o allega la verifica/.test(p.testo()));
  assert.equal(p.s.chiamate('POST', '/server/api/eventi/4/esito').length, 0);
  p.clic(p.tutti('.opzioni-esito button').find((b) => /Riprova/.test(b.textContent)));
  await p.aspetta(() => pillola(p, 'Verbi irregolari'));
});

test('con lo schema o la lezione si spunta quello che c\'era: niente proposte', opz, async () => {
  const p = await apri('#racconta/4');
  await p.aspetta(() => p.q('.domande-esito label'));
  assert.equal(p.s.chiamate('POST', '/server/api/eventi/4/proposte').length, 0);
  assert.equal(p.q('.opzioni-esito'), null);
  assert.ok(azione(p, 'allega-verifica'));
});

// --- La verifica corretta -----------------------------------------------------------------------------------

test('la verifica corretta: si allega, si toglie, parte con Salva come verifica del giorno giusto', opz, async () => {
  const p = await apri('#racconta/4', niente);
  await p.aspetta(() => pillola(p, 'Verbi irregolari') && p.A.fileRacconto);
  p.A.suFileTrascinati([file(p, 'pagina1.jpg'), file(p, 'appunti.pdf'), file(p, 'pagina2.jpg')]);
  await p.aspetta(() => p.tutti('.riga-file').length === 3);
  assert.equal(p.s.chiamate('POST', '/locale/carica').length, 0); // scelti, non ancora mandati
  assert.match(p.testo(), /circa 0,4 cent a foto/);
  p.clic(p.tutti('.riga-file [data-azione="togli-file"]')[1]);
  assert.deepEqual(p.tutti('.riga-file .nome-file').map((x) => x.textContent), ['pagina1.jpg', 'pagina2.jpg']);
  p.clic(azione(p, 'salva-esito'));
  await p.aspetta(() => /Leggo la verifica e aggiorno la scheda del prof/.test(p.testo()));
  const mandati = p.s.chiamate('POST', '/locale/carica');
  assert.deepEqual(mandati.map((c) => query(c).get('nome')), ['pagina1.jpg', 'pagina2.jpg']);
  assert.ok(mandati.every((c) => query(c).get('tipo') === 'verifica' && query(c).get('data') === '2026-10-27' && query(c).get('materia_id') === '4'));
  const corpo = p.s.chiamate('POST', '/server/api/eventi/4/esito')[0].corpo;
  assert.equal(corpo.materiali.length, 2);
  p.clic(azione(p, 'vedi-scheda'));
  await p.aspetta(() => p.w.location.hash === '#materia/4/prof');
});

test('un file non arriva: niente va perso, Salva rimanda solo quello', opz, async () => {
  let rotto = true;
  const p = await apri('#racconta/4', (s) => {
    niente(s);
    s.risposta = (m, percorso) => (percorso.startsWith('/locale/carica') && percorso.includes('due.jpg') && rotto ? [503, { errore: 'Il file non è arrivato al server di casa.', codice: 'rete' }] : undefined);
  });
  await p.aspetta(() => pillola(p, 'Verbi irregolari') && p.A.fileRacconto);
  p.clic(pillola(p, 'Verbi irregolari'));
  p.A.fileRacconto([file(p, 'uno.jpg'), file(p, 'due.jpg')]);
  await p.aspetta(() => p.tutti('.riga-file').length === 2);
  p.clic(azione(p, 'salva-esito'));
  await p.aspetta(() => /Non tutti i file sono arrivati/.test(p.testo()));
  assert.equal(p.s.chiamate('POST', '/server/api/eventi/4/esito').length, 0);
  assert.deepEqual(p.tutti('.riga-file').map((x) => x.dataset.fileStato), ['arrivato', 'errore']);
  assert.equal(pillola(p, 'Verbi irregolari').getAttribute('aria-pressed'), 'true');
  rotto = false;
  p.clic(azione(p, 'salva-esito'));
  await p.aspetta(() => /Leggo la verifica/.test(p.testo()));
  assert.deepEqual(p.s.chiamate('POST', '/locale/carica').map((c) => query(c).get('nome')), ['uno.jpg', 'due.jpg', 'due.jpg']);
});

test('interrogazione: le opzioni sì, i tipi di domande e la verifica corretta no', opz, async () => {
  const p = await apri('#racconta/4', (s) => { niente(s); s.esempio.stato.eventi.find((x) => x.id === 4).tipo = 'orale'; });
  await p.aspetta(() => pillola(p, 'Verbi irregolari'));
  assert.match(p.testo(), /Cosa ti ha chiesto/);
  assert.equal(p.q('[data-opzioni="tipi"]'), null);
  assert.equal(azione(p, 'allega-verifica'), null);
  assert.ok(p.q('#voto'));
});

// --- Il tipo delle domande aggiunte e le risposte che si riaprono (17/12) ------------------------------------------

const tipoAltra = (p, nome) => p.tutti('.aggiungi-domanda .tipi-altra button').find((b) => b.textContent === nome);
const righeAltre = (p) => p.tutti('.altre-domande .riga').map((r) => [r.querySelector('.forte').textContent, (r.querySelector('.secondario') || {}).textContent]);

test('ogni domanda aggiunta ha il suo tipo: si sceglie prima, si cambia dopo', opz, async () => {
  const p = await apri('#racconta/4');
  await p.aspetta(() => p.q('.domande-esito label') && tipoAltra(p, 'Crocette'));
  assert.deepEqual(p.tutti('.aggiungi-domanda .tipi-altra button').map((b) => b.textContent), ['Crocette', 'Vero o falso', 'Risposta multipla', 'Aperta']);
  p.clic(tipoAltra(p, 'Vero o falso'));
  p.scrivi(p.q('#altre-domande'), 'The past of go is went.');
  p.clic(azione(p, 'aggiungi-domanda'));
  p.scrivi(p.q('#altre-domande'), 'Write about your holidays.');
  p.clic(azione(p, 'aggiungi-domanda')); // il tipo resta scelto per quella dopo
  p.clic(tipoAltra(p, 'Vero o falso')); // ritoccato si toglie
  p.scrivi(p.q('#altre-domande'), 'Since o for?');
  p.clic(azione(p, 'aggiungi-domanda'));
  assert.deepEqual(righeAltre(p), [['The past of go is went.', 'Vero o falso'], ['Write about your holidays.', 'Vero o falso'], ['Since o for?', 'Senza tipo']]);
  p.clic(p.tutti('[data-azione="apri-domanda"]')[1]);
  await p.aspetta(() => p.q('#domanda-testo'));
  p.scrivi(p.q('#domanda-testo'), 'Write about\n your last holidays.');
  p.clic(p.q('.foglio [data-tipo-altra="aperta"]'));
  p.clic(azione(p, 'salva-domanda'));
  p.clic(tipoAltra(p, 'Crocette'));
  p.scrivi(p.q('#altre-domande'), 'She ___ here for years.'); // scritta e non aggiunta: conta, col suo tipo
  p.clic(azione(p, 'salva-esito'));
  await p.aspetta(() => /Ho aggiornato la scheda del prof/.test(p.testo()));
  assert.deepEqual(p.s.chiamate('POST', '/server/api/eventi/4/esito')[0].corpo.altre, [
    { testo: 'The past of go is went.', tipo: 'vero_falso' }, { testo: 'Write about your last holidays.', tipo: 'aperta' },
    { testo: 'Since o for?', tipo: null }, { testo: 'She ___ here for years.', tipo: 'scelta_multipla' }]);
});

test('da Cosa chiede il prof si riapre una verifica raccontata, si correggono le risposte e si torna lì', opz, async () => {
  const p = await apri('#materia/1/prof');
  await p.aspetta(() => p.q('[data-parte="andate"] [data-racconto="1"]'));
  assert.deepEqual(p.tutti('[data-parte="andate"] .riga').map((r) => r.querySelector('.secondario').textContent), ['15 ottobre · voto 8', '28 settembre · voto 7+']);
  p.clic(p.q('[data-racconto="1"]'));
  await p.aspetta(() => pillola(p, 'Le cause'));
  assert.equal(p.w.location.hash, '#racconta/1');
  assert.ok(p.q('.voce-menu[data-vista="materie"]').classList.contains('attiva') && !p.q('.voce-menu[data-vista="oggi"]').classList.contains('attiva'));
  const spuntate = p.tutti('.opzioni-esito [aria-pressed="true"]').map((b) => b.textContent);
  assert.deepEqual(spuntate, ['Le cause', 'Le conseguenze', 'Crocette']);
  assert.deepEqual(righeAltre(p).map((r) => r[1]), ['Crocette', 'Vero o falso', 'Senza tipo']);
  assert.equal(p.q('#voto').value, '7+');
  assert.match(p.q('.riga-file').textContent, /Verifica sui Gracchi e Mario/);
  assert.doesNotMatch(p.testo(), /a pagamento/); // quel file è già letto
  // Si corregge.
  p.clic(pillola(p, 'Le conseguenze'));
  p.clic(p.tutti('[data-azione="togli-domanda"]')[1]);
  p.clic(p.tutti('[data-azione="apri-domanda"]')[1]);
  p.clic(await p.aspetta(() => p.q('.foglio [data-tipo-altra="risposta_multipla"]')));
  p.clic(azione(p, 'salva-domanda'));
  p.scrivi(p.q('#voto'), '8');
  p.clic(azione(p, 'salva-esito'));
  await p.aspetta(() => p.w.location.hash === '#materia/1/prof' && /28 settembre · voto 8/.test(p.testo()));
  const corpo = p.s.chiamate('POST', '/server/api/eventi/1/esito')[0].corpo;
  assert.deepEqual(corpo, { voci_uscite: ['proposta:1', 'tipo:scelta_multipla'], altre: [{ testo: 'In che anno muore Tiberio Gracco?', tipo: 'scelta_multipla' }, { testo: 'Perché Silla marciò su Roma?', tipo: 'risposta_multipla' }], voto: '8', materiali: [6] });
  assert.equal(p.s.chiamate('POST', '/locale/carica').length, 0);
});

test('riaperta e non cambiata: Salva torna indietro senza mandare niente; cambiata, Annulla chiede', opz, async () => {
  const p = await apri('#materia/1/prof');
  p.clic(await p.aspetta(() => p.q('[data-racconto="1"]')));
  await p.aspetta(() => pillola(p, 'Le cause'));
  p.clic(azione(p, 'salva-esito'));
  await p.aspetta(() => p.q('[data-racconto="1"]'));
  assert.equal(p.s.chiamate('POST', '/server/api/eventi/1/esito').length, 0);
  p.clic(p.q('[data-racconto="1"]'));
  await p.aspetta(() => pillola(p, 'Le cause'));
  // Il file che c'era si stacca dal racconto, ma non si elimina.
  p.clic(azione(p, 'togli-file'));
  assert.equal(p.s.chiamate('DELETE', '/server/api/materiale/6').length, 0);
  p.clic(azione(p, 'annulla-esito'));
  await p.aspetta(() => /Lasciare le modifiche\?/.test(p.testo()));
  p.clic(azione(p, 'conferma'));
  await p.aspetta(() => p.w.location.hash === '#materia/1/prof');
  assert.equal(p.s.chiamate('POST', '/server/api/eventi/1/esito').length, 0);
});

test('un\'interrogazione raccontata si riapre senza tipi di domanda; quello che era spuntato resta anche se oggi c\'è uno schema', opz, async () => {
  const p = await apri('#racconta/2', (s) => { s.esempio.stato.schemi.find((x) => x.id === 3).evento_id = 2; });
  await p.aspetta(() => p.q('.domande-esito[data-fonte="schema"] label') && pillola(p, 'I protagonisti'));
  assert.equal(pillola(p, 'I protagonisti').getAttribute('aria-pressed'), 'true');
  assert.equal(p.q('.tipi-altra'), null);
  assert.deepEqual(righeAltre(p), [['Chi erano i triumviri?', undefined]]);
  assert.equal(p.s.chiamate('POST', '/server/api/eventi/2/proposte').length, 0);
  p.clic(p.q('.domande-esito label input'));
  p.clic(azione(p, 'salva-esito'));
  await p.aspetta(() => p.s.chiamate('POST', '/server/api/eventi/2/esito').length === 1);
  assert.deepEqual(p.s.chiamate('POST', '/server/api/eventi/2/esito')[0].corpo.voci_uscite, ['proposta:2', 'schema:3:1']);
});

// --- Cambiare ed eliminare una verifica ------------------------------------------------------------------------

test('materia: un clic sulla verifica la apre; nome, giorno e tipo si cambiano; Elimina chiede prima', opz, async () => {
  const p = await apri('#materia/1');
  const riga = await p.aspetta(() => p.q('[data-sezione="prossime"] [data-verifica="3"]'));
  p.clic(riga);
  await p.aspetta(() => p.q('#verifica-argomento'));
  assert.match(p.q('.foglio').textContent, /Modifica verifica/);
  assert.equal(p.q('#verifica-argomento').value, 'Impero romano da Augusto a Nerone');
  p.scrivi(p.q('#verifica-argomento'), 'Da Augusto a Traiano');
  p.scrivi(p.q('#verifica-data'), '2026-11-04');
  p.clic(azione(p, 'salva-verifica'));
  await p.aspetta(() => /Da Augusto a Traiano/.test(p.q('[data-sezione="prossime"]').textContent));
  assert.deepEqual(p.s.chiamate('PATCH', '/server/api/eventi/3')[0].corpo, { tipo: 'scritta', argomento: 'Da Augusto a Traiano', data: '2026-11-04' });
  assert.match(p.q('[data-sezione="prossime"]').textContent, /4 novembre/);
  await p.aspetta(() => !p.q('#verifica-argomento'));
  p.clic(p.q('[data-sezione="prossime"] [data-verifica="3"]'));
  p.clic(await p.aspetta(() => azione(p, 'elimina-verifica')));
  await p.aspetta(() => /Eliminare «Da Augusto a Traiano»\?/.test(p.testo()));
  assert.match(p.testo(), /Schemi, lezioni e file restano/);
  assert.equal(p.s.chiamate('DELETE', '/server/api/eventi/3').length, 0);
  p.clic(azione(p, 'conferma'));
  await p.aspetta(() => p.s.chiamate('DELETE', '/server/api/eventi/3').length === 1 && !p.q('[data-verifica="3"]'));
});

test('Oggi: la matita sulla prossima e le righe di Più avanti; senza cambiare niente non si manda niente', opz, async () => {
  const p = await apri();
  p.clic(await p.aspetta(() => p.q('[data-visita="prossima"] [data-azione="modifica-verifica"]')));
  await p.aspetta(() => p.q('#verifica-argomento'));
  p.clic(azione(p, 'salva-verifica'));
  await p.aspetta(() => !p.q('#verifica-argomento'));
  assert.equal(p.s.chiamate('PATCH', '/server/api/eventi/3').length, 0);
  p.clic(p.q('.elenco [data-verifica]'));
  await p.aspetta(() => p.q('#verifica-argomento'));
});

test('Com\'è andata: con Modifica si corregge la verifica; eliminata, si torna a Oggi', opz, async () => {
  const p = await apri('#racconta/4', niente);
  await p.aspetta(() => pillola(p, 'Verbi irregolari') && p.A.fileRacconto);
  p.A.fileRacconto([file(p, 'pagina.jpg')]);
  p.clic(pillola(p, 'Verbi irregolari'));
  // Il giorno: resta spuntato tutto. L'argomento: si ripropongono le opzioni, i file restano.
  p.clic(azione(p, 'modifica-verifica'));
  p.scrivi(await p.aspetta(() => p.q('#verifica-data')), '2026-10-26');
  p.clic(azione(p, 'salva-verifica'));
  await p.aspetta(() => /26 ottobre/.test(p.q('.testa-pagina').textContent));
  assert.equal(pillola(p, 'Verbi irregolari').getAttribute('aria-pressed'), 'true');
  await p.aspetta(() => !p.q('#verifica-argomento'));
  p.clic(azione(p, 'modifica-verifica'));
  p.scrivi(await p.aspetta(() => p.q('#verifica-argomento')), 'Unit 3');
  p.clic(azione(p, 'salva-verifica'));
  await p.aspetta(() => /Unit 3/.test(p.q('.testa-pagina').textContent));
  await p.aspetta(() => p.s.chiamate('POST', '/server/api/eventi/4/proposte').length === 2 && pillola(p, 'Verbi irregolari'));
  assert.equal(p.tutti('.riga-file').length, 1);
  await p.aspetta(() => !p.q('#verifica-argomento'));
  p.clic(azione(p, 'modifica-verifica'));
  p.clic(await p.aspetta(() => azione(p, 'elimina-verifica')));
  p.clic(await p.aspetta(() => azione(p, 'conferma')));
  await p.aspetta(() => p.w.location.hash === '#oggi' && !p.q('[data-racconta="4"]'));
});

test('un file: si cambia anche il giorno, e si manda solo quello', opz, async () => {
  const p = await apri('#materia/1');
  const m = p.s.esempio.stato.materiale[1][0];
  await p.aspetta(() => p.q('[data-sezione="materiale"] .riga'));
  p.A.apriMateriale(m, p.A.materiaDi(1));
  p.scrivi(await p.aspetta(() => p.q('#mat-data')), '2026-10-01');
  p.clic(azione(p, 'salva-materiale'));
  await p.aspetta(() => p.s.chiamate('PATCH', '/server/api/materiale/' + m.id).length === 1);
  assert.deepEqual(p.s.chiamate('PATCH', '/server/api/materiale/' + m.id)[0].corpo, { data: '2026-10-01' });
});
