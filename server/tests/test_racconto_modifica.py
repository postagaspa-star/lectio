"""Riaprire e correggere "Com'è andata", e il tipo delle domande aggiunte a mano (contratto 7, server 1.10.0). Richiesta di
Andrea del 17/12/2026. Dati solo finti."""

import json

from aiuti import VERIFICA_GEMINI, aggiungi_testo, crea_materia, lezione_pronta, sfondo_tutto
from app import db, prompt, racconto, scheda
from test_eventi_oggi import evento
from test_racconto import esito_di, opzioni, racconta


def previste(client, auth, evento_id: int) -> dict:
    r = client.get(f"/api/eventi/{evento_id}/previste", headers=auth)
    assert r.status_code == 200, r.text
    return r.json()


def salvato(servizi, evento_id: int) -> dict:
    with db.aperta(servizi.settings.db_path) as conn:
        return json.loads(conn.execute("SELECT esito FROM eventi WHERE id = ?", (evento_id,)).fetchone()["esito"])


def metti_esito(servizi, evento_id: int, esito: dict) -> None:
    with db.aperta(servizi.settings.db_path) as conn:
        conn.execute("UPDATE eventi SET esito = ? WHERE id = ?", (json.dumps(esito), evento_id))


def test_si_riapre_con_tutto_quello_che_era_stato_risposto(client, auth, servizi):
    m = crea_materia(client, auth, "Fisica", "Bianchi", colore="blu")
    e = evento(client, auth, m["id"], "2026-10-26", argomento="La velocità")
    assert previste(client, auth, e["id"])["racconto"] is None
    f = aggiungi_testo(client, auth, m["id"], VERIFICA_GEMINI, "verifica")
    v = opzioni(client, auth, e["id"])["voci"][0]
    altre = [{"testo": "Che cos'è la velocità media?", "tipo": "aperta"}, {"testo": "Il metro è una unità di tempo", "tipo": "vero_falso"},
             {"testo": "Quali di queste sono grandezze vettoriali?", "tipo": "risposta_multipla"}, {"testo": "Quanto vale g?", "tipo": None}]
    r = racconta(client, auth, e["id"], voci_uscite=[v["chiave"], "tipo:scelta_multipla"], altre=altre, voto="8", materiali=[f["id"]])
    assert r.status_code == 200 and r.json()["totale_vere"] == 5
    d = previste(client, auth, e["id"])["racconto"]
    assert d["scelte"] == [v, {"chiave": "tipo:scelta_multipla", "testo": "Crocette"}]
    assert d["altre"] == altre and d["voto"] == "8" and [x["id"] for x in d["materiali"]] == [f["id"]]
    assert esito_di(client, auth, e["id"])["altre_domande"].split("\n")[1] == "Il metro è una unità di tempo"  # per le app di prima
    # Si corregge: via una domanda, un'altra cambia tipo, voto tolto.
    assert racconta(client, auth, e["id"], voci_uscite=[], altre=[{**altre[0], "tipo": "scelta_multipla"}], materiali=[f["id"]]).status_code == 200
    d = previste(client, auth, e["id"])["racconto"]
    assert d["scelte"] == [] and d["altre"] == [{**altre[0], "tipo": "scelta_multipla"}] and d["voto"] is None


def test_salvare_senza_cambiare_niente_non_rifa_la_scheda(client, auth, servizi):
    m = crea_materia(client, auth)
    e = evento(client, auth, m["id"], "2026-10-26", argomento="Augusto")
    corpo = {"altre": [{"testo": "Chi era Seiano?", "tipo": "aperta"}], "voto": "7"}
    assert racconta(client, auth, e["id"], **corpo).status_code == 200
    sfondo_tutto(servizi)

    def da_fare():
        with db.aperta(servizi.settings.db_path) as conn:
            return conn.execute("SELECT da_aggiornare FROM schede WHERE materia_id = ?", (m["id"],)).fetchone()[0]
    assert da_fare() == 0
    assert racconta(client, auth, e["id"], **corpo).status_code == 200 and da_fare() == 0
    assert racconta(client, auth, e["id"], **{**corpo, "voto": "7+"}).status_code == 200 and da_fare() == 1


def test_un_racconto_di_prima_si_riapre(client, auth, servizi):
    """Come li salvava il server fino alla 1.9: righe di testo, testi a parte, niente `preparata`."""
    m = crea_materia(client, auth)
    aggiungi_testo(client, auth, m["id"])
    e = evento(client, auth, m["id"], "2026-10-26", argomento="Augusto")
    l = lezione_pronta(client, auth, servizi, m["id"], evento_id=e["id"])
    d = l["domande"][0]
    metti_esito(servizi, e["id"], {"domande_uscite": [d["id"]], "voci_uscite": ["proposta:2", "schema:99:3"], "testi_uscite": ["argomento: Le province", "argomento: Il senato"],
                                   "altre_domande": "Chi era Seiano?\n\nE il pretorio?", "voto": None, "previste_uscite": 2, "totale_vere": 5, "percentuale": 40})
    r = previste(client, auth, e["id"])
    assert r["racconto"]["scelte"] == [{"chiave": f"domanda:{d['id']}", "testo": d["testo"]}, {"chiave": "schema:99:3", "testo": "Le province"},
                                       {"chiave": "proposta:2", "testo": "Il senato"}]
    assert r["racconto"]["altre"] == [{"testo": "Chi era Seiano?", "tipo": None}, {"testo": "E il pretorio?", "tipo": None}]
    # Lo schema non c'è più: quella parte resta da vedere e da togliere, e si può salvare di nuovo.
    assert r["gruppi"][-1] == {"fonte": "schema", "id": None, "voci": [{"chiave": "schema:99:3", "testo": "Le province"}]}
    chiavi = [x["chiave"] for x in r["racconto"]["scelte"]]
    assert racconta(client, auth, e["id"], voci_uscite=chiavi, altre=r["racconto"]["altre"]).status_code == 200
    assert previste(client, auth, e["id"])["racconto"]["scelte"] == r["racconto"]["scelte"]
    assert racconta(client, auth, e["id"], voci_uscite=["schema:98:1"]).status_code == 422


