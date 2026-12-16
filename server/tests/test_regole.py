"""Le regole del prof sono generali: niente argomenti delle verifiche lette (contratto 5.1, server 1.6.7). Andrea,
16/12/2026: "l'AI estrae dalle verifiche non delle regole generali, ma i concetti specifici"."""

import json

import pytest

from aiuti import aggiungi_testo, crea_materia, sfondo_tutto
from app import prompt, prompt_studio, regole
from app import scheda as schede

pagamento = pytest.mark.pagamento

VERIFICA = """Verifica di storia
1) Leggi il brano di Robespierre e spiega perché, secondo l'autore, il Terrore difende la Rivoluzione francese.
2) Elenca le cause della Rivoluzione francese in dieci righe. [4 punti]
3) Segna sulla linea del tempo la presa della Bastiglia e motiva la scelta.
TOT 20 pt"""
VISTI = ["Rivoluzione francese", "Terrore", "Robespierre", "presa della Bastiglia"]


def _punto(frase, prova):
    return {"frase": frase, "prova": prova}


SPECIFICO = {
    "argomenti_visti": VISTI,
    "verifiche": {
        "struttura": [_punto("Chiede le cause della rivoluzione francese.", "Elenca le cause della Rivoluzione francese"),
                      _punto("Alla fine una linea del tempo da completare", "Segna sulla linea del tempo")],
        "contesto": [_punto("Parte da un brano scritto da Robespierre.", "Leggi il brano di Robespierre")],
        "consegne": ["Elenca le cause della Rivoluzione francese in dieci righe.", "Leggi il brano di … e spiega perché, secondo l'autore, …"],
        "richieste": [_punto("Motivare la scelta", "motiva la scelta")], "totale": 20},
    "interrogazioni": None,
}
GENERALE = {
    "argomenti_visti": ["Bastiglia"],
    "verifiche": {
        "struttura": [_punto("Chiede le cause di un evento, in dieci righe", "Elenca le cause della Rivoluzione francese"),
                      _punto("Alla fine una linea del tempo da completare", "Segna sulla linea del tempo")],
        "contesto": [_punto("Parte da un brano breve di un protagonista", "Leggi il brano di Robespierre")],
        "consegne": ["Elenca le cause della [...] in dieci righe.", "Leggi il brano di … e spiega perché, secondo l'autore, …"],
        "richieste": [_punto("Motivare la scelta", "motiva la scelta")], "totale": 20},
    "interrogazioni": None,
}
DOMANDE = {"domande": [{"doc": "V1", "testo": "Elenca le cause della Rivoluzione francese in dieci righe.", "tipo": "aperta",
                        "argomento": "Rivoluzione francese"}],
           "cosa_corregge": [], "cosa_premia": [], "lunghezza_risposte": None, "consigli": []}


def test_una_regola_non_nomina_gli_argomenti():
    assert regole.nominati("Chiede le cause delle rivoluzioni francesi", VISTI) == ["Rivoluzione francese"]  # anche al plurale
    assert regole.nominati("Chiede di situare una presa di posizione", VISTI) == []  # solo una parte dell'argomento: passa
    assert regole.nominati("Chiede le cause della Rivoluzione francese", VISTI) == ["Rivoluzione francese"]
    assert regole.nominati("Chiede le cause di un evento", VISTI) == []
    assert regole.nominati("Chiede il rapporto tra le densità", ["densita"]) == ["densita"]
    # Le parole del modo di chiedere non sono argomenti, anche se l'AI le mette nell'elenco.
    assert regole.nominati("Una tabella da completare e un brano da leggere", ["tabella", "brano", "Analisi del testo"]) == []
    assert regole.nominati("ILLUSTRA IL RAGIONAMENTO: motiva i passaggi logici.", ["ragionamento logico"]) == []
    # I nomi propri che vengono dai documenti, anche se non sono nell'elenco; l'inizio di frase non conta.
    assert regole.nominati("Fa raccontare un'uscita a Lisbona", [], "Racconta l'uscita a Lisbona") == ["Lisbona"]
    assert regole.nominati("Racconta un'uscita. Elenca i fatti", [], "Racconta l'uscita a Lisbona. Elenca") == []


