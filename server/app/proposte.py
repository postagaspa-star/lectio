"""Le opzioni di "Com'è andata" quando per la verifica non c'era niente di preparato (contratto 7, server 1.6.6).

Richiesta di Andrea del 16/12/2026: "anche se non ho fatto nessuna lezione lui non può semplicemente darmi un campo
bianco da riempire; facciamo che lui dia comunque delle opzioni su cosa mettere a scelta multipla".

- Gli argomenti li propone l'AI una volta sola per verifica, dal titolo e dal materiale della materia, e restano in
  `eventi.proposte`. Se l'AI non risponde (o il mese è finito) si propongono i titoli del materiale, gratis, e la
  volta dopo si riprova.
- I tipi di domanda sono un elenco fisso, gratis: prima quelli che il prof usa già.
- Una proposta spuntata dice cosa è uscito, ma non è una cosa che Lectio aveva previsto: non conta nella centratura."""

import json
import logging
import sqlite3
import threading

from . import ai, db, prompt, regole, titoli
from .rete import ErroreFornitore
from .spesa import TettoRaggiunto

log = logging.getLogger("uvicorn.error")

MASSIMO_VOCI = 8
MINIMO_VOCI = 3
FILE_LETTI = 4  # quanti file si leggono per proporre: quelli che parlano dell'argomento
CARATTERI_FILE = 1_800
TITOLI_IN_PIU = 30
TOKEN_USCITA = 500
LINGUE = ("ingles", "tedesc", "frances", "spagnol", "latin", "grec", "russ", "cines", "lingu")

_lucchetto = threading.Lock()  # due aperture insieme della stessa pagina non pagano due volte


def _pulita(voce) -> str:
    return " ".join(str(voce or "").split()).strip(" .;:,«»\"")[:80]


def _senza_doppioni(voci) -> list[str]:
    uscita, viste = [], set()
    for v in voci:
        t = _pulita(v)
        if len(t) >= 3 and t.casefold() not in viste:
            viste.add(t.casefold())
            uscita.append(t[:1].upper() + t[1:])
    return uscita


def valida(o: dict) -> list[str]:
    voci = o.get("voci")
    if not isinstance(voci, list) or any(not isinstance(v, str) for v in voci):
        return ['serve "voci", una lista di testi']
    if len(_senza_doppioni(voci)) < MINIMO_VOCI:
        return ['servono da 6 a 8 "voci" diverse']
    if any(len(_pulita(v).split()) > 9 for v in voci):
        return ['ogni voce deve avere da 1 a 6 parole']
    return []


def salvate(evento: sqlite3.Row) -> dict:
    try:
        dati = json.loads(evento["proposte"] or "{}")
    except ValueError:
        dati = {}
    return dati if isinstance(dati, dict) else {}


def voci_di(evento: sqlite3.Row) -> dict[str, str]:
    """Chiave → testo delle proposte salvate ("proposta:3": "La legge oraria")."""
    return {f"proposta:{v['n']}": v["testo"] for v in salvate(evento).get("voci") or []}


def nome_tipo(chiave: str) -> str | None:
    """"tipo:esercizio" → "esercizi"; None se non è un tipo di domanda."""
    parte, _, tipo = chiave.partition(":")
    return prompt.TIPI_DOMANDA_IN_PAROLE[tipo] if parte == "tipo" and tipo in prompt.TIPI_DOMANDA and tipo != "altro" else None


def tipi(materia: sqlite3.Row, scheda: dict | None) -> list[dict]:
    """I tipi di domanda da spuntare: prima quelli che il prof usa di più. Le traduzioni solo nelle lingue."""
    quote = {t["tipo"]: float(t.get("quota") or 0) for t in (scheda or {}).get("tipi_domanda") or [] if isinstance(t, dict) and t.get("tipo")}
    lingua = any(titoli.senza_accenti(p).startswith(LINGUE) for p in str(materia["nome"]).split())
    scelti = [t for t in prompt.TIPI_DOMANDA if t != "altro" and (t != "traduzione" or lingua or quote.get(t))]
    scelti.sort(key=lambda t: -quote.get(t, 0))  # a parità resta l'ordine dell'elenco
    return [{"chiave": f"tipo:{t}", "testo": prompt.TIPI_DOMANDA_IN_PAROLE[t].capitalize()} for t in scelti]


