"""Le cartine geografiche degli schemi (server 1.7.0, contratto 18.1 e 28.7): sempre in Storia, altrove se chieste, solo i
territori e le guerre che contano, e con una modifica si aggiungono immagini senza toccare il testo."""

import json
from pathlib import Path

import httpx
import pytest

from aiuti import crea_materia, aggiungi_testo, sfondo_tutto
from app import cartine, db, modifiche, prompt_studio
from app.immagini import Commons, NonRisponde, Trovata
from finti import ServerFinto, file_commons
from test_modifiche import modifica
from test_studio import SENZA_CARTINE, crea_schema, firmato_su_ogni_pagina, schema_pronto, studio_tutto

pagamento = pytest.mark.pagamento

IMPERO = {"sezione": 2, "nome": "Province di Augusto", "tipo": "impero", "da": -27, "a": 14, "pagina_it": "Impero romano",
          "pagina_en": "Roman Empire", "raccolte": ["Roman Empire"]}
MAPPA = {"titolo": "Roman Empire 14 AD-it.svg", "descrizione": "Le province romane alla morte di Augusto, nel 14 d.C."}


def voce(**altro) -> dict:
    return {"sezione": 1, "nome": "Lega lombarda", "tipo": "alleanza", "da": 1167, "a": 1250, "pagina_it": "Lega Lombarda",
            "pagina_en": "Lombard League", "raccolte": ["Lombard League"], **altro}


def trovata(titolo: str, descrizione: str = "", tipo: str = "image/svg+xml", categorie: str = "") -> Trovata:
    return Trovata(f"File:{titolo}", f"https://x/{titolo}", "CC0", descrizione, categorie, tipo)


def immagini_di(d: dict) -> list[tuple[int, dict]]:
    return [(s["n"], b) for s in d["contenuto"]["sezioni"] for b in s["blocchi"] if b["tipo"] == "immagine"]


def senza_immagini(d: dict) -> list[dict]:
    return [{**s, "blocchi": [b for b in s["blocchi"] if b["tipo"] != "immagine"]} for s in d["contenuto"]["sezioni"]]


# --------------------------------------------------------------------------- quando e quante

def test_sempre_in_storia_altrove_solo_se_chieste():
    q = cartine.quante_cartine
    assert [cartine.e_storia(x) for x in ("Storia", "STORIA E GEOGRAFIA", "Geostoria", "Filosofia e Storia")] == [True] * 4
    assert [cartine.e_storia(x) for x in ("Storia dell'Arte", "Storia della musica", "Filosofia", "Preistoria dei robot", None)] == [False] * 5
    assert (q("essenziale", "", "Storia"), q("completo", None, "Storia"), q("approfondito", "", "Storia")) == (3, 6, 8)
    assert q("completo", "", "Storia dell'Arte") == 0 and q("completo", "Metti tante foto", "Filosofia") == 0
    assert q("completo", "metti le cartine politiche", "Italiano") == 6 and q("completo", "una mappa geografica dei viaggi", "Italiano") == 6
    assert q("completo", "fammi la mappa dei concetti", "Italiano") == 0  # in Lectio la mappa è quella dei concetti
    assert q("completo", "senza cartine", "Storia") == 0 and q("completo", "niente immagini", "Storia") == 0
    assert q("completo", "senza foto", "Storia") == 6  # le foto no, le cartine sì
    assert q("completo", "metti 2 cartine", "Storia") == 2 and q("completo", "40 cartine", "Storia") == 12
    assert q("completo", "aggiungi una cartina della Lega lombarda", "Storia") == 1
    assert q("completo", "una cartina per ogni guerra", "Storia") == 6
    assert q("approfondito", "molte più cartine di tutti gli stati", "Storia") == 10


# --------------------------------------------------------------------------- quali

