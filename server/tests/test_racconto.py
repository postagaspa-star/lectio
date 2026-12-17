"""Com'è andata dal server 1.6.6 (richieste di Andrea del 16/12/2026): opzioni da spuntare anche senza niente di preparato,
i file della verifica corretta insieme al racconto, verifiche che si possono cambiare ed eliminare (contratto 7)."""

import json

import pytest

from aiuti import VERIFICA_GEMINI, aggiungi_testo, crea_materia, lezione_pronta, sfondo_tutto
from app import db, proposte, scheda
from test_eventi_oggi import evento
from test_spesa import spendi

pagamento = pytest.mark.pagamento


def esito_di(client, auth, evento_id: int) -> dict:
    return next(x for x in client.get("/api/eventi", headers=auth).json() if x["id"] == evento_id)["esito"]


def opzioni(client, auth, evento_id: int) -> dict:
    r = client.post(f"/api/eventi/{evento_id}/proposte", headers=auth)
    assert r.status_code == 200, r.text
    return r.json()


def racconta(client, auth, evento_id: int, **corpo):
    return client.post(f"/api/eventi/{evento_id}/esito", headers=auth, json=corpo)


def test_in_prova_le_opzioni_ci_sono_sempre(client, auth):
    m = crea_materia(client, auth, "Fisica", "Bianchi", colore="blu")
    e = evento(client, auth, m["id"], "2026-10-26", argomento="La velocità")
    o = opzioni(client, auth, e["id"])
    assert len(o["voci"]) >= proposte.MINIMO_VOCI and all(v["chiave"].startswith("proposta:") and v["testo"] for v in o["voci"])
    # I tipi di domanda sono fissi; le traduzioni solo nelle lingue, "altro" mai.
    assert [t["chiave"] for t in o["tipi"]] == ["tipo:aperta", "tipo:definizione", "tipo:date", "tipo:esercizio", "tipo:vero_falso",
                                               "tipo:scelta_multipla", "tipo:risposta_multipla", "tipo:collegamento"]
    assert o["tipi"][0]["testo"] == "Domande aperte" and o["tipi"][4]["testo"] == "Vero o falso"
    inglese = crea_materia(client, auth, "Lingua inglese", "Neri", colore="verde")
    assert "tipo:traduzione" in [t["chiave"] for t in opzioni(client, auth, evento(client, auth, inglese["id"], "2026-10-26")["id"])["tipi"]]
    orale = client.post(f"/api/materie/{m['id']}/eventi", headers=auth, json={"tipo": "orale", "argomento": "Il moto", "data": "2026-10-26"}).json()
    assert opzioni(client, auth, orale["id"])["tipi"] == []
    assert client.post("/api/eventi/9999/proposte", headers=auth).status_code == 404


@pagamento
def test_le_scrive_l_ai_una_volta_sola_dal_materiale_giusto(client, auth, server):
    m = crea_materia(client, auth, "Fisica", "Bianchi", colore="blu")
    aggiungi_testo(client, auth, m["id"], "La velocità media è lo spazio diviso il tempo. La velocità si misura in metri al secondo. "
                   "La velocità istantanea si legge sul tachimetro.", titolo="La velocità")
    aggiungi_testo(client, auth, m["id"], "Il calore passa dal corpo caldo a quello freddo.", titolo="Il calore")
    e = evento(client, auth, m["id"], "2026-10-26", argomento="La velocità")
    server.proposte = {"voci": ["Velocità media", "velocità  media", "Legge oraria.", "Grafico spazio-tempo", "Unità di misura"]}
    o = opzioni(client, auth, e["id"])
    assert [v["testo"] for v in o["voci"]] == ["Velocità media", "Legge oraria", "Grafico spazio-tempo", "Unità di misura"]
    prompt = server.ultimo_prompt
    assert "tachimetro" in prompt and "corpo caldo" not in prompt and "- Il calore" in prompt and "La velocità" in prompt
    server.proposte = {"voci": ["Altro", "Ancora", "Diverso"]}
    server.ultimo_prompt = None
    assert opzioni(client, auth, e["id"]) == o and server.ultimo_prompt is None  # già scritte: non si ripagano
    # Con un altro argomento quelle di prima non valgono più.
    client.patch(f"/api/eventi/{e['id']}", headers=auth, json={"argomento": "Il calore"})
    assert [v["testo"] for v in opzioni(client, auth, e["id"])["voci"]] == ["Altro", "Ancora", "Diverso"]


