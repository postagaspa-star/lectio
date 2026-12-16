/*
 * L'interfaccia del telefono nel browser del computer, per guardarla mentre la si scrive (niente app, niente server vero).
 * Si ricompone a ogni richiesta. Esempio: http://127.0.0.1:8613/?prova=1&scena=oggi&tema=chiaro
 */
import { createServer } from 'node:http';
import { extname } from 'node:path';
import { componi } from './prepara.mjs';

const TIPI = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8', '.ttf': 'font/ttf', '.txt': 'text/plain; charset=utf-8' };
const porta = Number(process.env.PORT || process.argv[2] || 8613);
createServer((req, res) => {
  const nome = decodeURIComponent(new URL(req.url, 'http://x').pathname).replace(/^\/+/, '') || 'index.html';
  try {
    const dati = componi().get(nome);
    if (!dati) { res.writeHead(404).end(); return; }
    res.writeHead(200, { 'Content-Type': TIPI[extname(nome)] || 'application/octet-stream', 'Cache-Control': 'no-store' }).end(dati);
  } catch (e) {
    res.writeHead(500, { 'Content-Type': 'text/plain; charset=utf-8' }).end(String(e.message));
  }
}).listen(porta, '127.0.0.1', () => console.log('http://127.0.0.1:' + porta + '/?prova=1&scena=oggi'));