def test_mai_una_citta_sola_ne_cose_non_nominate_ne_doppioni():
    o = {"cartine": [voce(), voce(nome="Crema", tipo="città"), voce(nome="LEGA LOMBARDA"), voce(nome="Impero inca", tipo="impero"),
                     voce(nome="Regno di Sicilia", sezione=9), voce(nome="Sesta crociata"), "rotta", voce(nome="", tipo="regno"),
                     voce(nome="Stato della Chiesa", da=1250, a=1198, pagina_it="Stato Pontificio", pagina_en="", raccolte="Maps of the Papal States")]}
    o["cartine"][1].update(pagina_it="Crema", pagina_en="Crema")
    nominata = lambda nome: "inca" not in nome  # noqa: E731
    uscite = cartine.pulisci_scelta(o, [1, 2], nominata, ["Sesta crociata"], 6)
    assert [x["nome"] for x in uscite] == ["Lega lombarda", "Stato della Chiesa"]
    assert (uscite[1]["da"], uscite[1]["a"], uscite[1]["raccolte"]) == (1198, 1250, ["Papal States"])
    assert len(cartine.pulisci_scelta(o, [1, 2], nominata, [], 1)) == 1
    assert "Crema" in [x["nome"] for x in cartine.pulisci_scelta(o, [1, 2], nominata, [], 6, citta=True)]


def test_le_istruzioni_dicono_che_cosa_conta():
    testo = prompt_studio.messaggi_scegli_cartine("Storia", "I Comuni", [{"n": 1, "titolo": "I Comuni", "testo": "Asti, Pisa"}], 6,
                                                  ["Regno di Sicilia"], "la Lega lombarda")[1]["content"]
    assert "tutte le guerre, le crociate e le conquiste" in testo and "una città o un comune da soli" in testo and "non Crema, Lodi e Tortona" in testo and "solo nominato" in testo
    assert "ci sono già, non ripeterle: Regno di Sicilia" in testo and "la Lega lombarda" in testo
    # Chi scrive il testo non descrive cartine che non ci sono (modifica 12 del 16/12).
    assert "Mai una didascalia, mai la descrizione di una cartina" in prompt_studio.REGOLE_SCHEMA
    assert "non descrivere cartine" in prompt_studio.richiesta_modifica("Più semplice", "questa parte dello schema")


def test_la_stessa_cosa_in_due_parti_e_una_cartina_sola():
    due = {"cartine": [voce(da=1167, a=1177), voce(nome="Lega lombarda ricostituita", da=1226, a=1250),
                       voce(nome="Regno di Sicilia", pagina_it="Regno di Sicilia", pagina_en="Kingdom of Sicily")]}
    nomi = [x["nome"] for x in cartine.pulisci_scelta(due, [1], lambda _: True, [], 6)]
    assert nomi == ["Lega lombarda", "Regno di Sicilia"]
    europa = [voce(nome=f"Europa nel {x}", pagina_it="Europa", pagina_en="Europe", da=x, a=x) for x in (1914, 1919, 1938)]
    assert [x["nome"] for x in cartine.pulisci_scelta({"cartine": europa}, [1], lambda _: True, [], 6)] == ["Europa nel 1914", "Europa nel 1938"]


# --------------------------------------------------------------------------- dove

def test_bandiere_altri_alfabeti_e_gif_non_sono_cartine():
    assert cartine.e_cartina(trovata("Kingdom of Sicily 1154.svg"), True)
    assert not cartine.e_cartina(trovata("Kingdom of Sicily 1154.svg"), False)  # da una pagina serve che lo dica il nome…
    assert cartine.e_cartina(trovata("Kingdom of Sicily 1154.svg", categorie="Maps of the Kingdom of Sicily|SVG"), False)  # …o la categoria
    assert cartine.e_cartina(trovata("Holy Roman Empire 1000 map-it.svg"), False)
    for no in ("Flag map of the Kingdom of Sicily.svg", "Kingdom of Sicily 1154-ar.svg", "Сицилийское королевство 1154.png",
               "Kingdom of Sicily 1154 locator.svg", "Bandiera mappa.svg", "Regno di Sicilia dialetti.svg"):
        assert not cartine.e_cartina(trovata(no), True), no
    assert not cartine.e_cartina(trovata("Battle of Legnano map.gif", tipo="image/gif"), True)


