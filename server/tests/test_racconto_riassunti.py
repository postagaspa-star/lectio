"""I riassunti sono racconti (server 1.9.0, contratto 26.1). Andrea, 16/12/2026: «devono essere dei racconti, ed ogni frase
deve essere collegata con un filo logico alla precedente». Il paragrafo che ha mandato metteva i fatti in fila."""

import json

import pytest

from app import controllo, db, prompt_studio, riassunti, schema_ripasso, stile
from test_studio import schema_pronto, studio_tutto

pagamento = pytest.mark.pagamento
MATERIA = {"nome": "Storia", "prof": None}


def sezione(n, titolo="Parte", testo="Un fatto. " * 40, **altro):
    return {"n": n, "titolo": f"{titolo} {n}", "campi": [], "blocchi": [{"tipo": "paragrafo", "titolo": None, "testo": testo, "fonti": []}], **altro}


QUADRO = {"n": 9, "titolo": "Quadro d'insieme", "campi": [], "blocchi": [
    {"tipo": "tabella", "titolo": None, "intestazione": ["Quando", "Che cosa"], "righe": [["1167", "Lega lombarda"]], "fonti": []}]}


def prompt(forma, **altro):
    return prompt_studio.messaggi_riassunto(MATERIA, "I Comuni", "Testo dello schema", forma, 300, 2, filo=forma != "punti", **altro)


def test_le_istruzioni_chiedono_un_racconto_e_non_vietano_i_legami():
    for forma in ("misto", "discorsivo"):
        sistema, utente = (m["content"] for m in prompt(forma))
        assert "formula o collegamento che lì" not in sistema and "Legare tra loro i fatti" in sistema and "inventare una causa" in sistema
        assert "Ogni frase parte da quella prima" in utente and '"filo"' in utente and "due-quattro frasi" not in utente
    assert "Quello che non trova posto nel filo non va nel racconto, ma nei \"punti\"" in prompt("misto")[1]["content"]
    assert "Quello che non trova posto nel filo non va nel racconto. Poi" in prompt("discorsivo")[1]["content"]
    punti = prompt("punti")[1]["content"]
    assert "Ogni frase parte" not in punti and '"filo"' not in punti


def test_uno_schema_lungo_si_scrive_a_gruppi_e_sa_da_dove_riparte():
    sezioni = [sezione(n) for n in range(1, 10)]
    gruppi = riassunti.dividi_in_gruppi({"sezioni": sezioni})
    assert [[s["n"] for s in g] for g in gruppi] == [[1, 2, 3, 4], [5, 6, 7, 8], [9]]
    assert len(riassunti.dividi_in_gruppi({"sezioni": sezioni[:3]})) == 1
    lunghe = [sezione(n, testo="Un fatto. " * 900) for n in range(1, 4)]  # 9.000 caratteri l'una
    assert [len(g) for g in riassunti.dividi_in_gruppi({"sezioni": lunghe})] == [1, 1, 1]
    vuota = {"n": 3, "titolo": "", "campi": [], "blocchi": []}
    assert [len(g) for g in riassunti.dividi_in_gruppi({"sezioni": [*sezioni[:2], vuota]})] == [2]
    utente = prompt("misto", misure_parti=[("Parte 5", 150)], indice=["Parte 1", "Parte 5"], prima="La fine della parte 4.")[1]["content"]
    assert "«Parte 5» 150 parole" in utente and "La fine della parte 4." in utente and "Parte 1; Parte 5" in utente


def test_il_quadro_finale_non_si_racconta():
    contenuto = {"sezioni": [sezione(1), sezione(2), QUADRO]}
    for forma in ("misto", "discorsivo"):
        assert [s["n"] for s in riassunti.da_raccontare(contenuto, forma)["sezioni"]] == [1, 2]
    assert len(riassunti.da_raccontare(contenuto, "punti")["sezioni"]) == 3
    assert len(riassunti.da_raccontare({"sezioni": [QUADRO]}, "misto")["sezioni"]) == 1  # uno schema che è solo una tabella
    assert len(contenuto["sezioni"]) == 3


def test_le_tabelle_arrivano_con_titolo_e_colonne():
    """16/12/2026: senza «A Firenze i guelfi si dividono | Bianchi | Neri» il riassunto dava la seconda colonna ai ghibellini."""
    s = {"n": 1, "titolo": "Guelfi e ghibellini", "campi": [], "blocchi": [
        {"tipo": "tabella", "titolo": "A Firenze i guelfi si dividono", "intestazione": ["**Bianchi**", "Neri"],
         "righe": [["Più autonomia dal papa.", "Legami più stretti con il papa."]], "fonti": []}]}
    testo = riassunti.testo_schema({"sezioni": [s]})
    assert "[A Firenze i guelfi si dividono]" in testo
    assert "Bianchi: Più autonomia dal papa. | Neri: Legami più stretti con il papa." in testo
    corta = {**s["blocchi"][0], "righe": [["Uno", "", "Tre"]]}  # una casella vuota e una senza colonna non rompono niente
    assert "Bianchi: Uno | Tre" in schema_ripasso.testo_leggibile([{**s, "blocchi": [corta]}])


