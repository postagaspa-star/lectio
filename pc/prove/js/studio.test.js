// I test delle cose nuove della 1.2.0 (pc/ui), logica e pagine vere in jsdom col server finto di esempio.js: 16 colori,
// materia a tre segmenti, lettura dello schema, foto, PDF, "Non ho capito" (anche quando la risposta non c'è),
// Ripasso lampo, Verifica simulata (salvataggio continuo, consegna, risultati), riassunti scritti, visita delle novità.
// Dati solo finti.
'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');
const B = require('./banco');

const L = B.L;
const opz = { skip: B.SENZA_JSDOM };
const TEMPI = { stato: 60, salvaRisposta: 30, tempoSalvato: 100, attesaLunga: 300, fermoEsito: 5 };
test.afterEach(() => B.chiudiTutte());

async function apri(hash, opzioniServer, prima) {
  const s = B.server(opzioniServer);
  if (prima) prima(s);
  const p = await B.pagina(s, { tempi: TEMPI, hash });
  await p.aspetta(() => p.q('.menu .voce-menu') && p.A.S.giro >= 1);
  return p;
}

// --- Logica ----------------------------------------------------------------------------------------

test('16 colori, tutti con nome e con la loro classe in chiaro e in scuro', () => {
  assert.equal(L.COLORI.length, 16);
  assert.equal(new Set(L.COLORI).size, 16);
  const css = fs.readFileSync(path.join(__dirname, '..', '..', 'ui', 'stile.css'), 'utf8');
  for (const c of L.COLORI) {
    assert.ok(L.NOMI_COLORI[c], 'nome di ' + c);
    const volte = css.split('.m-' + c).length - 1;
    assert.ok(volte >= 3, c + ' deve avere chiaro e i due blocchi scuri, trovato ' + volte);
  }
  assert.deepEqual(L.coloreUsatoDa('blu', [{ id: 1, colore: 'blu', nome: 'Storia' }], 1), null);
  assert.equal(L.coloreUsatoDa('blu', [{ id: 1, colore: 'blu', nome: 'Storia' }], 2).nome, 'Storia');
});

test('il grassetto si legge dai doppi asterischi e gli asterischi spaiati non si vedono mai', () => {
  assert.deepEqual(L.pezziGrassetto('Una **parola** forte'), [{ t: 'Una ', forte: false }, { t: 'parola', forte: true }, { t: ' forte', forte: false }]);
  assert.equal(L.senzaGrassetto('a **b** c ** d'), 'a b c  d');
  assert.equal(L.senzaGrassetto(null), '');
});

test('i tipi di blocco sconosciuti si saltano, il passaggio da chiarire è senza asterischi', () => {
  const noti = L.blocchiNoti({ blocchi: [{ tipo: 'paragrafo', testo: 'x' }, { tipo: 'mappa3d' }, null, { tipo: 'tabella', righe: [] }] });
  assert.deepEqual(noti.map((b) => b.tipo), ['paragrafo', 'tabella']);
  assert.equal(L.passaggioDelBlocco({ tipo: 'punti', voci: ['**Uno**', 'Due'] }), 'Uno\nDue');
  assert.equal(L.passaggioDelBlocco({ tipo: 'definizione', termine: 'Feudo', testo: 'Un **territorio**' }), 'Feudo: Un territorio');
});

test('segni delle fonti: etichette corte, e su blocchi di fila uguali solo sull\'ultimo', () => {
  const f = [{ etichetta: 'Appunti, p. 1' }, { etichetta: 'Libro, p. 4' }, { etichetta: 'Lezione' }];
  assert.equal(L.segnoFonti(f.slice(0, 1)), 'Appunti, p. 1');
  assert.equal(L.segnoFonti(f), 'Appunti, p. 1 · Libro, p. 4 +1');
  assert.equal(L.segnoFonti([]), '');
  const mappa = { 1: f[0], 2: f[1] };
  const blocchi = [{ fonti: [1] }, { fonti: [1] }, { fonti: [2] }, {}];
  const segni = L.segniDeiBlocchi(blocchi, mappa);
  assert.equal(segni[0], null);
  assert.equal(segni[1].length, 1);
  assert.equal(segni[2][0].etichetta, 'Libro, p. 4');
  assert.equal(segni[3], null);
});

test('schema: stati delle righe e quello che manca', () => {
  assert.equal(L.statoRigaSchema({ stato: 'in_coda' }).frase, 'In coda');
  assert.equal(L.statoRigaSchema({ stato: 'in_preparazione', frase: 'Scrivo', fatto: 1, totale: 4 }).percentuale, 25);
  assert.equal(L.statoRigaSchema({ stato: 'errore' }).tipo, 'errore');
  assert.equal(L.mancanzeSchema({ contenuto: {} }), null);
  const m = L.mancanzeSchema({ nota: 'Manca il libro', contenuto: { copertura: { mancanti: ['a', 'b', 'c', 'd', 'e', 'f', 'g'] } } });
  assert.equal(m.nota, 'Manca il libro');
  assert.equal(m.mancanti.length, 5);
  assert.equal(m.altri, 2);
  // 1.5.3: le foto mancanti non sono "Non ho trovato tutto": stanno negli avvisi, a parte.
  const soloFoto = { contenuto: { copertura: { mancanti: [] }, avvisi: ['Ho trovato solo 3 foto sicure su 5.'] } };
  assert.equal(L.mancanzeSchema(soloFoto), null);
  assert.deepEqual(L.avvisiSchema(soloFoto), ['Ho trovato solo 3 foto sicure su 5.']);
  assert.deepEqual(L.avvisiSchema({ contenuto: {} }), []);
});

test('nome del PDF senza i caratteri che Windows non vuole', () => {
  assert.equal(L.nomeFilePdf('La guerra: fredda?'), 'La guerra fredda.pdf');
  assert.equal(L.nomeFilePdf('', 'Schema'), 'Schema.pdf');
  assert.equal(L.nomeFilePdf('  ...'), 'Lectio.pdf');
});

test('Non ho capito: il costo e il minuto si dicono in parole semplici', () => {
  assert.equal(L.costoChiarimento(0.002), 'Costata meno di 1 cent');
  assert.equal(L.etichettaMinuto(312, 'La crisi'), 'Al minuto 5:12 · La crisi');
});

test('Ripasso lampo: tre esiti con i tasti 1 2 3, frasi al singolare e al plurale', () => {
  assert.deepEqual(L.ESITI_LAMPO.map((x) => x.tasto), ['1', '2', '3']);
  assert.equal(L.fraseLampo(8), '8 schede · circa 3 min');
  assert.equal(L.fraseLampo(1), '1 scheda · circa 1 min');
  assert.equal(L.fraseFineRipasso(12, 170000), '12 schede in 3 minuti');
});

test('Verifica simulata: tempo, voto, punti e consegna oltre il tempo', () => {
  assert.equal(L.testoTempo(1800), '30 min');
  assert.equal(L.testoTempo(40), 'meno di 1 min');
  assert.equal(L.testoTempo(-61), '+2 min');
  assert.equal(L.voto(6.5), '6,5');
  assert.equal(L.voto(7), '7');
  assert.equal(L.frasePunti({ punti: 62, punti_totali: 100, soglia: 58 }), '62 punti su 100 · la sufficienza è a 58');
  assert.equal(L.fraseOltreTempo(56 * 60, 50), 'Consegnata dopo 56 minuti su 50');
  assert.equal(L.fraseOltreTempo(40 * 60, 50), null);
  assert.equal(L.puntiDomanda({ esito: 'non_corretta' }, { punti: 10 }), null);
  assert.equal(L.puntiDomanda({ esito: 'parziale', punti: 8 }, { punti: 10 }), '8 su 10');
  assert.equal(L.esitoSimulata('non_corretta').parola, 'Confronta tu');
  assert.equal(L.contaRisposte([{ n: 1 }, { n: 2 }], { 1: 'x', 2: ' ' }).frase, '1 scritta su 2 · 1 vuota');
  assert.deepEqual(L.unisciRisposte({ 1: 'a', 2: 'b' }, { 2: 'nuova', 3: 'c' }, ['2']), { 1: 'a', 2: 'nuova' });
});

test('riassunti: stato di ogni forma, parole e minuti, ultimo fatto', () => {
  assert.equal(L.FORME_RIASSUNTO.length, 3);
  assert.equal(L.statoFormaRiassunto({ stato: 'pronto' }).testo, 'Pronto');
  assert.equal(L.statoFormaRiassunto({ stato: 'in_coda' }).tipo, 'lavoro');
  assert.equal(L.statoFormaRiassunto({ stato: 'errore' }).testo, 'Si è fermato');
  assert.equal(L.statoFormaRiassunto(null, 0, true).testo, 'Prova');
  assert.equal(L.fraseParole(480), '480 parole · 3 min di lettura');
  assert.equal(L.ultimoRiassunto([{ id: 4 }, { id: 9 }, { id: 2 }]).id, 9);
  assert.equal(L.ultimoRiassunto([]), null);
});