def test_consegne_con_il_segnaposto():
    assert regole.con_segnaposto("Spiega [...] e ... in breve") == "Spiega … e … in breve"
    assert regole.con_segnaposto("Qual è la … di … … ? Scrivi il risultato dell' … (in [...] ).") == "Qual è la … di …? Scrivi il risultato dell'… (in …)."
    assert regole.con_segnaposto("…: spiega perché … : …") == "Spiega perché …"
    assert regole.con_segnaposto("Traduci le frasi (...)") == "Traduci le frasi"
    assert regole.pezzi("Spiega perché, secondo l'autore, …") == ["Spiega perché, secondo l'autore,"]
    assert regole.pezzi("Descrivi …") == []  # tolto l'argomento non dice più come chiede
    documenti = [{"id": "V1", "tipo": "verifica", "titolo": "Verifica", "testo": VERIFICA}]
    m = {"argomenti_visti": VISTI, "verifiche": {"consegne": [
        "Elenca le cause della ... in dieci righe.", "Elenca le cause della Rivoluzione francese in dieci righe.",
        "Confronta con parole tue … e …", "Descrivi …"]}}
    v = schede.modulo_da(m, documenti, [])["verifiche"]
    assert v["consegne"] == ["Elenca le cause della … in dieci righe."]  # le altre: con l'argomento, inventata, vuota


@pagamento
def test_le_voci_con_l_argomento_si_riscrivono_una_volta(client, auth, servizi, server):
    m = crea_materia(client, auth, "Storia", "Bianchi")
    aggiungi_testo(client, auth, m["id"], VERIFICA, tipo="verifica")
    server.scheda_forzata, server.modulo_forzato = DOMANDE, [SPECIFICO, GENERALE]
    sfondo_tutto(servizi)
    s = client.get(f"/api/materie/{m['id']}/scheda", headers=auth).json()
    v = s["verifiche"]
    assert v["struttura"] == "Chiede le cause di un evento, in dieci righe.\nAlla fine una linea del tempo da completare."
    assert v["contesto"] == "Parte da un brano breve di un protagonista."
    assert v["consegne"] == ["Elenca le cause della … in dieci righe.", "Leggi il brano di … e spiega perché, secondo l'autore, …"]
    assert v["punti_totali"] == 20
    assert [a["nome"] for a in s["argomenti"]] == ["Rivoluzione francese"]  # nella pagina gli argomenti restano
    chieste = [d["messages"] for p, d in server.chiamate if p == "/v1/chat/completions"
               and "Descrivi come fa le verifiche" in d["messages"][1]["content"]]
    assert len(chieste) == 2 and "nomina Rivoluzione francese" in chieste[1][-1]["content"]
    # Le voci già generali non sono tra quelle da riscrivere.
    assert "linea del tempo da completare" not in chieste[1][-1]["content"]


@pagamento
def test_quello_che_resta_specifico_non_entra(client, auth, servizi, server):
    m = crea_materia(client, auth, "Storia", "Bianchi")
    aggiungi_testo(client, auth, m["id"], VERIFICA, tipo="verifica")
    server.scheda_forzata, server.modulo_forzato = DOMANDE, SPECIFICO  # anche la seconda volta
    sfondo_tutto(servizi)
    v = client.get(f"/api/materie/{m['id']}/scheda", headers=auth).json()["verifiche"]
    assert v["struttura"] == "Alla fine una linea del tempo da completare." and v["contesto"] == ""
    assert v["richieste"] == ["Motivare la scelta"]
    assert "Rivoluzione" not in json.dumps(v) and "Robespierre" not in json.dumps(v)
    # Quello che scrive Andrea a mano resta com'è, anche se nomina un argomento.
    r = client.put(f"/api/materie/{m['id']}/scheda", json={"verifiche": {"contesto": "Spesso la Rivoluzione francese."}}, headers=auth)
    assert r.json()["verifiche"]["contesto"] == "Spesso la Rivoluzione francese."