def test_lo_stile_non_fa_piu_togliere_i_legami_da_un_testo_lungo():
    legata = "Il papa si oppose. Infatti temeva per le sue terre. Quindi cercò alleati. Tuttavia i re tardarono. "
    assert any("Inoltre" in p for p in stile.problemi(legata))
    assert not any("Inoltre" in p for p in stile.problemi(legata + "Poi la guerra riprese. " * 30))
    frase = "I Comuni conservarono i documenti."
    assert stile.problemi(frase) and not stile.problemi(frase, "Gli archivi: i documenti dei Comuni.")
    assert "un racconto" in prompt_studio.RICORDA_FILO or "racconto" in prompt_studio.richiesta_riscrittura(["x"], [], prompt_studio.RICORDA_FILO)


def prepara(client, auth, servizi, forma="misto"):
    _, d = schema_pronto(client, auth, servizi)
    return client.post(f"/api/schemi/{d['id']}/riassunti", json={"forma": forma}, headers=auth).json()


def leggi(client, auth, r):
    x = client.get(f"/api/riassunti/{r['id']}", headers=auth).json()
    assert x["stato"] == "pronto", x
    return x["contenuto"]["parti"]


@pagamento
@pytest.mark.parametrize("forma", ["misto", "discorsivo"])
def test_le_frasi_staccate_si_fanno_ricucire(client, auth, servizi, server, forma):
    r = prepara(client, auth, servizi, forma)
    server.staccate_coda = [["1.1"]]
    studio_tutto(servizi)
    parti = leggi(client, auth, r)
    assert parti[0]["titolo"] == "Ricucita" and "perciò" in parti[0]["paragrafi"][0]
    assert all(p["titolo"] != "Ricucita" for p in parti[1:]) and "filo" not in parti[0]
    assert len(server.riletture_racconto) == 2  # la seconda trova tutto a posto
    richiesta = next(d["messages"][-1]["content"] for p, d in server.chiamate if p.endswith("completions")
                     and "il racconto si rompe" in str(d["messages"][-1]["content"]))
    assert "Augusto tenne il potere vero" in richiesta and "non si capisce" in richiesta


@pagamento
def test_una_parte_ricucita_con_un_fatto_inventato_non_si_usa(client, auth, servizi, server):
    r = prepara(client, auth, servizi)
    server.staccate_coda = [["1.1"], []]
    server.fuori_coda = [[], [{"n": 1, "motivo": "la causa non c'è"}]]  # il primo è il controllo della scrittura
    studio_tutto(servizi)
    assert leggi(client, auth, r)[0]["paragrafi"] == ["Augusto tenne il potere vero."]


@pagamento
def test_se_la_rilettura_non_riesce_il_riassunto_resta(client, auth, servizi, server, monkeypatch):
    r = prepara(client, auth, servizi)

    def rotta(*a, **k):
        raise riassunti.ai.RispostaNonUsabile()

    monkeypatch.setattr(riassunti.PreparazioneRiassunto, "_staccate", rotta)
    studio_tutto(servizi)
    assert leggi(client, auth, r)[0]["paragrafi"] == ["Augusto tenne il potere vero."]


@pagamento
def test_per_punti_niente_racconto_e_niente_rilettura(client, auth, servizi, server):
    r = prepara(client, auth, servizi, "punti")
    studio_tutto(servizi)
    assert leggi(client, auth, r)[0]["punti"] and not server.riletture_racconto


@pagamento
def test_uno_schema_lungo_ha_tutte_le_parti_in_ordine(client, auth, servizi, server):
    r = prepara(client, auth, servizi)
    lungo = {"sezioni": [sezione(n) for n in range(1, 7)] + [QUADRO]}
    with db.aperta(servizi.settings.db_path) as conn, db.transazione(conn):
        conn.execute("UPDATE schemi SET contenuto = ?, titolo = 'I Comuni' WHERE id = ?", (json.dumps(lungo), r["schema_id"]))
    studio_tutto(servizi)
    assert [p["titolo"] for p in leggi(client, auth, r)] == ["Il potere 1", "Il potere 2", "Il potere 3", "Il potere 4", "Il potere 1", "Il potere 2"]
    assert client.get(f"/api/riassunti/{r['id']}", headers=auth).json()["titolo"] == "I Comuni"
    scritti = [d["messages"][1]["content"] for p, d in server.chiamate if p.endswith("completions") and len(d["messages"]) == 2
               and "Scrivi il riassunto di questo schema" in str(d["messages"][1]["content"])]
    assert len(scritti) == 2 and "La parte appena scritta" not in scritti[0] and "Il potere 4" in scritti[1]
    assert "Lega lombarda" not in "".join(scritti)


def test_il_controllo_dei_fatti_non_guarda_il_filo():
    assert [c[k] for c, k in controllo.foglie({"parti": [{"titolo": "T", "filo": ["passo"], "paragrafi": ["frase"], "punti": []}]})] == ["frase"]