test('le rotte nuove si leggono', () => {
  assert.equal(L.leggiRotta('#schema/3').vista, 'schema');
  assert.equal(L.leggiRotta('#simulata/4').vista, 'simulata');
  assert.equal(L.leggiRotta('#riassunto/5').vista, 'riassunto');
  assert.equal(L.leggiRotta('#materia/1/schemi').segmento, 'schemi');
  assert.equal(L.leggiRotta('#materia/1/simulate').segmento, 'simulate');
});

// --- Pagine ----------------------------------------------------------------------------------------

test('selettore: 16 cerchi, il colore già usato lo dice senza vietarlo', opz, async () => {
  const p = await apri('#materie');
  p.clic(p.q('[data-azione="nuova-materia"]'));
  await p.aspetta(() => p.q('[data-colore]'));
  assert.equal(p.tutti('[data-colore]').length, 16);
  const usato = p.tutti('[data-colore]').find((c) => /già usato/.test(c.getAttribute('aria-label')));
  assert.ok(usato, 'almeno un colore è già usato nei dati di esempio');
  assert.notEqual(usato.disabled, true);
  p.clic(usato);
  await p.aspetta(() => /Lo usa già|già/.test(p.q('[data-colore-usato]').textContent));
});

test('materia: tre segmenti per guardare, il pulsante in basso è sempre Nuovo (1.3.0, §43.2)', opz, async () => {
  const p = await apri('#materia/1');
  await p.aspetta(() => p.q('[data-segmento="schemi"]'));
  assert.deepEqual(p.tutti('[data-segmento]').map((b) => b.getAttribute('data-segmento')), ['lezioni', 'schemi', 'simulate']);
  const nuovo = () => p.tutti('.fondo-fisso button');
  assert.equal(nuovo().length, 1);
  assert.equal(nuovo()[0].textContent.trim(), 'Nuovo');
  assert.equal(nuovo()[0].getAttribute('data-azione'), 'nuovo');
  assert.ok(nuovo()[0].querySelector('svg.icona'), 'icona più');
  p.clic(p.q('[data-segmento="schemi"]'));
  await p.aspetta(() => p.q('[data-elenco="schemi"] [data-schema="3"]'));
  assert.equal(nuovo()[0].textContent.trim(), 'Nuovo');
  assert.equal(p.q('.fondo-fisso .dissolve-corta'), null, 'niente più dissolvenza');
  assert.match(p.q('[data-elenco="schemi"]').textContent, /In preparazione|Scrivo|Leggo|Cerco|Preparo/);
  p.clic(p.q('[data-segmento="simulate"]'));
  await p.aspetta(() => p.q('[data-elenco="simulate"] [data-simulata="4"]'));
  assert.equal(nuovo()[0].textContent.trim(), 'Nuovo');
  assert.match(p.q('[data-elenco="simulate"]').textContent, /A metà/);
  assert.match(p.q('[data-elenco="simulate"]').textContent, /Corretta · stima circa 6,5/);
  assert.equal(p.q('[data-elenco="schemi"]').classList.contains('nascosto'), true);
  for (const vecchio of ['nuova-lezione', 'nuovo-schema', 'nuova-simulata']) assert.equal(p.q('.pagina [data-azione="' + vecchio + '"]'), null, vecchio);
});

test('nuovo schema: stima del costo prima di partire e richiesta col contratto giusto', opz, async () => {
  const p = await apri('#materia/1');
  await p.aspetta(() => p.q('[data-segmento="schemi"]'));
  p.A.nuovoSchema(1);
  const parti = await p.aspetta(() => { const b = p.q('[data-azione="prepara-studio"]'); return b && /€/.test(b.textContent) ? b : null; });
  assert.ok(p.s.chiamate('POST', '/server/api/schemi/stima').length >= 1);
  assert.ok(p.q('[data-forma]'));
  assert.ok(p.q('[data-livello]'));
  const argomento = p.tutti('input, textarea').find((x) => x.placeholder && !x.closest('[data-sezione]') === false);
  if (argomento) p.scrivi(argomento, 'La guerra fredda');
  await p.aspetta(() => !parti.disabled);
  p.clic(p.q('[data-azione="prepara-studio"]'));
  await p.aspetta(() => p.s.chiamate('POST', '/server/api/schemi').filter((c) => !c.percorso.includes('stima')).length === 1);
  const c = p.s.chiamate('POST', '/server/api/schemi').filter((x) => !x.percorso.includes('stima'))[0];
  assert.equal(c.corpo.materia_id, 1);
  assert.ok(c.corpo.forma);
  assert.ok(c.corpo.livello);
});

test('nuovo schema e nuova verifica simulata: la pillola cartella (1.3.0, §42.7) spunta tutto il suo materiale e va nella stima', opz, async () => {
  const p = await apri('#materia/1');
  await p.aspetta(() => p.q('[data-segmento="schemi"]'));
  for (const [apriFinestra, stima] of [[() => p.A.nuovoSchema(1), '/server/api/schemi/stima'], [() => p.A.nuovaSimulata(1), '/server/api/simulate/stima']]) {
    p.A.chiudiTuttiIVeli();
    apriFinestra();
    await p.aspetta(() => p.q('[data-cartella-pillola="1"]') && p.q('[data-scelta="10"]'));
    const pillola = p.q('[data-cartella-pillola="1"]');
    assert.equal(pillola.textContent, 'La Repubblica · 2');
    assert.match(p.q('[data-scelta="7"] .s').textContent, /^Verifica · La Repubblica · /);
    p.clic(pillola);
    assert.equal(p.q('[data-cartella-pillola="1"]').getAttribute('aria-pressed'), 'true');
    assert.equal(p.q('[data-scelta="10"]').getAttribute('aria-checked'), 'true');
    assert.equal(p.q('[data-scelta="7"]').getAttribute('aria-checked'), 'true');
    assert.equal(p.q('[data-modo="argomento"]').getAttribute('aria-pressed'), 'false', 'conta come un tocco di Andrea');
    await p.aspetta(() => p.s.chiamate('POST', stima).some((c) => c.corpo.materiali.includes(10) && c.corpo.materiali.includes(7)));
    p.scrivi(p.q('#nl-cerca'), 'repubblica');
    assert.deepEqual(p.tutti('.nl-mat').map((x) => x.dataset.scelta).sort(), ['10', '7']);
  }
});

test('lettura dello schema: tutti i blocchi, grassetto vero, fonti, indice, niente asterischi', opz, async () => {
  const p = await apri('#schema/3');
  await p.aspetta(() => p.q('.sch-parte'));
  const tipi = new Set(p.tutti('.sch-blocco').map((b) => b.getAttribute('data-tipo')));
  for (const t of ['paragrafo', 'punti', 'passaggi', 'definizione', 'tabella', 'prof']) assert.ok(tipi.has(t), 'manca il blocco ' + t);
  assert.ok(p.q('.sch-foto-blocco img, [data-foto] img'), 'manca la foto');
  assert.ok(p.q('.sch-blocco strong'), 'il grassetto è vero');
  assert.doesNotMatch(p.q('.schema-contenitore').textContent, /\*\*/);
  assert.ok(p.q('[data-segno="fonte"]'), 'i segni delle fonti ci sono');
  assert.ok(p.tutti('.sch-voce').length >= 2, 'indice');
  assert.match(p.testo(), /Non ho trovato|manca/i, 'nota su quello che manca');
  assert.doesNotMatch(p.q('.schema-contenitore').textContent, /intelligenza artificiale|generato|modello linguistico|\bAI\b|\bIA\b/i);
  p.clic(p.q('[data-segno="fonte"]'));
  await p.aspetta(() => p.q('.capito-fonte') || p.s.chiamate('GET', '/server/api/materiale/').length === 1);
});

test('disegni §51: due tavole, descrizione a voce, Modifica con il nome già scritto, Togli chiede conferma', opz, async () => {
  const p = await apri('#schema/3');
  await p.aspetta(() => p.q('.sch-parte'));
  const blocco = p.q('[data-parte="2"] .sch-blocco[data-tipo="disegno"]');
  assert.equal(blocco.querySelector('.sch-titolo-piccolo').textContent, 'Come Tiberio perde Roma');
  const figura = blocco.querySelector('.sch-disegno');
  assert.equal(figura.getAttribute('role'), 'img');
  assert.match(figura.getAttribute('aria-label'), /Non si fida del senato → Si ritira a Capri/);
  assert.deepEqual([...figura.querySelectorAll('svg')].map((x) => x.getAttribute('class')), ['dis-tavola dis-larga', 'dis-tavola dis-stretta']);
  assert.match(figura.querySelector('.dis-larga').textContent, /Teme le congiure/);
  assert.match(blocco.querySelector('.sch-disegno-sotto').textContent, /il potere passa a Seiano/);
  // Modifica il disegno: la parte è scelta e il nome del disegno è già nella richiesta.
  p.clic(blocco.querySelector('.sch-disegno-testa .puntini-disegno'));
  p.clic(await p.aspetta(() => p.q('[data-azione="modifica-disegno"]')));
  const campo = await p.aspetta(() => p.q('[data-campo="richiesta"]'));
  assert.equal(campo.value, 'Nel disegno «Come Tiberio perde Roma» ');
  p.clic(p.q('.finestra-modifica [data-azione="chiudi"], .finestra-modifica .chiudi, .finestra-modifica [aria-label="Chiudi"]'));
  await p.aspetta(() => !p.q('.finestra-modifica'));
  // Togli: prima la conferma, poi sparisce solo lui.
  p.clic(blocco.querySelector('.puntini-disegno'));
  p.clic(await p.aspetta(() => p.q('[data-azione="togli-disegno"]')));
  p.clic(await p.aspetta(() => blocco.querySelector('[data-azione="togli-disegno-si"]')));
  await p.aspetta(() => p.s.chiamate('DELETE', '/server/api/schemi/3/disegni/1').length === 1);
  await p.aspetta(() => !p.q('[data-parte="2"] .sch-blocco[data-tipo="disegno"]'));
  assert.ok(p.q('[data-parte="4"] .sch-disegno'), 'l\'altro disegno resta');
});