@pagamento
def test_se_l_ai_non_va_si_propongono_i_titoli_e_la_volta_dopo_si_riprova(client, auth, server, servizi):
    m = crea_materia(client, auth, "Fisica", "Bianchi", colore="blu")
    for titolo in ("La velocità", "Moto rettilineo", "Unità di misura"):
        aggiungi_testo(client, auth, m["id"], f"{titolo}: appunti di fisica sul moto dei corpi.", titolo=titolo)
    e = evento(client, auth, m["id"], "2026-10-26", argomento="La velocità")
    spendi(servizi, 1.9999)
    o = opzioni(client, auth, e["id"])
    assert {v["testo"] for v in o["voci"]} == {"La velocità", "Moto rettilineo", "Unità di misura"} and o["tipi"]
    assert client.patch("/api/impostazioni", headers=auth, json={"tetto_eur": 5}).status_code == 200
    server.proposte = {"voci": ["Velocità media", "Legge oraria", "Grafico spazio-tempo"]}
    nuove = opzioni(client, auth, e["id"])["voci"]
    assert [v["testo"] for v in nuove] == ["Velocità media", "Legge oraria", "Grafico spazio-tempo"]
    # Le chiavi di prima non diventano le nuove: si dice di riaprire la pagina.
    r = racconta(client, auth, e["id"], voci_uscite=[o["voci"][0]["chiave"]])
    assert r.status_code == 422 and r.json()["campo"] == "voci_uscite"
    assert racconta(client, auth, e["id"], voci_uscite=[nuove[0]["chiave"]]).status_code == 200


def test_le_opzioni_spuntate_dicono_cosa_e_uscito_ma_non_contano_come_previste(client, auth, servizi):
    m = crea_materia(client, auth, "Fisica", "Bianchi", colore="blu")
    e = evento(client, auth, m["id"], "2026-10-26", argomento="La velocità")
    voci = opzioni(client, auth, e["id"])["voci"]
    r = racconta(client, auth, e["id"], voci_uscite=[voci[0]["chiave"], voci[1]["chiave"], "tipo:esercizio", "tipo:vero_falso"], altre_domande="La legge oraria")
    assert r.status_code == 200 and r.json() == {"previste_uscite": 0, "totale_vere": 3, "percentuale": 0}
    # Lectio non aveva preparato niente: la centratura non scende.
    assert client.get(f"/api/materie/{m['id']}", headers=auth).json()["centratura"] is None
    with db.aperta(servizi.settings.db_path) as conn:
        (x,) = scheda._esiti(conn, m["id"])
    assert x["uscite"] == [f"argomento: {voci[0]['testo']}", f"argomento: {voci[1]['testo']}"] and x["altre"] == ["La legge oraria"]
    assert x["tipi"] == ["esercizi", "vero o falso"]
    from app import prompt
    testo = prompt.messaggi_scheda({"nome": "Fisica", "prof": ""}, [], [x])[1]["content"]
    assert "Tipo di domande: esercizi, vero o falso." in testo
    assert racconta(client, auth, e["id"], voci_uscite=["tipo:altro"]).status_code == 422
    assert racconta(client, auth, e["id"], voci_uscite=["tipo:inventato"]).status_code == 422


@pagamento
def test_con_qualcosa_di_preparato_niente_proposte_e_niente_spesa(client, auth, servizi, server):
    m = crea_materia(client, auth)
    aggiungi_testo(client, auth, m["id"])
    e = evento(client, auth, m["id"], "2026-10-29")
    lezione_pronta(client, auth, servizi, m["id"], evento_id=e["id"])
    server.ultimo_prompt = None
    assert opzioni(client, auth, e["id"]) == {"voci": [], "tipi": []} and server.ultimo_prompt is None


