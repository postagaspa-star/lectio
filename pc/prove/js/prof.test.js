// Cosa chiede il prof (PC 1.6.0, docs/aspetto.md §46): la scheda piccola nella materia, i dettagli con il pulsante per
// caricare le verifiche, la Modifica. Dati solo finti.
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('path');
const B = require('./banco.js');
const L = require(path.join(__dirname, '..', '..', 'ui', 'logica.js'));

const opz = { skip: B.SENZA_JSDOM };
test.afterEach(() => B.chiudiTutte());

async function apri(hash) {
  const s = B.server({});
  const p = await B.pagina(s, { hash: hash || '#oggi' });
  await p.aspetta(() => p.q('.scorre .pagina'));
  return p;
}

const SCHEDA = '/server/api/materie/1/scheda';
const azione = (p, nome) => p.q('[data-azione="' + nome + '"]');

// --- Le frasi ------------------------------------------------------------------------------------------

test('quando si è aggiornata: oggi con l\'ora, ieri, poi la data (l\'8 e l\'11 con l\'apostrofo)', () => {
  assert.equal(L.aggiornataIl('2026-12-16T17:05:47+01:00', '2026-12-16'), 'aggiornata oggi alle 17:05');
  assert.equal(L.aggiornataIl('2026-12-15T17:05:47+01:00', '2026-12-16'), 'aggiornata ieri');
  assert.equal(L.aggiornataIl('2026-12-08T17:05:47+01:00', '2026-12-16'), 'aggiornata l\'8 dicembre');
  assert.equal(L.aggiornataIl('2026-11-24T18:30:55+01:00', '2026-12-16'), 'aggiornata il 24 novembre');
  assert.equal(L.aggiornataIl(null, '2026-12-16'), '');
});

test('i tipi di domanda dal più usato; la scheda è piena anche con le sole note', () => {
  const sc = { tipi_domanda: [{ tipo: 'aperta', quota: 0.08 }, { tipo: 'vero_falso', quota: 0 }, { tipo: 'esercizio', quota: 0.92 }] };
  assert.deepEqual(L.tipiInOrdine(sc).map((t) => t.nome + ' ' + t.percentuale + '%'), ['Esercizi 92%', 'Aperte 8%']);
  assert.equal(L.schedaPiena({}), false);
  assert.equal(L.schedaPiena({ note_mie: 'Chiede le date' }), true);
});

test('l\'esempio di un argomento si vede solo se dice qualcosa in più del nome', () => {
  assert.equal(L.esempioArgomento({ nome: 'Tylor e Morgan', esempio: 'argomento: Tylor e Morgan.' }), '');
  assert.equal(L.esempioArgomento({ nome: 'Densità', esempio: 'Qual è la densità?' }), 'Qual è la densità?');
  assert.equal(L.esempioArgomento({ nome: 'x', esempio: 'a'.repeat(200) }), 'a'.repeat(200) + '…');
  assert.equal(L.esempioArgomento({ nome: 'x', esempio: null }), '');
});

// --- La scheda piccola -----------------------------------------------------------------------------------

test('materia: la scheda ha solo gli argomenti e le percentuali, e con un clic apre i dettagli; Indietro torna alla materia', opz, async () => {
  const p = await apri('#materia/1');
  const b = await p.aspetta(() => azione(p, 'apri-prof'));
  assert.match(b.textContent, /Cosa chiede il prof/);
  // Andrea, 16/12: "la percentuale e i main argument, ma solo queste due cose, nulla di più".
  assert.deepEqual(Array.from(b.querySelectorAll('.legenda span')).map((x) => x.textContent).slice(0, 2), ['Aperte 60%', 'Definizioni 25%']);
  assert.equal(b.querySelectorAll('.pillola.argomento').length, 3);
  assert.doesNotMatch(b.textContent, /punti|ggiornata|Basata/);
  assert.doesNotMatch(p.q('.pagina-materia').textContent, /Come fa le verifiche|Cosa corregge/);
  p.clic(b);
  await p.aspetta(() => p.w.location.hash === '#materia/1/prof' && p.q('[data-modulo="verifiche"]'));
  p.clic(azione(p, 'indietro'));
  await p.aspetta(() => p.w.location.hash === '#materia/1' && azione(p, 'apri-prof'));
});