def test_prima_quelle_del_secolo_giusto_e_in_italiano():
    chiesa = voce(nome="Stato della Chiesa", da=1198, a=1250, pagina_it="Stato Pontificio", pagina_en="Papal States", raccolte=["Papal States"])
    punti = {t: cartine.punteggio(trovata(t, d), chiesa) for t, d in (
        ("Development of the Papal State.jpg", "Papal States of the 8th - 13th century"), ("Papal States 1815.svg", ""),
        ("Papal States 1250-it.svg", ""), ("Papal States 1250.svg", ""), ("Map of Emilia.svg", ""))}
    assert max(punti, key=punti.get) == "Papal States 1250-it.svg"
    assert punti["Papal States 1815.svg"] < min(punti["Papal States 1250.svg"], punti["Development of the Papal State.jpg"])
    atlante = Trovata("File:C. 1250 Papal States.jpg", "u", "Di Gustav Droysen, Public domain, Wikimedia Commons", "", "", "image/jpeg")
    assert cartine.punteggio(atlante, chiesa) < punti["Papal States 1250.svg"]
    punica = voce(nome="Seconda guerra punica", da=-218, a=-201, pagina_it="", pagina_en="Second Punic War", raccolte=[])
    assert cartine.punteggio(trovata("Second Punic War 218 BC.svg"), punica) > cartine.punteggio(trovata("Second Punic War 1918.svg"), punica)
    assert cartine.anni_in("dal 218-201 a.C. al 14, nel 1154.") == [-218, -201, 1154]


def test_nella_didascalia_solo_gli_anni_scritti_nel_file():
    f = trovata("Città membre delle Leghe Lombarde.png", "Città della prima e della seconda Lega Lombarda (1167 e 1226).")
    d = cartine.didascalia
    assert d(voce(), f, "1167 e 1226") == "Lega lombarda, 1167 e 1226"
    assert d(voce(), f, "1300") == d(voce(), f, None) == d(voce(), f, "nel 1167, forse") == "Lega lombarda"
    assert d(voce(), f, "circa 1226") == "Lega lombarda, 1226"
    papa = trovata("Development of the Papal State.jpg", "Stato papale dell'VIII - XIII secolo")
    assert d(voce(nome="Stato della Chiesa"), papa, "VIII-XIII secolo") == "Stato della Chiesa, VIII-XIII secolo"
    assert d(voce(nome="Stato della Chiesa"), papa, "XII secolo") == "Stato della Chiesa"


def test_la_cartina_va_dopo_il_blocco_che_ne_parla():
    blocchi = [{"tipo": "paragrafo", "testo": "I Comuni crescono."}, {"tipo": "punti", "voci": ["Nasce la **Lega lombarda** nel 1167"]},
               {"tipo": "immagine", "n": 1, "didascalia": "Alessandria"}, {"tipo": "paragrafo", "testo": "La Lega lombarda vince."}]
    assert cartine.posto(blocchi, "Lega lombarda") == 3 and cartine.posto(blocchi, "Regno di Sicilia") == 1 and cartine.posto([], "X") == 0


def test_le_raccolte_del_secolo_giusto_si_aprono_per_prime():
    assert cartine.secoli_di(voce(da=1152, a=1250)) == ["12th century", "13th century"] and cartine.secoli_di(voce(da=1914, a=1918)) == ["20th century"]
    assert cartine.secoli_di(voce(da=1200, a=1200)) == ["12th century"] and cartine.secoli_di(voce(da=-218, a=-201)) == []
    nomi = ["Category:Old maps of the Holy Roman Empire", "Category:Maps of the Holy Roman Empire in the 18th century",
            "Category:Maps of the Holy Roman Empire", "Category:Maps of the Holy Roman Empire in the 13th century"]
    ordinate = sorted(nomi, key=lambda x: cartine._ordine_raccolta(x, ["13th century"]))
    assert ordinate == [nomi[3], nomi[2], nomi[1], nomi[0]]
    atlante = Trovata("File:C. 1250 Italy.jpg", "u", "Di Gustav Droysen, Public domain", "", "", "image/jpeg")
    assert cartine.riga(atlante).endswith("[pagina di un vecchio atlante]") and "atlante" not in cartine.riga(trovata("Italy 1250.svg"))


