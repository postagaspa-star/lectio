"""La modifica fa quello che è stato chiesto (server 1.8.0, contratto 28.8). Andrea, 16/12/2026: «gli ho detto di ordinare
gli argomenti di Federico II in un solo capitolo, e lui lo ha fatto parzialmente». Il piano legge tutto e prende anche dalle
parti non scelte, una rilettura finale controlla la richiesta e fa correggere, i titoli e le immagini seguono il testo."""

import json

import pytest

from aiuti import lezione_pronta, prepara_tutto
from app import modifiche
from test_modifiche import json_di, modifica, riassunto_pronto
from test_studio import schema_pronto, studio_tutto

pagamento = pytest.mark.pagamento


def schema_di(client, auth, ident) -> dict:
    return client.get(f"/api/schemi/{ident}", headers=auth).json()


def stato_di(client, auth, m) -> dict:
    return client.get(f"/api/modifiche/{m['id']}", headers=auth).json()


# --------------------------------------------------------------------------- pezzi puri

def test_le_parti_toccate_oltre_a_quelle_scelte_si_dicono():
    assert modifiche.frase_oltre({15: "Comuni e Impero"}, []) is None
    assert modifiche.frase_oltre({15: "Comuni e Impero", 16: "La fine"}, [15, 16]) == (
        "Per fare tutto ho toccato anche «Comuni e Impero» e «La fine», che non avevi scelto.")


def test_gli_anni_che_tornano_indietro():
    testo = "Nasce nel 1194.\nLe nozze del 1186.\nNel 1197 muore Enrico VI.\nNel 1197 il regno passa a lui."
    assert modifiche.anni_in_ordine(testo) == "1194, 1186 (torna indietro), 1197"
    assert modifiche.anni_in_ordine("Nessuna data") == ""


def _sezione(n, titolo, *blocchi):
    return {"n": n, "titolo": titolo, "blocchi": list(blocchi)}


def _testo(t):
    return {"tipo": "paragrafo", "testo": t, "fonti": []}


def _immagine(n, didascalia):
    return {"tipo": "immagine", "n": n, "didascalia": didascalia, "credito": "X"}


def test_le_immagini_seguono_il_testo_che_cambia_parte():
    prima = {10: _sezione(10, "Lega", _testo("La Lega lombarda"), _immagine(4, "Lega lombarda, 1167"), _testo("Federico a Castel del Monte"),
                          _immagine(3, "Castel del Monte")),
             16: _sezione(16, "La fine", _testo("La sesta crociata"), _immagine(8, "Sesta crociata"), _immagine(9, "Un ritratto"))}
    nuove = {10: _sezione(10, "Lega", _testo("Nasce la Lega lombarda"), _testo("Legnano")),
             11: _sezione(11, "Federico II", _testo("Le nozze"), _testo("Fa costruire Castel del Monte"), _testo("Guida la sesta crociata"))}
    modifiche.rimetti_immagini(prima, nuove, {10: {"unisci": []}, 11: {"unisci": [10, 16]}})
    assert [b.get("n") for b in nuove[10]["blocchi"]] == [None, 4, None]
    # L'ultima non la nomina nessuno: va in fondo alla parte che ha accolto la sua.
    assert [b.get("n") for b in nuove[11]["blocchi"]] == [None, None, 3, None, 8, 9]


def test_il_quadro_d_insieme_si_riconosce():
    tabella = {"tipo": "tabella", "righe": [["1", "2"]], "fonti": []}
    piano = {"sezioni": [{"titolo": "Le date"}]}
    assert modifiche.numero_quadro({"sezioni": [_sezione(1, "A", _testo("x")), _sezione(2, "Quadro d'insieme", tabella)]}, piano) == 2
    assert modifiche.numero_quadro({"sezioni": [_sezione(1, "A", _testo("x")), _sezione(2, "Le date", tabella)]}, piano) is None
    assert modifiche.numero_quadro({"sezioni": [_sezione(1, "A", _testo("x"))]}, None) is None
    assert modifiche.numero_quadro({"sezioni": []}, None) is None