def test_il_file_della_verifica_insieme_al_racconto_si_conta_una_volta_sola(client, auth, servizi):
    m = crea_materia(client, auth)
    e = evento(client, auth, m["id"], "2026-10-26", argomento="Augusto")
    f = aggiungi_testo(client, auth, m["id"], VERIFICA_GEMINI, "verifica")
    altra = crea_materia(client, auth, "Arte", "Verdi", colore="viola")
    estraneo = aggiungi_testo(client, auth, altra["id"])
    r = racconta(client, auth, e["id"], materiali=[estraneo["id"]])
    assert r.status_code == 422 and r.json()["campo"] == "materiali"
    # Solo il file, senza spuntare niente: la verifica è raccontata e non conta due volte.
    assert racconta(client, auth, e["id"], materiali=[f["id"]]).status_code == 200
    with db.aperta(servizi.settings.db_path) as conn:
        assert scheda._esiti(conn, m["id"]) == [] and scheda.conta_basi(conn, m["id"])["esiti"] == 0
    assert racconta(client, auth, e["id"], materiali=[f["id"]], altre_domande="Che cos'è il principato?").status_code == 200
    with db.aperta(servizi.settings.db_path) as conn:
        documenti, esiti = scheda._documenti(conn, m["id"]), scheda._esiti(conn, m["id"])
        assert scheda.conta_basi(conn, m["id"])["esiti"] == 1
    risposta = {"domande": [{"doc": "V1", "testo": "Che cos'è il principato?", "tipo": "definizione", "argomento": "Principato"},
                            {"doc": "E1", "testo": "Che cos'è il principato?", "tipo": "definizione", "argomento": "Principato"}]}
    assert scheda.conta(risposta, documenti, esiti)["argomenti"][0]["volte"] == 1
    # Se dal file non esce nessuna domanda (per esempio solo la griglia dei voti) il racconto conta.
    assert scheda.conta({"domande": risposta["domande"][1:]}, documenti, esiti)["argomenti"][0]["volte"] == 1
    # Senza il file sono due verifiche diverse.
    assert scheda.conta(risposta, documenti, [{**esiti[0], "materiali": []}])["argomenti"][0]["volte"] == 2


def test_una_verifica_si_cambia_e_si_elimina(client, auth, servizi, orologio):
    m = crea_materia(client, auth)
    aggiungi_testo(client, auth, m["id"])
    e = evento(client, auth, m["id"], "2026-10-26", argomento="Augusto")
    l = lezione_pronta(client, auth, servizi, m["id"], evento_id=e["id"])
    client.post(f"/api/eventi/{e['id']}/nascondi-racconto", headers=auth)
    r = client.patch(f"/api/eventi/{e['id']}", headers=auth, json={"argomento": "Tiberio", "data": "2026-10-28", "tipo": "orale"})
    assert r.status_code == 200 and (r.json()["argomento"], r.json()["data"], r.json()["tipo"]) == ("Tiberio", "2026-10-28", "orale")
    orologio.avanza(days=2)  # chiusa con la X e poi spostata: quando è fatta si richiede
    assert [x["evento"]["id"] for x in client.get("/api/oggi", headers=auth).json()["da_raccontare"]] == [e["id"]]
    assert racconta(client, auth, e["id"], altre_domande="Chi era Seiano?").status_code == 200
    sfondo_tutto(servizi)
    assert client.get(f"/api/materie/{m['id']}/scheda", headers=auth).json()["basata_su"]["esiti"] == 1
    assert client.delete(f"/api/eventi/{e['id']}", headers=auth).json() == {"ok": True}
    # La lezione resta, il racconto no: la scheda si rifà senza.
    assert client.get(f"/api/lezioni/{l['id']}", headers=auth).status_code == 200
    sfondo_tutto(servizi)
    assert client.get(f"/api/materie/{m['id']}/scheda", headers=auth).json()["basata_su"]["esiti"] == 0


def test_il_giorno_di_un_file_si_cambia(client, auth):
    m = crea_materia(client, auth)
    f = aggiungi_testo(client, auth, m["id"], VERIFICA_GEMINI, "verifica")
    r = client.patch(f"/api/materiale/{f['id']}", headers=auth, json={"data": "2026-10-20"})
    assert r.status_code == 200 and r.json()["data"] == "2026-10-20" and r.json()["titolo"] == f["titolo"]
    r = client.patch(f"/api/materiale/{f['id']}", headers=auth, json={"data": "ieri"})
    assert r.status_code == 422 and r.json()["campo"] == "data"


def test_le_proposte_si_leggono_anche_se_salvate_male():
    assert proposte.salvate({"proposte": "non è json"}) == {} and proposte.voci_di({"proposte": None}) == {}
    assert json.loads(json.dumps(proposte.voci_di({"proposte": '{"da": "ai", "voci": [{"n": 2, "testo": "Seiano"}]}'}))) == {"proposta:2": "Seiano"}
