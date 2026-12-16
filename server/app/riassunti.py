"""I riassunti scritti (contratto 26): si fanno da uno schema pronto, per punti, discorsivi o una
via di mezzo. La fonte è solo lo schema, che è già stato controllato sui documenti; il riassunto
ripassa dallo stesso controllo, confrontato con lo schema.

I paragrafi sono un racconto (1.9.0, contratto 26.1; Andrea, 16/12/2026: «devono essere dei racconti, ed ogni frase deve
essere collegata con un filo logico alla precedente»): poche parti per volta, il filo deciso prima di scrivere, e una
rilettura che trova le frasi staccate da quella prima e le fa ricucire."""

import json
import logging
import re
import sqlite3

from . import ai, clock, controllo, db, prompt_studio, schema_ripasso, stile
from .lezione import Annullata, ErroreLezione
from .rete import ErroreFornitore

log = logging.getLogger("uvicorn.error")

FORME = ("punti", "discorsivo", "misto")
NOME_FORMA = {"punti": "Per punti", "discorsivo": "Discorsivo", "misto": "Via di mezzo"}
PROPORZIONE = {"punti": 0.4, "misto": 0.5, "discorsivo": 0.6}
PAROLE_MINIME = 120
# 16/12/2026: con 1.500 parole per uno schema di 16 parti restavano meno di 100 parole a parte, e per starci il modello
# metteva i fatti in fila. Un racconto ha bisogno di spazio per i passaggi.
PAROLE_MASSIME = {"punti": 1500, "misto": 3200, "discorsivo": 3200}
PAROLE_PARTE = (80, 420)
CARATTERI_SCHEMA = 90_000
SEZIONI_GRUPPO = 4
GIRI_FILO = 2
CARATTERI_GRUPPO = 12_000


def testo_schema(contenuto: dict) -> str:
    return schema_ripasso.testo_leggibile(contenuto.get("sezioni") or [])[:CARATTERI_SCHEMA]


def da_raccontare(contenuto: dict, forma: str) -> dict:
    """Lo schema da cui si scrive. Il quadro d'insieme in fondo (solo una tabella con le date di tutto) in un racconto
    ripeterebbe da capo la storia come elenco: resta nello schema e nel riassunto per punti."""
    sezioni = contenuto.get("sezioni") or []
    if forma != "punti" and len(sezioni) > 1 and [b.get("tipo") for b in sezioni[-1].get("blocchi") or []] == ["tabella"]:
        return {**contenuto, "sezioni": sezioni[:-1]}
    return contenuto


def parole_volute(testo: str, forma: str) -> int:
    return max(PAROLE_MINIME, min(PAROLE_MASSIME[forma], round(len(testo.split()) * PROPORZIONE[forma])))


def _lista(v) -> list:
    return v if isinstance(v, list) else ([v] if isinstance(v, str) else [])


def _pulito(v) -> str:
    return stile.formule_in_testo(" ".join(str(v or "").split()))


def valida(o: dict) -> list[str]:
    parti = o.get("parti")
    if not isinstance(parti, list) or not parti or any(not isinstance(p, dict) for p in parti):
        return ['servono le "parti"']
    if not any(_lista(p.get("paragrafi")) or _lista(p.get("punti")) for p in parti):
        return ['le "parti" sono vuote']
    return []


def sezioni_usate(contenuto: dict) -> int:
    """Quante sezioni dello schema arrivano al modello (il testo si ferma a CARATTERI_SCHEMA)."""
    n, totale = 0, 0
    for s in contenuto.get("sezioni") or []:
        lunghezza = len(schema_ripasso.testo_di([s]))
        if not lunghezza:
            continue
        if totale >= CARATTERI_SCHEMA:
            break
        n, totale = n + 1, totale + lunghezza + 2
    return n


