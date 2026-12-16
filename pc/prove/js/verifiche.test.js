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