# --------------------------------------------------------------------------- schema

@pagamento
def test_il_piano_prende_anche_da_una_parte_non_scelta_e_cambia_il_titolo(client, auth, servizi, server):
    _, d = schema_pronto(client, auth, servizi)
    sezioni = d["contenuto"]["sezioni"]
    server.piano_modifica = {"vuole": "Tutto Augusto nella parte 1", "controlli": ["La parte 1 racconta anche la fine"], "parti": [
        {"n": 1, "azione": "riscrivi", "compito": "Racconta tutto in ordine", "titolo": "Augusto, dall'inizio alla fine", "unisci": [2]},
        {"n": 2, "azione": "togli"}], "nota": None}
    m = modifica(client, auth, "schema", d["id"], "Metti tutto Augusto nella parte 1", [1])
    studio_tutto(servizi)
    m = stato_di(client, auth, m)
    assert m["stato"] == "pronta" and m["cambiate"] == [1], m
    assert f"Per fare tutto ho toccato anche «{sezioni[1]['titolo']}», che non avevi scelto." in m["nota"]
    dopo = schema_di(client, auth, d["id"])["contenuto"]["sezioni"]
    assert dopo[0]["titolo"] == "Augusto, dall'inizio alla fine" and len(dopo) == len(sezioni) - 1
    # La rilettura ha visto la richiesta, quello che doveva essere vero, il testo di prima e quello nuovo.
    assert len(server.riletture) == 1
    letta = server.riletture[0]
    assert "Metti tutto Augusto nella parte 1" in letta and "1. La parte 1 racconta anche la fine" in letta
    assert f"PARTE 2 — {sezioni[1]['titolo']}" in letta and "Lectio ha tolto le parti 2" in letta
    # Una modifica dopo ritrova la parte nel piano dello schema anche con il titolo nuovo.
    server.piano_modifica = None
    m = modifica(client, auth, "schema", d["id"], "Più semplice", [1])
    studio_tutto(servizi)
    assert stato_di(client, auth, m)["stato"] == "pronta"
    assert schema_di(client, auth, d["id"])["contenuto"]["sezioni"][0]["titolo"] == "Augusto, dall'inizio alla fine"


@pagamento
def test_la_rilettura_fa_correggere_e_aggiusta_il_titolo(client, auth, servizi, server):
    _, d = schema_pronto(client, auth, servizi)
    titolo = d["contenuto"]["sezioni"][0]["titolo"]
    server.esiti_rilettura = [
        {"problemi": [{"n": 1, "che_cosa": "La morte è raccontata prima della nascita: mettila in fondo", "in_breve": "La morte sta prima della nascita."},
                      {"n": 99, "che_cosa": "non esiste", "in_breve": ""}, "rotto"], "titoli": [{"n": 1, "titolo": "Augusto"}, {"n": 2, "titolo": "Non toccata"}]},
        {"problemi": []}]
    m = modifica(client, auth, "schema", d["id"], "In ordine cronologico", [1])
    studio_tutto(servizi)
    m = stato_di(client, auth, m)
    assert m["stato"] == "pronta" and "Da ricontrollare" not in (m["nota"] or ""), m
    assert len(server.riletture) == 2 and len(server.richieste_modifica) == 2
    correzione = server.richieste_modifica[1]
    assert "La morte è raccontata prima della nascita" in correzione and "rileggendola ci sono dei problemi" in correzione
    assert titolo in correzione.split("Com'erano prima della modifica")[1]
    sezioni = schema_di(client, auth, d["id"])["contenuto"]["sezioni"]
    assert sezioni[0]["titolo"] == "Augusto" and sezioni[1]["titolo"] == d["contenuto"]["sezioni"][1]["titolo"]


