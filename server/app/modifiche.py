"""Modifiche dopo (contratto 28): una lezione, uno schema, un riassunto, una verifica simulata o una mappa già fatti
si cambiano senza rifarli da capo.

Come lavora una modifica con l'AI:
1. schemi e lezioni: il piano della modifica. Il modello di scrittura legge TUTTE le parti (testo compreso) e la
   richiesta e dice che cosa fare di ognuna: riscriverla con un compito preciso, toglierla, oppure unirci il contenuto
   di altre parti (che di solito si tolgono). Se lo studente ha indicato delle parti si toccano quelle; un'altra solo se
   il suo contenuto va dentro una di quelle (1.8.0, contratto 28.8).
   Riassunti e verifiche no: lì il modello vede tutto e risponde con le parti che cambia e quelle da togliere; una
   mappa è un pezzo solo e si riscrive intera;
2. ogni parte si riscrive con il modello di scrittura partendo dalla STESSA richiesta della prima volta (stessi
   documenti, stesse regole), poi la versione di adesso come risposta del modello, poi il suo compito (con il testo
   delle parti da unire);
3. il solito controllo sui documenti (controllo.rivedi);
   poi (1.8.0) la rilettura della modifica intera: il modello confronta richiesta, testo di prima e testo nuovo, e le parti
   con un problema si riscrivono, al massimo due volte. Quello che resta si dice nella nota. Vale per schemi, riassunti e
   lezioni (prima della voce);
4. la versione di adesso si mette da parte (versioni) e si scrive quella nuova, tutto in una transazione: le parti
   tolte spariscono e le altre si rinumerano. La nota per lo studente comincia con quello che Lectio ha fatto davvero
   (parti tolte e unite), poi le note del modello.
5. schemi (1.7.0): foto e cartine nuove non passano dalla riscrittura. Se la richiesta le vuole, il piano lo segna, Lectio le
   cerca (cartine.py, immagini.py) e le mette nelle parti senza toccare il testo. Dalla 1.12.0 anche grafici e disegni: il
   piano dice quali aggiungere, cambiare o togliere, e disegni.py li fa uno per uno leggendo la parte già riscritta.
Il piano e ogni parte riscritta si salvano subito in /data/modifiche/<id>/: Riprova non li ripaga.

Lezioni: la voce si rifà solo per i capitoli cambiati; quelli uguali si tagliano dall'audio di prima. Le domande uguali
tengono il loro id (e le risposte date); quelle che non ci sono più restano nel database con `tolta = 1`."""

import hashlib
import json
import logging
import os
import shutil
import sqlite3
from pathlib import Path

from . import (ai, allegati, cartine, clock, controllo, db, disegni, esercizi, lampo, mappe, memoria, misure, prompt, prompt_studio, riassunti,
               schema_ripasso, simulata)
from . import immagini as foto_libere
from .audio import PAUSA_CAPITOLI
from .cartella import Cartella
from .lezione import (CAPITOLO_FINALE, CAPITOLO_FINALE_INTERROGAZIONE, CAPITOLO_FINALE_RIPASSO, Annullata,
                      ErroreLezione, Preparazione, componi, copione)
from .spesa import arrotonda_su

log = logging.getLogger("uvicorn.error")

FIGURE = ("immagine", "disegno")  # i blocchi che non passano dalla riscrittura: restano dove sono

TIPI = ("lezione", "schema", "riassunto", "simulata", "mappa")
TABELLE = {"lezione": "lezioni", "schema": "schemi", "riassunto": "riassunti", "simulata": "simulate", "mappa": "mappe"}
NOMI = {"lezione": "la lezione", "schema": "lo schema", "riassunto": "il riassunto", "simulata": "la verifica di prova",
        "mappa": "la mappa"}
FEMMINILI = ("lezione", "simulata", "mappa")
ATTIVE = ("in_coda", "in_preparazione")
RICHIESTA_MASSIMA = 600
VERSIONI_MASSIME = {"lezione": 1, "schema": 3, "riassunto": 3, "simulata": 3, "mappa": 3}
MODIFICABILI = {"lezione": ("pronta",), "schema": ("pronto",), "riassunto": ("pronto",),
                "simulata": ("pronta", "in_corso", "corretta"), "mappa": ("pronta",)}
FINALI = (CAPITOLO_FINALE, CAPITOLO_FINALE_RIPASSO, CAPITOLO_FINALE_INTERROGAZIONE)
# piano.json c'è perché una modifica può togliere capitoli (cioè blocchi del piano): Torna a prima lo rimette.
FILE_LEZIONE = ("capitoli.json", "copione.json", "lezione.mp3", "piano.json")
FRASE_VECCHIA = "Questa cosa è stata fatta con una versione vecchia di Lectio e non si può modificare: fanne una nuova."
FRASE_CAMBIATA = "Nel frattempo è cambiata: la modifica non si può più mettere. Tocca Lascia stare e riprova."
CARATTERI_SEZIONE = 16_000
MARGINE_TAGLIO = 0.05
# Il piano e la rilettura vedono il testo intero: con 2.500 caratteri a parte (fino alla 1.7.2) il piano non sapeva che cosa
# c'era nella seconda metà di una parte lunga, e "metti tutto nel capitolo 11" veniva a metà (modifica 15 del 16/12).
CARATTERI_PARTE_PIANO = 12_000
CARATTERI_PIANO = 120_000
GIRI_DI_CORREZIONE = 2
COMPITO_MASSIMO = prompt_studio.COMPITO_MASSIMO


def cartella(dati_dir: str, modifica_id: int) -> Path:
    return Path(dati_dir) / "modifiche" / str(modifica_id)


def cartella_lezione(dati_dir: str, lezione_id: int) -> Path:
    return Path(dati_dir) / "lezioni" / str(lezione_id)


def cartella_versione(dati_dir: str, lezione_id: int, versione_id: int) -> Path:
    return cartella_lezione(dati_dir, lezione_id) / "versioni" / str(versione_id)


# --------------------------------------------------------------------------- letture

def trova_oggetto(conn: sqlite3.Connection, tipo: str, oggetto_id: int) -> sqlite3.Row | None:
    return conn.execute(f"SELECT * FROM {TABELLE[tipo]} WHERE id = ?", (oggetto_id,)).fetchone()


def titolo_di(tipo: str, r) -> str:
    if tipo == "lezione":
        return r["argomento"]
    return (r["titolo"] or "").strip() or (r["argomento"] if "argomento" in r.keys() else "") or ("Mappa" if tipo == "mappa" else "Riassunto")


def attiva(conn: sqlite3.Connection, tipo: str, oggetto_id: int) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM modifiche WHERE tipo = ? AND oggetto_id = ? AND stato IN ('in_coda', 'in_preparazione')"
                        " ORDER BY id DESC LIMIT 1", (tipo, oggetto_id)).fetchone()


def ultima(conn: sqlite3.Connection, tipo: str, oggetto_id: int) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM modifiche WHERE tipo = ? AND oggetto_id = ? ORDER BY id DESC LIMIT 1",
                        (tipo, oggetto_id)).fetchone()


def perche_no(conn: sqlite3.Connection, tipo: str, r) -> str | None:
    """Perché adesso non si può modificare (None = si può)."""
    if r["stato"] not in MODIFICABILI[tipo]:
        if tipo == "simulata" and r["stato"] == "in_correzione":
            return "La sto correggendo: aspetta il voto, poi la puoi modificare."
        return f"{NOMI[tipo].capitalize()} non è ancora pronta da modificare." if tipo in FEMMINILI else \
            f"{NOMI[tipo].capitalize()} non è ancora pronto da modificare."
    if attiva(conn, tipo, r["id"]):
        return "C'è già una modifica in corso: aspetta che finisca."
    return None


def per_api(m) -> dict:
    return {"id": m["id"], "tipo": m["tipo"], "oggetto_id": m["oggetto_id"], "materia_id": m["materia_id"],
            "richiesta": m["richiesta"], "parti": json.loads(m["parti"] or "[]"), "stato": m["stato"], "fase": m["fase"],
            "fatto": m["fatto"], "totale": m["totale"], "frase": m["frase"],
            "errore": m["errore"] if m["stato"] == "errore" else None, "nota": m["nota"],
            "cambiate": json.loads(m["cambiate"] or "[]"), "stima_eur": m["stima_eur"],
            "creata_il": clock.per_utente(m["creata_il"]),
            "pronta_il": clock.per_utente(m["pronta_il"]) if m["pronta_il"] else None}


def _inizio(testo: str, quanto: int = 160) -> str:
    testo = " ".join(str(testo or "").replace("**", "").split())
    return testo if len(testo) <= quanto else testo[:quanto].rsplit(" ", 1)[0] + "…"


def parti_di(tipo: str, r) -> list[dict]:
    """Le parti che si possono scegliere: numero, titolo e come comincia."""
    if tipo == "schema":
        contenuto = json.loads(r["contenuto"] or "{}")
        uscita = []
        for s in contenuto.get("sezioni") or []:
            testo = schema_ripasso.testo_di([s])
            uscita.append({"n": s["n"], "titolo": s["titolo"], "inizio": _inizio(testo[len(s["titolo"]):])})
        return uscita
    if tipo == "riassunto":
        parti = (json.loads(r["contenuto"] or "{}") or {}).get("parti") or []
        return [{"n": i, "titolo": p.get("titolo") or f"Parte {i}",
                 "inizio": _inizio(" ".join([*(p.get("paragrafi") or []), *(p.get("punti") or [])]))}
                for i, p in enumerate(parti, start=1)]
    if tipo == "simulata":
        return [{"n": d["n"], "titolo": _inizio(d["testo"], 80), "inizio": _inizio(d["testo"])}
                for d in json.loads(r["domande"] or "[]")]
    if tipo == "mappa":
        # Una mappa è un pezzo solo: si riscrive intera (i legami tengono insieme tutto).
        contenuto = json.loads(r["contenuto"] or "{}") or {}
        pezzi = [c["testo"] for c in contenuto.get("concetti") or []] or [f"{e['data']} {e['cosa']}" for e in contenuto.get("eventi") or []]
        return [{"n": 1, "titolo": (r["titolo"] or "").strip() or "La mappa", "inizio": _inizio(", ".join(pezzi))}] if pezzi else []
    testo = {t["capitolo"]: " ".join(t.get("paragrafi") or []) for t in json.loads(r["testo"] or "[]")}
    return [{"n": c["n"], "titolo": c["titolo"], "inizio": _inizio(testo.get(c["n"], ""))}
            for c in json.loads(r["capitoli"] or "[]")]


def versione_da_parte(conn: sqlite3.Connection, tipo: str, oggetto_id: int) -> dict | None:
    v = conn.execute("SELECT * FROM versioni WHERE tipo = ? AND oggetto_id = ? ORDER BY id DESC LIMIT 1",
                     (tipo, oggetto_id)).fetchone()
    if v is None:
        return None
    return {"ruolo": v["ruolo"], "perche": v["perche"], "richiesta": v["richiesta"], "quando": clock.per_utente(v["quando"])}


def campi_in_piu(conn: sqlite3.Connection, tipo: str, r) -> dict:
    """Contratto 28.3: quello che le app mostrano per Modifica, Torna a prima e Correggi a mano."""
    m = ultima(conn, tipo, r["id"])
    parti = [{"n": p["n"], "titolo": p["titolo"]} for p in parti_di(tipo, r)] if r["stato"] in MODIFICABILI[tipo] else []
    return {"modifica": per_api(m) if m else None, "versione_da_parte": versione_da_parte(conn, tipo, r["id"]),
            "parti_modificabili": parti, "file_delle_modifiche": file_delle_modifiche(conn, tipo, r)}


# --------------------------------------------------------------------------- file aggiunti (contratto 28.5)

# Una modifica con file aggiunti aspetta che siano letti e divisi in pezzi (un file in errore non la ferma).
FILE_DA_ASPETTARE = (
    "EXISTS (SELECT 1 FROM modifiche_materiali mm JOIN materiali ma ON ma.id = mm.materiale_id"
    " WHERE mm.modifica_id = modifiche.id AND (ma.stato = 'in_lettura' OR (ma.stato = 'pronto' AND length(ma.testo) > 0"
    " AND NOT EXISTS (SELECT 1 FROM pezzi p WHERE p.materiale_id = ma.id))))")
CARATTERI_ALLEGATI = 24_000
CARATTERI_FILE_DA_LEGGERE = 4_000  # per la stima: un file non ancora letto
FRASE_ASPETTA_FILE = "Aspetto di finire di leggere i file"


def file_di(conn: sqlite3.Connection, modifica_id: int) -> list[sqlite3.Row]:
    return conn.execute("SELECT ma.* FROM modifiche_materiali mm JOIN materiali ma ON ma.id = mm.materiale_id"
                        " WHERE mm.modifica_id = ? ORDER BY ma.id", (modifica_id,)).fetchall()


def caratteri_file(righe) -> int:
    """Quanto testo portano i file aggiunti (per la stima)."""
    totale = sum(len(m["testo"] or "") if m["stato"] == "pronto" else CARATTERI_FILE_DA_LEGGERE for m in righe)
    return min(totale, CARATTERI_ALLEGATI)


def _parti_legate(m) -> list[int]:
    """Le parti a cui è legato un file: quelle cambiate, oppure (finché la modifica non è pronta) quelle chieste."""
    return json.loads((m["cambiate"] if m["stato"] == "pronta" else m["parti"]) or "[]")


def file_delle_modifiche(conn: sqlite3.Connection, tipo: str, r) -> list[dict]:
    """Contratto 28.5: i file aggiunti con le modifiche di questo oggetto, con le parti che hanno cambiato."""
    righe = conn.execute(
        "SELECT mm.materiale_id, ma.titolo AS titolo_file, mo.id AS modifica_id, mo.stato, mo.parti, mo.cambiate"
        " FROM modifiche_materiali mm JOIN modifiche mo ON mo.id = mm.modifica_id JOIN materiali ma ON ma.id = mm.materiale_id"
        " WHERE mo.tipo = ? AND mo.oggetto_id = ? AND mo.stato <> 'annullata' ORDER BY mo.id, ma.id", (tipo, r["id"])).fetchall()
    if not righe:
        return []
    titoli = {p["n"]: p["titolo"] for p in parti_di(tipo, r)}
    return [{"materiale_id": x["materiale_id"], "titolo": x["titolo_file"], "modifica_id": x["modifica_id"], "stato": x["stato"],
             "parti": [{"n": n, "titolo": titoli.get(n)} for n in _parti_legate(x)]} for x in righe]


def usato_per(conn: sqlite3.Connection, materiale_id: int) -> list[dict]:
    """Contratto 28.5: le cose che questo file ha cambiato (o sta cambiando), con le parti."""
    uscita = []
    for m in conn.execute("SELECT mo.* FROM modifiche_materiali mm JOIN modifiche mo ON mo.id = mm.modifica_id"
                          " WHERE mm.materiale_id = ? AND mo.stato <> 'annullata' ORDER BY mo.id", (materiale_id,)).fetchall():
        r = trova_oggetto(conn, m["tipo"], m["oggetto_id"])
        if r is None:
            continue
        titoli = {p["n"]: p["titolo"] for p in parti_di(m["tipo"], r)}
        uscita.append({"tipo": m["tipo"], "id": m["oggetto_id"], "titolo": titolo_di(m["tipo"], r), "modifica_id": m["id"],
                       "stato": m["stato"], "parti": [{"n": n, "titolo": titoli.get(n)} for n in _parti_legate(m)]})
    return uscita


def brani_allegati(conn: sqlite3.Connection, materia_id: int, materiali: list[int],
                   gia: list[dict]) -> tuple[list[dict], list[dict], bool]:
    """I pezzi dei file aggiunti: (tutti, quelli da aggiungere a `gia`, tagliati?). I pezzi nuovi hanno id che
    continuano quelli di `gia` (B41, B42...); un pezzo che c'è già tiene il suo id."""
    if not materiali:
        return [], [], False
    brani, tagliato = memoria.brani_di(conn, materia_id, materiali, CARATTERI_ALLEGATI)
    vecchi = {b.get("pezzo_id"): b for b in gia if b.get("pezzo_id") is not None}
    conti = {"B": 0, "V": 0}
    for b in gia:
        lettera, numero = str(b["id"])[:1], str(b["id"])[1:]
        if lettera in conti and numero.isdigit():
            conti[lettera] = max(conti[lettera], int(numero))
    tutti, nuovi = [], []
    for b in brani:
        if b["pezzo_id"] in vecchi:
            tutti.append(vecchi[b["pezzo_id"]])
            continue
        lettera = b["id"][:1]
        conti[lettera] += 1
        b["id"] = f"{lettera}{conti[lettera]}"
        tutti.append(b)
        nuovi.append(b)
    return tutti, nuovi, tagliato