# --------------------------------------------------------------------------- Wikimedia che non risponde

def commons(server: ServerFinto) -> Commons:
    return Commons(transport=server.trasporto())


def test_troppe_richieste_si_ritenta_e_non_diventa_non_trovato():
    server = ServerFinto()
    server.file_cartine = [MAPPA]
    server.wiki_guasti = [429, "occupato", 503]
    assert [f.titolo for f in commons(server).della_pagina("it", "Impero romano")] == ["File:Roman Empire 14 AD-it.svg"]
    assert len(server.wiki) == 4 and server.wiki[-1]["ospite"] == "it.wikipedia.org"
    server.wiki_guasti = ["occupato"] * 4
    with pytest.raises(NonRisponde):
        commons(server).cerca_file("Roman Empire map")
    server.wiki_guasti = [429]
    assert commons(server).cerca("Augusto statua")  # anche le foto: prima un 429 voleva dire "nessuna foto"


def test_le_immagini_di_una_pagina_arrivano_tutte_una_ricerca_si_ferma():
    chieste = []

    def risponde(r: httpx.Request) -> httpx.Response:
        p = dict(r.url.params)
        chieste.append(p)
        if p["generator"] == "images":
            secondo = "gimcontinue" in p
            return httpx.Response(200, json={"query": {"pages": {"2" if secondo else "1": file_commons(f"Map {2 if secondo else 1}.svg")}},
                                             **({} if secondo else {"continue": {"gimcontinue": "x", "continue": "||"}})})
        return httpx.Response(200, json={"query": {"pages": {"1": file_commons("Map 3.svg")}}, "continue": {"gsroffset": 12, "continue": "-||"}})

    c = Commons(transport=httpx.MockTransport(risponde))
    assert [f.titolo for f in c.della_pagina("en", "X")] == ["File:Map 1.svg", "File:Map 2.svg"]
    assert len(c.cerca_file("X map")) == 1 and len(chieste) == 3


def test_licenze_chiuse_restano_fuori():
    server = ServerFinto()
    server.file_cartine = [{**MAPPA, "licenza": "CC BY-NC 4.0"}, {**MAPPA, "titolo": "Due.svg", "licenza": "Fair use"}, MAPPA]
    (f,) = commons(server).cerca_file("x")
    assert f.titolo == "File:Roman Empire 14 AD-it.svg" and f.url.endswith(".png") and f.credito == "Di Cartografo, CC BY-SA 4.0, Wikimedia Commons"


# --------------------------------------------------------------------------- lo schema nuovo

