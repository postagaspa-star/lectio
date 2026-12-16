/*
 * Lectio per il telefono: l'interfaccia è quella del computer (pc/ui), una fonte sola.
 *
 * Qui si compone la cartella che finisce nell'app:
 *   - tutti i file di pc/ui;
 *   - i file del telefono (questa cartella): ponte.js, telefono.css/js, telefono-studio.css/js;
 *   - index.html con i file del telefono agganciati;
 *   - le parole giuste per il telefono (parole.json, parole-studio.json): "computer" → "telefono", "Fai clic" → "Tocca".
 *
 * Una frase dell'elenco che nel file del computer non c'è più FERMA la build: vuol dire che sul computer è cambiata
 * e va riguardata anche qui.
 *
 *   node prepara.mjs <cartella di destinazione>
 */
import { mkdirSync, readFileSync, readdirSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { dirname, join, relative, sep } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const QUI = dirname(fileURLToPath(import.meta.url));
const PC = join(QUI, '..', '..', 'pc', 'ui');
const DEL_TELEFONO = ['ponte.js', 'telefono.css', 'telefono-studio.css', 'telefono.js', 'telefono-studio.js'];
const PAROLE = ['parole.json', 'parole-studio.json'];

function file(cartella, base = cartella) {
  return readdirSync(cartella).flatMap((n) => {
    const p = join(cartella, n);
    return statSync(p).isDirectory() ? file(p, base) : [relative(base, p).split(sep).join('/')];
  });
}

function cambia(testo, da, a, dove) {
  if (!testo.includes(da)) throw new Error(dove + ': non trovo più «' + da + '»');
  return testo.split(da).join(a);
}

/** Tutti i file dell'interfaccia del telefono: nome → Buffer. */
export function componi() {
  const esito = new Map();
  // Git su Windows può dare i file con gli a capo \r\n: le parole da cambiare prendono anche più righe, quindi si parte da \n.
  const leggi = (p) => (/\.(js|css|html)$/.test(p) ? Buffer.from(readFileSync(p, 'utf8').replace(/\r\n/g, '\n'), 'utf8') : readFileSync(p));
  for (const n of file(PC)) esito.set(n, leggi(join(PC, n)));
  for (const n of DEL_TELEFONO) esito.set(n, leggi(join(QUI, n)));

  let pagina = esito.get('index.html').toString('utf8');
  pagina = cambia(pagina, 'content="width=device-width, initial-scale=1"', 'content="width=device-width, initial-scale=1, viewport-fit=cover"', 'index.html');
  pagina = cambia(pagina, '</head>', '  <link rel="stylesheet" href="telefono.css">\n  <link rel="stylesheet" href="telefono-studio.css">\n  <script src="ponte.js"></script>\n</head>', 'index.html');
  pagina = cambia(pagina, '<script src="avvio.js"></script>', '<script src="telefono.js"></script>\n  <script src="telefono-studio.js"></script>\n  <script src="avvio.js"></script>', 'index.html');
  esito.set('index.html', Buffer.from(pagina, 'utf8'));

  for (const elenco of PAROLE) {
    const parole = JSON.parse(readFileSync(join(QUI, elenco), 'utf8'));
    for (const [nome, coppie] of Object.entries(parole)) {
      if (!esito.has(nome)) throw new Error(elenco + ': il file ' + nome + ' non c\'è');
      let testo = esito.get(nome).toString('utf8');
      for (const [da, a] of coppie) testo = cambia(testo, da, a, nome);
      esito.set(nome, Buffer.from(testo, 'utf8'));
    }
  }
  return esito;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const dove = process.argv[2];
  if (!dove) { console.error('Serve la cartella di destinazione.'); process.exit(2); }
  const tutti = componi();
  rmSync(dove, { recursive: true, force: true });
  for (const [nome, dati] of tutti) {
    const p = join(dove, ...nome.split('/'));
    mkdirSync(dirname(p), { recursive: true });
    writeFileSync(p, dati);
  }
  console.log(tutti.size + ' file in ' + dove);
}