def parole_parte(sezione: dict, forma: str) -> int:
    """Quanto è lunga la parte di una sezione, alla decina: è un'indicazione."""
    n = len(schema_ripasso.testo_di([sezione]).split()) * PROPORZIONE[forma]
    return int(round(max(PAROLE_PARTE[0], min(PAROLE_PARTE[1], n)), -1))


def dividi_in_gruppi(contenuto: dict) -> list[list[dict]]:
    """Le sezioni da scrivere insieme (16/12/2026): tutto in una volta, uno schema di 16 parti diventava un elenco di fatti.
    Uno schema corto resta in un gruppo solo."""
    usate = [s for s in contenuto.get("sezioni") or [] if schema_ripasso.testo_di([s]).strip()][:sezioni_usate(contenuto)]
    gruppi: list[list[dict]] = []
    lunghezza = 0
    for s in usate:
        quanto = len(schema_ripasso.testo_di([s]))
        if not gruppi or len(gruppi[-1]) >= SEZIONI_GRUPPO or lunghezza + quanto > CARATTERI_GRUPPO:
            gruppi.append([])
            lunghezza = 0
        gruppi[-1].append(s)
        lunghezza += quanto
    return gruppi


def testo_parte(parte: dict) -> str:
    return "\n".join([parte.get("titolo") or "", *parte["paragrafi"], *(f"- {x}" for x in parte["punti"])]).strip()


def parti_che_mancano(o: dict, sezioni: int) -> str | None:
    """1.3.5: una parte per sezione. Dalla 1.9.0 si scrivono poche sezioni per volta: anche una sola in meno si richiede."""
    if len(o.get("parti") or []) < sezioni:
        return (f"hai scritto {len(o['parti'])} parti ma lo schema ha {sezioni} sezioni: serve una parte per ogni "
                f"sezione, nello stesso ordine, senza saltarne")
    return None


def normalizza(o: dict, forma: str) -> list[dict]:
    """Ogni parte nella forma chiesta, anche se il modello ha mischiato paragrafi e punti."""
    uscita = []
    for p in o.get("parti") or []:
        if not isinstance(p, dict):
            continue
        paragrafi = [x for x in (_pulito(v) for v in _lista(p.get("paragrafi"))) if x]
        punti = [x for x in (_pulito(v) for v in _lista(p.get("punti"))) if x]
        if forma == "punti":
            paragrafi, punti = [], punti or paragrafi
        elif forma == "discorsivo":
            paragrafi, punti = paragrafi or ([" ".join(punti)] if punti else []), []
        if not paragrafi and not punti:
            continue
        titolo = stile.ripulisci(_pulito(p.get("titolo"))[:100]) if p.get("titolo") else None
        uscita.append({"titolo": titolo or None, "paragrafi": paragrafi, "punti": punti})
    return uscita


def conta_parole(parti: list[dict]) -> int:
    return sum(len(re.findall(r"\S+", t)) for p in parti for t in [*p["paragrafi"], *p["punti"]])


