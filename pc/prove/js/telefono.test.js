// L'app del telefono è questa stessa interfaccia più i file di android/ui. prepara.mjs cambia alcune parole e aggancia
// poche righe: se una frase di pc/ui cambia, qui si vede subito (e non solo quando si fa l'APK).
'use strict';

const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { execFileSync } = require('node:child_process');

test('l\'interfaccia del telefono si compone da quella del computer', () => {
  const dove = fs.mkdtempSync(path.join(os.tmpdir(), 'lectio-telefono-'));
  try {
    execFileSync(process.execPath, [path.join(__dirname, '../../../android/ui/prepara.mjs'), dove], { stdio: 'pipe' });
    const pagina = fs.readFileSync(path.join(dove, 'index.html'), 'utf8');
    for (const pezzo of ['telefono.css', 'ponte.js', 'telefono.js', 'viewport-fit=cover']) assert.ok(pagina.includes(pezzo), pezzo);
    assert.ok(pagina.indexOf('ponte.js') < pagina.indexOf('logica.js'), 'il ponte si carica per primo');
    assert.ok(pagina.indexOf('telefono.js') < pagina.indexOf('avvio.js'), 'il telefono prima di avvio');
    // App 2.0.2: toccando un interruttore in fondo a un elenco lungo saliva tutta la pagina, barra in basso compresa.
    const stile = fs.readFileSync(path.join(dove, 'stile.css'), 'utf8').replace(/\/\*[\s\S]*?\*\//g, '');
    const regola = (chi) => { const r = new RegExp('(?:^|\\n)' + chi + ' \\{([^}]*)\\}').exec(stile); assert.ok(r, chi); return r[1]; };
    assert.match(regola('html'), /overflow: hidden/);
    assert.match(regola('body'), /position: relative;[\s\S]*overflow: clip/, 'la pagina intera non scorre mai');
    assert.match(regola('\\.scorre'), /position: relative/);
    assert.match(regola('\\.interruttore'), /position: relative/, 'la casella invisibile resta nella sua riga');
    for (const nome of fs.readdirSync(dove).filter((x) => x.endsWith('.js'))) {
      const testo = fs.readFileSync(path.join(dove, nome), 'utf8');
      assert.doesNotThrow(() => new Function(testo), nome);
      assert.ok(!/(dal|sul|questo) computer\b(?![^\n]*\*\/)/.test(testo.replace(/\/\*[\s\S]*?\*\/|\/\/[^\n]*/g, '')), nome + ': c\'è ancora "computer"');
    }
  } finally {
    fs.rmSync(dove, { recursive: true, force: true });
  }
});