@pagamento
def test_schema_di_storia_con_la_cartina(client, auth, servizi, server):
    server.cartine, server.file_cartine, server.periodo = [IMPERO, {**IMPERO, "nome": "Roma", "tipo": "città"}], [MAPPA], "14"
    m, d = schema_pronto(client, auth, servizi)
    foto, carta = immagini_di(d)
    assert foto[1]["didascalia"] == "Augusto" and "cartina" not in foto[1]
    assert carta[0] == 2 and carta[1] == {"tipo": "immagine", "n": 2, "didascalia": "Province di Augusto",
                                          "credito": "Di Cartografo, CC BY-SA 4.0, Wikimedia Commons", "cartina": True}
    assert d["contenuto"]["avvisi"] == ["Ho trovato solo 1 foto sicura su 3."]
    assert client.get(f"/api/schemi/{d['id']}/immagini/2", headers=auth).headers["content-type"] == "image/jpeg"
    firmato_su_ogni_pagina(client.get(f"/api/schemi/{d['id']}/pdf", headers=auth).content)
    # Ha guardato la pagina italiana, quella inglese e la raccolta.
    assert {"it.wikipedia.org", "en.wikipedia.org"} <= {x["ospite"] for x in server.wiki}
    assert any(x.get("gcmtitle") == "Category:Maps of the Roman Empire" for x in server.wiki)
    # Cambia foto: la stessa cartina non torna, e se non ce n'è un'altra lo dice.
    assert client.post(f"/api/schemi/{d['id']}/immagini/2/cambia", headers=auth).status_code == 404
    server.file_cartine = [MAPPA, {"titolo": "Impero romano 14 mappa.svg", "descrizione": "Nel 14 d.C."}]
    assert client.post(f"/api/schemi/{d['id']}/immagini/2/cambia", headers=auth).status_code == 200
    with open(Path(servizi.settings.dati_dir) / "schemi" / str(d["id"]) / "immagini.json", encoding="utf-8") as f:
        assert json.load(f)["foto"][1]["file"] == "File:Impero romano 14 mappa.svg"
    dopo = client.delete(f"/api/schemi/{d['id']}/immagini/2", headers=auth).json()
    assert [b["n"] for _, b in immagini_di(dopo)] == [1]


@pagamento
def test_cartina_che_non_va_bene_o_wikipedia_ferma_lo_dice(client, auth, servizi, server):
    server.cartine, server.file_cartine, server.cartina_buona = [IMPERO], [MAPPA], None
    m, d = schema_pronto(client, auth, servizi)
    assert len(immagini_di(d)) == 1
    assert d["contenuto"]["avvisi"][1:] == ["Non ho trovato una cartina giusta per: Province di Augusto."]
    server.file_cartine = []
    s = crea_schema(client, auth, m["id"])
    originale = server.gestisci
    servizi.ctx.foto._transport = httpx.MockTransport(
        lambda r: httpx.Response(429) if "wikipedia" in r.url.host or "filetype" not in str(r.url) and "/w/api.php" in str(r.url) else originale(r))
    studio_tutto(servizi)
    d = client.get(f"/api/schemi/{s['id']}", headers=auth).json()
    assert d["stato"] == "pronto"
    assert d["contenuto"]["avvisi"][1:] == [
        "Wikipedia non rispondeva e manca la cartina di: Province di Augusto. Chiedila più tardi con Modifica."]


@pagamento
def test_nelle_altre_materie_solo_se_le_chiede(client, auth, servizi, server):
    server.cartine, server.file_cartine = [IMPERO], [MAPPA]
    m = crea_materia(client, auth, nome="Storia dell'Arte")
    aggiungi_testo(client, auth, m["id"])
    sfondo_tutto(servizi)
    stima = {"materia_id": m["id"], "argomento": "Augusto"}
    assert client.post("/api/schemi/stima", json=stima, headers=auth).json()["immagini"] == 3
    s = crea_schema(client, auth, m["id"])
    studio_tutto(servizi)
    d = client.get(f"/api/schemi/{s['id']}", headers=auth).json()
    assert len(immagini_di(d)) == 1 and SENZA_CARTINE not in d["contenuto"]["avvisi"] and not server.richieste_cartine
    s = crea_schema(client, auth, m["id"], indicazioni="Metti 2 cartine geografiche")
    studio_tutto(servizi)
    d = client.get(f"/api/schemi/{s['id']}", headers=auth).json()
    assert [b["didascalia"] for _, b in immagini_di(d)] == ["Augusto", "Province di Augusto"]
    assert "al massimo 2" in server.richieste_cartine[0] and "Metti 2 cartine geografiche" in server.richieste_cartine[0]


# --------------------------------------------------------------------------- con una modifica

SOLO_CARTINE = {"parti": [], "immagini": {"cartine": True, "foto": False}, "nota": None}