class PreparazioneRiassunto:
    def __init__(self, ctx, riassunto_id: int):
        self.ctx = ctx
        self.id = riassunto_id
        with db.aperta(ctx.settings.db_path) as conn:
            r = conn.execute(
                "SELECT r.*, s.titolo AS schema_titolo, s.argomento, s.contenuto AS schema_contenuto, s.cambiato_il AS schema_cambiato_il,"
                " m.nome AS materia_nome, m.prof AS materia_prof"
                " FROM riassunti r JOIN schemi s ON s.id = r.schema_id JOIN materie m ON m.id = r.materia_id WHERE r.id = ?",
                (riassunto_id,)).fetchone()
        if r is None:
            raise Annullata()
        self.riga = dict(r)

    def controlla(self) -> None:
        with db.aperta(self.ctx.settings.db_path) as conn:
            r = conn.execute("SELECT stato FROM riassunti WHERE id = ?", (self.id,)).fetchone()
        if r is None or r["stato"] != "in_preparazione":
            raise Annullata()

    def esegui(self) -> None:
        self.controlla()
        forma = self.riga["forma"]
        contenuto = da_raccontare(json.loads(self.riga["schema_contenuto"] or "{}"), forma)
        testo = testo_schema(contenuto)
        if not testo.strip():
            raise ErroreLezione("Questo schema è vuoto: non c'è niente da riassumere.")
        titolo_schema = self.riga["schema_titolo"] or self.riga["argomento"]
        gruppi = dividi_in_gruppi(contenuto)
        titolo, parti = None, []
        for gruppo in gruppi:
            suo, nuove = self._scrivi(gruppo, forma, titolo_schema, [s["titolo"] for g in gruppi for s in g] if len(gruppi) > 1 else None,
                                      testo_parte(parti[-1]) if parti else None)
            titolo = titolo or suo
            parti += nuove
        if len(gruppi) > 1:
            titolo = titolo_schema  # quello scritto dal modello parla solo delle prime parti
        if not parti:
            raise ErroreLezione("Non sono riuscito a scrivere il riassunto: tocca Riprova.")
        nota = "Riassunto di prova: testo preso pari pari dallo schema. Serve la chiave Mistral per quello vero." if not self.ctx.testo.a_pagamento else None
        titolo = stile.ripulisci(_pulito(titolo)[:120]) or f"Riassunto: {titolo_schema}"
        with db.aperta(self.ctx.settings.db_path) as conn, db.transazione(conn):
            # schema_del: da quale versione dello schema è scritto (contratto 28.3, "schema_cambiato").
            cur = conn.execute("UPDATE riassunti SET stato = 'pronto', frase = NULL, errore = NULL, nota = ?, titolo = ?, parole = ?, contenuto = ?, pronto_il = ?,"
                               " schema_del = ? WHERE id = ? AND stato = 'in_preparazione'",
                               (nota, titolo, conta_parole(parti), json.dumps({"parti": parti}, ensure_ascii=False), clock.adesso(),
                                self.riga["schema_cambiato_il"], self.id))
            if cur.rowcount == 0:
                raise Annullata()
            db.aggiungi_novita(conn, "riassunto_pronto", f"Il riassunto di {self.riga['materia_nome']} è pronto", materia_id=self.riga["materia_id"])

    def _scrivi(self, gruppo: list[dict], forma: str, titolo_schema: str, indice: list[str] | None,
                prima: str | None) -> tuple[str | None, list[dict]]:
        """Alcune parti del riassunto, scritte e controllate: una per ogni sezione del gruppo."""
        testo = testo_schema({"sezioni": gruppo})
        materia = {"nome": self.riga["materia_nome"], "prof": self.riga["materia_prof"]}
        sezioni = len(gruppo)
        parole = parole_volute(testo, forma)
        misure_parti = [(s["titolo"], parole_parte(s, forma)) for s in gruppo] if sezioni > 1 else None
        messaggi = prompt_studio.messaggi_riassunto(materia, titolo_schema, testo, forma, parole, sezioni, filo=forma != "punti",
                                                    misure_parti=misure_parti, indice=indice, prima=prima)
        modello = self.ctx.settings.modello_scrittura
        # Largo: una risposta tagliata a metà non si può usare (la 1.3.0 si fermava qui con gli schemi lunghi), e il
        # modello scrive spesso più parole di quelle chieste. Lo spazio in più non costa: si pagano i token scritti.
        max_token = min(14_000, int(parole * 6) + 2500)
        cosa = f"Riassunto · {NOME_FORMA[forma].lower()}"
        riferimento = f"riassunto:{self.id}"
        dati = {"forma": forma, "sezioni": [{"titolo": s["titolo"], "testo": schema_ripasso.testo_di([s])} for s in gruppo]}
        grezzo = ai.chiedi_json(cassa=self.ctx.cassa, fornitore=self.ctx.testo, compito="riassunto", messaggi=messaggi, modello=modello, valida=valida,
                                max_token=max_token, cosa=cosa, dati=dati, materia_id=self.riga["materia_id"], prima_di_ogni_chiamata=self.controlla,
                                riferimento=riferimento)
        mancano = parti_che_mancano(grezzo, sezioni)
        if mancano:
            # Una richiesta in più, ma il riassunto che c'è non si butta: se la seconda non è meglio, resta il primo.
            try:
                nuovo = ai.chiedi_json(cassa=self.ctx.cassa, fornitore=self.ctx.testo, compito="riassunto", modello=modello, valida=valida,
                                       messaggi=messaggi + [{"role": "assistant", "content": json.dumps(grezzo, ensure_ascii=False)},
                                                            {"role": "user", "content": prompt_studio.correzione_riassunto(mancano)}],
                                       max_token=max_token, cosa=f"{cosa} (parti mancanti)", dati=dati, materia_id=self.riga["materia_id"],
                                       prima_di_ogni_chiamata=self.controlla, riferimento=riferimento)
            except ai.RispostaNonUsabile:
                nuovo = None
            if nuovo and len(nuovo["parti"]) > len(grezzo["parti"]):
                grezzo = nuovo
        fonti = testo + (f"\n\n{prima}" if prima else "")
        comuni = {"cosa": cosa, "materia_id": self.riga["materia_id"], "prima": self.controlla, "riferimento": riferimento}
        riveduto = controllo.rivedi(self.ctx, grezzo, [], compito="riassunto", messaggi=messaggi, modello=modello, valida=valida, max_token=max_token,
                                    altro=fonti, dati=dati, parlato=False, ricorda=prompt_studio.RICORDA_FILO if forma != "punti" else "", **comuni)
        parti = normalizza(riveduto, forma)
        if forma != "punti" and self.ctx.testo.a_pagamento:
            parti = self._ricuci(parti, forma, fonti, messaggi, max_token, comuni)
        return riveduto.get("titolo"), parti

    def _ricuci(self, parti: list[dict], forma: str, fonti: str, messaggi: list[dict], max_token: int, comuni: dict) -> list[dict]:
        """Il racconto riletto (16/12/2026): le frasi che non nascono da quella prima si fanno riscrivere, anche quelle rimaste
        sole perché il controllo dei fatti ne ha tolta una. Una parte ricucita con un fatto che nello schema non c'è non si
        usa: resta quella di prima, già controllata. Se la rilettura non riesce, il riassunto che c'è va bene lo stesso."""
        comuni = {k: v for k, v in comuni.items() if k != "prima"} | {"prima_di_ogni_chiamata": comuni["prima"]}
        for _ in range(GIRI_FILO):
            try:
                staccate = self._staccate(parti, comuni)
                if not staccate:
                    break
                adesso = {"parti": [{"n": i, **p} for i, p in enumerate(parti, start=1)]}
                nuove = ai.chiedi_json(
                    cassa=self.ctx.cassa, fornitore=self.ctx.testo, compito="riassunto", modello=self.ctx.settings.modello_scrittura, valida=valida,
                    messaggi=messaggi + [{"role": "assistant", "content": json.dumps(adesso, ensure_ascii=False)},
                                         {"role": "user", "content": prompt_studio.richiesta_filo(staccate, forma)}],
                    max_token=max_token, dati={}, **comuni | {"cosa": f"{comuni['cosa']} (filo)"})
                riscritte: dict[int, dict] = {}
                for p in nuove["parti"]:
                    norm = normalizza({"parti": [controllo.rifinisci(p, False)]}, forma)
                    if str(p.get("n")).isdigit() and int(p["n"]) in staccate and norm and norm[0]["paragrafi"]:
                        riscritte[int(p["n"])] = norm[0]
                fuori = controllo.frasi_fuori(self.ctx, {"parti": list(riscritte.values())}, fonti, lezione_id=None, cosa=comuni["cosa"],
                                              materia_id=comuni["materia_id"], prima=self.controlla, riferimento=comuni["riferimento"])
            except (ai.RispostaNonUsabile, ErroreFornitore):
                log.warning("riassunto %s: rilettura del racconto non riuscita, tengo quello che c'è", self.id)
                break
            sbagliate = {id(f[0]) for f in fuori}
            buone = {n: p for n, p in riscritte.items() if id(p["paragrafi"]) not in sbagliate and id(p["punti"]) not in sbagliate}
            parti = [{**buone[i], "titolo": buone[i]["titolo"] or p["titolo"]} if i in buone else p for i, p in enumerate(parti, start=1)]
            log.info("riassunto %s: filo, %s parti da ricucire, %s ricucite", self.id, len(staccate), len(buone))
        return parti

    def _staccate(self, parti: list[dict], comuni: dict) -> dict[int, list[tuple[str, str]]]:
        """Parte → [(frase, perché)] delle frasi che non nascono da quella prima."""
        frasi = {f"{i}.{j}": f for i, p in enumerate(parti, start=1)
                 for j, f in enumerate((f for t in p["paragrafi"] for f in stile.dividi_frasi(t)), start=1)}
        righe = "\n\n".join(f"Parte {i}. {p['titolo'] or ''}\n" + "\n".join(f"{k} {f}" for k, f in frasi.items() if k.split(".")[0] == str(i))
                           for i, p in enumerate(parti, start=1) if p["paragrafi"])
        risposta = ai.chiedi_json(cassa=self.ctx.cassa, fornitore=self.ctx.testo, compito="filo", messaggi=prompt_studio.messaggi_filo(righe),
                                  modello=self.ctx.settings.modello_piano, max_token=min(8000, 40 * len(frasi) + 800), dati={},
                                  valida=lambda o: [] if isinstance(o.get("frasi"), list) and o["frasi"] else ['serve "frasi", una voce per ogni frase'],
                                  **comuni | {"cosa": f"Rilettura · {comuni['cosa']}"})
        uscita: dict[int, list[tuple[str, str]]] = {}
        for v in risposta["frasi"]:
            chiave = str(v.get("n")) if isinstance(v, dict) else ""
            if chiave in frasi and v.get("tiene") is False:
                uscita.setdefault(int(chiave.split(".")[0]), []).append((frasi[chiave], str(v.get("riprende") or "")))
        return uscita