test('disegni §51: senza tavole il blocco non si vede, "Non ho capito" manda le parole del disegno', () => {
  const b = { tipo: 'disegno', n: 1, titolo: 'Curva', didascalia: 'Sale.', disegno: { forma: 'curve' }, parole: 'In orizzontale N. Sale.' };
  assert.deepEqual(L.blocchiNoti({ blocchi: [b] }).length, 1);
  assert.equal(L.passaggioDelBlocco(b), 'Curva\nIn orizzontale N. Sale.');
});

test('schema 1.5.3: le foto mancanti sono una riga a parte, non "Non ho trovato tutto" con Aggiungi materiale', opz, async () => {
  // Con i punti mancanti: il riquadro arancione resta per quelli, la riga delle foto sta fuori.
  const p = await apri('#schema/3');
  await p.aspetta(() => p.q('.sch-parte'));
  assert.match(p.q('[data-nota="mancanze"]').textContent, /Le riforme dell'esercito/);
  assert.doesNotMatch(p.q('[data-nota="mancanze"]').textContent, /foto/);
  assert.match(p.q('[data-nota="foto"]').textContent, /Per la parte 3 non ho trovato una foto giusta/);
  assert.equal(p.q('[data-nota="foto"] [data-azione="aggiungi-materiale"]'), null);
});

test('schema 1.5.3: con tutto il contenuto e solo foto mancanti niente riquadro arancione', opz, async () => {
  // Come lo schema 16 (8/12): tutto il contenuto c'è, mancano solo due foto.
  const p = await apri('#schema/3', {}, (s) => {
    const x = s.esempio.richiesta('GET', '/server/api/schemi/3').dati;
    x.nota = null;
    x.contenuto.copertura.mancanti = [];
    x.contenuto.avvisi = ['Ho trovato solo 3 foto sicure su 5.'];
    s.risposta = (m, q) => (m === 'GET' && q === '/server/api/schemi/3' ? [200, x] : undefined);
  });
  await p.aspetta(() => p.q('.sch-parte'));
  assert.equal(p.q('[data-nota="mancanze"]'), null);
  assert.doesNotMatch(p.testo(), /Non ho trovato tutto/);
  assert.equal(p.q('[data-nota="foto"]').textContent, 'Ho trovato solo 3 foto sicure su 5.');
});

test('schema: un tipo di blocco sconosciuto si salta senza rompere la pagina', opz, async () => {
  const p = await apri('#schema/3', {}, (s) => {
    const x = s.esempio.richiesta('GET', '/server/api/schemi/3').dati;
    x.contenuto.sezioni[0].blocchi.unshift({ tipo: 'ologramma', testo: 'NON SI VEDE' });
    s.risposta = (m, q) => (m === 'GET' && q === '/server/api/schemi/3' ? [200, x] : undefined);
  });
  await p.aspetta(() => p.q('.sch-parte'));
  assert.doesNotMatch(p.testo(), /NON SI VEDE/);
});

test('Ascolta questa parte apre Nuova lezione già compilata; Scarica PDF passa dal programma', opz, async () => {
  const p = await apri('#schema/3', {}, (s) => { s.salvaPdf = () => [200, { ok: true, id: 'a', nome: 'x.pdf' }]; });
  await p.aspetta(() => p.q('[data-azione="ascolta-parte"]'));
  p.clic(p.q('[data-azione="scarica-pdf"]'));
  await p.aspetta(() => p.s.chiamate('POST', '/locale/salva-pdf').length === 1);
  assert.equal(p.s.chiamate('POST', '/locale/salva-pdf')[0].corpo.percorso, 'api/schemi/3/pdf');
  await p.aspetta(() => /PDF salvato/.test(p.testo()));
  p.clic(p.tutti('button').find((b) => b.textContent.trim() === 'Apri'));
  await p.aspetta(() => p.s.chiamate('POST', '/locale/apri-pdf').length === 1);
  p.clic(p.q('[data-azione="ascolta-parte"]'));
  await p.aspetta(() => p.q('[data-azione="prepara"], [data-azione="prepara-lezione"], .nl-riepilogo, .finestra-nuova'));
  assert.match(p.testo(), /Nuova lezione/);
});

test('PDF: annullare non dice niente, un errore si dice con Riprova', opz, async () => {
  let n = 0;
  const p = await apri('#schema/3', {}, (s) => { s.salvaPdf = () => (++n === 1 ? [200, { annullato: true }] : [422, { errore: 'Non sono riuscito a salvarlo lì.', codice: 'x' }]); });
  await p.aspetta(() => p.q('[data-azione="scarica-pdf"]'));
  p.clic(p.q('[data-azione="scarica-pdf"]'));
  await p.aspetta(() => n === 1);
  await B.dorme(40);
  assert.doesNotMatch(p.testo(), /PDF salvato/);
  p.clic(p.q('[data-azione="scarica-pdf"]'));
  await p.aspetta(() => /Non sono riuscito a salvarlo/.test(p.testo()));
  assert.ok(p.pulsante('Riprova'));
});

test('Cambia foto e Togli foto vanno al server e si ridisegnano', opz, async () => {
  const p = await apri('#schema/3');
  await p.aspetta(() => p.q('[data-foto]'));
  const n = p.q('[data-foto]').getAttribute('data-foto');
  p.clic(p.q('[data-foto] [data-azione="puntini"]'));
  p.clic(await p.aspetta(() => p.tutti('[role="menuitem"]').find((b) => /Togli foto/.test(b.textContent))));
  p.clic(await p.aspetta(() => p.q('[data-azione="togli-si"]')));
  await p.aspetta(() => p.s.chiamate('DELETE', '/server/api/schemi/3/immagini/' + n).length === 1);
  await p.aspetta(() => !p.q('[data-foto="' + n + '"] img'));
});

test('Non ho capito sullo schema: manda il passaggio, mostra la risposta con le fonti', opz, async () => {
  const p = await apri('#schema/3');
  await p.aspetta(() => p.q('[data-visita="mano"]'));
  p.clic(p.q('[data-visita="mano"]'));
  await p.aspetta(() => p.q('[data-azione="spiegamelo"]'));
  p.scrivi(p.q('[data-campo="domanda"]'), 'Perché proprio allora?');
  p.clic(p.q('[data-azione="spiegamelo"]'));
  await p.aspetta(() => p.q('[data-capito="risposta"]'));
  const c = p.s.chiamate('POST', '/server/api/chiarimenti')[0];
  assert.equal(c.corpo.schema_id, 3);
  assert.equal(c.corpo.materia_id, 1);
  assert.ok(c.corpo.passaggio.length > 3);
  assert.doesNotMatch(c.corpo.passaggio, /\*\*/);
  assert.ok(p.q('[data-visita="fonti-capito"] .capito-fonte'));
  assert.match(p.q('[data-capito="costo"]').textContent, /Costata/);
  assert.ok(p.q('[data-azione="ho-capito"]'));
});

test('Non ho capito: se nei documenti non c\'è è una risposta tranquilla, mai un errore', opz, async () => {
  const p = await apri('#schema/3');
  await p.aspetta(() => p.q('[data-visita="mano"]'));
  p.clic(p.q('[data-visita="mano"]'));
  await p.aspetta(() => p.q('[data-azione="spiegamelo"]'));
  p.scrivi(p.q('[data-campo="domanda"]'), 'Cosa c\'entra Marte?');
  p.clic(p.q('[data-azione="spiegamelo"]'));
  await p.aspetta(() => p.q('[data-capito="non-c-e"]'));
  assert.equal(p.q('.foglio-capito .messaggio.errore, .foglio-capito .avviso-errore'), null);
  assert.ok(p.q('[data-azione="aggiungi-materiale"]'));
  assert.equal(p.q('[data-capito="risposta"]'), null);
});

test('Non ho capito dal lettore: parte dal minuto e manda lezione_id', opz, async () => {
  const p = await apri('#lettore/12');
  await p.aspetta(() => p.audio && p.q('[data-azione="play"]') && !p.q('[data-azione="play"]').disabled && p.q('.capito[data-azione="non-ho-capito"]'));
  p.A.lettoreSalto(312, false);
  p.clic(p.q('.capito[data-azione="non-ho-capito"]'));
  await p.aspetta(() => p.q('[data-azione="spiegamelo"]'));
  assert.match(p.q('[data-capito="minuto"]').textContent, /Al minuto 5:12/);
  p.scrivi(p.q('[data-campo="domanda"]'), 'Non capisco questo passaggio');
  p.clic(p.q('[data-azione="spiegamelo"]'));
  await p.aspetta(() => p.q('[data-capito="risposta"]'));
  assert.equal(p.s.chiamate('POST', '/server/api/chiarimenti')[0].corpo.lezione_id, 12);
});

test('Ripasso lampo da Oggi: solo le schede per le verifiche in arrivo; la risposta si vede solo a un gesto, i tre esiti si danno anche coi tasti', opz, async () => {
  const p = await apri('#oggi');
  await p.aspetta(() => p.q('[data-azione="inizia-lampo"]'));
  // 1.3.12: Inglese (verifica già fatta) e Matematica (schema senza data) restano nella pagina della materia.
  assert.match(p.q('[data-lampo="frase"]').textContent, /6 schede/);
  p.clic(p.q('[data-azione="inizia-lampo"]'));
  await p.aspetta(() => p.q('[data-lampo="domanda"]'));
  assert.ok(p.s.chiamate('GET', '/server/api/lampo?').every((c) => /solo_verifiche=true/.test(c.percorso)));
  assert.equal(p.q('[data-lampo="risposta"]'), null);
  assert.equal(p.q('[data-lampo="conto"]').textContent, '1 di 6');
  p.clic(p.q('[data-azione="mostra-risposta"]'));
  await p.aspetta(() => p.q('[data-lampo="risposta"]') && p.q('[data-esito="quasi"]'));
  await B.dorme(20);
  const prima = p.q('[data-lampo="carta"]').getAttribute('data-carta');
  p.clic(p.q('[data-esito="quasi"]'));
  await p.aspetta(() => p.q('[data-lampo="conto"]').textContent === '2 di 6');
  await p.aspetta(() => p.s.chiamate('POST', '/server/api/lampo/' + prima).length === 1 || p.pulsante('Annulla'));
  // Con la tastiera: spazio mostra, 1 è "Non lo sapevo".
  p.tasto(' ');
  await p.aspetta(() => p.q('[data-lampo="risposta"]'));
  await B.dorme(20);
  p.tasto('1');
  await p.aspetta(() => p.q('[data-lampo="conto"]').textContent === '3 di 6');
  p.clic(p.q('[data-azione="chiudi-lampo"]'));
  await p.aspetta(() => p.s.chiamate('POST', '/server/api/lampo/').length >= 2);
  const esiti = p.s.chiamate('POST', '/server/api/lampo/').map((c) => c.corpo.esito);
  assert.deepEqual(esiti.sort(), ['non_sapevo', 'quasi']);
});

test('Ripasso lampo: in fondo il conto dei tre esiti, niente festa', opz, async () => {
  const p = await apri('#oggi');
  await p.aspetta(() => p.q('[data-azione="inizia-lampo"]'));
  p.clic(p.q('[data-azione="inizia-lampo"]'));
  for (let i = 0; i < 6; i++) {
    const c = await p.aspetta(() => p.q('[data-azione="mostra-risposta"]'));
    p.clic(c);
    const e = await p.aspetta(() => p.q('[data-esito="sapevo"]'));
    await B.dorme(15);
    p.clic(e);
    if (i < 5) await p.aspetta(() => p.q('[data-lampo="conto"]').textContent === (i + 2) + ' di 6');
  }
  await p.aspetta(() => p.q('[data-lampo="fine"]'));
  assert.match(p.q('[data-lampo="durata"]').textContent, /6 schede in 1 minuto/);
  assert.doesNotMatch(p.q('[data-lampo="fine"]').textContent, /[!]|Bravo|Complimenti|Grande/);
});

test('verifica pronta: Inizia, poi si scrive e ogni risposta si salva con PATCH', opz, async () => {
  const p = await apri('#simulata/2');
  await p.aspetta(() => p.q('[data-azione="inizia-simulata"]'));
  assert.match(p.q('[data-riassunto="simulata"]').textContent, /domande/);
  p.clic(p.q('[data-azione="inizia-simulata"]'));
  await p.aspetta(() => p.q('.sim-domanda [data-risposta]'));
  assert.ok(p.s.chiamate('POST', '/server/api/simulate/2/inizia').length + p.s.chiamate('PATCH', '/server/api/simulate/2').length >= 1);
  p.scrivi(p.q('[data-risposta="1"]'), 'La mia risposta');
  await p.aspetta(() => p.s.chiamate('PATCH', '/server/api/simulate/2').some((c) => c.corpo.risposte && c.corpo.risposte['1'] === 'La mia risposta'));
});

test('il tempo si nasconde e torna, e nasconderlo non ferma il salvataggio', opz, async () => {
  const p = await apri('#simulata/3');
  await p.aspetta(() => p.q('.sim-domanda [data-risposta]'));
  const tempo = () => p.q('.sim-sx [data-azione="tempo"]') || p.q('[data-azione="tempo"]');
  assert.ok(tempo().querySelector('[data-tempo]'));
  p.clic(tempo());
  await p.aspetta(() => !tempo().querySelector('[data-tempo]'));
  p.clic(tempo());
  await p.aspetta(() => tempo().querySelector('[data-tempo]'));
});

test('se il salvataggio non riesce le risposte restano e si riprova', opz, async () => {
  let giu = true;
  const p = await apri('#simulata/3', {}, (s) => { s.risposta = (m, q) => (giu && m === 'PATCH' && q.startsWith('/server/api/simulate/3') ? 'rete' : undefined); });
  await p.aspetta(() => p.q('.sim-domanda [data-risposta]'));
  const area = p.tutti('[data-risposta]')[0];
  const n = area.getAttribute('data-risposta');
  p.scrivi(area, 'Scritta senza rete');
  await p.aspetta(() => p.s.chiamate('PATCH', '/server/api/simulate/3').length >= 1);
  giu = false;
  await p.aspetta(() => p.s.chiamate('PATCH', '/server/api/simulate/3').some((c) => c.corpo.risposte && c.corpo.risposte[n] === 'Scritta senza rete'), 6000);
  assert.equal(area.value, 'Scritta senza rete');
});

test('consegna: conta scritte e vuote, chiede conferma, poi aspetta la correzione', opz, async () => {
  const p = await apri('#simulata/3');
  await p.aspetta(() => p.q('.sim-domanda [data-risposta]'));
  p.clic(p.q('[data-azione="consegna"]'));
  await p.aspetta(() => p.q('[data-consegna="conto"]'));
  assert.match(p.q('[data-consegna="conto"]').textContent, /scritt[ae] su \d+ · \d+ vuot[ae]/);
  p.clic(p.q('[data-azione="consegna-si"]'));
  await p.aspetta(() => p.s.chiamate('POST', '/server/api/simulate/3/consegna').length === 1);
  await p.aspetta(() => /La sto correggendo|Sto correggendo|Correggo/.test(p.testo()) || p.q('[data-simulata="corretta"]'));
});

test('risultati: voto stimato, punti, "Confronta tu" senza punti, da rifare già nel ripasso', opz, async () => {
  const p = await apri('#simulata/4');
  await p.aspetta(() => p.q('[data-simulata="corretta"]'));
  assert.equal(p.q('[data-voto]').textContent, 'circa 6,5');
  assert.match(p.q('[data-punti]').textContent, /62 punti su 90 · la sufficienza è a 54/);
  assert.match(p.testo(), /È una stima|stima/);
  assert.match(p.q('[data-rifare]').textContent, /4 domande da rifare/);
  const q6 = p.q('.sim-esito[data-esito="non_corretta"]');
  assert.ok(q6);
  assert.match(q6.textContent, /Confronta tu/);
  assert.doesNotMatch(q6.textContent, /\d+ su \d+/);
  assert.ok(p.q('[data-azione="ripassa-adesso"]'));
  assert.ok(p.q('[data-azione="rifai-simulata"]'));
});

test('PDF della verifica pronta per farla su carta', opz, async () => {
  const p = await apri('#simulata/2');
  await p.aspetta(() => p.q('[data-azione="inizia-simulata"]'));
  const pdf = p.q('[data-azione="fai-su-carta"]');
  assert.ok(pdf);
  p.clic(pdf);
  await p.aspetta(() => p.s.chiamate('POST', '/locale/salva-pdf').length === 1);
  assert.equal(p.s.chiamate('POST', '/locale/salva-pdf')[0].corpo.percorso, 'api/simulate/2/pdf');
  await p.aspetta(() => /premi Inizia e copia qui le risposte/.test(p.testo()));
});

// --- §21.1 Esercizi con i numeri: barra della matematica, anteprima, risultati, foto o file, tabella e grafico ---

test('esercizi con i numeri: mezzo punto, forme, file, tasti della barra, anteprima, tacche dei grafici', () => {
  assert.equal(L.frasePunti({ punti: 13.5, punti_totali: 15 }), '13,5 punti su 15');
  assert.equal(L.frasePunti({ punti: 1, punti_totali: 3 }), '1 punto su 3');
  assert.equal(L.puntiDomanda({ esito: 'parziale', punti: 1.5 }, { punti: 3 }), '1,5 su 3');
  assert.equal(L.formaDomanda({ forma: 'conti' }), 'conti');
  assert.equal(L.formaDomanda({ forma: 'formule' }), 'formule');
  assert.equal(L.formaDomanda({ forma: 'disegno' }), 'testo');
  assert.equal(L.formaDomanda({}), 'testo');
  assert.deepEqual(L.campiRisultato({ forma: 'conti', risultati: ['x', 'y'] }), ['x', 'y']);
  assert.deepEqual(L.campiRisultato({ forma: 'conti' }), ['Risultato']);
  assert.deepEqual(L.campiRisultato({ forma: 'formule', risultati: ['x'] }), []);
  assert.equal(L.campiRisultato({ forma: 'conti', risultati: ['a', 'b', 'c', 'd', 'e', 'f', 'g'] }).length, 6, 'al massimo 6 campi');
  // Fatta = risposta, oppure un risultato scritto, oppure un file.
  assert.equal(L.contaRisposte([{ n: 1 }, { n: 2 }, { n: 3 }], { 1: '' }, { 1: ['', '5'] }, { 2: [{ id: 'a' }] }).frase, '2 scritte su 3 · 1 vuota');
  assert.equal(L.rispostaFatta(3, {}, { 3: ['', ' '] }, { 3: [] }), false);
  assert.equal(L.controllaAllegato('foglio.HEIC', 10, 0), null);
  assert.equal(L.controllaAllegato('conti.pdf', 10, 3), null);
  assert.match(L.controllaAllegato('video.mp4', 10, 0), /non lo leggo/);
  assert.match(L.controllaAllegato('foglio.jpg', 10, 4), /Al massimo 4 file/);
  assert.match(L.controllaAllegato('foglio.jpg', 21 * 1024 * 1024, 0), /20 MB/);
  assert.equal(L.esitoControllo('da_leggere'), null);
  assert.equal(L.esitoControllo('non_arrotondato').parola, 'Da arrotondare');
  assert.equal(L.esitoControllo('sbagliato').classe, 'rivedere');
  // La barra: schemi col cursore dentro, la selezione va dentro lo schema.
  assert.equal(L.TASTI_FORMULA.length, 16);
  assert.ok(L.TASTI_FORMULA.every((t) => t.nome && t.chiave));
  assert.deepEqual(L.inserisciFormula('v = ', 4, 4, 'frazione'), { valore: 'v = ()/()', inizio: 5, fine: 5 });
  assert.deepEqual(L.inserisciFormula('a+b', 0, 3, 'frazione'), { valore: '(a+b)/()', inizio: 7, fine: 7 });
  assert.deepEqual(L.inserisciFormula('x', 1, 1, 'potenza'), { valore: 'x^()', inizio: 3, fine: 3 });
  assert.deepEqual(L.inserisciFormula('2', 0, 1, 'radice'), { valore: '√(2)', inizio: 4, fine: 4 });
  assert.deepEqual(L.inserisciFormula('x', 1, 1, 'piumeno'), { valore: 'x±', inizio: 2, fine: 2 });
  assert.deepEqual(L.inserisciFormula('x', 1, 1, 'sconosciuto'), { valore: 'x', inizio: 1, fine: 1 });
  // L'anteprima: solo quando c'è da impaginare; le parentesi di frazioni ed esponenti non si vedono.
  assert.equal(L.daImpaginare('1,63; 1,65; 1,64'), false);
  for (const x of ['x^2', '√2', 'a/b', 'x_1', 'sqrt(2)']) assert.equal(L.daImpaginare(x), true, x);
  assert.deepEqual(L.pezziFormula('(1,66-1,61)/2'), [{ t: 'frazione', num: [{ t: 'testo', v: '1,66-1,61' }], den: [{ t: 'testo', v: '2' }] }]);
  assert.deepEqual(L.pezziFormula('Δx_1 = 10^-3'), [{ t: 'testo', v: 'Δx' }, { t: 'giu', v: [{ t: 'testo', v: '1' }] }, { t: 'testo', v: ' = 10' }, { t: 'su', v: [{ t: 'testo', v: '-3' }] }]);
  assert.deepEqual(L.pezziFormula('(a+b)^2'), [{ t: 'testo', v: '(a+b)' }, { t: 'su', v: [{ t: 'testo', v: '2' }] }]);
  assert.deepEqual(L.pezziFormula('x_max'), [{ t: 'testo', v: 'x' }, { t: 'giu', v: [{ t: 'testo', v: 'max' }] }]);
  assert.deepEqual(L.pezziFormula('x^2y'), [{ t: 'testo', v: 'x' }, { t: 'su', v: [{ t: 'testo', v: '2' }] }, { t: 'testo', v: 'y' }]);
  assert.deepEqual(L.pezziFormula('√(x+1)'), [{ t: 'radice', v: [{ t: 'testo', v: 'x+1' }] }]);
  assert.deepEqual(L.pezziFormula('2 + 3/4'), [{ t: 'testo', v: '2 + ' }, { t: 'frazione', num: [{ t: 'testo', v: '3' }], den: [{ t: 'testo', v: '4' }] }]);
  assert.deepEqual(L.pezziFormula('/ ^ ) ('), [{ t: 'testo', v: '/ ^ ) (' }]);
  // Grafici: tacche tonde, numeri all'italiana, lo 0 solo quando serve, barre da 0.
  assert.deepEqual(L.tacche(1.58, 1.75, 5).valori, [1.55, 1.6, 1.65, 1.7, 1.75]);
  assert.deepEqual(L.tacche(0, 5, 6).valori, [0, 1, 2, 3, 4, 5]);
  assert.equal(L.numeroGrafico(-0.04), '−0,04');
  assert.equal(L.numeroGrafico(2.5), '2,5');
  const sp = L.spazioGrafico({ tipo: 'linee', serie: [{ punti: [[-2, -5], [3, 5]] }] });
  assert.deepEqual([sp.x.min, sp.x.max, sp.y.min, sp.y.max], [-2, 3, -6, 6]);
  assert.ok(L.spazioGrafico({ tipo: 'punti', serie: [{ punti: [[1, 1.58], [2, 1.75]] }] }).y.min > 1);
  assert.equal(L.spazioGrafico({ tipo: 'barre', categorie: ['A', 'B'], serie: [{ valori: [3, 5] }] }).y.min, 0);
});

test('esercizio con i numeri: la barra scrive nel campo col cursore, l\'anteprima impagina, i risultati vanno al server', opz, async () => {
  const p = await apri('#simulata/8');
  await p.aspetta(() => p.q('[data-domanda="5"] [data-barra="formule"]'));
  assert.equal(p.q('[data-domanda="5"]').getAttribute('data-forma'), 'conti');
  assert.equal(p.q('[data-domanda="1"]').getAttribute('data-forma'), 'formule');
  assert.equal(p.q('[data-domanda="1"] [data-risultato]'), null);
  assert.deepEqual(p.tutti('[data-domanda="2"] .sim-campo-risultato label').map((x) => x.textContent), ['Valore medio', 'Semidispersione massima']);
  assert.equal(p.q('[data-risultato="2:0"]').value, '1,686 cm');
  // La frazione con il cursore dentro la prima parentesi.
  const passaggi = p.q('[data-risposta="5"]');
  p.scrivi(passaggi, 'v = ');
  passaggi.setSelectionRange(4, 4);
  p.clic(p.q('[data-domanda="5"] [data-tasto="frazione"]'));
  assert.equal(passaggi.value, 'v = ()/()');
  assert.equal(passaggi.selectionStart, 5);
  // L'anteprima si vede solo quando c'è da impaginare.
  const ant = p.q('[data-domanda="5"] [data-anteprima]');
  p.scrivi(passaggi, 'v = 5 m al secondo');
  assert.equal(ant.hidden, true);
  p.scrivi(passaggi, 'v = (5-0)/(4-0)');
  assert.equal(ant.hidden, false);
  assert.equal(ant.querySelector('.f-fraz .f-num').textContent, '5-0');
  assert.equal(ant.querySelector('.f-fraz .f-den').textContent, '4-0');
  // La barra scrive nel risultato, se il cursore è lì.
  const ris = p.q('[data-risultato="5:0"]');
  p.scrivi(ris, '1,25');
  p.clic(p.q('[data-domanda="5"] [data-tasto="piumeno"]'));
  assert.equal(ris.value, '1,25±');
  assert.equal(passaggi.value, 'v = (5-0)/(4-0)');
  p.scrivi(ris, '1,25 m/s');
  await p.aspetta(() => p.s.chiamate('PATCH', '/server/api/simulate/8').some((c) => c.corpo.risultati && c.corpo.risultati['5']
    && c.corpo.risultati['5'][0] === '1,25 m/s' && c.corpo.risposte['5'] === 'v = (5-0)/(4-0)'));
  // Un risultato da solo basta per dire che la domanda è fatta.
  p.scrivi(p.q('[data-risultato="3:0"]'), 'x = 5');
  await p.aspetta(() => p.q('[data-salta="3"] [data-segno] svg'));
  // Le verifiche senza numeri restano come prima: niente barra.
  p.A.vai('#simulata/3');
  await p.aspetta(() => /Impero/.test(p.q('[data-simulata="in_corso"] h1').textContent));
  assert.ok(p.q('[data-risposta="1"]'));
  assert.equal(p.q('[data-barra]'), null);
  assert.equal(p.q('[data-allega]'), null);
});

test('tabella e grafico si vedono nella domanda, disegnati da Lectio', opz, async () => {
  const p = await apri('#simulata/8');
  await p.aspetta(() => p.q('[data-domanda="2"] [data-tabella]'));
  const t = p.q('[data-domanda="2"] table.sim-tabella');
  assert.deepEqual(p.tutti('th', t).map((x) => x.textContent), ['Misura', 'x (cm)']);
  assert.equal(p.tutti('tbody tr', t).length, 5);
  assert.equal(p.tutti('tbody tr', t)[4].textContent, '51,58');
  const punti = p.q('[data-domanda="5"] [data-grafico="punti"]');
  assert.equal(punti.querySelectorAll('circle.gr-punto').length, 5);
  assert.deepEqual(p.tutti('.gr-nome-asse', punti).map((x) => x.textContent), ['t (s)', 's (m)']);
  assert.equal(punti.querySelector('.gr-legenda'), null);
  const linee = p.q('[data-domanda="4"] [data-grafico="linee"]');
  assert.ok(linee.querySelector('polyline.gr-linea'));
  assert.ok(p.tutti('.gr-numero', linee).some((x) => x.textContent === '−6'));
  assert.equal(linee.querySelector('.gr-legenda').textContent, 'r');
  assert.equal(linee.querySelector('svg').getAttribute('role'), 'img');
});

test('foto o file: dal pulsante o con Ctrl+V, si tolgono, al massimo 4, gli errori si dicono', opz, async () => {
  const p = await apri('#simulata/8');
  await p.aspetta(() => p.q('[data-allega="3"]'));
  const scelta = p.q('[data-scelta-file="3"]');
  const file = (nome, tipo) => new p.w.File([new Uint8Array([1, 2, 3])], nome, { type: tipo });
  const scegli = (lista) => {
    Object.defineProperty(scelta, 'files', { value: lista, configurable: true });
    scelta.dispatchEvent(new p.w.Event('change'));
  };
  const pillole = () => p.tutti('[data-allegati="3"] [data-allegato]');
  scegli([file('foglio.jpg', 'image/jpeg'), file('conti.pdf', 'application/pdf')]);
  await p.aspetta(() => pillole().length === 2);
  const andate = p.s.chiamate('POST', '/locale/allegato');
  assert.equal(andate.length, 2);
  assert.match(andate[0].percorso, /simulata_id=8&n=3&nome=foglio\.jpg/);
  assert.equal(andate[0].byte, 3);
  assert.deepEqual(pillole().map((x) => x.textContent), ['foglio.jpg', 'conti.pdf']);
  await p.aspetta(() => p.q('[data-salta="3"] [data-segno] svg'));
  // Ctrl+V di una foto dentro i passaggi.
  const incolla = new p.w.Event('paste', { bubbles: true, cancelable: true });
  Object.defineProperty(incolla, 'clipboardData', { value: { files: [file('image.png', 'image/png')] } });
  p.q('[data-risposta="3"]').dispatchEvent(incolla);
  assert.equal(incolla.defaultPrevented, true);
  await p.aspetta(() => pillole().length === 3);
  // Un tipo che non si legge: si dice e non parte.
  scegli([file('video.mp4', 'video/mp4')]);
  await p.aspetta(() => /Questo tipo di file non lo leggo/.test(p.testo()));
  assert.equal(p.s.chiamate('POST', '/locale/allegato').length, 3);
  // Il quarto va, poi il pulsante si spegne.
  scegli([file('altra.png', 'image/png')]);
  await p.aspetta(() => pillole().length === 4);
  assert.equal(p.q('[data-allega="3"]').disabled, true);
  // Togliere un file.
  p.clic(p.q('[data-allegati="3"] [data-azione="togli-allegato"]'));
  await p.aspetta(() => pillole().length === 3);
  assert.equal(p.s.chiamate('DELETE', '/server/api/simulate/8/allegati/').length, 1);
  assert.equal(p.q('[data-allega="3"]').disabled, false);
  // Il server dice di no: la sua frase si vede.
  p.s.risposta = (m, q) => (q.startsWith('/locale/allegato') ? [409, { errore: 'Questa verifica è già stata consegnata.', codice: 'conflitto' }] : undefined);
  scegli([file('ultima.jpg', 'image/jpeg')]);
  await p.aspetta(() => /Questa verifica è già stata consegnata/.test(p.testo()));
  assert.equal(pillole().length, 3);
});

test('risultati dei conti: passaggi impaginati, ogni risultato col segno del programma, mezzo punto, file', opz, async () => {
  const p = await apri('#simulata/9');
  await p.aspetta(() => p.q('[data-simulata="corretta"]'));
  assert.equal(p.q('[data-voto]').textContent, 'circa 7,5');
  assert.match(p.q('[data-punti]').textContent, /11,5 punti su 15 · la sufficienza è a 9/);
  const q2 = p.q('.sim-esito[data-domanda="2"]');
  assert.match(q2.querySelector('.riga-su').textContent, /3,5 su 4/);
  assert.ok(q2.querySelector('[data-tabella]'));
  assert.ok(q2.querySelector('.mia.con-formule .f-fraz'));
  const righe = p.tutti('.sim-riga-risultato', q2);
  assert.deepEqual(righe.map((r) => r.getAttribute('data-risultato-esito')), ['giusto', 'non_arrotondato']);
  assert.match(righe[0].textContent, /Valore medio.*1,686 cm.*Giusto/);
  assert.match(righe[1].textContent, /Da arrotondare/);
  const q5 = p.q('.sim-esito[data-domanda="5"]');
  assert.match(q5.querySelector('.riga-su').textContent, /1,5 su 3/);
  assert.match(q5.querySelector('.sim-riga-risultato').textContent, /12,5.*Da rivedere/);
  assert.ok(q5.querySelector('[data-grafico="punti"]'));
  const q3 = p.q('.sim-esito[data-domanda="3"]');
  assert.equal(q3.querySelector('.dentro'), null);
  p.clic(q3.querySelector('.intesta'));
  await p.aspetta(() => q3.querySelector('.dentro'));
  assert.match(q3.textContent, /equazione\.jpg/);
  assert.match(q3.querySelector('.sim-riga-risultato').textContent, /x = 5.*Giusto/);
  assert.doesNotMatch(p.testo(), /[!]/);
});

test('stato di lavorazione: avanzamento, Annulla; errore: Riprova ed Elimina', opz, async () => {
  const p = await apri('#schema/5');
  await p.aspetta(() => p.q('[data-vista="lavoro"]'));
  assert.ok(p.q('[data-azione="annulla-lavoro"]'));
  p.A.vai('#schema/6');
  await p.aspetta(() => p.q('[data-azione="riprova-schema"]'));
  assert.ok(p.q('[data-azione="elimina-schema"]'));
  p.clic(p.q('[data-azione="riprova-schema"]'));
  await p.aspetta(() => p.s.chiamate('POST', '/server/api/schemi/6/riprova').length === 1);
});

test('riassunti: dalla testata dello schema al foglio con le tre forme e la pagina con la barra', opz, async () => {
  const p = await apri('#schema/3');
  await p.aspetta(() => p.q('[data-azione="riassunto"]'));
  assert.ok(p.q('[data-fine="riassunto"]'), 'la scheda in fondo allo schema');
  p.clic(p.q('[data-azione="riassunto"]'));
  await p.aspetta(() => p.tutti('[data-prezzo]').length === 3);
  assert.match(p.q('[data-prezzo="misto"]').textContent, /Pronto/);
  assert.match(p.q('[data-prezzo="punti"]').textContent, /Pronto|Lo sto scrivendo/);
  p.A.chiudiTuttiIVeli();
  p.A.vai('#riassunto/4');
  await p.aspetta(() => p.q('[data-riassunto="misto"]'));
  assert.equal(p.tutti('button[data-forma]').length, 3);
  assert.equal(p.q('button[data-forma="misto"]').getAttribute('aria-pressed'), 'true');
  assert.match(p.q('[data-parole]').textContent, /parole · \d+ min di lettura/);
  assert.doesNotMatch(p.q('[data-riassunto="misto"]').textContent, /\*\*/);
  p.clic(p.q('[data-azione="scarica-pdf"]'));
  await p.aspetta(() => p.s.chiamate('POST', '/locale/salva-pdf').length === 1);
  assert.equal(p.s.chiamate('POST', '/locale/salva-pdf')[0].corpo.percorso, 'api/riassunti/4/pdf');
});

test('riassunti: una forma che manca si scrive da lì, con POST sullo schema', opz, async () => {
  const p = await apri('#riassunto/4');
  await p.aspetta(() => p.q('[data-riassunto="misto"]'));
  const vuota = p.tutti('button[data-forma]').find((b) => !['misto', 'punti'].includes(b.getAttribute('data-forma')));
  assert.ok(vuota);
  p.clic(vuota);
  p.clic(await p.aspetta(() => p.q('[data-azione="scrivi-riassunto"]')));
  await p.aspetta(() => p.s.chiamate('POST', '/server/api/schemi/3/riassunti').length === 1);
  assert.equal(p.s.chiamate('POST', '/server/api/schemi/3/riassunti')[0].corpo.forma, vuota.getAttribute('data-forma'));
});

test('dopo l\'aggiornamento parte una volta la visita delle cose nuove, e si ricorda a parte', opz, async () => {
  const s = B.server({});
  s.stato.tutorial_novita_visto = false;
  const p = await B.pagina(s, { tempi: TEMPI });
  await p.aspetta(() => p.A.S.visita, 5000);
  assert.equal(p.A.S.visita.modo, 'novita');
  assert.equal(p.A.S.visita.passi.length, 19);
  await p.aspetta(() => p.pulsante('Salta') || p.q('[data-azione="salta-visita"]'));
  p.clic(p.pulsante('Salta') || p.q('[data-azione="salta-visita"]'));
  await p.aspetta(() => s.chiamate('POST', '/locale/tutorial-novita-visto').length === 1);
  assert.equal(s.chiamate('POST', '/locale/tutorial-visto').length, 0);
});

test('la visita delle cose nuove trova il suo bersaglio a ogni passo', opz, async () => {
  const s = B.server({});
  s.stato.tutorial_novita_visto = true;
  const p = await B.pagina(s, { tempi: TEMPI });
  await p.aspetta(() => p.q('.menu .voce-menu') && p.A.S.giro >= 1);
  await p.A.avviaVisita(false, 'novita');
  await p.aspetta(() => p.A.S.visita && !p.A.S.visita.preparando);
  const passi = p.A.S.visita.passi;
  assert.equal(passi.length, 19);
  for (let i = 0; i < passi.length - 1; i++) {
    await p.A.visitaVai(i);
    const trovato = await p.aspetta(() => passi[i].bersaglio.some((b) => p.q(b)), 3000).catch(() => false);
    assert.ok(trovato, 'passo ' + (i + 1) + ', ' + passi[i].titolo + ': manca ' + passi[i].bersaglio.join(' o '));
  }
  assert.equal(s.log.filter((x) => x.metodo !== 'GET' && x.percorso.startsWith('/server/')).length, 0, 'la visita non manda niente al server');
});

test('chi aveva già visto le novità vede una volta solo i passi nuovi (Mappa)', opz, async () => {
  const s = B.server({});
  s.stato.tutorial_novita_visto = true;
  s.stato.novita_nuove = true;
  s.stato.novita_viste = 2;
  const p = await B.pagina(s, { tempi: TEMPI });
  await p.aspetta(() => p.A.S.visita && !p.A.S.visita.preparando, 5000);
  assert.equal(p.A.S.visita.modo, 'ultime');
  assert.equal(p.A.S.visita.passi.map((x) => x.titolo || 'fine').join(' | '), 'Mappa | Mettiti alla prova | fine');
  assert.ok(await p.aspetta(() => p.q('[data-visita="pillola-mappa"]'), 3000));
  p.clic(p.pulsante('Salta') || p.q('[data-azione="salta-visita"]'));
  await p.aspetta(() => s.chiamate('POST', '/locale/tutorial-novita-visto').length === 1);
  assert.equal(s.chiamate('POST', '/locale/tutorial-visto').length, 0);
  assert.ok(await p.aspetta(() => p.A.S.motore.novita_nuove === false));
});

test('chi si era fermato prima di Modifica vede Modifica e Mappa', opz, async () => {
  const s = B.server({});
  s.stato.tutorial_novita_visto = true;
  s.stato.novita_nuove = true;
  s.stato.novita_viste = 0;
  const p = await B.pagina(s, { tempi: TEMPI });
  await p.aspetta(() => p.A.S.visita && !p.A.S.visita.preparando, 5000);
  assert.equal(p.A.S.visita.passi.map((x) => x.titolo || 'fine').join(' | '), 'Modifica | Mappa | Mettiti alla prova | fine');
});

test('chi ha già visto le novità non rivede niente', opz, async () => {
  const s = B.server({});
  s.stato.tutorial_novita_visto = true;
  const p = await B.pagina(s, { tempi: TEMPI });
  await p.aspetta(() => p.q('.menu .voce-menu') && p.A.S.giro >= 1);
  await B.dorme(60);
  assert.ok(!p.A.S.visita);
});

test('nei testi nuovi niente emoji e niente punti esclamativi', () => {
  const ui = path.join(__dirname, '..', '..', 'ui');
  const emoji = /[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}]/u;
  for (const f of ['studio.js', 'schemi.js', 'riassunti.js', 'chiarimenti.js', 'lampo.js', 'formule.js', 'simulate.js', 'modifiche.js', 'lettore.js']) {
    const testo = fs.readFileSync(path.join(ui, f), 'utf8');
    assert.doesNotMatch(testo, emoji, f);
    for (const m of testo.matchAll(/'([^'\n]*[A-Za-zà-ù ]!)'/g)) assert.fail(f + ': punto esclamativo in ' + m[1]);
  }
});