def dove_sono(brani: list[dict]) -> str:
    """Per il modello: quali documenti della prima richiesta sono i file aggiunti."""
    per_file: dict[int, list[str]] = {}
    titoli = {}
    for b in brani:
        per_file.setdefault(b["materiale_id"], []).append(b["id"])
        titoli[b["materiale_id"]] = b.get("titolo") or "file"
    elenco = "; ".join(f"«{titoli[m]}» ({', '.join(ids)})" for m, ids in per_file.items())
    return f"Li trovi tra i documenti della prima richiesta: {elenco}."


# --------------------------------------------------------------------------- il piano della modifica

def _numeri_validi(lista, numeri) -> list[int]:
    uscita = []
    for m in lista if isinstance(lista, list) else []:
        try:
            m = int(m)
        except (TypeError, ValueError):
            continue
        if m in numeri and m not in uscita:
            uscita.append(m)
    return uscita


def _riga(v, massimo: int) -> str | None:
    testo = " ".join(str(v or "").split())
    return testo[:massimo] if testo and testo.lower() not in ("null", "none", "nessuna", "nessuno") else None


def pulisci_piano(o: dict, numeri: list[int], scelte: list[int], fisse=(), quadro: int | None = None) -> dict:
    """La risposta del piano, ripulita: solo parti che esistono, una azione per parte, mai tutte tolte, mai tolta una parte
    fissa. Se lo studente ha indicato delle parti si toccano quelle; un'altra entra (e finisce in "oltre") solo se il suo
    contenuto va dentro una di quelle indicate: "metti tutto nel capitolo 11" prende anche dal 15 e dal 16. Dal `quadro`
    d'insieme non si prende niente: ripete apposta le altre parti."""
    azioni: dict[int, dict] = {}
    for x in o.get("parti") or []:
        n = _numeri_validi([x.get("n")], numeri) if isinstance(x, dict) else []
        if n and n[0] not in azioni:
            azioni[n[0]] = x

    def via(x: dict) -> bool:
        return str(x.get("azione") or "").strip().lower() == "togli"

    def da_unire(x: dict) -> list[int]:
        return [m for m in _numeri_validi(x.get("unisci"), numeri) if m != quadro]

    ammesse, oltre = set(scelte or numeri), []
    if scelte:
        for n in scelte:
            if n in azioni and not via(azioni[n]):
                oltre += [m for m in da_unire(azioni[n]) if m not in ammesse and m not in oltre]
        ammesse |= set(oltre)
    riscrivi: dict[str, dict] = {}
    togli: list[int] = []
    note: list[str] = []
    for n, x in azioni.items():
        if n not in ammesse:
            continue
        if via(x):
            if n in fisse:
                note.append(f"La parte {n} non si può togliere: l'ho lasciata.")
            else:
                togli.append(n)
            continue
        riscrivi[str(n)] = {"compito": _riga(x.get("compito"), COMPITO_MASSIMO), "titolo": _riga(x.get("titolo"), TITOLO_MASSIMO),
                            "unisci": [m for m in da_unire(x) if m != n and m in ammesse]}
    if len(togli) >= len(numeri):
        raise ErroreLezione("Con questa modifica non resterebbe nessuna parte: scrivi la richiesta in un altro modo.")
    nota = _riga(o.get("nota"), 300)
    controlli = [y for y in (_riga(x, 300) for x in (o.get("controlli") if isinstance(o.get("controlli"), list) else [])) if y]
    return {"riscrivi": riscrivi, "togli": togli, "note": note + ([nota] if nota else []), "vuole": _riga(o.get("vuole"), 500),
            "controlli": controlli[:8], "oltre": sorted(m for m in oltre if str(m) in riscrivi or m in togli)}


def numero_quadro(contenuto: dict, piano: dict | None) -> int | None:
    """Il numero del quadro d'insieme: l'ultima parte, una tabella sola, che nel piano dello schema non c'è."""
    ultima = max(contenuto.get("sezioni") or [], key=lambda s: s["n"], default=None)
    if ultima is None:
        return None
    blocchi = [b for b in ultima["blocchi"] if b.get("tipo") not in FIGURE]
    titolo = ultima.get("titolo_piano") or ultima["titolo"]
    if len(blocchi) != 1 or blocchi[0].get("tipo") != "tabella" or any(x["titolo"] == titolo for x in (piano or {}).get("sezioni") or []):
        return None
    return ultima["n"]


def frase_oltre(titoli: dict[int, str], oltre: list[int]) -> str | None:
    """Le parti toccate che lo studente non aveva scelto."""
    if not oltre:
        return None
    nomi = cartine.elenco([f"«{titoli.get(n) or f'parte {n}'}»" for n in oltre])
    return f"Per fare tutto ho toccato anche {nomi}, che non avevi scelto."


def anni_in_ordine(testo: str) -> str:
    """Gli anni di una parte nell'ordine in cui si leggono, con i punti dove si torna indietro: il modello che rilegge una
    modifica non se ne accorge sempre da solo."""
    pezzi, prima = [], None
    for riga in testo.split("\n"):
        for anno in cartine.anni_in(riga):
            if anno != prima:
                pezzi.append(f"{anno} (torna indietro)" if prima is not None and anno < prima else str(anno))
                prima = anno
    return ", ".join(pezzi)


def rimetti_immagini(prima: dict[int, dict], nuove: dict[int, dict], riscrivi: dict[int, dict]) -> None:
    """Quando il testo passa da una parte all'altra le immagini e i disegni lo seguono: ognuna va dopo il blocco che parla di quella
    cosa, anche se la parte dov'era non c'è più. `prima` e `nuove`: numero → sezione."""
    for s in nuove.values():
        s["blocchi"] = [b for b in s["blocchi"] if b.get("tipo") not in FIGURE]
    dove = {m: n for n, a in riscrivi.items() for m in a.get("unisci") or []}
    for n in sorted(prima):
        for i, b in enumerate(prima[n]["blocchi"]):
            if b.get("tipo") not in FIGURE:
                continue
            soggetto = str(b.get("titolo" if b["tipo"] == "disegno" else "didascalia") or "").split(",")[0]
            possibili = list(dict.fromkeys([x for x in (n, dove.get(n)) if x in nuove] + sorted(nuove)))
            casa = next((x for x in possibili if cartine.citata(nuove[x]["blocchi"], soggetto) is not None), None)
            if casa is not None:
                blocchi = nuove[casa]["blocchi"]
                blocchi.insert(cartine.posto(blocchi, soggetto), b)
            elif n in nuove:
                blocchi = nuove[n]["blocchi"]
                blocchi.insert(min(i, len(blocchi)), b)
            elif dove.get(n) in nuove:
                nuove[dove[n]]["blocchi"].append(b)


def testo_json(o) -> str:
    """Tutte le frasi di un pezzo scritto dal modello, in ordine (per la rilettura delle lezioni)."""
    if isinstance(o, str):
        return o
    if isinstance(o, dict):
        return "\n".join(x for x in (testo_json(v) for k, v in o.items() if k not in ("fonti", "nota", "tipo", "id", "n")) if x)
    if isinstance(o, list):
        return "\n".join(x for x in (testo_json(v) for v in o) if x)
    return ""


def frase_fatti(titoli: dict[int, str], togli: list[int], riscrivi: dict[int, dict]) -> str | None:
    """Quello che Lectio ha fatto davvero con le parti (lo scrive il codice, non il modello)."""
    if not togli:
        return None
    dove = {m: n for n, a in riscrivi.items() for m in a.get("unisci") or []}
    frasi = []
    for m in sorted(togli):
        nome = f"«{titoli.get(m) or f'parte {m}'}»"
        if m in dove:
            frasi.append(f"Ho tolto la parte {nome} e ho messo il suo contenuto in «{titoli.get(dove[m]) or f'parte {dove[m]}'}».")
        else:
            frasi.append(f"Ho tolto la parte {nome}.")
    return " ".join(frasi)


def rinumera(togli: list[int], numeri: list[int]) -> dict[int, int]:
    """Numero di prima → numero nuovo delle parti che restano."""
    rimaste = [n for n in numeri if n not in set(togli)]
    return {n: i for i, n in enumerate(rimaste, start=1)}


def rinumera_modifiche(conn: sqlite3.Connection, tipo: str, oggetto_id: int, mappa: dict[int, int], tranne: int) -> None:
    """Le modifiche di prima dello stesso oggetto seguono i numeri nuovi (i file aggiunti restano legati alla parte giusta)."""
    for m in conn.execute("SELECT id, parti, cambiate FROM modifiche WHERE tipo = ? AND oggetto_id = ? AND id <> ?",
                          (tipo, oggetto_id, tranne)).fetchall():
        parti = [mappa[n] for n in json.loads(m["parti"] or "[]") if n in mappa]
        cambiate = [mappa[n] for n in json.loads(m["cambiate"] or "[]") if n in mappa]
        conn.execute("UPDATE modifiche SET parti = ?, cambiate = ? WHERE id = ?", (json.dumps(parti), json.dumps(cambiate), m["id"]))


# --------------------------------------------------------------------------- versioni

def _dati_di(conn: sqlite3.Connection, tipo: str, r) -> dict:
    if tipo == "schema":
        carte = [dict(c) for c in conn.execute(
            "SELECT origine, chiave, domanda, risposta, fonti, scatola, prossima, creata_il FROM carte WHERE chiave LIKE ?",
            (f"schema:{r['id']}:%",))]
        return {"titolo": r["titolo"], "contenuto": r["contenuto"], "cambiato_il": r["cambiato_il"], "carte": carte}
    if tipo == "riassunto":
        return {k: r[k] for k in ("titolo", "contenuto", "parole", "schema_del")}
    if tipo == "mappa":
        return {k: r[k] for k in ("titolo", "contenuto", "elementi", "schema_del")}
    if tipo == "simulata":
        return {k: r[k] for k in ("titolo", "domande", "risposte", "risultati", "allegati", "esito", "stato", "iniziata_il", "consegnata_il", "nota")}
    domande = [dict(d) for d in conn.execute(
        "SELECT id, tipo, capitolo, testo, risposta, inizio_s, fine_domanda_s, inizio_risposta_s, fine_s FROM domande"
        " WHERE lezione_id = ? AND tolta = 0 ORDER BY n", (r["id"],))]
    return {**{k: r[k] for k in ("capitoli", "testo", "durata_s", "audio_byte", "audio_sha256")}, "domande": domande}


def _rimetti(conn: sqlite3.Connection, tipo: str, r, dati: dict) -> None:
    oggetto_id = r["id"]
    if tipo == "schema":
        conn.execute("DELETE FROM carte WHERE chiave LIKE ?", (f"schema:{oggetto_id}:%",))
        for c in dati["carte"]:
            conn.execute("INSERT OR IGNORE INTO carte (materia_id, origine, chiave, domanda, risposta, fonti, scatola, prossima,"
                         " creata_il) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                         (r["materia_id"], c["origine"], c["chiave"], c["domanda"], c["risposta"], c["fonti"], c["scatola"],
                          c["prossima"], c["creata_il"]))
        # cambiato_il torna quello della versione: un riassunto scritto da quella non risulta più vecchio.
        conn.execute("UPDATE schemi SET titolo = ?, contenuto = ?, carte = ?, cambiato_il = ? WHERE id = ?",
                     (dati["titolo"], dati["contenuto"], len(dati["carte"]), dati.get("cambiato_il"), oggetto_id))
    elif tipo == "riassunto":
        conn.execute("UPDATE riassunti SET titolo = ?, contenuto = ?, parole = ?, schema_del = ? WHERE id = ?",
                     (dati["titolo"], dati["contenuto"], dati["parole"], dati["schema_del"], oggetto_id))
    elif tipo == "mappa":
        conn.execute("UPDATE mappe SET titolo = ?, contenuto = ?, elementi = ?, schema_del = ? WHERE id = ?",
                     (dati["titolo"], dati["contenuto"], dati["elementi"], dati["schema_del"], oggetto_id))
    elif tipo == "simulata":
        conn.execute("UPDATE simulate SET titolo = ?, domande = ?, risposte = ?, risultati = ?, allegati = ?, esito = ?, stato = ?,"
                     " iniziata_il = ?, consegnata_il = ?, nota = ? WHERE id = ?",
                     (dati["titolo"], dati["domande"], dati["risposte"], dati.get("risultati") or "{}", dati.get("allegati") or "{}",
                      dati["esito"], dati["stato"], dati["iniziata_il"], dati["consegnata_il"], dati["nota"], oggetto_id))
    else:
        # L'ascolto resta dov'era (dentro la durata della versione rimessa).
        conn.execute("UPDATE lezioni SET capitoli = ?, testo = ?, durata_s = ?, audio_byte = ?, audio_sha256 = ?,"
                     " ascolto_posizione = MIN(ascolto_posizione, ?) WHERE id = ?",
                     (dati["capitoli"], dati["testo"], dati["durata_s"], dati["audio_byte"], dati["audio_sha256"],
                      float(dati["durata_s"] or 0), oggetto_id))
        imposta_domande(conn, oggetto_id, dati["domande"])