@pagamento
def test_modifica_aggiunge_cartine_e_non_tocca_il_testo(client, auth, servizi, server):
    _, d = schema_pronto(client, auth, servizi)
    server.cartine, server.file_cartine = [IMPERO], [MAPPA]
    # Il piano sbaglia come il 16/12: chiede di riscrivere una parte solo per metterci una cartina. La parte non si riscrive.
    server.piano_modifica = {**SOLO_CARTINE, "parti": [{"n": 1, "azione": "riscrivi", "compito": "Aggiungi una cartina politica con la didascalia"}]}
    m = modifica(client, auth, "schema", d["id"], "Devi aggiungere molte più foto, cioè le cartine politiche delle guerre e degli stati")
    studio_tutto(servizi)
    m = client.get(f"/api/modifiche/{m['id']}", headers=auth).json()
    assert m["stato"] == "pronta" and m["cambiate"] == [2] and m["nota"] == "Ho aggiunto una cartina: Province di Augusto.", m
    assert not server.richieste_modifica and "NON riscrivere nessuna parte per questo" in server.piani_modifica[-1]
    dopo = client.get(f"/api/schemi/{d['id']}", headers=auth).json()
    assert senza_immagini(dopo) == senza_immagini(d) and dopo["carte"] == d["carte"] and dopo["contenuto"]["avvisi"] == []
    assert [(n, b["n"], b.get("cartina")) for n, b in immagini_di(dopo)] == [(1, 1, None), (2, 2, True)]
    with db.aperta(servizi.settings.db_path) as conn:  # il testo è lo stesso: i riassunti non diventano vecchi
        assert conn.execute("SELECT cambiato_il FROM schemi WHERE id = ?", (d["id"],)).fetchone()[0] is None
    # Torna a prima e poi di nuovo alla modifica: le immagini ci sono sempre.
    prima = client.post(f"/api/schemi/{d['id']}/scambia-versione", headers=auth).json()
    assert prima["contenuto"]["sezioni"] == d["contenuto"]["sezioni"]
    poi = client.post(f"/api/schemi/{d['id']}/scambia-versione", headers=auth).json()
    assert poi["contenuto"] == dopo["contenuto"]
    assert client.get(f"/api/schemi/{d['id']}/immagini/2", headers=auth).status_code == 200
    # Una seconda modifica non ripete quella che c'è già e non riusa i numeri.
    m = modifica(client, auth, "schema", d["id"], "Ancora una cartina")
    studio_tutto(servizi)
    m = client.get(f"/api/modifiche/{m['id']}", headers=auth).json()
    assert m["stato"] == "errore" and m["errore"].startswith("Non ho trovato immagini adatte, quindi lo schema è rimasto com'era.")
    assert "non ripeterle: Province di Augusto" in server.richieste_cartine[-1]
    assert client.get(f"/api/schemi/{d['id']}", headers=auth).json()["contenuto"] == dopo["contenuto"]


@pagamento
def test_modifica_con_testo_foto_e_parti_scelte(client, auth, servizi, server):
    _, d = schema_pronto(client, auth, servizi)
    legioni = {**IMPERO, "nome": "Legioni nelle province", "tipo": "guerra", "pagina_it": "Legione romana", "pagina_en": "Roman legion"}
    server.cartine, server.file_cartine = [IMPERO, legioni], [MAPPA]
    server.piano_modifica = {"parti": [{"n": 1, "azione": "riscrivi", "compito": "Semplifica le frasi"}],
                             "immagini": {"cartine": True, "foto": True}, "nota": None}
    m = modifica(client, auth, "schema", d["id"], "Più semplice, con 2 cartine e 1 foto")
    studio_tutto(servizi)
    m = client.get(f"/api/modifiche/{m['id']}", headers=auth).json()
    # Una sola cartina per due voci: lo stesso file non entra due volte.
    assert m["stato"] == "pronta" and m["cambiate"] == [1, 2], m
    assert m["nota"] == ("Ho aggiunto una cartina: Province di Augusto. Ho aggiunto una foto: Tiberio. "
                         "Non ho trovato una cartina giusta per: Legioni nelle province.")
    assert len(server.richieste_modifica) == 1 and "Semplifica le frasi" in server.richieste_modifica[0]
    dopo = client.get(f"/api/schemi/{d['id']}", headers=auth).json()
    assert sorted(b["didascalia"] for _, b in immagini_di(dopo)) == ["Augusto", "Province di Augusto", "Tiberio"]
    assert len({b["n"] for _, b in immagini_di(dopo)}) == 3
    # Con le parti scelte si guardano solo quelle.
    modifica(client, auth, "schema", d["id"], "Aggiungi una cartina", [1])
    studio_tutto(servizi)
    assert "PARTE 1:" in server.richieste_cartine[-1] and "PARTE 2:" not in server.richieste_cartine[-1]