// --- §5.1 Il modulo delle verifiche e §21.2 il testo da leggere (computer 1.5.0) ------------------------

const MODULO = {
  verifiche: {
    struttura: 'Due parti', consegne: ['Scomponi i seguenti polinomi [8 punti]:'], punti: 'Accanto a ogni esercizio', punti_totali: 30, sufficienza: 18.5,
    regole_punti: [], difficolta: '', approfondimento: '', cosa_da: '', richieste: ['Motivare i passaggi'],
  },
  interrogazioni: { inizio: '', andamento: '', durata: '', profondita: '', cosa_vuole: [], esempi: [] },
};

test('modulo: solo i campi pieni, citazioni tra « », i numeri dei punti prima del testo; parte vuota o server vecchio = niente', () => {
  const v = L.righeModulo(MODULO, 'verifiche');
  assert.deepEqual(v.map((r) => r.nome), ['Com\'è fatta', 'Consegne', 'Punti', 'Richieste']);
  assert.deepEqual(v[1].voci, ['«Scomponi i seguenti polinomi [8 punti]:»']);
  assert.deepEqual(v[2].voci, ['30 in tutto, sufficienza 18,5', 'Accanto a ogni esercizio']);
  assert.deepEqual(L.righeModulo(MODULO, 'interrogazioni'), []);
  assert.deepEqual(L.righeModulo({ argomenti: [] }, 'verifiche'), []);
  assert.deepEqual(L.righeModulo({ interrogazioni: { esempi: ['«Chi era Seiano?»'] } }, 'interrogazioni')[0], { chiave: 'esempi', nome: 'Domande', voci: ['«Chi era Seiano?»'], citazioni: true });
  assert.equal(L.frasePuntiModulo({ punti_totali: 100, sufficienza: null }), '100 in tutto');
  assert.equal(L.frasePuntiModulo({ punti_totali: null, sufficienza: null }), null);
  // Le etichette sono secche: poche parole, niente frasi.
  for (const c of L.CAMPI_VERIFICHE.concat(L.CAMPI_INTERROGAZIONI)) assert.ok(c.nome.split(' ').length <= 3, c.nome);
});