test('dopo una verifica nuova la scheda piccola si aggiorna da sola, anche se il server ci mette di più della lettura', opz, async () => {
  const p = await apri();
  // Come è successo il 16/12: il file è letto, la scheda si riscrive dopo, e la pagina restava su quella vecchia.
  let letture = 0;
  let schede = 0;
  const vecchia = { materia_id: 1, aggiornata_il: '2026-10-20T10:00:00+02:00', basata_su: { verifiche: 1, interrogazioni: 0, esiti: 0 }, argomenti: [{ nome: 'Uno', volte: 1, esempio: '' }], tipi_domanda: [], stato: 'pronta' };
  const nuova = Object.assign({}, vecchia, { aggiornata_il: '2026-10-27T10:05:00+01:00', argomenti: [{ nome: 'Uno', volte: 1, esempio: '' }, { nome: 'Due', volte: 1, esempio: '' }] });
  p.s.risposta = (m, percorso) => {
    if (m !== 'GET') return undefined;
    if (percorso === '/server/api/materie/1/materiale') {
      letture += 1;
      return [200, [{ id: 77, materia_id: 1, tipo: 'verifica', titolo: 'Verifica nuova', data: '2026-10-27', stato: letture < 3 ? 'in_lettura' : 'pronto', cartella_id: null }]];
    }
    if (percorso === SCHEDA) {
      if (letture < 3) return [200, vecchia];
      schede += 1;
      return [200, schede < 4 ? Object.assign({}, vecchia, { stato: 'in_aggiornamento' }) : nuova];
    }
    return undefined;
  };
  p.A.vai('#materia/1');
  await p.aspetta(() => azione(p, 'apri-prof') && /Uno/.test(azione(p, 'apri-prof').textContent));
  await p.aspetta(() => /La sto aggiornando/.test(azione(p, 'apri-prof').textContent));
  await p.aspetta(() => /Due/.test(azione(p, 'apri-prof').textContent) && !/La sto aggiornando/.test(azione(p, 'apri-prof').textContent));
  // Finito: non si chiede più niente.
  const n = p.s.chiamate('GET', SCHEDA).length;
  await B.dorme(350);
  assert.equal(p.s.chiamate('GET', SCHEDA).length, n);
});

// --- I dettagli ------------------------------------------------------------------------------------------

test('dettagli: domande, argomenti con l\'esempio da aprire, come rispondere, note e da dove viene', opz, async () => {
  const p = await apri('#materia/1/prof');
  await p.aspetta(() => p.q('[data-parte="argomenti"]'));
  assert.match(p.q('.testata-materia').textContent, /Cosa chiede il prof[\s\S]*Storia · Basata su 2 verifiche, 1 interrogazione e 2 racconti · aggiornata il 24 ottobre/);
  assert.match(p.q('[data-parte="domande"]').textContent, /Aperte60%Definizioni25%Date15%/);
  const primo = p.q('[data-parte="argomenti"] .prof-argomento');
  assert.match(primo.textContent, /Cause e conseguenze4 volte/);
  const esempio = primo.querySelector('.citazione');
  assert.equal(esempio.hasAttribute('hidden'), true);
  p.clic(primo.querySelector('button'));
  assert.equal(esempio.hidden, false);
  assert.match(esempio.textContent, /«Perché cadde la Repubblica\?»/);
  assert.match(p.q('[data-parte="risposte"]').textContent, /Quanto scrivere[\s\S]*Cosa corregge[\s\S]*Cosa premia[\s\S]*Consigli/);
  assert.match(p.q('[data-parte="note"]').textContent, /Seiano/);
  // Solo verifiche e interrogazioni, non gli appunti.
  assert.ok(p.tutti('[data-parte="fonti"] [data-materiale]').length > 0);
  assert.doesNotMatch(p.q('[data-parte="fonti"]').textContent, /Appunti ·|Libro ·/);
});

test('dettagli: Carica verifica fa scegliere il file e parte già da Verifica; anche trascinandolo', opz, async () => {
  const p = await apri('#materia/1/prof');
  await p.aspetta(() => azione(p, 'carica-verifica'));
  let scelto = null;
  const vero = p.A.scegliFile;
  p.A.scegliFile = (m, accetta, tipo) => { scelto = { id: m.id, accetta, tipo }; };
  p.clic(azione(p, 'carica-verifica'));
  p.A.scegliFile = vero;
  assert.equal(scelto.id, 1);
  assert.equal(scelto.tipo, 'verifica');
  assert.match(scelto.accetta, /\.pdf.*\.jpg/);
  p.A.suFileTrascinati([new p.w.File(['testo della verifica'], 'verifica.txt', { type: 'text/plain' })]);
  await p.aspetta(() => azione(p, 'aggiungi-file'));
  assert.equal(p.q('[data-tipo-materiale="verifica"]').getAttribute('aria-pressed'), 'true');
  p.clic(azione(p, 'aggiungi-file'));
  await p.aspetta(() => p.s.chiamate('POST', '/locale/carica').length === 1);
  assert.match(p.s.chiamate('POST', '/locale/carica')[0].percorso, /tipo=verifica/);
  // Si resta nei dettagli, che dicono che la sta leggendo.
  await p.aspetta(() => /Sto leggendo la verifica nuova/.test(p.testo()));
  assert.equal(p.w.location.hash, '#materia/1/prof');
});

