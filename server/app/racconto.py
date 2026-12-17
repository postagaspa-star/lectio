"""Le risposte di "Com'è andata" già salvate, da riaprire e correggere (contratto 7, server 1.10.0).

Richiesta di Andrea del 17/12/2026: "si possano modificare le risposte date al form che si compila dopo aver fatto una
verifica/interrogazione"; "quando aggiungi tu qualche domanda devi poter selezionare se era a crocette, vero o falso,
risposta multipla o aperta".

Nel frattempo la lezione, lo schema o la verifica di prova possono essere cambiati o spariti: quello che era spuntato
resta da vedere e da togliere, con il testo di allora."""

import json
import sqlite3

from . import prompt, proposte

FONTI = {"domanda": "lezione", "simulata": "simulata", "schema": "schema"}


def letto(evento: sqlite3.Row) -> dict | None:
    try:
        dati = json.loads(evento["esito"]) if evento["esito"] else None
    except ValueError:
        return None
    return dati if isinstance(dati, dict) else None


def altre(esito: dict) -> list[dict]:
    """Le domande aggiunte a mano, con il tipo se l'ha detto. Prima della 1.10.0 erano solo righe di testo."""
    voci = esito.get("altre")
    if not isinstance(voci, list):
        voci = [{"testo": r} for r in str(esito.get("altre_domande") or "").split("\n")]
    return [{"testo": str(v["testo"]).strip(), "tipo": v.get("tipo") if v.get("tipo") in prompt.TIPI_ALTRE else None}
            for v in voci if isinstance(v, dict) and str(v.get("testo") or "").strip()]


def uguali(prima: dict, dopo: dict) -> bool:
    """Le stesse risposte, anche se spuntate in un altro ordine."""
    return (altre(prima) == altre(dopo) and (prima.get("voto") or None) == dopo["voto"]
            and all(set(prima.get(k) or []) == set(dopo[k]) for k in ("domande_uscite", "voci_uscite", "materiali")))


def _domande(conn: sqlite3.Connection, esito: dict) -> dict[str, str]:
    """Le domande della lezione che erano uscite. Se la lezione non c'è più vale il testo salvato col racconto."""
    salvati, uscita = esito.get("testi") if isinstance(esito.get("testi"), dict) else {}, {}
    for d in esito.get("domande_uscite") or []:
        chiave = f"domanda:{d}"
        r = None if chiave in salvati else conn.execute("SELECT testo FROM domande WHERE id = ?", (d,)).fetchone()
        if chiave in salvati or r is not None:
            uscita[chiave] = str(salvati[chiave] if r is None else r["testo"])
    return uscita


def domande_uscite(conn: sqlite3.Connection, esito: dict) -> list[str]:
    return list(_domande(conn, esito).values())


def _testi(conn: sqlite3.Connection, esito: dict) -> dict[str, str]:
    """Chiave → testo di quello che era spuntato, tipi di domanda esclusi."""
    if isinstance(esito.get("testi"), dict):
        return {str(k): str(v) for k, v in esito["testi"].items()}
    # Prima della 1.10.0 i testi stavano in `testi_uscite`: prima le cose preparate, poi le proposte.
    chiavi = [str(c) for c in esito.get("voci_uscite") or [] if not str(c).startswith("tipo:")]
    ordinate = [c for c in chiavi if not c.startswith("proposta:")] + [c for c in chiavi if c.startswith("proposta:")]
    uscita = _domande(conn, esito)
    for c, t in zip(ordinate, esito.get("testi_uscite") or []):
        uscita[c] = str(t).removeprefix("argomento: ")
    return uscita


def apri(conn: sqlite3.Connection, evento: sqlite3.Row, gruppi: list[dict]) -> tuple[list[dict], dict | None]:
    """I gruppi da spuntare con dentro anche quello che era già spuntato e oggi non c'è più, e le risposte salvate
    (None se la verifica non è ancora raccontata)."""
    esito = letto(evento)
    if esito is None:
        return gruppi, None
    gruppi = [{**g, "voci": list(g["voci"])} for g in gruppi]
    scelte, viste = [], set()
    for chiave, testo in _testi(conn, esito).items():
        fonte = FONTI.get(chiave.split(":")[0])
        if fonte is not None:
            g = next((x for x in gruppi if x["fonte"] == fonte), None)
            if g is None:
                g = {"fonte": fonte, "id": None, "voci": []}
                gruppi.append(g)
            if all(v["chiave"] != chiave for v in g["voci"]):
                # Lo schema rifatto ha chiavi nuove: la parte con lo stesso titolo è la stessa.
                uguale = next((v for v in g["voci"] if v["testo"].casefold() == testo.casefold()), None)
                if uguale is None:
                    g["voci"].append({"chiave": chiave, "testo": testo})
                else:
                    chiave, testo = uguale["chiave"], uguale["testo"]
        if chiave not in viste:
            viste.add(chiave)
            scelte.append({"chiave": chiave, "testo": testo})
    for c in esito.get("voci_uscite") or []:
        nome = proposte.nome_tipo(str(c))
        if nome:
            scelte.append({"chiave": c, "testo": nome.capitalize()})
    ids = [x for x in esito.get("materiali") or [] if isinstance(x, int)]
    materiali = [{"id": r["id"], "titolo": r["titolo"], "origine": r["origine"]} for r in conn.execute(
        f"SELECT id, titolo, origine FROM materiali WHERE materia_id = ? AND id IN ({','.join('?' * len(ids))}) ORDER BY id",
        (evento["materia_id"], *ids))] if ids else []
    return gruppi, {"scelte": scelte, "altre": altre(esito), "voto": esito.get("voto"), "materiali": materiali}