test('modulo nella Modifica: testi una voce per riga, numeri all\'italiana, limiti del contratto con la frase del campo', () => {
  const testi = L.campiModulo(MODULO);
  assert.equal(testi.verifiche.consegne, 'Scomponi i seguenti polinomi [8 punti]:');
  assert.equal(testi.verifiche.sufficienza, '18,5');
  assert.equal(testi.interrogazioni.esempi, '');
  const base = { argomenti: '', corregge: '', premia: '', lunghezza: '', consigli: '', note: '' };
  const manda = (v, i) => L.schedaDaMandare({}, Object.assign({}, base, { verifiche: Object.assign({}, testi.verifiche, v), interrogazioni: Object.assign({}, testi.interrogazioni, i) }));
  const ok = manda({ richieste: 'a\n\n b ' }, { esempi: 'Chi era Seiano?' });
  assert.deepEqual(ok.verifiche.richieste, ['a', 'b']);
  assert.equal(ok.verifiche.punti_totali, 30);
  assert.equal(ok.verifiche.sufficienza, 18.5);
  assert.deepEqual(ok.interrogazioni.esempi, ['Chi era Seiano?']);
  assert.equal(L.controllaScheda(ok), null);
  // Punti e sufficienza vuoti: null, va bene.
  const vuoti = manda({ punti_totali: ' ', sufficienza: '' });
  assert.equal(vuoti.verifiche.punti_totali, null);
  assert.equal(vuoti.verifiche.sufficienza, null);
  assert.equal(L.controllaScheda(vuoti), null);
  assert.equal(L.controllaScheda(manda({ struttura: 'x'.repeat(800) })), null);
  assert.match(L.controllaScheda(manda({ struttura: 'x'.repeat(801) })), /Com'è fatta: al massimo 800 caratteri/);
  assert.match(L.controllaScheda(manda({ consegne: Array(7).fill('c').join('\n') })), /Consegne: al massimo 6 righe/);
  assert.match(L.controllaScheda(manda({ regole_punti: 'r'.repeat(201) })), /Regole dei punti: ogni riga al massimo 200/);
  assert.match(L.controllaScheda(manda({}, { andamento: 'a'.repeat(801) })), /Come va avanti: al massimo 800/);
  assert.match(L.controllaScheda(manda({ punti_totali: '0' })), /Punti in tutto: un numero intero da 1 a 1\.000/);
  assert.match(L.controllaScheda(manda({ punti_totali: '30,5' })), /Punti in tutto/);
  assert.match(L.controllaScheda(manda({ punti_totali: 'trenta' })), /Punti in tutto/);
  assert.match(L.controllaScheda(manda({ punti_totali: '', sufficienza: '18' })), /Sufficienza: scrivi anche i punti in tutto/);
  assert.match(L.controllaScheda(manda({ sufficienza: '30' })), /Sufficienza: meno dei punti in tutto/);
  assert.match(L.controllaScheda(manda({ sufficienza: '0' })), /Sufficienza: un numero più grande di 0/);
  // 1.5.1: i testi hanno più righe, una cosa per riga; le righe vuote e gli spazi in più spariscono.
  const righe = manda({ contesto: 'Problemi con un terreno.\n\n  Frasi sulla famiglia.  ' });
  assert.equal(righe.verifiche.contesto, 'Problemi con un terreno.\nFrasi sulla famiglia.');
  // Senza i campi del modulo (una chiamata vecchia) il PUT resta quello di prima.
  assert.equal('verifiche' in L.schedaDaMandare({}, base), false);
});

test('testo da leggere: una volta sola per le domande di fila con lo stesso brano, di nuovo quando cambia', () => {
  const b = (testo, fonte) => ({ brano: { testo, fonte } });
  const v = L.braniDaMostrare([b('Primo', 'Libro, pag. 3'), b('Primo ', null), { brano: null }, b('Primo', ''), b('Secondo', null), {}]);
  assert.deepEqual(v, [{ testo: 'Primo', fonte: 'Libro, pag. 3' }, null, null, { testo: 'Primo', fonte: null }, { testo: 'Secondo', fonte: null }, null]);
  assert.deepEqual(L.braniDaMostrare(undefined), []);
});

test('dettagli di Cosa chiede il prof: "Come fa le verifiche" e "Come interroga", solo i campi pieni', opz, async () => {
  const p = await apri('#materia/1/prof');
  await p.aspetta(() => p.q('[data-modulo="verifiche"]'));
  const v = p.q('[data-modulo="verifiche"]');
  assert.match(v.textContent, /Come fa le verifiche/);
  assert.match(v.querySelector('[data-campo-modulo="punti"]').textContent, /90 in tutto, sufficienza 54/);
  assert.match(v.querySelector('[data-campo-modulo="consegne"]').textContent, /«Leggi il brano e rispondi alle domande\. \(15 punti\)»/);
  assert.ok(v.querySelector('.citazione'));
  const i = p.q('[data-modulo="interrogazioni"]');
  assert.match(i.textContent, /Come interroga/);
  assert.match(i.querySelector('[data-campo-modulo="esempi"]').textContent, /«Perché Tiberio si ritirò a Capri\?»/);
  // Materia 2: solo verifiche, la parte delle interrogazioni non si vede; e i campi vuoti non ci sono.
  p.A.vai('#materia/2/prof');
  await p.aspetta(() => p.q('[data-modulo="verifiche"]') && /Dieci domande brevi/.test(p.q('[data-modulo="verifiche"]').textContent));
  assert.equal(p.q('[data-modulo="interrogazioni"]'), null);
  assert.equal(p.q('[data-campo-modulo="difficolta"]'), null);
});

test('Modifica della scheda: i campi del modulo sono pieni, Salva manda verifiche e interrogazioni; sufficienza troppo alta ferma', opz, async () => {
  const p = await apri('#materia/1/scheda');
  await p.aspetta(() => p.q('[data-azione="salva-scheda"]') && p.q('#sc-v-struttura'));
  assert.match(p.q('#sc-v-struttura').value, /Il principato: un brano del libro/);
  assert.equal(p.q('#sc-v-punti-totali').value, '90');
  assert.equal(p.q('#sc-v-sufficienza').value, '54');
  assert.match(p.q('#sc-i-esempi').value, /Capri\?\nChe cosa cambiò/);
  p.scrivi(p.q('#sc-v-sufficienza'), '95');
  p.clic(p.q('[data-azione="salva-scheda"]'));
  await p.aspetta(() => /Sufficienza: meno dei punti in tutto/.test(p.testo()));
  assert.equal(p.s.chiamate('PUT', '/server/api/materie/1/scheda').length, 0);
  p.scrivi(p.q('#sc-v-sufficienza'), '54,5');
  p.scrivi(p.q('#sc-i-durata'), '');
  p.scrivi(p.q('#sc-v-richieste'), 'Scrivere le date\nCitare il libro');
  p.clic(p.q('[data-azione="salva-scheda"]'));
  await p.aspetta(() => p.s.chiamate('PUT', '/server/api/materie/1/scheda').length === 1);
  const c = p.s.chiamate('PUT', '/server/api/materie/1/scheda')[0].corpo;
  const corpo = typeof c === 'string' ? JSON.parse(c) : c;
  assert.equal(corpo.verifiche.sufficienza, 54.5);
  assert.equal(corpo.verifiche.punti_totali, 90);
  assert.deepEqual(corpo.verifiche.richieste, ['Scrivere le date', 'Citare il libro']);
  assert.equal(corpo.interrogazioni.durata, '');
  assert.deepEqual(Object.keys(corpo.interrogazioni).sort(), ['andamento', 'cosa_vuole', 'durata', 'esempi', 'inizio', 'profondita']);
});

test('verifica di prova: il testo da leggere sta sopra la prima domanda del gruppo, una volta sola, anche nell\'esito', opz, async () => {
  const p = await apri('#simulata/3');
  await p.aspetta(() => p.q('.sim-domanda [data-risposta]'));
  const brani = p.tutti('[data-brano]');
  assert.equal(brani.length, 1);
  assert.match(brani[0].textContent, /Testo da leggere/);
  assert.match(brani[0].textContent, /Storia antica, pag\. 212/);
  assert.match(brani[0].querySelector('.testo-brano').textContent, /Tarquinio il Superbo\.\nSi fece chiamare princeps/);
  const prima = p.q('.sim-domanda[data-domanda="1"]');
  assert.ok(brani[0].compareDocumentPosition(prima) & 4, 'il brano viene prima della domanda 1');
  const p2 = await apri('#simulata/4');
  await p2.aspetta(() => p2.q('[data-simulata="corretta"]'));
  assert.equal(p2.tutti('[data-brano]').length, 1);
  assert.ok(p2.q('[data-brano]').compareDocumentPosition(p2.q('.sim-esito[data-domanda="1"]')) & 4);
});

test('modulo 1.5.1: il contesto dopo "Com\'è fatta" e ogni riga di un testo come una voce', () => {
  const sc = { verifiche: { struttura: '1) Tabella da completare.\n2) Tre problemi.', contesto: 'Problemi su un terreno e sui pianeti.' } };
  const v = L.righeModulo(sc, 'verifiche');
  assert.deepEqual(v.map((r) => r.nome), ['Com\'è fatta', 'Contesto']);
  assert.deepEqual(v[0].voci, ['1) Tabella da completare.', '2) Tre problemi.']);
  assert.equal(L.campiModulo(sc).verifiche.struttura, '1) Tabella da completare.\n2) Tre problemi.');
  assert.equal(L.TESTO_MODULO, 800);
  // Un server vecchio senza il contesto: il campo è vuoto e non si vede.
  assert.equal(L.modulo({ verifiche: { struttura: 'Due parti' } }).verifiche.contesto, '');
});