def _materiale(conn: sqlite3.Connection, materia_id: int, argomento: str) -> tuple[list[dict], list[str]]:
    """I file che parlano dell'argomento (o, se non si trovano, gli ultimi) e i titoli degli altri."""
    righe = [dict(r) for r in conn.execute(
        "SELECT m.id, m.tipo, m.titolo, m.data, m.testo, c.nome AS cartella FROM materiali m LEFT JOIN cartelle c"
        " ON c.id = m.cartella_id WHERE m.materia_id = ? AND m.stato = 'pronto' ORDER BY m.data DESC, m.id DESC", (materia_id,))]
    punti = titoli.suggeriti(argomento, righe)["punti"] if argomento else {}
    adatti = sorted((r for r in righe if punti.get(str(r["id"]))), key=lambda r: -punti[str(r["id"])])[:FILE_LETTI]
    letti = adatti or righe[:FILE_LETTI]
    scelti = {r["id"] for r in letti}
    return ([{"id": f"M{i}", "tipo": r["tipo"], "titolo": r["titolo"], "data": r["data"], "testo": (r["testo"] or "")[:CARATTERI_FILE]}
             for i, r in enumerate(letti, start=1)],
            [r["titolo"] for r in righe if r["id"] not in scelti][:TITOLI_IN_PIU])


def prepara(ctx, evento_id: int, scheda: dict | None) -> list[dict]:
    """Le proposte della verifica, scritte adesso se non ci sono ancora. Non solleva mai per colpa dell'AI."""
    mia = "ai" if ctx.testo.a_pagamento else "prova"  # quelle finte non restano quando arriva la chiave
    with _lucchetto:
        with db.aperta(ctx.settings.db_path) as conn:
            e = conn.execute("SELECT * FROM eventi WHERE id = ?", (evento_id,)).fetchone()
            prima = salvate(e)
            if prima.get("da") != mia:
                materia = conn.execute("SELECT * FROM materie WHERE id = ?", (e["materia_id"],)).fetchone()
                letti, altri = _materiale(conn, e["materia_id"], e["argomento"] or "")
        if prima.get("da") == mia:
            return _in_uscita(prima["voci"])
        ricorrenti = [a["nome"] for a in (regole.adatta(scheda, e["argomento"] or "") or {}).get("argomenti") or [] if isinstance(a, dict) and a.get("nome")]
        da = mia
        try:
            oggetto = ai.chiedi_json(
                cassa=ctx.cassa, fornitore=ctx.testo, compito="proposte",
                messaggi=prompt.messaggi_proposte({"nome": materia["nome"], "prof": materia["prof"]}, dict(e), letti, altri, ricorrenti),
                modello=ctx.settings.modello_piano, valida=valida, max_token=TOKEN_USCITA,
                cosa=f"Opzioni di Com'è andata, {materia['nome']}", dati={"documenti": letti, "argomento": e["argomento"]},
                materia_id=materia["id"])
            testi = _senza_doppioni(oggetto["voci"])[:MASSIMO_VOCI]
        except (TettoRaggiunto, ErroreFornitore, ai.RispostaNonUsabile) as errore:
            log.warning("evento %s: opzioni senza AI (%s)", evento_id, getattr(errore, "frase", errore))
            da, testi = "materiale", _senza_doppioni([r["titolo"] for r in letti] + altri)[:MASSIMO_VOCI]
        # I numeri vanno avanti: una pagina rimasta aperta con le opzioni di prima non spunta per sbaglio quelle nuove.
        base = max((v["n"] for v in prima.get("voci") or []), default=0)
        voci = [{"n": base + i, "testo": t} for i, t in enumerate(testi, start=1)]
        with db.aperta(ctx.settings.db_path) as conn:
            conn.execute("UPDATE eventi SET proposte = ? WHERE id = ?", (json.dumps({"da": da, "voci": voci}, ensure_ascii=False), evento_id))
        return _in_uscita(voci)


def _in_uscita(voci: list[dict]) -> list[dict]:
    return [{"chiave": f"proposta:{v['n']}", "testo": v["testo"]} for v in voci]