@pagamento
def test_quello_che_resta_sbagliato_si_dice_nella_nota(client, auth, servizi, server):
    _, d = schema_pronto(client, auth, servizi)
    titolo = d["contenuto"]["sezioni"][0]["titolo"]
    guaio = {"problemi": [{"n": 1, "che_cosa": "Manca la battaglia di Azio", "in_breve": "Manca la battaglia di Azio"}]}
    server.esiti_rilettura = [json.loads(json.dumps(guaio)) for _ in range(5)]
    m = modifica(client, auth, "schema", d["id"], "Metti tutto qui", [1])
    studio_tutto(servizi)
    m = stato_di(client, auth, m)
    assert m["stato"] == "pronta" and f"Da ricontrollare in «{titolo}»: Manca la battaglia di Azio." in m["nota"]
    # Una riscrittura, due correzioni al massimo, e una rilettura dopo ognuna.
    assert len(server.richieste_modifica) == 1 + modifiche.GIRI_DI_CORREZIONE
    assert len(server.riletture) == 1 + modifiche.GIRI_DI_CORREZIONE


@pagamento
def test_il_quadro_non_conta_come_doppione(client, auth, servizi, server):
    _, d = schema_pronto(client, auth, servizi)
    ultima = d["contenuto"]["sezioni"][-1]
    if modifiche.numero_quadro(d["contenuto"], None) != ultima["n"]:
        pytest.skip("lo schema di prova non ha il quadro")
    modifica(client, auth, "schema", d["id"], "Non ripetere niente")
    studio_tutto(servizi)
    assert f"La parte {ultima['n']} è il quadro che riassume tutto lo schema" in server.piani_modifica[0]
    assert f"La parte {ultima['n']} è il quadro che riassume tutto lo schema" in server.riletture[0]


# --------------------------------------------------------------------------- riassunto e lezione

@pagamento
def test_la_rilettura_vale_anche_per_il_riassunto(client, auth, servizi, server):
    _, d = schema_pronto(client, auth, servizi)
    x = riassunto_pronto(client, auth, servizi, d["id"])
    server.esiti_rilettura = [{"problemi": [{"n": 1, "che_cosa": "Manca l'ordine del tempo", "in_breve": "Manca l'ordine"}]}]
    m = modifica(client, auth, "riassunto", x["id"], "In ordine cronologico", [1])
    studio_tutto(servizi)
    m = stato_di(client, auth, m)
    assert m["stato"] == "pronta" and m["cambiate"] == [1], m
    assert len(server.riletture) == 2 and "titoli" not in server.riletture[0].split("Schema JSON:")[1]
    assert "Parte 1. Correggi questi problemi" in server.richieste_modifica[-1]
    assert len(client.get(f"/api/riassunti/{x['id']}", headers=auth).json()["contenuto"]["parti"]) == len(x["contenuto"]["parti"])


@pagamento
def test_la_lezione_si_rilegge_prima_della_voce(client, auth, servizi, server):
    lez = lezione_pronta(client, auth, servizi)
    n = lez["capitoli"][1]["n"]
    server.piano_modifica = {"parti": [{"n": n, "azione": "riscrivi", "compito": "Racconta in ordine", "unisci": []}], "nota": None}
    server.esiti_rilettura = [{"problemi": [{"n": n, "che_cosa": "Il 14 d.C. viene prima del 27 a.C.", "in_breve": "Date al contrario"}]}]
    m = modifica(client, auth, "lezione", lez["id"], "In ordine cronologico", [n])
    prepara_tutto(servizi)
    m = stato_di(client, auth, m)
    assert m["stato"] == "pronta" and m["cambiate"] == [n], m
    assert len(server.riletture) == 2 and "Il 14 d.C. viene prima del 27 a.C." in server.richieste_modifica[-1]
    assert "una lezione da ascoltare" in server.riletture[0]


def test_in_modalita_prova_niente_rilettura(client, auth, servizi):
    _, d = schema_pronto(client, auth, servizi)
    m = modifica(client, auth, "schema", d["id"], "Più semplice", [1])
    studio_tutto(servizi)
    assert stato_di(client, auth, m)["nota"] is None
    assert "Cambiato in prova" in json_di(schema_di(client, auth, d["id"])["contenuto"]["sezioni"][0])