def in_errore(db_path: str, riassunto_id: int, frase: str) -> None:
    with db.aperta(db_path) as conn, db.transazione(conn):
        r = conn.execute("SELECT r.materia_id, m.nome FROM riassunti r JOIN materie m ON m.id = r.materia_id WHERE r.id = ? AND r.stato = 'in_preparazione'",
                         (riassunto_id,)).fetchone()
        if r is None:
            return
        conn.execute("UPDATE riassunti SET stato = 'errore', errore = ?, frase = NULL WHERE id = ?", (frase, riassunto_id))
        db.aggiungi_novita(conn, "riassunto_errore", f"Il riassunto di {r['nome']} si è fermato: tocca Riprova", materia_id=r["materia_id"])


def per_api(r: sqlite3.Row) -> dict:
    return {
        "id": r["id"], "schema_id": r["schema_id"], "materia_id": r["materia_id"], "forma": r["forma"], "titolo": r["titolo"], "stato": r["stato"],
        "frase": r["frase"] or ("Scrivo il riassunto" if r["stato"] in ("in_coda", "in_preparazione") else None), "errore": r["errore"], "nota": r["nota"],
        "stima_eur": r["stima_eur"], "creato_il": clock.per_utente(r["creato_il"]), "pronto_il": clock.per_utente(r["pronto_il"]) if r["pronto_il"] else None,
        "parole": r["parole"], "contenuto": json.loads(r["contenuto"]) if r["contenuto"] else None,
    }