def test_gli_argomenti_vecchi_entrano_solo_se_c_entrano():
    scheda = {**schede.vuota(), "argomenti": [{"nome": "Rivoluzione francese", "volte": 2, "esempio": "Elenca le cause"},
                                              {"nome": "Congresso di Vienna", "volte": 1, "esempio": ""}]}
    libro = [{"id": "B1", "tipo": "libro", "testo": "Nel Congresso che si tenne a Vienna le potenze ridisegnarono l'Europa."},
             {"id": "V1", "tipo": "verifica", "testo": VERIFICA}]
    ora = regole.adatta(scheda, "La Restaurazione", "", libro)
    assert [a["nome"] for a in ora["argomenti"]] == ["Congresso di Vienna"]  # la verifica vecchia non fa testo
    assert len(scheda["argomenti"]) == 2  # la scheda vera non cambia
    assert len(regole.adatta(scheda, "La Rivoluzione francese e il Congresso di Vienna")["argomenti"]) == 2
    # Con tutto il materiale della materia (niente file scelti) decide solo il titolo.
    assert regole.adatta(scheda, "La Restaurazione")["argomenti"] == []
    assert [a["nome"] for a in regole.adatta(scheda, "Il Congresso e le sue conseguenze")["argomenti"]] == ["Congresso di Vienna"]
    testo = prompt.scheda_in_parole(ora)
    assert "Congresso di Vienna" in testo and "Rivoluzione" not in testo and "tornano spesso" not in testo
    assert regole.adatta(None, "x") is None
    lettura = {"argomento": "La Restaurazione", "indicazioni": "", "materia": {"nome": "Storia", "prof": ""}, "evento": None,
               "scheda": ora, "brani": libro[:1], "durata_min": 10, "da_ripassare": None}
    sim = prompt_studio.messaggi_simulata(lettura, 30, 5)
    assert "Rivoluzione" not in sim[1]["content"] and prompt.REGOLA_ALTRI_ARGOMENTI in sim[1]["content"]
    assert prompt.REGOLA_ALTRI_ARGOMENTI in prompt.messaggi_piano(lettura, 3, 4, 3.0)[0]["content"]
    assert "Rivoluzione" not in prompt_studio.messaggi_correzione_simulata([], scheda)[1]["content"]


@pagamento
@pytest.mark.parametrize("scelto", [False, True])
def test_prova_su_un_argomento_nuovo(client, auth, servizi, server, scelto):
    """Con tutto il materiale o con il file scelto, a chi prepara la prova non arriva l'argomento della verifica vecchia."""
    m = crea_materia(client, auth, "Storia", "Bianchi")
    aggiungi_testo(client, auth, m["id"], VERIFICA, tipo="verifica")
    aggiungi_testo(client, auth, m["id"], "La Rivoluzione francese comincia nel 1789 con gli Stati generali.", tipo="libro")
    nuovo = aggiungi_testo(client, auth, m["id"], "La Restaurazione riporta sul trono i sovrani di prima.", tipo="libro")
    server.scheda_forzata, server.modulo_forzato = DOMANDE, GENERALE
    sfondo_tutto(servizi)
    corpo = {"materia_id": m["id"], "argomento": "La Restaurazione", "minuti": 30}
    if scelto:
        corpo["materiali"] = [nuovo["id"]]
    assert client.post("/api/simulate", json=corpo, headers=auth).status_code in (200, 201)
    for _ in range(20):
        if servizi.lavoro.passo_studio() != "fatto":
            break
    chiesta = next(c["messages"][-1]["content"] for p, c in server.chiamate if p == "/v1/chat/completions"
                   and "verifica di prova da 30 minuti" in c["messages"][-1]["content"])
    del_prof = chiesta.rsplit("<scheda>\n", 1)[1].split("</scheda>")[0]
    assert "Chiede le cause di un evento" in del_prof and "Rivoluzione" not in del_prof


def test_le_istruzioni_chiedono_regole_generali():
    testo = prompt.messaggi_modulo({"nome": "Storia", "prof": None}, [], [])[1]["content"]
    assert "mai DI CHE COSA parlava quella verifica" in testo and '"argomenti_visti"' in testo
    assert "un esempio preso dai documenti" not in testo
    assert "è una regola che vale anche per la prossima verifica" in prompt.messaggi_scheda({"nome": "Storia", "prof": None}, [], [])[1]["content"]