test('dettagli: una scheda vuota invita a caricare la verifica; una in errore si riprova', opz, async () => {
  const p = await apri();
  const vuota = { materia_id: 1, aggiornata_il: null, basata_su: { verifiche: 0, interrogazioni: 0, esiti: 0 }, argomenti: [], tipi_domanda: [], cosa_corregge: [], cosa_premia: [], lunghezza_risposte: '', consigli: [], note_mie: '', stato: 'vuota' };
  let risposta = vuota;
  p.s.risposta = (m, percorso) => (m === 'GET' && percorso === SCHEDA ? [200, risposta] : undefined);
  p.A.vai('#materia/1/prof');
  await p.aspetta(() => /Ancora vuota: la scrivo io quando carichi una verifica/.test(p.testo()));
  assert.equal(p.q('[data-modulo]'), null);
  risposta = Object.assign({}, vuota, { stato: 'errore', errore: 'Non ci sono riuscito.' });
  p.w.LectioApp.S.aggiornaPagina();
  await p.aspetta(() => azione(p, 'riprova-scheda'));
  p.clic(azione(p, 'riprova-scheda'));
  await p.aspetta(() => p.s.chiamate('POST', SCHEDA + '/aggiorna').length === 1);
});

test('dettagli: più di sei argomenti si vedono con Vedi tutti', opz, async () => {
  const p = await apri();
  const sc = { materia_id: 1, aggiornata_il: null, basata_su: { verifiche: 1 }, argomenti: Array.from({ length: 8 }, (_, i) => ({ nome: 'Argomento ' + (i + 1), volte: 1, esempio: '' })), tipi_domanda: [], stato: 'pronta' };
  p.s.risposta = (m, percorso) => (m === 'GET' && percorso === SCHEDA ? [200, sc] : undefined);
  p.A.vai('#materia/1/prof');
  await p.aspetta(() => p.tutti('.prof-argomento').length === 6);
  p.clic(p.q('[data-tutti="argomenti"]'));
  assert.equal(p.tutti('.prof-argomento').length, 8);
  assert.equal(p.q('[data-tutti="argomenti"]'), null);
});

// --- La Modifica -----------------------------------------------------------------------------------------

test('Modifica si apre dai dettagli; Salva torna ai dettagli, uscire con qualcosa di scritto chiede prima', opz, async () => {
  const p = await apri('#materia/1/prof');
  await p.aspetta(() => p.q('[data-modulo="verifiche"]'));
  p.clic(azione(p, 'modifica-scheda'));
  await p.aspetta(() => p.q('#sc-note'));
  assert.deepEqual(p.tutti('[data-modulo-modifica]').map((x) => x.getAttribute('data-modulo-modifica')), ['generale', 'verifiche', 'interrogazioni']);
  // Niente di scritto: Annulla torna subito.
  p.clic(azione(p, 'annulla-scheda'));
  await p.aspetta(() => p.w.location.hash === '#materia/1/prof' && azione(p, 'modifica-scheda'));
  p.clic(azione(p, 'modifica-scheda'));
  await p.aspetta(() => p.q('#sc-note'));
  p.scrivi(p.q('#sc-note'), 'Chiede sempre le date');
  p.A.vai('#oggi');
  await p.aspetta(() => /Lasciare le modifiche\?/.test(p.d.body.textContent));
  p.clic(Array.from(p.d.querySelectorAll('.velo button')).find((b) => b.textContent === 'Continua'));
  await B.dorme(30);
  assert.equal(p.w.location.hash, '#materia/1/scheda');
  p.clic(azione(p, 'salva-scheda'));
  await p.aspetta(() => p.w.location.hash === '#materia/1/prof' && /Chiede sempre le date/.test(p.testo()));
  assert.equal(p.s.chiamate('PUT', SCHEDA).length, 1);
});