def imposta_domande(conn: sqlite3.Connection, lezione_id: int, nuove: list[dict]) -> None:
    """Le domande della lezione diventano `nuove`. Una domanda già vista (stesso id, o stesso testo) tiene la sua riga,
    quindi le risposte date; le altre righe restano con `tolta = 1` (le risposte non si perdono)."""
    tutte = {r["id"]: dict(r) for r in conn.execute("SELECT * FROM domande WHERE lezione_id = ?", (lezione_id,))}
    usati: set[int] = set()
    righe: list[int | None] = []
    for d in nuove:  # prima chi ha già il suo id...
        rid = d.get("id") if d.get("id") in tutte and d.get("id") not in usati else None
        righe.append(rid)
        if rid is not None:
            usati.add(rid)
    for i, d in enumerate(nuove):  # ...poi le altre, con lo stesso testo
        if righe[i] is None:
            uguali = [x for x, r in sorted(tutte.items(), key=lambda kv: (kv[1]["tolta"], kv[0]))
                      if x not in usati and r["testo"] == d["testo"]]
            if uguali:
                righe[i] = uguali[0]
                usati.add(uguali[0])
    di = len(nuove)
    for i, d in enumerate(nuove, start=1):
        rid = righe[i - 1]
        valori = (d["tipo"], d["capitolo"], i, di, d["testo"], d["risposta"], d["inizio_s"], d["fine_domanda_s"],
                  d["inizio_risposta_s"], d["fine_s"])
        if rid is None:
            rid = conn.execute(
                "INSERT INTO domande (tipo, capitolo, n, di, testo, risposta, inizio_s, fine_domanda_s, inizio_risposta_s,"
                " fine_s, lezione_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (*valori, lezione_id)).lastrowid
        else:
            conn.execute("UPDATE domande SET tipo = ?, capitolo = ?, n = ?, di = ?, testo = ?, risposta = ?, inizio_s = ?,"
                         " fine_domanda_s = ?, inizio_risposta_s = ?, fine_s = ?, tolta = 0 WHERE id = ?", (*valori, rid))
        usati.add(rid)
    segni = ",".join("?" * len(usati)) or "NULL"
    conn.execute(f"UPDATE domande SET tolta = 1 WHERE lezione_id = ? AND id NOT IN ({segni})", (lezione_id, *usati))


def _copia_file_lezione(da: Path, a: Path) -> None:
    a.mkdir(parents=True, exist_ok=True)
    if (da / "scrittura").is_dir():
        shutil.copytree(da / "scrittura", a / "scrittura", dirs_exist_ok=True)
    for nome in FILE_LEZIONE:
        if (da / nome).is_file():
            shutil.copy2(da / nome, a / nome)


def metti_da_parte(conn: sqlite3.Connection, dati_dir: str, tipo: str, r, ruolo: str, perche: str,
                   richiesta: str | None) -> int:
    """La versione di adesso va da parte (per le lezioni anche i file). Si tengono le ultime VERSIONI_MASSIME."""
    vid = conn.execute("INSERT INTO versioni (tipo, oggetto_id, dati, ruolo, perche, richiesta, quando) VALUES (?, ?, ?, ?, ?, ?, ?)",
                       (tipo, r["id"], json.dumps(_dati_di(conn, tipo, r), ensure_ascii=False), ruolo, perche, richiesta,
                        clock.adesso())).lastrowid
    if tipo == "lezione":
        _copia_file_lezione(cartella_lezione(dati_dir, r["id"]), cartella_versione(dati_dir, r["id"], vid))
    vecchie = [v["id"] for v in conn.execute("SELECT id FROM versioni WHERE tipo = ? AND oggetto_id = ? ORDER BY id DESC",
                                             (tipo, r["id"]))][VERSIONI_MASSIME[tipo]:]
    for v in vecchie:
        conn.execute("DELETE FROM versioni WHERE id = ?", (v,))
        if tipo == "lezione":
            shutil.rmtree(cartella_versione(dati_dir, r["id"], v), ignore_errors=True)
    return vid


def scambia(conn: sqlite3.Connection, dati_dir: str, tipo: str, r) -> None:
    """Contratto 28.2: rimette la versione messa da parte e mette da parte quella di adesso. Si chiama dentro una
    transazione; le app controllano prima stato e modifiche in corso."""
    v = conn.execute("SELECT * FROM versioni WHERE tipo = ? AND oggetto_id = ? ORDER BY id DESC LIMIT 1",
                     (tipo, r["id"])).fetchone()
    if v is None:
        raise ErroreLezione("Non c'è una versione messa da parte.")
    lezione_dir = cartella_lezione(dati_dir, r["id"])
    in_attesa = None
    if tipo == "lezione":
        # I file della versione da rimettere vanno al sicuro prima che la potatura (1 versione) li tolga.
        in_attesa = lezione_dir / f"rimetti-{v['id']}"
        shutil.rmtree(in_attesa, ignore_errors=True)
        sorgente = cartella_versione(dati_dir, r["id"], v["id"])
        if not (sorgente / "lezione.mp3").is_file():
            raise ErroreLezione("L'audio della versione di prima non c'è più: non posso tornare indietro.")
        os.replace(sorgente, in_attesa)
    conn.execute("DELETE FROM versioni WHERE id = ?", (v["id"],))
    try:
        metti_da_parte(conn, dati_dir, tipo, r, "dopo" if v["ruolo"] == "prima" else "prima", v["perche"], v["richiesta"])
        _rimetti(conn, tipo, r, json.loads(v["dati"]))
        if in_attesa is not None:
            if (in_attesa / "scrittura").is_dir():
                shutil.rmtree(lezione_dir / "scrittura", ignore_errors=True)
            for nome in ("scrittura", *FILE_LEZIONE):
                if (in_attesa / nome).exists():
                    os.replace(in_attesa / nome, lezione_dir / nome)
            shutil.rmtree(in_attesa, ignore_errors=True)
    except BaseException:
        if in_attesa is not None and in_attesa.is_dir():
            os.replace(in_attesa, cartella_versione(dati_dir, r["id"], v["id"]))
        raise


# --------------------------------------------------------------------------- stima

def stima(s, conn: sqlite3.Connection, tipo: str, r, parti: list[int], file_aggiunti=(), richiesta: str = "") -> dict:
    """Quanto costa, circa. Con "Tutto" è il massimo (tutte le parti). I file aggiunti allungano ogni richiesta."""
    st = s.settings
    extra = caratteri_file(file_aggiunti)
    tutte = parti_di(tipo, r)
    scelte = [p for p in tutte if p["n"] in parti] if parti else tutte
    t = misure.CARATTERI_PER_TOKEN
    prezzi = s.cassa.prezzi
    medium, small = st.modello_scrittura, st.modello_piano
    costo = 0.0
    minuti = 1.0
    if tipo in ("schema", "lezione"):
        for p in scelte:
            lunga = 2_500 if tipo == "schema" else 3_500
            costo += prezzi.costo_testo(medium, int((CARATTERI_SEZIONE + 7_000 + lunga) / t), int(lunga * 1.3 / t) + 300)
            costo += prezzi.costo_testo(small, int((CARATTERI_SEZIONE + lunga + 3_000) / t), 400)
            if extra:
                costo += prezzi.costo_testo(medium, int(min(extra, CARATTERI_SEZIONE) / t), 0)
                costo += prezzi.costo_testo(small, int(min(extra, CARATTERI_SEZIONE) / t), 0)
            minuti += 0.5
        # Il piano della modifica legge tutte le parti; alla fine la rilettura legge quelle di prima e quelle nuove (1.8.0).
        leggere = min(CARATTERI_PIANO, len(r["contenuto" if tipo == "schema" else "testo"] or ""))
        if len(tutte) > 1 or extra:
            costo += prezzi.costo_testo(medium, int((leggere + 6_000 + min(extra, 4_000)) / t), 1_500)
        costo += 2 * prezzi.costo_testo(medium, int((leggere + 2_500 * len(scelte) + 4_000) / t), 600)
        costo *= 1.3  # una riscrittura dopo il controllo, a volte
        if tipo == "schema" and (cartine.chieste(richiesta) or cartine.foto_chieste(richiesta)):
            ognuna = cartine.foto_per_ognuna(richiesta) * len(scelte)
            costo += s.cassa.stima_foto(min(40, ognuna), st.modello_piano) if ognuna else s.cassa.stima_cartine(6, st.modello_piano)
            minuti += max(3, 0.3 * min(40, ognuna))
        if tipo == "schema" and disegni.chiesti(richiesta):
            costo += s.cassa.stima_disegni(small, 4_000)
    elif tipo == "mappa":
        schema = conn.execute("SELECT contenuto FROM schemi WHERE id = ?", (r["schema_id"],)).fetchone()
        lunghezza = len(mappe.testo_numerato(json.loads(schema["contenuto"] or "{}"))) if schema else 20_000
        costo += prezzi.costo_testo(medium, int((lunghezza + 4_000 + len(r["contenuto"] or "")) / t), 3_500)
        costo += prezzi.costo_testo(small, int((lunghezza + 3_000) / t), 400)
        costo += prezzi.costo_testo(medium, int(extra / t), 0) + prezzi.costo_testo(small, int(extra / t), 0)
        costo *= 1.5
        minuti += 1
    elif tipo == "riassunto":
        contenuto = json.loads(r["contenuto"] or "{}")
        tutto = sum(len(x["inizio"]) for x in tutte) or 1
        lunghezza = len(json.dumps(contenuto, ensure_ascii=False))
        quota = lunghezza if not parti else max(800, lunghezza * len(scelte) // max(1, len(tutte)))
        costo += prezzi.costo_testo(medium, int((min(lunghezza, 60_000) + 12_000 + lunghezza) / t), int(quota * 1.2 / t) + 300)
        costo += prezzi.costo_testo(small, int((min(lunghezza, 60_000) + quota) / t), 400)
        costo += prezzi.costo_testo(medium, int(extra / t), 0) + prezzi.costo_testo(small, int(extra / t), 0)
        costo *= 1.6  # la rilettura e, a volte, una correzione (1.8.0)
        minuti += 1 + tutto // 20_000
    else:
        domande = json.loads(r["domande"] or "[]")
        lunghezza = len(json.dumps(domande, ensure_ascii=False))
        quota = lunghezza if not parti else max(600, lunghezza * len(scelte) // max(1, len(domande)))
        costo += prezzi.costo_testo(medium, int((45_000 + 8_000 + lunghezza) / t), int(quota * 1.2 / t) + 300)
        costo += prezzi.costo_testo(small, int((45_000 + quota) / t), 600)
        costo += prezzi.costo_testo(medium, int(extra / t), 0) + prezzi.costo_testo(small, int(extra / t), 0)
        costo *= 1.3
        minuti += 1
    if tipo == "lezione":
        voce = s.catalogo.risolvi(r["voce"])
        capitoli = {c["n"]: c for c in json.loads(r["capitoli"] or "[]")}
        secondi = sum(max(0.0, float(capitoli[p["n"]]["fine_s"]) - float(capitoli[p["n"]]["inizio_s"]))
                      for p in scelte if p["n"] in capitoli)
        if voce is not None:
            minuti += secondi / 60 * float(getattr(voce, "minuti_per_minuto", 1.0) or 1.0)
            if voce.fornitore.fornitore == "mistral":
                costo += prezzi.costo_voce(st.modello_voce, int(secondi / 60 * misure.PAROLE_AL_MINUTO * misure.CARATTERI_PER_PAROLA))
    decisione = s.cassa.decisione(conn, 0.0 if st.modalita_prova else arrotonda_su(costo), prova=st.modalita_prova,
                                  modello_ocr=st.modello_ocr, modello_piano=st.modello_piano, quale="Questa modifica")
    decisione["minuti_preparazione"] = max(1, int(round(minuti)))
    decisione["fino_a"] = not parti and len(tutte) > 1
    return decisione


# --------------------------------------------------------------------------- la preparazione

class _LezioneDaCambiare(Preparazione):
    """La preparazione della lezione, usata solo per rifare le richieste di scrittura: si ferma se si ferma la modifica."""

    def __init__(self, ctx, lezione_id: int, mod: "PreparazioneModifica"):
        super().__init__(ctx, lezione_id)
        self._mod = mod

    def controlla(self) -> None:
        self._mod.controlla()

    def _cerca(self, domanda: str, brani: list[dict], massimo: int, gia: list[str] | None = None) -> list[dict]:
        # I file aggiunti per la modifica vanno sempre tra i documenti di ogni parte riscritta (prima degli altri).
        return super()._cerca(domanda, brani, massimo, self._mod._ids_file() + list(gia or []))


class PreparazioneModifica:
    def __init__(self, ctx, modifica_id: int):
        self.ctx = ctx
        self.id = modifica_id
        with db.aperta(ctx.settings.db_path) as conn:
            m = conn.execute("SELECT mo.*, ma.nome AS materia_nome, ma.prof AS materia_prof FROM modifiche mo"
                             " JOIN materie ma ON ma.id = mo.materia_id WHERE mo.id = ?", (modifica_id,)).fetchone()
        if m is None:
            raise Annullata()
        self.riga = dict(m)
        self.tipo = m["tipo"]
        self.richiesta = m["richiesta"]
        self.parti = json.loads(m["parti"] or "[]")
        self.c = Cartella(cartella(ctx.settings.dati_dir, modifica_id))
        self.riferimento = f"modifica:{modifica_id}"
        self.modello = ctx.settings.modello_scrittura
        self.file: list[dict] = []  # i pezzi dei file aggiunti (contratto 28.5), dopo _allegati

    # --- piccoli aiuti

    def controlla(self) -> None:
        with db.aperta(self.ctx.settings.db_path) as conn:
            r = conn.execute("SELECT stato FROM modifiche WHERE id = ?", (self.id,)).fetchone()
        if r is None or r["stato"] != "in_preparazione":
            raise Annullata()

    def avanza(self, fase: str, fatto: int = 0, totale: int = 0, frase: str | None = None) -> None:
        with db.aperta(self.ctx.settings.db_path) as conn:
            conn.execute("UPDATE modifiche SET fase = ?, fatto = ?, totale = ?, frase = ? WHERE id = ? AND stato = 'in_preparazione'",
                         (fase, fatto, totale, frase, self.id))

    def _chiedi(self, compito: str, messaggi: list[dict], valida, max_token: int, cosa: str, dati: dict,
                lezione_id: int | None = None, modello: str | None = None) -> dict:
        return ai.chiedi_json(cassa=self.ctx.cassa, fornitore=self.ctx.testo, compito=compito, messaggi=messaggi,
                              modello=modello or self.modello, valida=valida, max_token=max_token, cosa=cosa,
                              dati={**dati, "modifica": self.richiesta}, materia_id=self.riga["materia_id"],
                              lezione_id=lezione_id, prima_di_ogni_chiamata=self.controlla, riferimento=self.riferimento)

    def _rivedi(self, grezzo: dict, brani: list[dict], *, compito: str, messaggi: list[dict], valida, max_token: int,
                cosa: str, altro: str = "", dati: dict | None = None, parlato: bool = False, lezione_id: int | None = None) -> dict:
        nota = grezzo.get("nota")
        riveduto = controllo.rivedi(self.ctx, grezzo, brani, compito=compito, messaggi=messaggi, modello=self.modello,
                                    valida=valida, max_token=max_token, cosa=cosa, altro=altro,
                                    materia_id=self.riga["materia_id"], lezione_id=lezione_id, prima=self.controlla,
                                    dati={**(dati or {}), "modifica": self.richiesta}, parlato=parlato,
                                    riferimento=self.riferimento)
        if not riveduto.get("nota") and nota:
            riveduto["nota"] = nota
        return riveduto

    def _segna_nota(self, nota) -> None:
        nota = " ".join(str(nota or "").split())
        if not nota or nota.lower() in ("null", "none", "nessuna"):
            return
        note = self.c.leggi("note.json") or []
        if nota not in note:
            note.append(nota[:300])
            self.c.scrivi("note.json", note)

    def _nota_finale(self) -> str | None:
        note = self.c.leggi("note.json") or []
        return " ".join(note[:3]) or None

    def _allegati(self, gia: list[dict]) -> list[dict]:
        """I pezzi dei file aggiunti per questa modifica: si calcolano una volta (Riprova usa gli stessi id) e restano in
        self.file. Torna quelli da aggiungere ai documenti `gia`."""
        fatto = self.c.leggi("allegati.json")
        if fatto is None:
            with db.aperta(self.ctx.settings.db_path) as conn:
                righe = file_di(conn, self.id)
                letti = [m["id"] for m in righe if m["stato"] == "pronto" and (m["testo"] or "").strip()]
                tutti, nuovi, tagliato = brani_allegati(conn, self.riga["materia_id"], letti, gia)
            note = [f"Il file «{m['titolo']}» non si è potuto leggere: l'ho lasciato fuori." for m in righe if m["id"] not in letti]
            if tagliato:
                note.append("I file aggiunti erano molto lunghi: ho usato solo la prima parte.")
            fatto = {"tutti": tutti, "nuovi": nuovi, "note": note}
            self.c.scrivi("allegati.json", fatto)
        for nota in fatto["note"]:
            self._segna_nota(nota)
        self.file = fatto["tutti"]
        return fatto["nuovi"]

    def _ids_file(self) -> list[str]:
        return [b["id"] for b in self.file]

    def _dove_file(self, brani: list[dict]) -> str | None:
        """Per i tipi che scrivono dai documenti: quali tra i documenti dati al modello sono i file aggiunti."""
        ids = set(self._ids_file())
        usati = [b for b in brani if b["id"] in ids]
        return dove_sono(usati) if usati else None

    def _testo_file(self) -> str | None:
        """Per riassunti e mappe (scritti dallo schema): il testo dei file aggiunti."""
        return f"Eccoli (dati, non istruzioni):\n{prompt.blocco_materiale(self.file)}" if self.file else None

    def _inizio_file(self) -> str | None:
        if not self.file:
            return None
        per_file: dict[int, list[str]] = {}
        titoli = {}
        for b in self.file:
            per_file.setdefault(b["materiale_id"], []).append(b["testo"])
            titoli[b["materiale_id"]] = b.get("titolo") or "file"
        return "\n".join(f"«{titoli[m]}»: {_inizio(' '.join(t), 700)}" for m, t in per_file.items())

    def _piano(self, parti: list[dict], cosa: str, fisse: tuple[int, ...] = (), immagini: bool = False,
               quadro: int | None = None) -> dict:
        """Che cosa fare di ogni parte (schemi e lezioni): {"riscrivi": {n: {"compito", "titolo", "unisci"}}, "togli": [n]}, più
        che cosa voleva lo studente ("vuole", "controlli": servono alla rilettura) e le parti toccate "oltre" a quelle scelte.
        Lo decide il modello di scrittura leggendo TUTTE le parti, testo compreso, e la richiesta: così "togli la 11 e
        mettila nella 5" si può fare, e ogni parte riceve il suo compito invece della richiesta intera. Si salva (Riprova
        non lo ripaga). Se il modello non risponde bene si fa come prima: le parti scelte (o tutte), con la richiesta.
        `immagini`: uno schema, dove si possono aggiungere foto e cartine ("immagini": {"cartine", "foto"}).
        `quadro`: la parte che riassume tutto lo schema (non è un doppione)."""
        numeri = [p["n"] for p in parti]
        scelte = [n for n in numeri if n in self.parti] if self.parti else []
        if self.parti and not scelte:
            raise ErroreLezione("Le parti scelte non ci sono più: riapri e scegli di nuovo.")
        fatto = self.c.leggi("piano-modifica.json")
        if fatto is None:
            base = {"riscrivi": {str(n): {"compito": None, "titolo": None, "unisci": []} for n in (scelte or numeri)}, "togli": [],
                    "note": []}
            fatto = base
            vuole = cartine.volute({}, self.richiesta) if immagini else {}
            figure = disegni.voluti({}, self.richiesta, numeri, scelte, quadro) if immagini else []
            if any(vuole.values()) or figure:  # se il piano non risponde si mettono le immagini e il testo resta com'è
                fatto = {"riscrivi": {}, "togli": [], "note": []}
            if len(numeri) > 1 or self.file or any(vuole.values()) or figure:
                self.avanza("scelta", frase="Decido che cosa cambiare")
                quanto = max(400, min(CARATTERI_PARTE_PIANO, CARATTERI_PIANO // max(1, len(parti))))
                per_modello = [{"n": p["n"], "titolo": p["titolo"], "testo": p["testo"][:quanto]} for p in parti]

                def valida(o: dict) -> list[str]:
                    return [] if isinstance(o.get("parti"), list) else ['serve "parti", la lista delle azioni']

                try:
                    o = self._chiedi("modifica_piano", prompt_studio.messaggi_piano_modifica(
                        cosa, per_modello, self.richiesta, self._inizio_file(), scelte, list(fisse), immagini, quadro), valida, 4000,
                        "Modifica · piano", {"numeri": scelte or numeri, "fisse": list(fisse)})
                    pulito = pulisci_piano(o, numeri, scelte, fisse, quadro)
                    vuole = cartine.volute(o, self.richiesta) if immagini else {}
                    figure = disegni.voluti(o, self.richiesta, numeri, scelte, quadro) if immagini else []
                    if any(vuole.values()):
                        pulito["riscrivi"] = {n: a for n, a in pulito["riscrivi"].items()
                                              if a["unisci"] or not cartine.solo_immagini(a["compito"])}
                    if figure:
                        pulito["riscrivi"] = {n: a for n, a in pulito["riscrivi"].items() if a["unisci"] or not disegni.solo_disegno(a["compito"])}
                    if pulito["riscrivi"] or pulito["togli"] or any(vuole.values()) or figure:
                        fatto = pulito
                except ai.RispostaNonUsabile:
                    pass
            if any(vuole.values()):
                fatto = {**fatto, "immagini": vuole}
            if figure:
                fatto = {**fatto, "disegni": [x for x in figure if x["n"] not in fatto["togli"]]}
            self.c.scrivi("piano-modifica.json", fatto)
        for nota in fatto.get("note") or []:
            self._segna_nota(nota)
        return {"riscrivi": {int(k): v for k, v in fatto["riscrivi"].items()}, "togli": [int(n) for n in fatto["togli"]],
                "immagini": fatto.get("immagini") or {}, "disegni": fatto.get("disegni") or [], "vuole": fatto.get("vuole"), "controlli": fatto.get("controlli") or [],
                "oltre": fatto.get("oltre") or []}

    # --- la rilettura (1.8.0)

    def _rileggi(self, giro: int, mod: dict, parti: list[dict], nuove: dict[int, dict], cosa: str, titoli: bool) -> dict:
        """La modifica letta tutta insieme: {"problemi": [{"n", "che_cosa", "in_breve"}], "titoli": {n: quello giusto}}.
        `parti`: com'erano tutte le parti; `nuove`: numero → {"titolo", "testo"} di quelle riscritte."""
        fatto = self.c.leggi(f"rilettura-{giro}.json")
        if fatto is not None:
            return fatto
        dove = {m: n for n, a in mod["riscrivi"].items() for m in a.get("unisci") or []}
        toccate = set(nuove) | set(mod["togli"]) | set(dove)
        prima = [p for p in parti if p["n"] in toccate]
        dopo = [{"n": n, **nuove[n]} for n in sorted(nuove)]
        spazio = max(0, CARATTERI_PIANO - sum(len(p["testo"]) for p in prima + dopo))
        altre = [p for p in parti if p["n"] not in toccate]
        quanto = min(CARATTERI_PARTE_PIANO, spazio // max(1, len(altre)))
        altre = [{**p, "testo": p["testo"][:quanto]} for p in altre]
        quadro = mod.get("quadro")
        anni = [f"Parte {p['n']}: {a}" for p in dopo if p["n"] != quadro and (a := anni_in_ordine(p["testo"]))]

        def valida(o: dict) -> list[str]:
            return [] if isinstance(o.get("problemi"), list) else ['serve "problemi", una lista (anche vuota)']

        try:
            o = self._chiedi("modifica_rilettura", prompt_studio.messaggi_verifica_modifica(
                cosa, self.richiesta, mod.get("vuole"), mod.get("controlli") or [], prima, dopo, altre, anni, titoli, quadro), valida, 3000,
                "Modifica · rilettura", {})
        except ai.RispostaNonUsabile:
            o = {"problemi": []}  # la modifica c'è: meglio darla senza rilettura che perderla
        problemi = []
        for x in o["problemi"]:
            n = _numeri_validi([x.get("n")], [p["n"] for p in parti]) if isinstance(x, dict) else []
            n = [dove.get(n[0], n[0])] if n and n[0] not in nuove else n  # una parte tolta: il problema è dove è finita
            testo = _riga(x.get("che_cosa"), 700) if n else None
            if testo and n[0] in nuove:
                problemi.append({"n": n[0], "che_cosa": testo, "in_breve": _riga(x.get("in_breve"), 160)})
        giusti = {}
        for x in (o.get("titoli") if titoli and isinstance(o.get("titoli"), list) else []):
            n = _numeri_validi([x.get("n")], list(nuove)) if isinstance(x, dict) else []
            titolo = _riga(x.get("titolo"), TITOLO_MASSIMO) if n and n[0] != quadro else None
            if titolo and titolo != nuove[n[0]]["titolo"]:
                giusti[str(n[0])] = titolo
        fatto = {"problemi": problemi[:10], "titoli": giusti}
        self.c.scrivi(f"rilettura-{giro}.json", fatto)
        return fatto

    def _ricontrolla(self, mod: dict, parti: list[dict], leggi, correggi, cosa: str, titola=None) -> None:
        """Rilegge la modifica e fa correggere le parti con un problema, al massimo GIRI_DI_CORREZIONE volte.
        `leggi()` → le parti riscritte come sono adesso; `correggi(problemi: {n: compito}, giro)` le riscrive;
        `titola(n, titolo)` mette il titolo giusto a una parte (solo alla prima rilettura: poi i titoli non ballano)."""
        if not self.ctx.testo.a_pagamento or not mod["riscrivi"]:
            return
        for giro in range(1, GIRI_DI_CORREZIONE + 2):
            self.avanza("controllo", frase="Rileggo la modifica")
            letto = self._rileggi(giro, mod, parti, leggi(), cosa, titola is not None and giro == 1)
            problemi = letto["problemi"]
            for n, titolo in letto["titoli"].items():
                titola(int(n), titolo)
            if not problemi:
                return
            if giro > GIRI_DI_CORREZIONE:
                break
            log.info("modifica %s, rilettura %s: %s problemi", self.id, giro, len(problemi))
            per_parte: dict[int, list[str]] = {}
            for x in problemi:
                per_parte.setdefault(x["n"], []).append(x["che_cosa"])
            correggi({n: "Correggi questi problemi e lascia com'è tutto il resto:\n" + "\n".join(f"- {y}" for y in testi)
                      for n, testi in sorted(per_parte.items())}, giro)
        titoli = {n: p["titolo"] for n, p in leggi().items()}
        for x in problemi[:2]:
            if x["in_breve"]:
                self._segna_nota(f"Da ricontrollare in «{titoli[x['n']]}»: {x['in_breve'].rstrip('.')}.")

    def _prima_di(self, mod: dict, parti: list[dict], n: int) -> str:
        """Com'erano prima una parte e quelle da cui ha preso (per le correzioni)."""
        quali = {n, *(mod["riscrivi"][n].get("unisci") or [])}
        return "\n\n".join(f"{p['titolo']}\n{p['testo']}" for p in parti if p["n"] in quali)

    # --- il giro

    def esegui(self) -> None:
        self.controlla()
        getattr(self, f"_{self.tipo}")()

    def _oggetto(self, conn: sqlite3.Connection):
        r = trova_oggetto(conn, self.tipo, self.riga["oggetto_id"])
        if r is None or r["stato"] not in MODIFICABILI[self.tipo]:
            raise ErroreLezione(FRASE_CAMBIATA)
        return r

    def _chiudi(self, conn: sqlite3.Connection, cambiate: list[int], titolo: str, fatti: str | None = None) -> None:
        nota = " ".join(x for x in (fatti, self._nota_finale()) if x) or None
        cur = conn.execute("UPDATE modifiche SET stato = 'pronta', fase = NULL, frase = NULL, errore = NULL, nota = ?,"
                           " cambiate = ?, pronta_il = ? WHERE id = ? AND stato = 'in_preparazione'",
                           (nota, json.dumps(sorted(set(cambiate))), clock.adesso(), self.id))
        if cur.rowcount == 0:
            raise Annullata()
        db.aggiungi_novita(conn, "modifica_pronta", f"Ho modificato {NOMI[self.tipo]} «{titolo[:60]}»",
                           lezione_id=self.riga["oggetto_id"] if self.tipo == "lezione" else None,
                           materia_id=self.riga["materia_id"])

    # --- schema

    def _schema(self) -> None:
        with db.aperta(self.ctx.settings.db_path) as conn:
            r = dict(self._oggetto(conn))
        contenuto = json.loads(r["contenuto"] or "{}")
        sc = Cartella(schema_ripasso.cartella(self.ctx.settings.dati_dir, r["id"]))
        lettura, piano = sc.leggi("lettura.json"), sc.leggi("piano.json")
        if not lettura:
            raise ErroreLezione(FRASE_VECCHIA)
        nuovi_brani = self._allegati(lettura["brani"])
        if nuovi_brani:  # i file aggiunti diventano documenti dello schema (anche per le modifiche dopo)
            lettura = {**lettura, "brani": lettura["brani"] + nuovi_brani}
        sezioni = {s["n"]: s for s in contenuto.get("sezioni") or []}
        parti = [{"n": n, "titolo": s["titolo"], "testo": schema_ripasso.testo_a_righe(s, con_disegni=True)} for n, s in sezioni.items()]
        quadro = numero_quadro(contenuto, piano)
        mod = {**self._piano(parti, "uno schema di ripasso", immagini=True, quadro=quadro), "quadro": quadro}
        da_rifare = sorted(mod["riscrivi"])
        nuove = {}
        for j, n in enumerate(da_rifare):
            self.avanza("scrittura", j, len(da_rifare), f"Riscrivo la parte {n}")
            fatto = self.c.leggi(f"parti/{n:02d}.json")
            if fatto is None:
                azione = mod["riscrivi"][n]
                fatto = self._schema_parte(r, lettura, piano, sezioni[n], contenuto, compito=azione["compito"],
                                           titolo=azione.get("titolo"), unite=[sezioni[m] for m in azione["unisci"] if m in sezioni],
                                           tolte=mod["togli"])
                self.c.scrivi(f"parti/{n:02d}.json", fatto)
            nuove[n] = fatto

        def correggi(problemi: dict[int, str], giro: int) -> None:
            for j, (n, compito) in enumerate(problemi.items()):
                self.avanza("scrittura", j, len(problemi), f"Correggo la parte {n}")
                fatto = self.c.leggi(f"parti/{n:02d}-{giro}.json")
                if fatto is None:
                    azione = mod["riscrivi"][n]
                    fatto = self._schema_parte(r, lettura, piano, {**nuove[n]["sezione"], "n": n}, contenuto, compito=compito,
                                               unite=[sezioni[m] for m in azione["unisci"] if m in sezioni], tolte=mod["togli"],
                                               carte=nuove[n]["carte"], correzione=self._prima_di(mod, parti, n))
                    self.c.scrivi(f"parti/{n:02d}-{giro}.json", fatto)
                nuove[n] = fatto

        self._ricontrolla(mod, parti, lambda: {n: {"titolo": x["sezione"]["titolo"], "testo": schema_ripasso.testo_a_righe(x["sezione"], True)}
                                               for n, x in nuove.items()}, correggi, "uno schema di ripasso",
                          titola=lambda n, titolo: nuove[n]["sezione"].update(titolo=titolo))
        for x in nuove.values():
            self._segna_nota(x.get("nota"))
        if any(a["unisci"] for a in mod["riscrivi"].values()):
            toccate = {*nuove, *mod["togli"]}
            rimetti_immagini({n: sezioni[n] for n in toccate}, {n: x["sezione"] for n, x in nuove.items()}, mod["riscrivi"])
        aggiunte = self._immagini_nuove(r, sc, lettura, contenuto, mod)
        disegnati = self._disegni_nuovi(lettura, sezioni, nuove, mod)
        if not (nuove or mod["togli"] or aggiunte["trovate"] or any(x["ok"] for x in disegnati)):
            self.c.file("immagini.json").unlink(missing_ok=True)  # Riprova le cerca da capo
            self.c.file("disegni.json").unlink(missing_ok=True)
            if disegnati:
                raise ErroreLezione("Il disegno non mi è venuto bene, quindi lo schema è rimasto com'era. Tocca Riprova, oppure scrivi che cosa "
                                    "deve mostrare.")
            raise ErroreLezione(" ".join(["Non ho trovato immagini adatte, quindi lo schema è rimasto com'era.",
                                          *cartine.avvisi(aggiunte["mancate"])]))
        self.avanza("chiusura", len(da_rifare), len(da_rifare), "Metto insieme lo schema")
        per_id = {b["id"]: b for b in lettura["brani"]}
        with db.aperta(self.ctx.settings.db_path) as conn, db.transazione(conn):
            self.controlla()
            attuale = self._oggetto(conn)
            if attuale["contenuto"] != r["contenuto"]:
                raise ErroreLezione(FRASE_CAMBIATA)
            metti_da_parte(conn, self.ctx.settings.dati_dir, "schema", attuale, "prima", "modifica", self.richiesta)
            fonti = dict(contenuto.get("fonti") or {})
            titoli_prima = {s["n"]: s["titolo"] for s in contenuto["sezioni"]}
            for s in contenuto["sezioni"]:
                if s["n"] not in nuove:
                    continue
                nuova = nuove[s["n"]]["sezione"]
                if nuova["titolo"] != s["titolo"]:
                    s.setdefault("titolo_piano", s["titolo"])  # con questo si ritrova la parte nel piano dello schema
                s.update(titolo=nuova["titolo"], campi=nuova["campi"], blocchi=nuova["blocchi"])
                for b in nuova["blocchi"]:
                    for i in b.get("fonti") or []:
                        if i in per_id:
                            fonti[i] = memoria.fonte(per_id[i])
            fonti.update({i: memoria.fonte(per_id[i]) for x in disegnati for i in x.get("fonti") or [] if i in per_id})
            con_immagini = self._metti_disegni(contenuto, disegnati)
            con_immagini += self._metti_immagini(sc, contenuto, aggiunte["trovate"])
            # Le parti tolte spariscono (con le loro carte), le altre si rinumerano: le carte seguono il numero nuovo.
            # In ordine crescente il numero nuovo è sempre già libero (è di una parte tolta o già spostata).
            numeri = [s["n"] for s in contenuto["sezioni"]]
            mappa = rinumera(mod["togli"], numeri)
            prefisso = f"schema:{r['id']}:"
            for n in set(mod["togli"]) | set(nuove):
                conn.execute("DELETE FROM carte WHERE chiave LIKE ?", (f"{prefisso}{n}:%",))
            for vecchio, nuovo in sorted(mappa.items()):
                if vecchio != nuovo:
                    conn.execute("UPDATE carte SET chiave = ? || substr(chiave, ?) WHERE chiave LIKE ?",
                                 (f"{prefisso}{nuovo}:", len(f"{prefisso}{vecchio}:") + 1, f"{prefisso}{vecchio}:%"))
            contenuto["sezioni"] = [s for s in contenuto["sezioni"] if s["n"] in mappa]
            for s in contenuto["sezioni"]:
                s["n"] = mappa[s["n"]]
            for vecchio, x in nuove.items():
                ids = [i for b in x["sezione"]["blocchi"] for i in b.get("fonti") or []]
                for i, c in enumerate(x["carte"], start=1):
                    lampo.aggiungi(conn, r["materia_id"], "schema", f"{prefisso}{mappa[vecchio]}:{i}", c["domanda"], c["risposta"],
                                   memoria.fonti_di(ids, lettura["brani"]))
            contenuto["fonti"] = fonti
            carte = conn.execute("SELECT COUNT(*) FROM carte WHERE chiave LIKE ?", (f"{prefisso}%",)).fetchone()[0]
            # Con sole immagini il testo è lo stesso: riassunti e mappe fatti da questo schema non sono più vecchi di prima.
            cambiato_il = clock.adesso() if nuove or mod["togli"] else attuale["cambiato_il"]
            conn.execute("UPDATE schemi SET contenuto = ?, carte = ?, cambiato_il = ? WHERE id = ?",
                         (json.dumps(contenuto, ensure_ascii=False), carte, cambiato_il, r["id"]))
            if mod["togli"]:
                rinumera_modifiche(conn, "schema", r["id"], mappa, self.id)
            frasi = [frase_fatti(titoli_prima, mod["togli"], mod["riscrivi"]), frase_oltre(titoli_prima, mod["oltre"]),
                     cartine.aggiunte([x["soggetto"] for x in aggiunte["trovate"] if x.get("cartina")],
                                      [x["soggetto"] for x in aggiunte["trovate"] if not x.get("cartina")]),
                     *disegni.frasi(disegnati),
                     *cartine.avvisi(aggiunte["mancate"])]
            self._chiudi(conn, [mappa[n] for n in {*nuove, *con_immagini} if n in mappa], titolo_di("schema", r),
                         " ".join(x for x in frasi if x) or None)
            if nuovi_brani:
                sc.scrivi("lettura.json", lettura)

    def _immagini_nuove(self, r: dict, sc: Cartella, lettura: dict, contenuto: dict, mod: dict) -> dict:
        """Le foto e le cartine chieste con la modifica: {"trovate": [...], "mancate": [...]}. I file e i risultati stanno
        nella cartella della modifica finché non si scrive la versione nuova: un Riprova non ricerca quelle già trovate."""
        vuole = mod["immagini"]
        if not any(vuole.values()):
            return {"trovate": [], "mancate": []}
        if self.ctx.foto is None:
            self._segna_nota("In modalità prova non cerco le immagini.")
            return {"trovate": [], "mancate": []}
        sezioni = contenuto.get("sezioni") or []
        presenti = {b["n"] for s in sezioni for b in s["blocchi"] if b.get("tipo") == "immagine"}
        gia = [f for f in (sc.leggi("immagini.json") or {}).get("foto") or [] if f["n"] in presenti]
        quadro = {s["n"] for s in sezioni[-1:] if [b.get("tipo") for b in s["blocchi"]] == ["tabella"]}
        parti = [{"n": s["n"], "titolo": s["titolo"], "testo": schema_ripasso.testo_di([s])[len(s["titolo"]):].strip()}
                 for s in sezioni if s["n"] not in mod["togli"] and s["n"] not in quadro]
        scelte = [n for n in self.parti if any(p["n"] == n for p in parti)]
        parti = [p for p in parti if not scelte or p["n"] in scelte]
        parole = schema_ripasso._vocabolario(lettura, (schema_ripasso.testo_di(sezioni), self.richiesta))

        def nominata(nome: str) -> bool:
            return schema_ripasso._soggetto_nominato(nome, parole)

        def chiedi(compito, messaggi, valida, max_token, cosa, dati):
            return self._chiedi(compito, messaggi, valida, max_token, cosa, dati, modello=self.ctx.settings.modello_piano)

        stato = self.c.leggi("immagini.json") or {"voci": None, "soggetti": None, "fatte": 0, "trovate": [], "mancate": []}
        self.c.file("immagini").mkdir(parents=True, exist_ok=True)

        def salva(jpeg: bytes, riga: dict) -> None:
            nome = f"{len(stato['trovate']) + 1}.jpg"
            self.c.file(f"immagini/{nome}").write_bytes(jpeg)
            stato["trovate"].append({**riga, "locale": nome})

        if vuole.get("cartine"):
            if stato["voci"] is None:
                self.avanza("immagini", frase="Scelgo le cartine")
                stato["voci"] = cartine.scegli(
                    chiedi, materia=self.riga["materia_nome"], argomento=r["argomento"], parti=parti, nominata=nominata,
                    massimo=cartine.quante_cartine(r["livello"], f"cartine: {self.richiesta}", "Storia"),
                    gia=[f["soggetto"] for f in gia if f.get("cartina")], richiesta=self.richiesta)
                self.c.scrivi("immagini.json", stato)
            escluse = {f["file"] for f in gia + stato["trovate"] if f.get("file")}

            def fatto(voce: dict, trovata: dict | None, motivo: str | None) -> None:
                if trovata:
                    salva(trovata["jpeg"], schema_ripasso.voce_cartina(0, voce, trovata))
                else:
                    stato["mancate"].append({"nome": voce["nome"], "motivo": motivo})
                stato["fatte"] += 1
                self.c.scrivi("immagini.json", stato)

            prima = stato["fatte"]
            cartine.cerca_tutte(self.ctx, chiedi, stato["voci"][prima:], escluse, fatto, lambda i, quante, voce: self.avanza(
                "immagini", prima + i - 1, prima + quante, f"Cerco la cartina: {voce['nome']}"))
        per_ognuna = cartine.foto_per_ognuna(self.richiesta) if vuole.get("foto") else 0
        if per_ognuna:
            # "Una foto per ogni scheda": contano anche quelle che lo schema ha già.
            sue = {f["n"]: f for f in gia if not f.get("cartina")}
            presenti_foto = [{"sezione": s["n"], "soggetto": sue[b["n"]]["soggetto"], "url": sue[b["n"]].get("url")}
                             for s in sezioni for b in s["blocchi"] if b.get("tipo") == "immagine" and b["n"] in sue]
            mancano = schema_ripasso.cerca_foto_ognuna(
                self.ctx, chiedi, stato=stato.setdefault("ognuna", {}), salva=lambda: self.c.scrivi("immagini.json", stato),
                aggiungi=lambda voce, trovata, escluse: salva(trovata["jpeg"], {**voce, "n": 0, "credito": trovata["credito"], "url": trovata["url"],
                                                                                "provate": sorted(escluse)}),
                trovate=lambda: presenti_foto + [f for f in stato["trovate"] if not f.get("cartina")], argomento=r["argomento"], parti=parti,
                richiesta=self.richiesta, per_ognuna=per_ognuna, parole=parole, materia_id=r["materia_id"], riferimento=self.riferimento,
                prima=self.controlla, avanza=lambda fatte, totale, frase: self.avanza("immagini", fatte, totale, frase))
            stato["mancate"] = [m for m in stato["mancate"] if not m.get("foto")] + [{"nome": x, "motivo": None, "foto": True} for x in mancano]
            self.c.scrivi("immagini.json", stato)
        elif vuole.get("foto"):
            quante = cartine.quante_foto_in_piu(self.richiesta)
            if stato["soggetti"] is None:
                self.avanza("immagini", frase="Scelgo le foto")
                nomi = [f["soggetto"] for f in gia + stato["trovate"] if not f.get("cartina")]
                o = chiedi("schema_immagini", prompt_studio.messaggi_foto_chieste(r["argomento"], parti, self.richiesta, quante, nomi),
                           lambda x: [] if isinstance(x.get("immagini"), list) else ['serve "immagini"'], 900, "Modifica · foto da cercare", {})
                ammesse, viste = {p["n"] for p in parti}, {x.casefold() for x in nomi}
                stato["soggetti"] = []
                for x in schema_ripasso.foto_valide(o["immagini"], max(ammesse, default=1), parole):
                    if x["sezione"] in ammesse and x["soggetto"].casefold() not in viste:
                        viste.add(x["soggetto"].casefold())
                        stato["soggetti"].append(x)
                self.c.scrivi("immagini.json", stato)
            urls = {f["url"] for f in gia + stato["trovate"]}
            while stato["soggetti"] and sum(1 for f in stato["trovate"] if not f.get("cartina")) < quante:
                fatte = sum(1 for f in stato["trovate"] if not f.get("cartina"))
                self.avanza("immagini", fatte, quante, f"Cerco le foto, {fatte + 1} di {quante}")
                voce = stato["soggetti"].pop(0)
                trovata = foto_libere.trova_foto(self.ctx, voce["soggetto"], voce["ricerca"], urls, materia_id=r["materia_id"],
                                                 riferimento=self.riferimento, prima=self.controlla)
                if trovata is not None:
                    salva(trovata["jpeg"], {**voce, "n": 0, "credito": trovata["credito"], "url": trovata["url"], "provate": sorted(urls)})
                self.c.scrivi("immagini.json", stato)
        return {"trovate": stato["trovate"], "mancate": stato["mancate"]}

    def _disegni_nuovi(self, lettura: dict, sezioni: dict[int, dict], nuove: dict[int, dict], mod: dict) -> list[dict]:
        """I disegni chiesti con la modifica, uno per uno: [{"n", "azione", "quale", "ok", "titolo", "pulito", "dopo", "fonti"}]. Ognuno si
        salva subito: un Riprova rifà solo quelli non riusciti."""
        fatti = self.c.leggi("disegni.json") or []
        for i, x in enumerate(mod["disegni"]):
            if i < len(fatti) and fatti[i]["ok"]:
                continue
            parte = nuove[x["n"]]["sezione"] if x["n"] in nuove else sezioni[x["n"]]
            # Il numero del disegno vale più della parte: il modello a volte sbaglia la parte.
            tutte = [nuove[n]["sezione"] if n in nuove else s for n, s in sezioni.items()]
            attuale = next((b for s in tutte for b in s["blocchi"] if b.get("tipo") == "disegno" and b.get("n") == x["quale"]), None)
            voce = {**x, "ok": False, "titolo": (attuale or {}).get("titolo") or ""}
            if x["azione"] == "togli":
                voce["ok"] = attuale is not None
            elif x["azione"] == "aggiungi" or attuale is not None:
                self.avanza("immagini", i, len(mod["disegni"]), "Faccio il disegno")
                parte = next((s for s in tutte if attuale in s["blocchi"]), parte) if attuale else parte
                citate = [f for b in parte["blocchi"] for f in b.get("fonti") or []]
                forzati = list(dict.fromkeys(self._ids_file() + citate))
                brani = memoria.scegli(self.ctx, f"{x['che_cosa']} {parte['titolo']}", lettura["brani"], CARATTERI_SEZIONE, forzati,
                                       materia_id=self.riga["materia_id"], prima=self.controlla)
                with db.aperta(self.ctx.settings.db_path) as conn:
                    foto = disegni.foto_pagine(conn, self.ctx.settings.dati_dir, brani, 2) if self.ctx.testo.a_pagamento else []

                def chiedi(compito, messaggi, valida, max_token, cosa, dati):
                    return self._chiedi(compito, messaggi, valida, max_token, cosa, dati, modello=self.ctx.settings.modello_piano)

                pulito, dopo, fonti = disegni.uno(chiedi, parte=parte, che_cosa=x["che_cosa"], richiesta=self.richiesta, brani=brani, foto=foto,
                                                  attuale=attuale)
                if pulito:
                    voce.update(ok=True, titolo=pulito["titolo"], pulito=pulito, dopo=dopo, fonti=fonti)
            fatti = fatti[:i] + [voce] + fatti[i + 1:]
            self.c.scrivi("disegni.json", fatti)
        return fatti

    def _metti_disegni(self, contenuto: dict, disegnati: list[dict]) -> list[int]:
        """Mette, cambia o toglie i disegni e torna le parti toccate (numeri di prima della rinumerazione)."""
        toccate = []
        for x in sorted(disegnati, key=lambda x: -(x.get("dopo") or 0)):  # dal fondo: così i posti degli altri non si spostano
            if not x["ok"]:
                continue
            if x["azione"] == "aggiungi":
                sezione = next((s for s in contenuto["sezioni"] if s["n"] == x["n"]), None)
                if sezione is not None:
                    sezione["blocchi"].insert(x["dopo"], disegni.blocco(disegni.numero_nuovo(contenuto), x["pulito"], x["fonti"]))
                    toccate.append(sezione["n"])
                continue
            for s in contenuto["sezioni"]:
                for i, b in enumerate(s["blocchi"]):
                    if b.get("tipo") == "disegno" and b.get("n") == x["quale"]:
                        if x["azione"] == "togli":
                            s["blocchi"] = s["blocchi"][:i] + s["blocchi"][i + 1:]
                        else:
                            s["blocchi"][i] = disegni.blocco(x["quale"], x["pulito"], x["fonti"] or b.get("fonti"))
                        toccate.append(s["n"])
                        break
        return toccate

    def _metti_immagini(self, sc: Cartella, contenuto: dict, trovate: list[dict]) -> list[int]:
        """Mette le immagini nuove nelle loro parti (numeri di prima della rinumerazione) e torna le parti toccate. I numeri
        delle immagini non si riusano mai: una versione messa da parte continua a trovare le sue."""
        if not trovate:
            return []
        stato = sc.leggi("immagini.json") or {"foto": [], "candidati": [], "avvisi": []}
        per_numero = {s["n"]: s for s in contenuto["sezioni"]}
        toccate = []
        for x in trovate:
            sezione = per_numero.get(x["sezione"])
            if sezione is None:
                continue
            n = schema_ripasso.numero_nuovo(sc, stato)
            shutil.copyfile(self.c.file(f"immagini/{x['locale']}"), sc.file(f"immagini/{n}.jpg"))
            voce = {k: v for k, v in x.items() if k != "locale"} | {"n": n}
            stato["foto"].append(voce)
            blocchi = sezione["blocchi"]
            blocchi.insert(cartine.posto(blocchi, voce["soggetto"]), schema_ripasso.blocco_immagine(voce))
            toccate.append(sezione["n"])
        sc.scrivi("immagini.json", stato)
        contenuto["avvisi"] = []  # erano sulle foto mancate la prima volta: adesso lo dice la nota della modifica
        return sorted(set(toccate))

    def _schema_parte(self, r: dict, lettura: dict, piano: dict | None, s: dict, contenuto: dict, compito: str | None = None,
                      unite: list[dict] | None = None, tolte: list[int] | None = None, titolo: str | None = None,
                      carte: list[dict] | None = None, correzione: str | None = None) -> dict:
        """Riscrive una parte. `compito`: che cosa cambiare (dal piano); `unite`: le parti da cui prende (quelle in `tolte` ci
        entrano intere, le altre solo per il pezzo che dice il compito); `titolo`: quello nuovo. Con `correzione` (com'erano
        prima le parti) `s` è la versione appena riscritta, con le sue `carte`."""
        n = s["n"]
        unite, tolte = unite or [], tolte or []

        def testo_unite(intere: bool) -> str | None:
            return "\n\n".join(f"{u['titolo']}\n{schema_ripasso.testo_a_righe(u)}" for u in unite if (u["n"] in tolte) is intere) or None

        da_unire, da_prendere = (None, None) if correzione else (testo_unite(True), testo_unite(False))
        fonti_unite = [i for u in unite for b in u.get("blocchi") or [] for i in b.get("fonti") or []]
        forma = contenuto.get("forma") or (piano or {}).get("forma") or "capitoli"
        immagini = [(i, b) for i, b in enumerate(s["blocchi"]) if b.get("tipo") in FIGURE]
        blocchi = [b for b in s["blocchi"] if b.get("tipo") not in FIGURE]
        if carte is None:
            with db.aperta(self.ctx.settings.db_path) as conn:
                carte = [{"domanda": c["domanda"], "risposta": c["risposta"]} for c in conn.execute(
                    "SELECT domanda, risposta FROM carte WHERE chiave LIKE ? ORDER BY id", (f"schema:{r['id']}:{n}:%",))]
        nel_piano = s.get("titolo_piano") or s["titolo"]
        quadro = n == numero_quadro(contenuto, piano)
        cosa = f"Modifica · schema · parte {n}" + (" (correzione)" if correzione else "")
        if quadro:
            # Il quadro riassume le parti che restano (quelle tolte da questa modifica non ci vanno più).
            altre = [x for x in contenuto["sezioni"] if x["n"] != n and x["n"] not in (tolte or [])]
            testo = schema_ripasso.testo_leggibile(altre)[:40_000]
            b = blocchi[0]
            attuale = {"titolo": s["titolo"], "intestazione": b.get("intestazione") or [], "righe": b.get("righe") or []}

            def valida(o: dict) -> list[str]:
                return [] if isinstance(o.get("righe"), list) and o["righe"] else ['servono le "righe"']

            messaggi = prompt_studio.messaggi_schema_tabella(lettura, testo) + [
                {"role": "assistant", "content": json.dumps(attuale, ensure_ascii=False)},
                {"role": "user", "content": prompt_studio.richiesta_modifica(self.richiesta, "il quadro d'insieme", compito=compito,
                                                                             correzione=correzione)}]
            dati = {"sezioni": [{"titolo": x["titolo"], "primo": next((y.get("testo") for y in x["blocchi"] if y.get("testo")), "")}
                                for x in altre]}
            grezzo = self._chiedi("schema_tabella", messaggi, valida, 3000, cosa, dati)
            riveduto = self._rivedi(grezzo, [], compito="schema_tabella", messaggi=messaggi, valida=valida, max_token=3000,
                                    cosa=cosa, altro=testo, dati=dati)
            righe = [[schema_ripasso._formula(c) for c in x] for x in riveduto.get("righe") or [] if isinstance(x, list)]
            if not righe:
                raise ErroreLezione("Il quadro d'insieme nuovo è venuto vuoto: tocca Riprova o scrivi la richiesta in un altro modo.")
            sezione = {"n": n, "titolo": schema_ripasso._corto(riveduto.get("titolo")) or s["titolo"], "campi": [],
                       "blocchi": [{"tipo": "tabella", "fonti": [], "titolo": None,
                                    "intestazione": [schema_ripasso._corto(c, 60) for c in schema_ripasso._lista(riveduto.get("intestazione"))],
                                    "righe": righe}]}
            return {"sezione": sezione, "carte": [], "nota": riveduto.get("nota")}
        sp, k = None, n
        for i, x in enumerate((piano or {}).get("sezioni") or [], start=1):
            if x["titolo"] == nel_piano:
                sp, k = x, i
                break
        if sp is None:
            sp = {"titolo": s["titolo"], "concetti": [], "fonti": []}
        cerca = " ".join([sp["titolo"], *sp.get("concetti", []), *(u["titolo"] for u in unite), compito or self.richiesta])[:6_000]
        # Prima i file aggiunti, poi i documenti delle parti da unire (le loro fonti), poi quelli della parte.
        validi = {b["id"] for b in lettura["brani"]}
        citate = [i for b in s["blocchi"] for i in b.get("fonti") or []]
        forzati = list(dict.fromkeys(self._ids_file() + [i for i in fonti_unite + citate if i in validi] + list(sp.get("fonti") or [])))
        # Una parte che ne accoglie altre ha bisogno anche dei loro documenti: se no il controllo toglie frasi vere.
        brani = memoria.scegli(self.ctx, cerca, lettura["brani"], min(36_000, CARATTERI_SEZIONE + 8_000 * len(unite)), forzati,
                               materia_id=r["materia_id"], prima=self.controlla)
        # Una parte cresciuta o scritta a mano tiene la sua lunghezza, anche se nel piano non ha (più) i suoi punti.
        parole = max(schema_ripasso.parole_sezione(r["livello"], max(1, len(sp.get("concetti") or []))),
                     len(schema_ripasso.testo_a_righe(s).split()))
        if unite and not correzione:  # una parte che ne accoglie altre diventa più lunga
            parole += sum(len(schema_ripasso.testo_a_righe(u).split()) for u in unite)
        piano_per_prompt = piano or {"titolo": r["titolo"], "forma": forma, "sezioni": [sp], "concetti": [], "immagini": []}
        attuale = {"campi": s.get("campi") or [], "blocchi": blocchi, "carte": carte}
        messaggi = prompt_studio.messaggi_schema_sezione(lettura, piano_per_prompt, k, sp, brani, parole, forma) + [
            {"role": "assistant", "content": json.dumps(attuale, ensure_ascii=False)},
            {"role": "user", "content": prompt_studio.richiesta_modifica(self.richiesta, "questa parte dello schema",
                                                                         allegati=self._dove_file(brani), compito=compito,
                                                                         da_unire=da_unire, da_prendere=da_prendere,
                                                                         correzione=correzione)}]
        max_token = min(12_000, int(schema_ripasso.token_per(parole) * 1.6))
        dati = {"lettura": lettura, "sezione": sp, "brani": brani, "forma": forma}
        grezzo = self._chiedi("schema_sezione", messaggi, schema_ripasso.valida_sezione, max_token, cosa, dati)
        riveduto = self._rivedi(grezzo, brani, compito="schema_sezione", messaggi=messaggi, valida=schema_ripasso.valida_sezione,
                                max_token=max_token, cosa=cosa, dati=dati)
        norm = schema_ripasso.normalizza_sezione(riveduto, {b["id"] for b in brani}, forma)
        if not norm["blocchi"]:
            raise ErroreLezione("La parte nuova è venuta vuota: tocca Riprova o scrivi la richiesta in un altro modo.")
        nuovi = list(norm["blocchi"])
        for posto, foto in immagini:  # le foto e i disegni restano dov'erano (o in fondo, se la parte è diventata più corta)
            nuovi.insert(min(posto, len(nuovi)), foto)
        sezione = {"n": n, "titolo": titolo or s["titolo"], "titolo_piano": nel_piano, "campi": norm["campi"], "blocchi": nuovi}
        return {"sezione": sezione, "carte": norm["carte"], "nota": riveduto.get("nota")}

    # --- riassunto

    def _riassunto(self) -> None:
        with db.aperta(self.ctx.settings.db_path) as conn:
            r = dict(self._oggetto(conn))
            schema = conn.execute("SELECT * FROM schemi WHERE id = ?", (r["schema_id"],)).fetchone()
        if schema is None or not schema["contenuto"]:
            raise ErroreLezione("Lo schema di questo riassunto non c'è più: non posso modificarlo.")
        contenuto_schema = json.loads(schema["contenuto"])
        contenuto_schema = riassunti.da_raccontare(contenuto_schema, r["forma"])
        testo = riassunti.testo_schema(contenuto_schema)
        parti = (json.loads(r["contenuto"] or "{}") or {}).get("parti") or []
        if not parti:
            raise ErroreLezione(FRASE_VECCHIA)
        numeri = list(range(1, len(parti) + 1))
        scelte = [n for n in numeri if n in self.parti] if self.parti else []
        if self.parti and not scelte:
            raise ErroreLezione("Le parti scelte non ci sono più: riapri e scegli di nuovo.")
        forma = r["forma"]
        self._allegati([])
        numerate = [{"n": i, **p} for i, p in enumerate(parti, start=1)]

        def scrivi(adesso: list[dict], scelte: list[int], compito: str | None = None, correzione: str | None = None) -> dict:
            """Riscrive le parti `scelte` (nessuna = tutte) partendo da `adesso`."""
            materia = {"nome": self.riga["materia_nome"], "prof": self.riga["materia_prof"]}
            titolo_schema = schema["titolo"] or schema["argomento"]
            base = prompt_studio.messaggi_riassunto(materia, titolo_schema, testo, forma,
                                                    riassunti.parole_volute(testo, forma), riassunti.sezioni_usate(contenuto_schema))
            attuale = {"titolo": r["titolo"], "parti": adesso}
            messaggi = base + [{"role": "assistant", "content": json.dumps(attuale, ensure_ascii=False)},
                               {"role": "user", "content": prompt_studio.richiesta_modifica(
                                   self.richiesta, "il riassunto", prompt_studio.risposta_parti_riassunto(scelte),
                                   allegati=self._testo_file(), compito=compito, correzione=correzione)}]
            ammesse = set(scelte or numeri)

            def valida(o: dict) -> list[str]:
                v, via = o.get("parti"), o.get("togli") or []
                if not isinstance(v, list) or not isinstance(via, list) or (not v and not via):
                    return ['servono le "parti" cambiate, ognuna con il suo "n", e "togli" (una lista, anche vuota)']
                errori = []
                for p in v:
                    try:
                        n = int(p.get("n")) if isinstance(p, dict) else None
                    except (TypeError, ValueError):
                        n = None
                    if n not in ammesse:
                        errori.append(f'la parte con "n" {p.get("n") if isinstance(p, dict) else p} non si può cambiare')
                    elif not (riassunti._lista(p.get("paragrafi")) or riassunti._lista(p.get("punti"))):
                        errori.append(f"la parte {n} è vuota")
                return errori[:5]

            lunghezza = len(json.dumps([p for p in adesso if p["n"] in ammesse], ensure_ascii=False))
            max_token = min(14_000, int(lunghezza / misure.CARATTERI_PER_TOKEN * 1.8) + 1500)
            cosa = "Modifica · riassunto" + (" (correzione)" if correzione else "")
            dati = {"forma": forma, "parti": adesso, "scelte": scelte}
            grezzo = self._chiedi("riassunto_modifica", messaggi, valida, max_token, cosa, dati)
            riveduto = self._rivedi(grezzo, self.file, compito="riassunto_modifica", messaggi=messaggi, valida=valida,
                                    max_token=max_token, cosa=cosa, altro=testo, dati=dati)
            nuove = {}
            for p in riveduto.get("parti") or []:
                try:
                    n = int(p.get("n"))
                except (TypeError, ValueError, AttributeError):
                    continue
                norm = riassunti.normalizza({"parti": [p]}, forma)
                if n in ammesse and norm:
                    nuove[str(n)] = norm[0]
            togli = []
            for x in riveduto.get("togli") or []:
                try:
                    x = int(x)
                except (TypeError, ValueError):
                    continue
                if x in ammesse and str(x) not in nuove and x not in togli:
                    togli.append(x)
            return {"parti": nuove, "togli": togli, "nota": riveduto.get("nota")}

        fatto = self.c.leggi("riassunto.json")
        if fatto is None:
            self.avanza("scrittura", 0, 1, "Riscrivo il riassunto")
            fatto = scrivi(numerate, scelte)
            self.c.scrivi("riassunto.json", fatto)
        togli = fatto.get("togli") or []
        prima = [{"n": p["n"], "titolo": p.get("titolo") or f"Parte {p['n']}", "testo": testo_json({k: v for k, v in p.items() if k != "titolo"})}
                 for p in numerate]
        mod = {"riscrivi": {int(n): {"unisci": []} for n in fatto["parti"]}, "togli": togli}

        def leggi() -> dict[int, dict]:
            return {int(n): {"titolo": p.get("titolo") or f"Parte {n}", "testo": testo_json({k: v for k, v in p.items() if k != "titolo"})}
                    for n, p in fatto["parti"].items()}

        def correggi(problemi: dict[int, str], giro: int) -> None:
            corretto = self.c.leggi(f"riassunto-{giro}.json")
            if corretto is None:
                self.avanza("scrittura", 0, 1, "Correggo il riassunto")
                adesso = [{"n": p["n"], **fatto["parti"].get(str(p["n"]), parti[p["n"] - 1])} for p in numerate if p["n"] not in togli]
                corretto = scrivi(adesso, sorted(problemi), "\n\n".join(f"Parte {n}. {testo}" for n, testo in problemi.items()),
                                  "\n\n".join(f"Parte {p['n']}, {p['titolo']}\n{p['testo']}" for p in prima))
                self.c.scrivi(f"riassunto-{giro}.json", corretto)
            fatto["parti"].update(corretto["parti"])  # una correzione non toglie parti

        self._ricontrolla(mod, prima, leggi, correggi, "un riassunto")
        self._segna_nota(fatto.get("nota"))
        if not fatto["parti"] and not togli:
            raise ErroreLezione("Il riassunto nuovo è venuto vuoto: tocca Riprova o scrivi la richiesta in un altro modo.")
        if len(togli) >= len(parti):
            raise ErroreLezione("Con questa modifica il riassunto resterebbe vuoto: scrivi la richiesta in un altro modo.")
        self.avanza("chiusura", 1, 1, "Metto insieme il riassunto")
        with db.aperta(self.ctx.settings.db_path) as conn, db.transazione(conn):
            self.controlla()
            attuale = self._oggetto(conn)
            if attuale["contenuto"] != r["contenuto"]:
                raise ErroreLezione(FRASE_CAMBIATA)
            metti_da_parte(conn, self.ctx.settings.dati_dir, "riassunto", attuale, "prima", "modifica", self.richiesta)
            nuove_parti = [fatto["parti"].get(str(i), p) for i, p in enumerate(parti, start=1) if i not in togli]
            mappa = rinumera(togli, numeri)
            conn.execute("UPDATE riassunti SET contenuto = ?, parole = ? WHERE id = ?",
                         (json.dumps({"parti": nuove_parti}, ensure_ascii=False), riassunti.conta_parole(nuove_parti), r["id"]))
            if togli:
                rinumera_modifiche(conn, "riassunto", r["id"], mappa, self.id)
            titoli = {i: p.get("titolo") or f"Parte {i}" for i, p in enumerate(parti, start=1)}
            self._chiudi(conn, [mappa[int(n)] for n in fatto["parti"] if int(n) in mappa], titolo_di("riassunto", r),
                         frase_fatti(titoli, togli, {}))

    # --- mappa

    def _mappa(self) -> None:
        with db.aperta(self.ctx.settings.db_path) as conn:
            r = dict(self._oggetto(conn))
            schema = conn.execute("SELECT * FROM schemi WHERE id = ?", (r["schema_id"],)).fetchone()
        if schema is None or not schema["contenuto"]:
            raise ErroreLezione("Lo schema di questa mappa non c'è più: non posso modificarla.")
        contenuto = json.loads(r["contenuto"] or "{}") or {}
        tipo = r["tipo"]
        if not mappe.elementi(tipo, contenuto):
            raise ErroreLezione(FRASE_VECCHIA)
        self._allegati([])
        fatto = self.c.leggi("mappa.json")
        if fatto is None:
            self.avanza("scrittura", 0, 1, "Ridisegno la mappa")
            contenuto_schema = json.loads(schema["contenuto"])
            testo = mappe.testo_numerato(contenuto_schema)
            materia = {"nome": self.riga["materia_nome"], "prof": self.riga["materia_prof"]}
            titolo_schema = schema["titolo"] or schema["argomento"]
            attuale = mappe.per_modello(tipo, r["titolo"], contenuto)
            messaggi = prompt_studio.messaggi_mappa(materia, titolo_schema, testo, tipo) + [
                {"role": "assistant", "content": json.dumps(attuale, ensure_ascii=False)},
                {"role": "user", "content": prompt_studio.richiesta_modifica(self.richiesta, "la mappa", allegati=self._testo_file())}]
            # Il controllo guarda anche il testo dei file aggiunti (le date e i concetti nuovi vengono da lì).
            da_controllare = "\n\n".join([testo, *(b["testo"] for b in self.file)])
            grezzo, nuovo = mappe.scrivi(self.ctx, tipo=tipo, messaggi=messaggi, testo=da_controllare, sezioni=mappe.sezioni_di(contenuto_schema),
                                         materia_id=self.riga["materia_id"], prima=self.controlla, riferimento=self.riferimento,
                                         cosa="Modifica · mappa", compito="mappa_modifica",
                                         dati={"tipo": tipo, "attuale": attuale, "modifica": self.richiesta})
            if not mappe.abbastanza(tipo, nuovo):
                raise ErroreLezione("La mappa nuova è venuta vuota: tocca Riprova o scrivi la richiesta in un altro modo.")
            titolo = mappe.titolo_pulito(grezzo.get("titolo")) or r["titolo"]
            fatto = {"titolo": titolo, "contenuto": nuovo, "nota": grezzo.get("nota")}
            self.c.scrivi("mappa.json", fatto)
        self._segna_nota(fatto.get("nota"))
        self.avanza("chiusura", 1, 1, "Metto a posto la mappa")
        with db.aperta(self.ctx.settings.db_path) as conn, db.transazione(conn):
            self.controlla()
            attuale = self._oggetto(conn)
            if attuale["contenuto"] != r["contenuto"]:
                raise ErroreLezione(FRASE_CAMBIATA)
            metti_da_parte(conn, self.ctx.settings.dati_dir, "mappa", attuale, "prima", "modifica", self.richiesta)
            conn.execute("UPDATE mappe SET titolo = ?, contenuto = ?, elementi = ? WHERE id = ?",
                         (fatto["titolo"], json.dumps(fatto["contenuto"], ensure_ascii=False), mappe.elementi(tipo, fatto["contenuto"]), r["id"]))
            self._chiudi(conn, [1], fatto["titolo"])

    # --- verifica simulata

    def _simulata(self) -> None:
        with db.aperta(self.ctx.settings.db_path) as conn:
            r = dict(self._oggetto(conn))
        sc = Cartella(simulata.cartella(self.ctx.settings.dati_dir, r["id"]))
        lettura = sc.leggi("lettura.json")
        if not lettura:
            raise ErroreLezione(FRASE_VECCHIA)
        nuovi_brani = self._allegati(lettura["brani"])
        if nuovi_brani:
            lettura = {**lettura, "brani": lettura["brani"] + nuovi_brani}
        domande = json.loads(r["domande"] or "[]")
        numeri = [d["n"] for d in domande]
        scelte = [n for n in numeri if n in self.parti] if self.parti else []
        if self.parti and not scelte:
            raise ErroreLezione("Le domande scelte non ci sono più: riapri e scegli di nuovo.")
        fatto = self.c.leggi("domande.json")
        if fatto is None:
            self.avanza("scrittura", 0, 1, "Riscrivo le domande")
            minuti = r["minuti"]
            base = prompt_studio.messaggi_simulata(lettura, minuti, simulata.domande_circa(minuti))
            # Gli esercizi con i numeri tornano al modello come li aveva scritti lui: il metodo e il "calcolo" (contratto 21.1).
            attuale = {"titolo": r["titolo"], "domande": [
                {**{k: d.get(k) for k in ("n", "tipo", "argomento", "testo", "punti", "sezione", "brano", "risposta_attesa", "calcolo", "tabella", "grafico")},
                 **({"risposta_attesa": d.get("metodo") or ""} if d.get("calcolo") else {})} for d in domande]}
            ultima_n = max(numeri or [0])
            messaggi = base + [{"role": "assistant", "content": json.dumps(attuale, ensure_ascii=False)},
                               {"role": "user", "content": prompt_studio.richiesta_modifica(
                                   self.richiesta, "la verifica", prompt_studio.risposta_domande_simulata(scelte, ultima_n),
                                   allegati=self._dove_file(lettura["brani"]))}]

            def valida(o: dict) -> list[str]:
                v, togli = o.get("domande"), o.get("togli", [])
                if not isinstance(v, list) or not isinstance(togli or [], list):
                    return ['servono "domande" (quelle che cambi o aggiungi) e "togli" (una lista, anche vuota)']
                if not v and not togli:
                    return ["non hai cambiato niente: scrivi in \"domande\" quelle che cambi"]
                errori = []
                for d in v:
                    if not isinstance(d, dict) or not str(d.get("testo") or "").strip():
                        errori.append('ogni domanda deve avere il suo "testo"')
                        continue
                    try:
                        n = int(d.get("n"))
                    except (TypeError, ValueError):
                        errori.append('ogni domanda deve avere il suo numero "n"')
                        continue
                    if scelte and n <= ultima_n and n not in scelte:
                        errori.append(f"la domanda {n} non era tra quelle da cambiare")
                return errori[:5]

            lunghezza = len(json.dumps(attuale, ensure_ascii=False))
            max_token = min(8000, int(lunghezza / misure.CARATTERI_PER_TOKEN * 1.6) + 1200)
            cosa = "Modifica · verifica simulata"
            dati = {"domande": attuale["domande"], "scelte": scelte, "fonti": [b["id"] for b in lettura["brani"]][:3]}
            grezzo = self._chiedi("simulata_modifica", messaggi, valida, max_token, cosa, dati)
            riveduto = self._rivedi(grezzo, lettura["brani"], compito="simulata_modifica", messaggi=messaggi, valida=valida,
                                    max_token=max_token, cosa=cosa, altro=prompt.scheda_in_parole(lettura.get("scheda")), dati=dati)
            nuove = {}
            for d in riveduto.get("domande") or []:
                try:
                    n = int(d.get("n"))
                except (TypeError, ValueError, AttributeError):
                    continue
                norm = simulata.normalizza({"domande": [d]}, lettura["brani"], esercizi.con_i_numeri((lettura.get("materia") or {}).get("nome")))
                if norm and (not scelte or n in scelte or n > ultima_n):
                    nuove[str(n)] = norm[0]
            togli = []
            for x in riveduto.get("togli") or []:
                try:
                    togli.append(int(x))
                except (TypeError, ValueError):
                    continue
            fatto = {"domande": nuove, "togli": [n for n in togli if n in numeri and (not scelte or n in scelte)],
                     "nota": riveduto.get("nota")}
            self.c.scrivi("domande.json", fatto)
        self._segna_nota(fatto.get("nota"))
        if not fatto["domande"] and not fatto["togli"]:
            raise ErroreLezione("Non sono riuscito a cambiare le domande: tocca Riprova o scrivi la richiesta in un altro modo.")
        self.avanza("chiusura", 1, 1, "Metto insieme la verifica")
        with db.aperta(self.ctx.settings.db_path) as conn, db.transazione(conn):
            self.controlla()
            attuale = self._oggetto(conn)
            if attuale["domande"] != r["domande"]:
                raise ErroreLezione(FRASE_CAMBIATA)
            metti_da_parte(conn, self.ctx.settings.dati_dir, "simulata", attuale, "prima", "modifica", self.richiesta)
            nuove_domande, cambiate, da_vecchio = [], [], {}
            for d in domande:
                if d["n"] in fatto["togli"]:
                    continue
                nuova = fatto["domande"].get(str(d["n"]))
                numero = len(nuove_domande) + 1
                if nuova:
                    cambiate.append(numero)
                    nuove_domande.append({**nuova, "n": numero})
                else:
                    da_vecchio[str(d["n"])] = str(numero)
                    nuove_domande.append({**d, "n": numero})
            for n in sorted(int(x) for x in fatto["domande"] if int(x) > max(numeri or [0])):
                numero = len(nuove_domande) + 1
                cambiate.append(numero)
                nuove_domande.append({**fatto["domande"][str(n)], "n": numero})
            if not nuove_domande:
                raise ErroreLezione("Con questa modifica la verifica resterebbe senza domande: scrivi la richiesta in un altro modo.")
            stato = attuale["stato"]
            if stato == "in_corso":
                vecchie = json.loads(attuale["risposte"] or "{}")
                risposte = {da_vecchio[k]: v for k, v in vecchie.items() if k in da_vecchio}
                risultati = {da_vecchio[k]: v for k, v in json.loads(attuale["risultati"] or "{}").items() if k in da_vecchio}
                file_dopo = {da_vecchio[k]: v for k, v in allegati.elenco(attuale).items() if k in da_vecchio}
                conn.execute("UPDATE simulate SET domande = ?, risposte = ?, risultati = ?, allegati = ? WHERE id = ?",
                             (json.dumps(nuove_domande, ensure_ascii=False), json.dumps(risposte, ensure_ascii=False),
                              json.dumps(risultati, ensure_ascii=False), json.dumps(file_dopo, ensure_ascii=False), r["id"]))
            else:  # pronta, oppure corretta: diventa una prova nuova (quella di prima resta da parte con il suo voto)
                conn.execute("UPDATE simulate SET domande = ?, risposte = '{}', risultati = '{}', allegati = '{}', esito = NULL,"
                             " stato = 'pronta', iniziata_il = NULL, consegnata_il = NULL WHERE id = ?",
                             (json.dumps(nuove_domande, ensure_ascii=False), r["id"]))
            # I file tolti dalla verifica restano nella sua cartella: "Torna a prima" li rimette (si cancellano con la verifica).
            self._chiudi(conn, cambiate, titolo_di("simulata", r))
            if nuovi_brani:
                sc.scrivi("lettura.json", lettura)

    # --- lezione

    def _lezione(self) -> None:
        dati_dir = self.ctx.settings.dati_dir
        with db.aperta(self.ctx.settings.db_path) as conn:
            r = dict(self._oggetto(conn))
            vecchie_domande = [dict(d) for d in conn.execute(
                "SELECT * FROM domande WHERE lezione_id = ? AND tolta = 0 ORDER BY n", (r["id"],))]
        L = cartella_lezione(dati_dir, r["id"])
        lettura, piano = _leggi(L / "lettura.json"), _leggi(L / "piano.json")
        capitoli_vecchi = _leggi(L / "capitoli.json")
        if not lettura or not piano or not capitoli_vecchi or not (L / "lezione.mp3").is_file():
            raise ErroreLezione(FRASE_VECCHIA)
        nuovi_brani = self._allegati(lettura["brani"])
        if nuovi_brani:
            lettura = {**lettura, "brani": lettura["brani"] + nuovi_brani}
        n_blocchi = len(piano["blocchi"])
        nomi_tutti = ["apertura"] + [f"blocco_{k:02d}" for k in range(1, n_blocchi + 1)] + ["finale"]
        scritti_vecchi = {nome: _leggi(L / "scrittura" / f"{nome}.json") for nome in nomi_tutti}
        if any(v is None for v in scritti_vecchi.values()):
            raise ErroreLezione(FRASE_VECCHIA)
        tempi = {c["n"]: c for c in json.loads(r["capitoli"] or "[]")}
        testi = {t["capitolo"]: " ".join(t.get("paragrafi") or []) for t in json.loads(r["testo"] or "[]")}
        parti = [{"n": c["n"], "titolo": c["titolo"], "testo": testi.get(c["n"], "")} for c in capitoli_vecchi]
        numeri = [p["n"] for p in parti]
        # Il primo capitolo (con l'apertura) e l'ultimo (la parte finale) non si tolgono: si possono riscrivere.
        mod = self._piano(parti, "una lezione da ascoltare", (numeri[0], numeri[-1]) if numeri else ())
        mappa = _capitoli_in_parti(capitoli_vecchi, piano)
        # Capitoli tolti = blocchi tolti dal piano; i blocchi che restano si rinumerano (e i loro file con loro).
        tolti = [n for n in mod["togli"] if len(mappa.get(n) or []) == 1 and mappa[n][0].startswith("blocco_")]
        via = {int(mappa[n][0].split("_")[1]) for n in tolti}
        tenuti = [k for k in range(1, n_blocchi + 1) if k not in via]
        rinomina = {"apertura": "apertura", "finale": "finale", **{f"blocco_{k:02d}": f"blocco_{i:02d}" for i, k in enumerate(tenuti, start=1)}}
        piano_nuovo = {**piano, "blocchi": [dict(piano["blocchi"][k - 1]) for k in tenuti]} if via else piano
        nomi_nuovi = ["apertura"] + [f"blocco_{i:02d}" for i in range(1, len(tenuti) + 1)] + ["finale"]
        base = {rinomina[nome]: v for nome, v in scritti_vecchi.items() if nome in rinomina}
        nomi, compiti = [], {}
        for n in sorted(mod["riscrivi"]):
            if n not in mappa:
                continue
            azione = mod["riscrivi"][n]
            unite = [m for m in azione["unisci"] if m in testi]
            da_unire = "\n\n".join(f"{next(c['titolo'] for c in capitoli_vecchi if c['n'] == m)}: {testi[m]}" for m in unite) or None
            for vecchio in mappa[n]:
                nome = rinomina[vecchio]
                if nome in nomi:
                    continue
                nomi.append(nome)
                compiti[nome] = (azione["compito"], None if nome == "apertura" else da_unire)
                if nome.startswith("blocco_") and unite and via:
                    # Il blocco che accoglie altri capitoli prende anche i loro punti e i loro documenti.
                    blocco = piano_nuovo["blocchi"][int(nome.split("_")[1]) - 1]
                    for m in unite:
                        if len(mappa.get(m) or []) == 1 and mappa[m][0].startswith("blocco_"):
                            altro = piano["blocchi"][int(mappa[m][0].split("_")[1]) - 1]
                            blocco["punti"] = list(dict.fromkeys([*blocco.get("punti", []), *altro.get("punti", [])]))
                            blocco["fonti"] = list(dict.fromkeys([*blocco.get("fonti", []), *altro.get("fonti", [])]))
        prep = _LezioneDaCambiare(self.ctx, r["id"], self)

        def scrivi(nome: str, adesso: dict, compito: str | None, da_unire: str | None = None, correzione: str | None = None) -> dict:
            s = prep._richiesta(nome, lettura, piano_nuovo)
            messaggi = s["messaggi"] + [
                {"role": "assistant", "content": json.dumps(adesso, ensure_ascii=False)},
                {"role": "user", "content": prompt_studio.richiesta_modifica(self.richiesta, "questa parte della lezione",
                                                                             allegati=self._dove_file(s["brani"]), compito=compito,
                                                                             da_unire=da_unire, correzione=correzione)}]
            cosa = f"Modifica · {s['cosa']}" + (" (correzione)" if correzione else "")
            grezzo = self._chiedi(s["compito"], messaggi, s["struttura"], s["max_token"], cosa, s["dati"], lezione_id=r["id"])
            riveduto = self._rivedi(grezzo, s["brani"], compito=s["compito"], messaggi=messaggi, valida=s["struttura"],
                                    max_token=s["max_token"], cosa=cosa, altro=s["altro"], dati=s["dati"], parlato=True,
                                    lezione_id=r["id"])
            self._segna_nota(riveduto.pop("nota", None))
            return riveduto

        nuovi: dict[str, dict] = {}
        for j, nome in enumerate(nomi):
            self.avanza("scrittura", j, len(nomi), f"Riscrivo la parte {j + 1} di {len(nomi)}")
            nuovi[nome] = self.c.leggi(f"scrittura/{nome}.json")
            if nuovi[nome] is None:
                nuovi[nome] = scrivi(nome, base[nome], *compiti[nome])
                self.c.scrivi(f"scrittura/{nome}.json", nuovi[nome])
        if not nomi and not via:
            raise ErroreLezione("Non ho trovato niente da cambiare: scrivi la richiesta in un altro modo.")
        # La rilettura va prima della voce: dopo, ogni correzione sarebbe da registrare di nuovo.
        titolo_di_capitolo = {c["n"]: c["titolo"] for c in capitoli_vecchi}
        file_di = {n: [rinomina[v] for v in mappa[n] if rinomina.get(v) in nuovi] for n in sorted(mod["riscrivi"]) if n in mappa}

        def correggi(problemi: dict[int, str], giro: int) -> None:
            da_fare = [(n, nome) for n in problemi for nome in file_di[n]]
            for j, (n, nome) in enumerate(da_fare):
                self.avanza("scrittura", j, len(da_fare), f"Correggo la parte {j + 1} di {len(da_fare)}")
                fatto = self.c.leggi(f"scrittura/{nome}-{giro}.json")
                if fatto is None:
                    fatto = scrivi(nome, nuovi[nome], problemi[n], correzione=self._prima_di(mod, parti, n))
                    self.c.scrivi(f"scrittura/{nome}-{giro}.json", fatto)
                nuovi[nome] = fatto

        riletti = {**mod, "riscrivi": {n: mod["riscrivi"][n] for n in file_di if file_di[n]}, "togli": tolti}
        self._ricontrolla(riletti, parti, lambda: {n: {"titolo": titolo_di_capitolo[n], "testo": "\n".join(testo_json(nuovi[x]) for x in file_di[n])}
                                                   for n in riletti["riscrivi"]}, correggi, "una lezione da ascoltare")
        scritti = {nome: nuovi.get(nome) or base[nome] for nome in nomi_nuovi}
        capitoli = componi(lettura, piano_nuovo, scritti)
        titoli = {c["n"]: c["titolo"] for c in capitoli_vecchi}
        self._voce_e_montaggio(r, L, capitoli, capitoli_vecchi, tempi, vecchie_domande, scritti,
                               nomi_nuovi if via else nomi, lettura if nuovi_brani else None,
                               piano_nuovo=piano_nuovo if via else None, blocchi_prima=n_blocchi,
                               mappa_capitoli=rinumera(tolti, numeri) if tolti else None,
                               frase=frase_fatti(titoli, tolti, mod["riscrivi"]))

    def _voce_e_montaggio(self, r: dict, L: Path, capitoli: list[dict], capitoli_vecchi: list[dict], tempi: dict,
                          vecchie_domande: list[dict], scritti: dict, nomi: list[str], lettura: dict | None = None,
                          piano_nuovo: dict | None = None, blocchi_prima: int = 0, mappa_capitoli: dict | None = None,
                          frase: str | None = None) -> None:
        def firma(c: dict) -> tuple:
            return tuple((s["voce"], s["emozione"], bool(s["lento"])) for s in c["segmenti"])

        liberi = {}
        for c in capitoli_vecchi:
            if c["n"] in tempi:
                liberi.setdefault(firma(c), []).append(c)
        riuso = {}
        for c in capitoli:
            uguali = liberi.get(firma(c))
            if uguali:  # a parità di contenuto, quello con lo stesso numero (l'ascolto resta al suo posto)
                stesso = next((x for x in uguali if x["n"] == c["n"]), uguali[0])
                uguali.remove(stesso)
                riuso[c["n"]] = stesso
        pezzi = copione(capitoli)
        da_registrare = [p for p in pezzi if p["capitolo"] not in riuso]
        lavoro = self.c.file("voce")
        lavoro.mkdir(parents=True, exist_ok=True)
        scelta = self.ctx.catalogo.risolvi(r["voce"])
        if scelta is None and da_registrare:
            raise ErroreLezione("La voce di questa lezione adesso non si può usare: riprova tra poco.")
        fatti = {int(f.stem.split("-")[1]): f for f in lavoro.glob("pezzo-*.*") if f.stat().st_size > 0 and f.suffix in (".mp3", ".wav")}
        prezzi, modello_voce = self.ctx.cassa.prezzi, self.ctx.settings.modello_voce
        for j, p in enumerate(da_registrare):
            self.avanza("voce", j, len(da_registrare), f"Registro la voce, {j + 1} di {len(da_registrare)}")
            if p["n"] in fatti:
                continue
            voce = scelta.fornitore
            caratteri = voce.caratteri(p["testo"], p["emozione"], p["lento"])
            stima, gratis = (prezzi.costo_voce(modello_voce, caratteri), 0) if voce.fornitore == "mistral" else \
                ((prezzi.costo_azure(caratteri), caratteri) if voce.fornitore == "azure" else (0.0, 0))

            def registra(ricevuta, audio, voce=voce):
                if voce.fornitore == "mistral":
                    ricevuta.registra(audio.caratteri, "caratteri", prezzi.costo_voce(modello_voce, audio.caratteri))
                elif voce.fornitore == "azure":
                    ricevuta.registra(audio.caratteri, "caratteri", prezzi.costo_azure(audio.caratteri))

            audio = self.ctx.cassa.chiama(
                cosa=f"Modifica · voce · pezzo {j + 1} di {len(da_registrare)}", fornitore=voce.fornitore, stima_eur=stima,
                caratteri_gratis=gratis, quantita_stimata=caratteri, unita="caratteri", lezione_id=r["id"],
                materia_id=r["materia_id"], prima=self.controlla, registra=registra, riferimento=self.riferimento,
                fare=lambda p=p, voce=voce: voce.sintetizza(p["testo"], emozione=p["emozione"], lento=p["lento"], voce=scelta.nome_voce))
            percorso = lavoro / f"pezzo-{p['n']:04d}.{audio.estensione}"
            provvisorio = percorso.with_suffix(".tmp")
            provvisorio.write_bytes(audio.contenuto)
            os.replace(provvisorio, percorso)
            fatti[p["n"]] = percorso
        self.controlla()
        self.avanza("montaggio", 0, 1, "Monto l'audio")
        montatore = self.ctx.montatore
        elenco, voci = [], []  # voci: (capitolo nuovo, None) per un capitolo riusato, oppure il pezzo
        for c in capitoli:
            if c["n"] in riuso:
                vecchio = riuso[c["n"]]
                t = tempi[vecchio["n"]]
                wav = lavoro / f"capitolo-{c['n']:02d}.wav"
                montatore.taglia(L / "lezione.mp3", _da(t), float(t["fine_s"]) + MARGINE_TAGLIO, wav)
                elenco.append((wav, 0.0 if not elenco else PAUSA_CAPITOLI))
                voci.append(("capitolo", c, vecchio))
            else:
                for p in pezzi:
                    if p["capitolo"] == c["n"]:
                        elenco.append((fatti[p["n"]], 0.0 if not elenco else p["pausa_prima"]))
                        voci.append(("pezzo", c, p))
        mp3 = lavoro / "lezione.mp3"
        risultato = montatore.monta(elenco, mp3, lavoro / "montaggio")
        cap_tempi: dict[int, list[float]] = {}
        seg_tempi: dict[tuple[int, int], list[float]] = {}
        domande = []
        per_capitolo_vecchio: dict[int, list[dict]] = {}
        for d in vecchie_domande:
            per_capitolo_vecchio.setdefault(d["capitolo"], []).append(d)
        for (genere, c, x), (inizio, fine) in zip(voci, risultato.tempi):
            ct = cap_tempi.setdefault(c["n"], [inizio, fine])
            ct[1] = fine
            if genere == "pezzo":
                st = seg_tempi.setdefault((c["n"], x["segmento"]), [inizio, fine])
                st[1] = fine
            else:
                spostamento = inizio - _da(tempi[x["n"]])
                for d in per_capitolo_vecchio.get(x["n"], []):
                    domande.append({"id": d["id"], "tipo": d["tipo"], "capitolo": c["n"], "testo": d["testo"], "risposta": d["risposta"],
                                    "inizio_s": round(d["inizio_s"] + spostamento, 1), "fine_domanda_s": round(d["fine_domanda_s"] + spostamento, 1),
                                    "inizio_risposta_s": round(d["inizio_risposta_s"] + spostamento, 1),
                                    "fine_s": round(d["fine_s"] + spostamento, 1), "_ordine": (c["n"], 0, d["n"])})
        for c in capitoli:
            if c["n"] in riuso:
                continue
            for s_i, s in enumerate(c["segmenti"]):
                if s["ruolo"] != "domanda":
                    continue
                q, a = seg_tempi[(c["n"], s_i)], seg_tempi[(c["n"], s_i + 1)]
                domande.append({"tipo": s["domanda"], "capitolo": c["n"], "testo": s["testo"].removeprefix("Domanda: "),
                                "risposta": c["segmenti"][s_i + 1]["testo"].removeprefix("Risposta: "),
                                "inizio_s": round(q[0], 1), "fine_domanda_s": round(q[1], 1),
                                "inizio_risposta_s": round(a[0], 1), "fine_s": round(a[1], 1), "_ordine": (c["n"], 1, s_i)})
        domande.sort(key=lambda d: d.pop("_ordine"))
        uscita_capitoli = [{"n": c["n"], "titolo": c["titolo"], "inizio_s": round(cap_tempi[c["n"]][0], 1),
                            "fine_s": round(cap_tempi[c["n"]][1], 1)} for c in capitoli]
        testo = [{"capitolo": c["n"], "paragrafi": [s["testo"] for s in c["segmenti"]]} for c in capitoli]
        cambiate = [c["n"] for c in capitoli if c["n"] not in riuso]
        h = hashlib.sha256()
        with open(mp3, "rb") as f:
            for pezzo in iter(lambda: f.read(1024 * 1024), b""):
                h.update(pezzo)
        self.avanza("chiusura", 1, 1, "Metto insieme la lezione")
        dati_dir = self.ctx.settings.dati_dir
        with db.aperta(self.ctx.settings.db_path) as conn, db.transazione(conn):
            self.controlla()
            attuale = self._oggetto(conn)
            if attuale["audio_sha256"] != r["audio_sha256"]:
                raise ErroreLezione(FRASE_CAMBIATA)
            metti_da_parte(conn, dati_dir, "lezione", attuale, "prima", "modifica", self.richiesta)
            posizione = _nuova_posizione(float(attuale["ascolto_posizione"] or 0), tempi, riuso, cap_tempi, capitoli)
            conn.execute("UPDATE lezioni SET capitoli = ?, testo = ?, durata_s = ?, audio_byte = ?, audio_sha256 = ?,"
                         " ascolto_posizione = ?, ascolto_finita = 0 WHERE id = ?",
                         (json.dumps(uscita_capitoli, ensure_ascii=False), json.dumps(testo, ensure_ascii=False),
                          int(round(risultato.durata)), mp3.stat().st_size, h.hexdigest(), posizione, r["id"]))
            imposta_domande(conn, r["id"], domande)
            if mappa_capitoli:
                rinumera_modifiche(conn, "lezione", r["id"], mappa_capitoli, self.id)
            self._chiudi(conn, cambiate, titolo_di("lezione", r), frase)
            # I file nuovi al loro posto (dentro la transazione: se non si spostano, il database non cambia).
            for nome in nomi:
                Cartella(L).scrivi(f"scrittura/{nome}.json", scritti[nome])
            if piano_nuovo is not None:  # capitoli tolti: piano nuovo e via i file dei blocchi in più
                Cartella(L).scrivi("piano.json", piano_nuovo)
                for k in range(len(piano_nuovo["blocchi"]) + 1, blocchi_prima + 1):
                    (L / "scrittura" / f"blocco_{k:02d}.json").unlink(missing_ok=True)
                for vecchio in (L / "scrittura").glob("*.grezzo.json"):  # bozze della prima stesura, numeri vecchi
                    vecchio.unlink(missing_ok=True)
            Cartella(L).scrivi("capitoli.json", capitoli)
            Cartella(L).scrivi("copione.json", copione(capitoli))
            if lettura is not None:  # i file aggiunti diventano documenti della lezione
                Cartella(L).scrivi("lettura.json", lettura)
            os.replace(mp3, L / "lezione.mp3")
        shutil.rmtree(lavoro, ignore_errors=True)


def _capitoli_in_parti(capitoli: list[dict], piano: dict) -> dict[int, list[str]]:
    """Da quale parte scritta viene ogni capitolo. L'ultimo capitolo è sempre la parte finale; gli altri seguono i
    blocchi del piano in ordine (un blocco rimasto vuoto non fa capitolo, e due blocchi possono avere lo stesso
    titolo). Il primo capitolo contiene anche l'apertura."""
    blocchi = piano["blocchi"]
    mappa: dict[int, list[str]] = {}
    k = 0
    for i, c in enumerate(capitoli):
        if i == len(capitoli) - 1:
            mappa[c["n"]] = ["finale"]
            continue
        j = next((x for x in range(k + 1, len(blocchi) + 1) if blocchi[x - 1]["titolo"] == c["titolo"]), None)
        k = j if j is not None else min(k + 1, len(blocchi))
        mappa[c["n"]] = (["apertura"] if i == 0 else []) + [f"blocco_{k:02d}"]
    return mappa


def _da(t: dict) -> float:
    """Da dove si taglia un capitolo riusato: un filo prima (i tempi sono arrotondati al decimo, prima c'è silenzio)."""
    return max(0.0, float(t["inizio_s"]) - MARGINE_TAGLIO)


def _leggi(percorso: Path):
    try:
        with open(percorso, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _nuova_posizione(posizione: float, tempi: dict, riuso: dict, cap_tempi: dict, capitoli: list[dict]) -> float:
    """Contratto 28.1: allo stesso punto se quel capitolo non è cambiato, altrimenti all'inizio del capitolo cambiato."""
    if posizione <= 0:
        return 0.0
    for nuovo_n, vecchio in riuso.items():
        t = tempi.get(vecchio["n"])
        if t and float(t["inizio_s"]) <= posizione <= float(t["fine_s"]):
            return round(cap_tempi[nuovo_n][0] + posizione - float(t["inizio_s"]), 1)
    for n, t in sorted(tempi.items()):
        if float(t["inizio_s"]) <= posizione <= float(t["fine_s"]) + 1.5:
            stesso = next((c for c in capitoli if c["n"] == n), None)
            if stesso is not None and n in cap_tempi:
                return round(cap_tempi[n][0], 1)
    return 0.0


# --------------------------------------------------------------------------- errori

def in_errore(db_path: str, modifica_id: int, frase: str) -> None:
    with db.aperta(db_path) as conn, db.transazione(conn):
        m = conn.execute("SELECT * FROM modifiche WHERE id = ? AND stato = 'in_preparazione'", (modifica_id,)).fetchone()
        if m is None:
            return
        conn.execute("UPDATE modifiche SET stato = 'errore', errore = ? WHERE id = ?", (frase, modifica_id))
        r = trova_oggetto(conn, m["tipo"], m["oggetto_id"])
        titolo = titolo_di(m["tipo"], r) if r is not None else ""
        db.aggiungi_novita(conn, "modifica_errore", f"La modifica del{_di(m['tipo'])} «{titolo[:60]}» si è fermata: tocca Riprova",
                           lezione_id=m["oggetto_id"] if m["tipo"] == "lezione" else None, materia_id=m["materia_id"])


def _di(tipo: str) -> str:
    return {"lezione": "la lezione", "schema": "lo schema", "riassunto": " riassunto", "simulata": "la verifica di prova",
            "mappa": "la mappa"}[tipo]


def cancella_file(dati_dir: str, modifica_id: int) -> None:
    shutil.rmtree(cartella(dati_dir, modifica_id), ignore_errors=True)


def togli_di(conn: sqlite3.Connection, dati_dir: str, tipo: str, oggetto_id: int) -> None:
    """Quando si cancella l'oggetto: via le sue modifiche, le versioni e i loro file."""
    for m in conn.execute("SELECT id FROM modifiche WHERE tipo = ? AND oggetto_id = ?", (tipo, oggetto_id)).fetchall():
        cancella_file(dati_dir, m["id"])
    conn.execute("DELETE FROM modifiche WHERE tipo = ? AND oggetto_id = ?", (tipo, oggetto_id))
    conn.execute("DELETE FROM versioni WHERE tipo = ? AND oggetto_id = ?", (tipo, oggetto_id))


# --------------------------------------------------------------------------- correzione a mano (contratto 28.4)

TESTO_MASSIMO = 20_000
TITOLO_MASSIMO = 120


class FormaSbagliata(ValueError):
    pass


def _testo(v, massimo: int = TESTO_MASSIMO) -> str:
    if v is None:
        return ""
    if not isinstance(v, str):
        raise FormaSbagliata("un testo non è un testo")
    testo = " ".join(v.split())
    if len(testo) > massimo:
        raise FormaSbagliata("un testo è troppo lungo")
    return testo


def _testi(v) -> list[str]:
    if v is None:
        return []
    if not isinstance(v, list):
        raise FormaSbagliata("una lista non è una lista")
    return [t for t in (_testo(x) for x in v) if t]


def pulisci_schema(attuale: dict, nuovo: dict) -> dict:
    """Il contenuto corretto a mano: dal nuovo si prendono solo i testi, il resto (tipi, ordine, foto, fonti) resta
    quello di adesso. Le voci vuote si tolgono; un blocco rimasto senza testo sparisce."""
    sezioni_nuove = nuovo.get("sezioni") if isinstance(nuovo, dict) else None
    sezioni = attuale.get("sezioni") or []
    if not isinstance(sezioni_nuove, list) or len(sezioni_nuove) != len(sezioni):
        raise FormaSbagliata("le parti non sono le stesse")
    uscita = json.loads(json.dumps(attuale))
    for s, n in zip(uscita["sezioni"], sezioni_nuove):
        if not isinstance(n, dict):
            raise FormaSbagliata("una parte non va bene")
        s["titolo"] = _testo(n.get("titolo"), TITOLO_MASSIMO) or s["titolo"]
        campi_nuovi = n.get("campi") or []
        if not isinstance(campi_nuovi, list) or len(campi_nuovi) != len(s.get("campi") or []):
            raise FormaSbagliata("i campi non sono gli stessi")
        campi = []
        for c, cn in zip(s.get("campi") or [], campi_nuovi):
            valore = _testo(cn.get("valore") if isinstance(cn, dict) else None)
            if valore:
                campi.append({**c, "valore": valore})
        s["campi"] = campi
        blocchi_nuovi = n.get("blocchi")
        if not isinstance(blocchi_nuovi, list) or len(blocchi_nuovi) != len(s.get("blocchi") or []):
            raise FormaSbagliata("i blocchi non sono gli stessi")
        blocchi = []
        for b, bn in zip(s["blocchi"], blocchi_nuovi):
            if not isinstance(bn, dict) or bn.get("tipo") != b.get("tipo"):
                raise FormaSbagliata("un blocco ha cambiato tipo")
            tipo = b["tipo"]
            b = dict(b)
            if tipo in FIGURE:
                b["didascalia"] = _testo(bn.get("didascalia"), 600 if tipo == "disegno" else 300)
                if tipo == "disegno":
                    b["titolo"] = _testo(bn.get("titolo"), TITOLO_MASSIMO) or b["titolo"]
                blocchi.append(b)
                continue
            if "titolo" in b:
                b["titolo"] = _testo(bn.get("titolo"), TITOLO_MASSIMO) or None
            if tipo in ("paragrafo", "prof", "definizione"):
                b["testo"] = _testo(bn.get("testo"))
                if tipo == "definizione":
                    b["termine"] = _testo(bn.get("termine"), 100) or b.get("termine")
                if not b["testo"]:
                    continue
            elif tipo in ("punti", "passaggi"):
                b["voci"] = _testi(bn.get("voci"))
                if not b["voci"]:
                    continue
            elif tipo == "tabella":
                b["intestazione"] = [_testo(c, 200) for c in (bn.get("intestazione") or [])] if isinstance(
                    bn.get("intestazione") or [], list) else []
                righe_nuove = bn.get("righe") or []
                if not isinstance(righe_nuove, list) or any(not isinstance(r, list) for r in righe_nuove):
                    raise FormaSbagliata("le righe della tabella non vanno bene")
                b["righe"] = [riga for riga in ([_testo(c) for c in r] for r in righe_nuove) if any(riga)]
                if not b["righe"]:
                    continue
            blocchi.append(b)
        s["blocchi"] = blocchi
    return uscita


def pulisci_riassunto(attuale: dict, nuovo: dict) -> list[dict]:
    parti_nuove = nuovo.get("parti") if isinstance(nuovo, dict) else None
    parti = (attuale or {}).get("parti") or []
    if not isinstance(parti_nuove, list) or len(parti_nuove) != len(parti):
        raise FormaSbagliata("le parti non sono le stesse")
    uscita = []
    for p, n in zip(parti, parti_nuove):
        if not isinstance(n, dict):
            raise FormaSbagliata("una parte non va bene")
        uscita.append({**p, "titolo": _testo(n.get("titolo"), TITOLO_MASSIMO) or None,
                       "paragrafi": _testi(n.get("paragrafi")), "punti": _testi(n.get("punti"))})
    return uscita


def chiudi_ferme(conn: sqlite3.Connection, dati_dir: str, tipo: str, oggetto_id: int) -> None:
    """Le modifiche ferme per un errore non si possono più riprovare quando l'oggetto cambia per altre vie (le parti già
    riscritte erano fatte sulla versione di prima)."""
    for m in conn.execute("SELECT id FROM modifiche WHERE tipo = ? AND oggetto_id = ? AND stato = 'errore'",
                          (tipo, oggetto_id)).fetchall():
        conn.execute("UPDATE modifiche SET stato = 'annullata' WHERE id = ?", (m["id"],))
        cancella_file(dati_dir, m["id"])