@pagamento
def test_riprova_dopo_wikipedia_ferma(client, auth, servizi, server):
    _, d = schema_pronto(client, auth, servizi)
    server.cartine, server.file_cartine, server.piano_modifica = [IMPERO], [MAPPA], SOLO_CARTINE
    server.wiki_guasti = [429] * 40
    m = modifica(client, auth, "schema", d["id"], "Aggiungi le cartine")
    studio_tutto(servizi)
    m = client.get(f"/api/modifiche/{m['id']}", headers=auth).json()
    assert m["stato"] == "errore" and "Wikipedia non rispondeva" in m["errore"]
    server.wiki_guasti = []
    assert client.post(f"/api/modifiche/{m['id']}/riprova", headers=auth).status_code == 200
    studio_tutto(servizi)
    m = client.get(f"/api/modifiche/{m['id']}", headers=auth).json()
    assert m["stato"] == "pronta" and m["nota"] == "Ho aggiunto una cartina: Province di Augusto."


def test_che_immagini_vuole_una_richiesta():
    v = cartine.volute
    assert v({}, "Aggiungi le cartine delle guerre") == {"cartine": True, "foto": False}
    assert v({}, "Aggiungi due foto") == {"cartine": False, "foto": True}
    assert v({}, "Più semplice") == v({}, "Togli la foto di Alessandria") == v({}, "Togli le cartine") == {"cartine": False, "foto": False}
    assert v({"immagini": {"cartine": False, "foto": True}}, "molte più foto, cioè cartine politiche") == {"cartine": True, "foto": True}
    s = cartine.solo_immagini
    assert s("Aggiungi una cartina politica della Lega") and s("Inserisci qui, dopo il primo paragrafo, una mappa dei territori")
    assert not s("Semplifica le frasi") and not s("Aggiungi una cartina e riscrivi il paragrafo su Legnano") and not s(None)
    assert [cartine.quante_foto_in_piu(x) for x in ("3 foto", "un'altra foto di Milano", "molte più foto", "altre foto")] == [3, 1, 6, 3]


def test_la_stima_conta_anche_le_immagini(client, auth, servizi):
    _, d = schema_pronto(client, auth, servizi)
    corpo = {"tipo": "schema", "id": d["id"], "richiesta": "Più semplice"}
    prima = client.post("/api/modifiche/stima", json=corpo, headers=auth).json()
    dopo = client.post("/api/modifiche/stima", json={**corpo, "richiesta": "Aggiungi le cartine"}, headers=auth).json()
    assert dopo["minuti_preparazione"] >= prima["minuti_preparazione"] + 3
    # In prova non si cercano immagini: la modifica lo dice e non cambia niente di nascosto.
    m = modifica(client, auth, "schema", d["id"], "Aggiungi le cartine")
    studio_tutto(servizi)
    m = client.get(f"/api/modifiche/{m['id']}", headers=auth).json()
    assert "modalità prova" in (m["nota"] or m["errore"])
    assert modifiche.frase_fatti({}, [], {}) is None