def test_con_uno_schema_rifatto_la_parte_uguale_e_la_stessa(client, auth, servizi):
    m = crea_materia(client, auth)
    e = evento(client, auth, m["id"], "2026-10-26", argomento="Augusto")
    metti_esito(servizi, e["id"], {"domande_uscite": [], "voci_uscite": ["schema:3:1"], "testi": {"schema:3:1": "Il principato"}, "altre": []})
    with db.aperta(servizi.settings.db_path) as conn:
        riga = conn.execute("SELECT * FROM eventi WHERE id = ?", (e["id"],)).fetchone()
        gruppi = [{"fonte": "schema", "id": 8, "voci": [{"chiave": "schema:8:2", "testo": "il Principato"}, {"chiave": "schema:8:3", "testo": "Tiberio"}]}]
        uscita, d = racconto.apri(conn, riga, gruppi)
    assert uscita == gruppi and d["scelte"] == [{"chiave": "schema:8:2", "testo": "il Principato"}]


def test_il_tipo_detto_da_andrea_vale_piu_di_quello_dell_ai(client, auth, servizi):
    m = crea_materia(client, auth)
    e = evento(client, auth, m["id"], "2026-10-26", argomento="Augusto")
    assert racconta(client, auth, e["id"], altre=[
        {"testo": "In che anno Ottaviano diventa Augusto?", "tipo": "scelta_multipla"}, {"testo": "In che anno muore Tiberio?", "tipo": "scelta_multipla"},
        {"testo": "Quali di questi erano figli di Agrippa?", "tipo": "risposta_multipla"}, {"testo": "Chi era Seiano?"}]).status_code == 200
    with db.aperta(servizi.settings.db_path) as conn:
        esiti = scheda._esiti(conn, m["id"])
    testo = prompt.messaggi_scheda({"nome": "Storia", "prof": ""}, [], esiti)[1]["content"]
    assert "«In che anno muore Tiberio?» a crocette, una sola risposta giusta" in testo and "«Chi era Seiano?»" not in testo
    # L'AI sbaglia il tipo, mette le due crocette sotto lo stesso numero e ne dimentica una: contano le parole di Andrea.
    risposta = {"domande": [{"doc": "E1", "es": 1, "testo": "In che anno Ottaviano diventa Augusto?", "tipo": "date", "argomento": "Augusto"},
                            {"doc": "E1", "es": 1, "testo": "In che anno muore Tiberio?", "tipo": "date", "argomento": "Tiberio"},
                            {"doc": "E1", "es": 2, "testo": "Chi era Seiano?", "tipo": "aperta", "argomento": "Seiano"}]}
    conti = scheda.conta(risposta, [], esiti)
    assert all(a["nome"] for a in conti["argomenti"])
    tipi = {t["tipo"]: t["quota"] for t in conti["tipi_domanda"]}
    assert tipi == {"scelta_multipla": 0.5, "risposta_multipla": 0.25, "aperta": 0.25}
    # In un'interrogazione le crocette non esistono.
    client.patch(f"/api/eventi/{e['id']}", headers=auth, json={"tipo": "orale"})
    with db.aperta(servizi.settings.db_path) as conn:
        assert scheda._esiti(conn, m["id"])[0]["tipi_altre"] == [None] * 4


def test_se_la_lezione_non_c_e_piu_il_racconto_resta(client, auth, servizi):
    m = crea_materia(client, auth)
    aggiungi_testo(client, auth, m["id"])
    e = evento(client, auth, m["id"], "2026-10-26", argomento="Augusto")
    l = lezione_pronta(client, auth, servizi, m["id"], evento_id=e["id"])
    d = l["domande"][0]
    assert racconta(client, auth, e["id"], voci_uscite=[f"domanda:{d['id']}"]).status_code == 200
    assert client.delete(f"/api/lezioni/{l['id']}", headers=auth).status_code == 200
    r = previste(client, auth, e["id"])
    assert r["gruppi"] == [{"fonte": "lezione", "id": None, "voci": [{"chiave": f"domanda:{d['id']}", "testo": d["testo"]}]}]
    assert racconta(client, auth, e["id"], voci_uscite=[f"domanda:{d['id']}"], altre=[{"testo": "Chi era Seiano?", "tipo": "aperta"}]).status_code == 200
    with db.aperta(servizi.settings.db_path) as conn:
        (x,) = scheda._esiti(conn, m["id"])
    assert x["uscite"] == [d["testo"]] and x["altre"] == ["Chi era Seiano?"]


def test_un_tipo_che_non_esiste_non_passa(client, auth):
    m = crea_materia(client, auth)
    e = evento(client, auth, m["id"], "2026-10-26")
    r = racconta(client, auth, e["id"], altre=[{"testo": "Chi era Seiano?", "tipo": "inventato"}])
    assert r.status_code == 422 and "domande aggiunte" in r.json()["errore"]
