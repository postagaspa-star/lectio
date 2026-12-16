"""Il tipo delle domande raccontate senza dirlo (server 1.7.2). Andrea, 16/12/2026, sulle voci finite in «altro»:
"dovresti dire all'AI di classificarle: leggere e capire dove metterle"."""

import pytest

from aiuti import aggiungi_testo, crea_materia, sfondo_tutto
from app import prompt
from app import scheda as schede

pagamento = pytest.mark.pagamento

VERIFICA = "1) Calcola l'area del campo. 2) Risolvi il problema della scatola. 3) Spiega con parole tue la differenza."


def _voce(doc, testo, tipo):
    return {"doc": doc, "testo": testo, "tipo": tipo, "argomento": testo[:40]}


def _scheda(*extra):
    return {"domande": [_voce("V1", "Calcola l'area del campo", "esercizio"), _voce("V1", "Risolvi il problema della scatola", "esercizio"),
                        *extra], "cosa_corregge": [], "cosa_premia": [], "lunghezza_risposte": None, "consigli": []}


def _chieste(server):
    return [d["messages"] for p, d in server.chiamate if p == "/v1/chat/completions"
            and "Per ognuna di' che tipo di domanda era" in d["messages"][1]["content"]]


def _tipi(client, auth, m):
    return {t["tipo"]: t["quota"] for t in client.get(f"/api/materie/{m['id']}/scheda", headers=auth).json()["tipi_domanda"]}


@pagamento
def test_le_voci_in_altro_tornano_all_ai(client, auth, servizi, server):
    m = crea_materia(client, auth, "Fisica", "Bianchi")
    aggiungi_testo(client, auth, m["id"], VERIFICA, tipo="verifica")
    server.scheda_forzata = _scheda(_voce("V1", "Spiega con parole tue la differenza", "boh"))  # un tipo che non esiste vale «altro»
    server.tipi_forzati = {"tipi": [{"n": 1, "tipo": "aperta"}, {"n": 9, "tipo": "date"}]}  # un numero in più non fa danni
    sfondo_tutto(servizi)
    assert _tipi(client, auth, m) == {"esercizio": 0.67, "aperta": 0.33}
    chiesta = _chieste(server)
    assert len(chiesta) == 1
    testo = chiesta[0][1]["content"]
    assert "1. «Spiega con parole tue la differenza»" in testo and "Calcola l'area" not in testo  # solo le voci dubbie
    assert "esercizi 2" in testo  # e come chiede di solito questo prof


@pagamento
def test_senza_voci_dubbie_niente_chiamata(client, auth, servizi, server):
    m = crea_materia(client, auth, "Fisica", "Bianchi")
    aggiungi_testo(client, auth, m["id"], VERIFICA, tipo="verifica")
    server.scheda_forzata = _scheda()
    sfondo_tutto(servizi)
    assert _chieste(server) == [] and _tipi(client, auth, m) == {"esercizio": 1.0}


@pagamento
def test_se_non_risponde_la_scheda_si_fa_lo_stesso(client, auth, servizi, server):
    m = crea_materia(client, auth, "Fisica", "Bianchi")
    aggiungi_testo(client, auth, m["id"], VERIFICA, tipo="verifica")
    server.scheda_forzata = _scheda(_voce("V1", "Spiega con parole tue la differenza", "altro"))
    server.tipi_forzati = {"tipi": "non lo so"}
    sfondo_tutto(servizi)
    s = client.get(f"/api/materie/{m['id']}/scheda", headers=auth).json()
    assert s["stato"] == "pronta" and {"tipo": "altro", "quota": 0.33} in s["tipi_domanda"]


def test_le_istruzioni_dicono_come_capire_il_tipo():
    materia = {"nome": "Fisica", "prof": None}
    esiti = [{"quando": "2026-11-25", "tipo": "scritta", "voto": "", "uscite": ["argomento: Errore medio"], "altre": [], "tipi": []}]
    scheda = prompt.messaggi_scheda(materia, [], esiti)[1]["content"]
    tipi = prompt.messaggi_tipi(materia, [{"testo": "Errore medio", "argomento": "", "da": "E1"}], {"esercizio": 3}, esiti)[1]["content"]
    for testo in (scheda, tipi):
        assert "guarda come questo prof chiede cose simili nelle altre" in testo and "non vuol dire «non lo so»" in testo
    assert "Anche ogni argomento raccontato in un esito è una voce" in scheda
    assert "argomento: Errore medio" in tipi and "esercizi 3" in tipi
    assert schede.valida_tipi({"tipi": [{"n": 1, "tipo": "boh"}]}) and not schede.valida_tipi({"tipi": [{"n": 1, "tipo": "altro"}]})


def test_i_pezzi_di_un_esercizio_si_contano_una_volta():
    documenti = [{"id": "V1", "tipo": "verifica", "titolo": "Verifica", "testo": "1) Completa le frasi: ieri io andare; domani tu venire; oggi "
                  "lei partire. 2) Racconta la tua estate. 3) Spiega il finale del libro e spiega il titolo del libro."}]
    esiti = [{"quando": "ieri", "tipo": "orale", "voto": "", "tipi": [], "altre": [], "uscite": ["la pioggia, il mare, la neve e il ghiaccio"]}]

    def voce(doc, es, testo, tipo):
        return {"doc": doc, "es": es, "testo": testo, "tipo": tipo, "argomento": testo}

    pezzi = [voce("V1", 1, "ieri io andare", "esercizio"), voce("V1", 1, "domani tu venire", "esercizio"), voce("V1", 1, "oggi lei partire", "esercizio"),
             voce("V1", 2, "Racconta la tua estate", "aperta"),
             voce("V1", 3, "Spiega il finale del libro", "aperta"), voce("V1", 3, "spiega il titolo del libro", "aperta"),
             voce("E1", 1, "la pioggia", "aperta"), voce("E1", 1, "il mare", "aperta"), voce("E1", 1, "la neve", "aperta")]
    tipi = {t["tipo"]: t["quota"] for t in schede.conta({"domande": pezzi}, documenti, esiti)["tipi_domanda"]}
    assert tipi == {"aperta": 0.8, "esercizio": 0.2}  # un esercizio, tre domande scritte e una a voce
    # Senza il numero dell'esercizio (risposte vecchie) si conta come prima.
    senza = [{k: v for k, v in d.items() if k != "es"} for d in pezzi]
    assert {t["tipo"]: t["quota"] for t in schede.conta({"domande": senza}, documenti, esiti)["tipi_domanda"]} == {"aperta": 0.67, "esercizio": 0.33}
