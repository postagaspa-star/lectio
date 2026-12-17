"""I disegni degli schemi (server 1.12.0, contratto 18.2): il modello dice che cosa disegnare, Lectio calcola dove. Mai più grafici
fatti con trattini e sbarre, mai scritte sovrapposte, e con una modifica si aggiunge un disegno senza toccare il testo."""

import copy
import json

import pytest

from app import disegni, pdf, schema_ripasso, tavole
from test_modifiche import modifica
from test_studio import crea_schema, firmato_su_ogni_pagina, materia_pronta, schema_pronto, studio_tutto

pagamento = pytest.mark.pagamento

CAMPIONI = {
    "rendimenti": {"forma": "curve", "asse_x": {"sigla": "N", "nome": "lavoratori impiegati"}, "asse_y": {"sigla": "y", "nome": "produzione di grano"}, "curve": [{"nome": "Produzione", "andamento": "cresce sempre meno"}], "gradini": True, "segni": [{"curva": "Produzione", "x": 2, "sigla_x": "N₁", "sigla_y": "y₁"}, {"curva": "Produzione", "x": 4, "sigla_x": "N₂", "sigla_y": "y₂"}, {"curva": "Produzione", "x": 6, "sigla_x": "N₃", "sigla_y": "y₃"}]},
    "mercato": {"forma": "curve", "asse_x": {"sigla": "Q", "nome": "quantità"}, "asse_y": {"sigla": "P", "nome": "prezzo"}, "curve": [{"nome": "Domanda", "andamento": "retta che scende"}, {"nome": "Offerta", "andamento": "retta che sale"}, {"nome": "Domanda nuova", "andamento": "retta che scende", "sposta": [2, 0]}], "incroci": [{"curve": ["Domanda", "Offerta"], "nome": "Equilibrio", "sigla_x": "Q₀", "sigla_y": "P₀"}, {"curve": ["Domanda nuova", "Offerta"], "nome": None, "sigla_x": "Q₁", "sigla_y": "P₁"}]},
    "malthus": {"forma": "curve", "asse_x": {"nome": "tempo"}, "asse_y": {"nome": "quantità"}, "curve": [{"nome": "Popolazione", "andamento": "cresce sempre di più"}, {"nome": "Risorse alimentari", "andamento": "retta che sale", "altezza": 5}], "incroci": [{"curve": ["Popolazione", "Risorse alimentari"], "nome": "Inizia la miseria"}]},
    "numeri": {"forma": "curve", "asse_x": {"nome": "anni"}, "asse_y": {"nome": "disoccupati (%)"}, "curve": [{"nome": "Stati Uniti", "punti": [[1929, 3.2], [1930, 8.7], [1931, 15.9], [1932, 23.6], [1933, 24.9], [1934, 21.7]]}]},
    "barre": {"forma": "barre", "unita": "%", "categorie": ["1929", "1930", "1931", "1932"], "serie": [{"nome": None, "valori": [3.2, 8.7, 15.9, 23.6]}]},
    "barre_lunghe": {"forma": "barre", "unita": "milioni di persone", "categorie": ["Agricoltura e allevamento", "Industria", "Servizi pubblici e privati"], "serie": [{"nome": "1951", "valori": [8.6, 5.8, 5.2]}, {"nome": "2001", "valori": [1.1, 6.8, 13.1]}]},
    "flusso": {"forma": "flusso", "nodi": [{"id": "a", "testo": "Crollo di Wall Street, 1929"}, {"id": "b", "testo": "Le banche falliscono"}, {"id": "c", "testo": "I risparmiatori perdono i depositi"}, {"id": "d", "testo": "Le imprese non ricevono più credito"}, {"id": "e", "testo": "Cala la domanda di beni"}, {"id": "f", "testo": "Disoccupazione di massa"}], "frecce": [{"da": "a", "a": "b"}, {"da": "b", "a": "c"}, {"da": "b", "a": "d"}, {"da": "c", "a": "e"}, {"da": "d", "a": "f"}, {"da": "e", "a": "f"}, {"da": "a", "a": "e", "testo": "panico"}]},
    "flusso_testi": {"forma": "flusso", "nodi": [{"id": "a", "testo": "Salario sopra la sussistenza"}, {"id": "b", "testo": "La popolazione cresce"}, {"id": "c", "testo": "Il cibo non basta"}], "frecce": [{"da": "a", "a": "b", "testo": "più figli"}, {"da": "b", "a": "c", "testo": "il cibo cresce più piano"}]},
    "ciclo3": {"forma": "ciclo", "voci": ["Denaro", "Merce e forza lavoro", "Più denaro di prima"]},
    "ciclo4": {"forma": "ciclo", "voci": ["Il salario sale sopra la sussistenza", "Nascono più figli e aumentano i lavoratori", "Troppi lavoratori: il salario scende", "La popolazione cala e i lavoratori diminuiscono"]},
    "ciclo5": {"forma": "ciclo", "voci": ["Espansione", "Boom", "Crisi", "Recessione", "Ripresa"]},
    "ciclo7": {"forma": "ciclo", "voci": ["Uno", "Due e qualcosa", "Tre", "Quattro", "Cinque", "Sei", "Sette"]},
    "scambi2": {"forma": "scambi", "nodi": [{"id": "f", "testo": "Famiglie"}, {"id": "i", "testo": "Imprese"}], "frecce": [{"da": "f", "a": "i", "testo": "lavoro"}, {"da": "i", "a": "f", "testo": "salari"}, {"da": "i", "a": "f", "testo": "beni e servizi"}, {"da": "f", "a": "i", "testo": "spesa per i consumi"}]},
    "scambi3": {"forma": "scambi", "nodi": [{"id": "p", "testo": "Proprietari terrieri"}, {"id": "s", "testo": "Classe sterile (artigiani)"}, {"id": "c", "testo": "Classe produttiva (contadini)"}], "frecce": [{"da": "c", "a": "p", "testo": "rendita per l'uso della terra"}, {"da": "p", "a": "c", "testo": "soldi per il grano"}, {"da": "p", "a": "s", "testo": "soldi per i manufatti"}, {"da": "s", "a": "c", "testo": "soldi per cibo e materie prime"}, {"da": "c", "a": "s", "testo": "soldi per gli attrezzi"}]},
    "scambi4": {"forma": "scambi", "nodi": [{"id": "f", "testo": "Famiglie"}, {"id": "i", "testo": "Imprese"}, {"id": "s", "testo": "Stato"}, {"id": "e", "testo": "Resto del mondo"}], "frecce": [{"da": "f", "a": "i", "testo": "consumi"}, {"da": "i", "a": "f", "testo": "redditi"}, {"da": "f", "a": "s", "testo": "imposte"}, {"da": "s", "a": "i", "testo": "spesa pubblica"}, {"da": "i", "a": "e", "testo": "esportazioni"}, {"da": "e", "a": "f", "testo": "importazioni"}]},
    "albero": {"forma": "albero", "radice": {"testo": "Sistemi economici", "figli": [{"testo": "Liberista", "figli": [{"testo": "Proprietà privata dei mezzi di produzione"}, {"testo": "Decide il mercato"}]}, {"testo": "Collettivista", "figli": [{"testo": "Proprietà dello Stato"}, {"testo": "Decide il piano"}]}, {"testo": "Misto", "figli": [{"testo": "Convivono pubblico e privato"}]}]}},
    "albero6": {"forma": "albero", "radice": {"testo": "Il pensiero economico", "figli": [{"testo": "Mercantilismo", "figli": []}, {"testo": "Fisiocrazia", "figli": []}, {"testo": "Scuola classica", "figli": []}, {"testo": "Marxismo", "figli": []}, {"testo": "Scuola neoclassica", "figli": []}, {"testo": "Keynesismo", "figli": []}]}},
    "piramide": {"forma": "piramide", "voci": [{"testo": "Re", "nota": "possiede tutta la terra"}, {"testo": "Grandi feudatari", "nota": "duchi, conti e marchesi"}, {"testo": "Cavalieri", "nota": None}, {"testo": "Contadini e servi della gleba", "nota": "lavorano la terra e danno una parte del raccolto"}]},
    "tempo": {"forma": "tempo", "voci": [{"quando": "1758", "cosa": "Quesnay pubblica il Tableau économique"}, {"quando": "1776", "cosa": "Smith pubblica La ricchezza delle nazioni"}, {"quando": "1817", "cosa": "Ricardo pubblica i Principi di economia politica e della tassazione"}, {"quando": "1867", "cosa": "Marx pubblica il primo libro del Capitale"}]},
    "tempo_lungo": {"forma": "tempo", "voci": [{"quando": "XVII-XVIII secolo", "cosa": "Mercantilismo"}, {"quando": "Metà del Settecento", "cosa": "Fisiocrazia in Francia"}, {"quando": "Ottocento", "cosa": "Marxismo"}]},
}


RENDIMENTI = {"titolo": "Rendimenti decrescenti", "didascalia": "Aumentando N aumenta anche y, ma sempre meno: y2 y3 è più corto di y1 y2.",
              **CAMPIONI["rendimenti"]}
CAUSE = {"titolo": "Perché nasce il principato", "didascalia": "Due cause portano allo stesso punto.", "forma": "flusso",
         "nodi": [{"id": "a", "testo": "Guerre civili"}, {"id": "b", "testo": "Senato debole"}, {"id": "c", "testo": "Principato"}],
         "frecce": [{"da": "a", "a": "c"}, {"da": "b", "a": "c"}]}


def disegni_di(d: dict) -> list[tuple[int, dict]]:
    return [(s["n"], b) for s in d["contenuto"]["sezioni"] for b in s["blocchi"] if b["tipo"] == "disegno"]


def senza_disegni(d: dict) -> list[dict]:
    return [{**s, "blocchi": [b for b in s["blocchi"] if b["tipo"] != "disegno"]} for s in d["contenuto"]["sezioni"]]


def scritte(t: dict) -> str:
    return " ".join(s[3] for s in t["segni"] if s[0] == "t")


# --------------------------------------------------------------------------- dove va ogni cosa

@pytest.mark.parametrize("nome", CAMPIONI)
def test_ogni_disegno_sta_nei_bordi_senza_scritte_sovrapposte(nome):
    d, guaio = disegni.pulisci({"titolo": "Prova", "didascalia": None, **copy.deepcopy(CAMPIONI[nome])})
    assert guaio is None
    pdf._font()
    for larga, misura in ((tavole.LARGA, None), (tavole.STRETTA, None), (tavole.LARGA, pdf._misura_pdf)):
        t = tavole.tavola(d["disegno"], larga, misura) if misura else tavole.tavola(d["disegno"], larga)
        assert tavole.difetti(t) == [], (nome, larga)
        assert t["w"] == larga and t["h"] > 60
    json.dumps(disegni.con_tavole({"sezioni": [{"blocchi": [disegni.blocco(1, d)]}]}))


@pytest.mark.parametrize("formula, pezzi", [("1/x", 2), ("x^2-4", 1), ("sqrt(x)", 1)])
def test_le_funzioni_si_interrompono_dove_non_esistono(formula, pezzi):
    d, guaio = disegni.pulisci({"titolo": "Funzione", "forma": "curve", "asse_x": {"sigla": "x"}, "asse_y": {"sigla": "y"},
                                "curve": [{"nome": f"y = {formula}", "formula": formula, "da": -5, "a": 5}]})
    assert guaio is None
    t = tavole.tavola(d["disegno"], tavole.STRETTA)
    assert tavole.difetti(t) == [] and sum(s[0] == "p" and s[-1].startswith("linea") for s in t["segni"]) == pezzi


def test_seno_e_coseno_fra_zero_e_due_pi_greco_sono_in_radianti():
    d, _ = disegni.pulisci({"titolo": "Onde", "forma": "curve", "asse_x": {"nome": "x"}, "asse_y": {"nome": "y"},
                            "curve": [{"nome": "seno", "formula": "sin(x)", "da": 0, "a": 6.2832}]})
    valori = [p[1] for p in d["disegno"]["curve"][0]["punti"]]
    assert max(valori) == 1 and min(valori) == -1 and abs(valori[-1]) < 0.001
    gradi, _ = disegni.pulisci({"titolo": "Onde", "forma": "curve", "asse_x": {"nome": "gradi"}, "asse_y": {"nome": "y"},
                                "curve": [{"nome": "seno", "formula": "sin(x)", "da": 0, "a": 360}]})
    assert max(p[1] for p in gradi["disegno"]["curve"][0]["punti"]) == 1


def test_una_parola_lunga_si_spezza_sul_suo_trattino():
    righe = tavole.a_capo("Imprenditori-capitalisti", 90, 13, 600)
    assert righe == ["Imprenditori-", "capitalisti"]
    assert "".join(r.rstrip("-") for r in tavole.a_capo("precipitevolissimevolmente", 60, 13, 600)) == "precipitevolissimevolmente"


def test_la_curva_dei_rendimenti_ha_gli_elementi_del_libro():
    d, guaio = disegni.pulisci(copy.deepcopy(RENDIMENTI))
    assert guaio is None
    assert d["didascalia"].endswith("y₂ y₃ è più corto di y₁ y₂.")  # i pedici come nella figura
    for larga in (tavole.LARGA, tavole.STRETTA):
        t = tavole.tavola(d["disegno"], larga)
        for s in ("N₁", "N₂", "N₃", "y₁", "y₂", "y₃", "Produzione", "lavoratori impiegati"):
            assert s in scritte(t)
        salti = [abs(s[4] - s[2]) for s in t["segni"] if s[0] == "l" and s[-1] == "salto"]
        assert len(salti) == 2 and salti[0] > salti[1]  # ogni aumento è più piccolo di quello prima
    parole = disegni.a_parole(disegni.blocco(1, d))
    assert "cresce sempre meno" in parole and "lavoratori impiegati" in parole


# --------------------------------------------------------------------------- che cosa scrive il modello

def test_i_grafici_fatti_con_i_caratteri_spariscono_dal_testo():
    vero = ("Nel grafico N indica i lavoratori impiegati e y la produzione. Ogni aumento successivo è meno rapido. "
            "y ↑ | ______ | ___/ | ___/ | __/ | __/ |__/ +----------------------→ N")
    assert disegni.senza_caratteri(vero) == "Nel grafico N indica i lavoratori impiegati e y la produzione. Ogni aumento successivo è meno rapido."
    assert schema_ripasso._formula(vero).endswith("è meno rapido.")
    for buono in ("Augusto → Tiberio → Caligola", "La domanda scende: prezzo ↑, quantità ↓", "Dal 1914 - 1918 e/o dopo", "a | b", "x = -3 + 2"):
        assert disegni.senza_caratteri(buono) == buono


@pytest.mark.parametrize("cambia, parola", [
    ({"forma": "torta"}, "forma"), ({"titolo": ""}, "titolo"), ({"curve": []}, "curve"),
    ({"curve": [{"nome": "Produzione", "andamento": "fa le capriole"}]}, "andamento"),
    ({"segni": [{"curva": "Produzione", "x": 12, "sigla_x": "N₁"}]}, "x = 12"),
])
def test_un_disegno_sbagliato_si_rimanda_indietro_con_il_perche(cambia, parola):
    fatto, guaio = disegni.pulisci({**copy.deepcopy(RENDIMENTI), **cambia})
    assert fatto is None and parola in guaio


def test_i_numeri_che_il_libro_non_dice_non_si_disegnano():
    d = {"titolo": "Disoccupati", "didascalia": None, **copy.deepcopy(CAMPIONI["barre"])}
    assert disegni.pulisci(d, "Nel 1929 erano il 3,2%, nel 1930 l'8,7%, nel 1931 il 15,9% e nel 1932 il 23,6%.")[1] is None
    assert "23,6" in disegni.pulisci(d, "Nel 1929 erano il 3,2%, nel 1930 l'8,7% e nel 1931 il 15,9%.")[1]


def test_una_fila_semplice_va_bene_solo_se_la_chiede_lo_studente():
    fila = {**CAUSE, "frecce": [{"da": "a", "a": "b"}, {"da": "b", "a": "c"}]}
    assert disegni.pulisci(fila)[1] is None
    assert "fila" in disegni.pulisci(fila, fila=False)[1]
    assert disegni.pulisci(CAUSE, fila=False)[1] is None


def test_quando_e_quanti():
    q = disegni.quanti
    assert (q("essenziale", ""), q("completo", None), q("approfondito", "")) == (2, 4, 6)
    assert q("completo", "senza disegni") == 0
    for si in ("Aggiungi in fondo un grafico sulla legge dei rendimenti decrescenti", "fammi un diagramma delle classi", "metti più disegni"):
        assert disegni.chiesti(si), si
    for no in ("Aggiungi le date", "Più semplice", "metti la cartina dell'Impero", "spiega meglio la geografia"):
        assert not disegni.chiesti(no), no


# --------------------------------------------------------------------------- schemi nuovi

@pagamento
def test_uno_schema_nuovo_nasce_con_i_disegni(client, auth, servizi, server):
    server.disegni = [{"parte": 1, "dopo": 1, "fonti": [], **CAUSE}, {"parte": 99, "dopo": 1, **CAUSE}]
    _, d = schema_pronto(client, auth, servizi)
    trovati = disegni_di(d)
    assert [(n, b["n"], b["titolo"]) for n, b in trovati] == [(1, 1, "Perché nasce il principato")]
    b = trovati[0][1]
    assert set(b["tavole"]) == {"larga", "stretta"} and "Guerre civili → Principato" in b["parole"]
    testi = [x for x in d["contenuto"]["sezioni"][0]["blocchi"] if x["tipo"] != "immagine"]
    assert testi[1]["tipo"] == "disegno"  # dopo il primo blocco
    assert len(server.richieste_disegni) == 1 and d["contenuto"]["sezioni"][0]["titolo"] in server.richieste_disegni[0]
    # Le tavole si calcolano quando si legge: nel database ci sono solo i dati.
    from app import db
    with db.aperta(servizi.settings.db_path) as conn:
        scritto = conn.execute("SELECT contenuto FROM schemi WHERE id = ?", (d["id"],)).fetchone()[0]
    assert "tavole" not in scritto and "Guerre civili" in scritto
    # Chi legge lo schema a parole (riassunti, mappe) non trova il disegno, che ripete il testo.
    assert "Guerre civili" not in schema_ripasso.testo_a_righe(d["contenuto"]["sezioni"][0])
    assert "[Disegno 1: Perché nasce il principato]" in schema_ripasso.testo_a_righe(d["contenuto"]["sezioni"][0], con_disegni=True)
    r = client.get(f"/api/schemi/{d['id']}/pdf", headers=auth)
    assert r.status_code == 200
    firmato_su_ogni_pagina(r.content)


# --------------------------------------------------------------------------- Economia: almeno due grafici

SEZIONI = [{"n": n, "titolo": f"Parte {n}", "blocchi": [{"tipo": "paragrafo", "titolo": None, "testo": "Il salario sale e la popolazione cresce.",
                                                         "fonti": []}]} for n in (1, 2, 3)]


def propone(risposte: list, materia: str, massimo: int = 4) -> tuple[list[dict], list[str], list[str]]:
    """`risposte`: che cosa dà il modello a ogni richiesta, con la correzione come fa ai.chiedi_json."""
    chieste = []

    def chiedi(compito, messaggi, valida, max_token, cosa, dati):
        chieste.append(messaggi[1]["content"])
        for _ in range(2):
            o = copy.deepcopy(risposte.pop(0))
            if not valida(o):
                return o
        raise AssertionError("due risposte sbagliate")

    fatti, avvisi = disegni.proponi(chiedi, argomento="I salari", materia=materia, sezioni=SEZIONI, massimo=massimo, indicazioni=None,
                                    brani=[], foto=[])
    return fatti, avvisi, chieste


def grafico(titolo: str, parte: int = 1) -> dict:
    return {"parte": parte, "dopo": 1, "titolo": titolo, "forma": "curve", "asse_x": {"nome": "salario"}, "asse_y": {"nome": "popolazione"},
            "curve": [{"nome": titolo, "andamento": "retta che sale"}]}


def test_quali_materie_hanno_i_grafici_obbligatori():
    m = disegni.grafici_minimi
    assert [m(x) for x in ("Economia", "economia politica", "Scienze economiche", "Economia aziendale")] == [(2, False)] * 4
    assert m("Diritto ed Economia") == (2, True)  # decide l'argomento dello schema
    assert [m(x) for x in ("Diritto", "Storia", "Scienze Umane", None)] == [(0, False)] * 4


def test_in_economia_i_due_grafici_sono_obbligatori():
    cause = {"parte": 2, "dopo": 1, **CAUSE}
    # Il primo giro ne ha uno solo: si rimanda indietro con il perché, e nel secondo ci sono tutti e due.
    fatti, avvisi, chieste = propone([{"disegni": [cause, grafico("Uno")]}, {"disegni": [cause, grafico("Uno"), grafico("Due", 2)]}], "Economia")
    assert sorted(x["pulito"]["titolo"] for x in fatti) == ["Due", "Perché nasce il principato", "Uno"] and avvisi == []
    assert len(chieste) == 1 and "obbligatorio" in chieste[0] and '"economia"' not in chieste[0]
    # Non bastava: ancora una richiesta, solo per il grafico che manca; passa anche con il posto pieno.
    fatti, avvisi, chieste = propone([{"disegni": [grafico("Uno")]}] * 2 + [{"disegni": [grafico("Due", 3)]}], "Economia", massimo=2)
    assert [x["pulito"]["titolo"] for x in fatti] == ["Uno", "Due"] and avvisi == []
    assert len(chieste) == 2 and "Adesso servono solo grafici" in chieste[1] and "Uno" in chieste[1]
    # Se proprio non ci sono, lo schema esce e lo dice.
    fatti, avvisi, _ = propone([{"disegni": [grafico("Uno")]}] * 2 + [{"disegni": []}] * 2, "Economia")
    assert len(fatti) == 1 and avvisi == ["Ho fatto solo 1 grafico: nei documenti non ho trovato altro da mettere su un grafico."]


def test_i_grafici_obbligatori_passano_prima_degli_altri_disegni():
    tanti = [{"parte": n, "dopo": 1, **CAUSE, "titolo": f"Cause {n}"} for n in (1, 2, 3)]
    fatti, _, _ = propone([{"disegni": [*tanti, grafico("Uno"), grafico("Due", 2)]}], "Economia", massimo=3)
    assert [x["pulito"]["titolo"] for x in fatti] == ["Uno", "Due", "Cause 1"]


def test_in_una_materia_mista_decide_l_argomento_e_in_diritto_niente():
    fatti, avvisi, chieste = propone([{"economia": False, "disegni": []}], "Diritto ed Economia")
    assert (fatti, avvisi) == ([], []) and '"economia": true' in chieste[0] and len(chieste) == 1
    fatti, avvisi, _ = propone([{"economia": True, "disegni": []}, {"economia": True, "disegni": [grafico("Uno"), grafico("Due", 2)]}],
                               "Diritto ed Economia")
    assert len(fatti) == 2 and avvisi == []
    fatti, avvisi, chieste = propone([{"disegni": []}], "Diritto")
    assert (fatti, avvisi) == ([], []) and "obbligatorio" not in chieste[0] and "assi, cioè" not in chieste[0]


@pagamento
def test_senza_disegni_se_non_li_vuole_o_se_non_vengono(client, auth, servizi, server):
    server.disegni = [{"parte": 1, "dopo": 1, "fonti": [], **CAUSE, "forma": "torta"}]
    m, d = schema_pronto(client, auth, servizi)
    assert d["stato"] == "pronto" and disegni_di(d) == []
    prima = len(server.richieste_disegni)
    s = crea_schema(client, auth, m["id"], indicazioni="senza disegni")
    studio_tutto(servizi)
    assert client.get(f"/api/schemi/{s['id']}", headers=auth).json()["stato"] == "pronto"
    assert len(server.richieste_disegni) == prima


# --------------------------------------------------------------------------- modifiche

@pagamento
def test_un_grafico_chiesto_dopo_si_aggiunge_senza_toccare_il_testo(client, auth, servizi, server):
    """Il caso del 17/12/2026: lo schema di Diritto finì con un grafico fatto di trattini dentro un paragrafo."""
    _, d = schema_pronto(client, auth, servizi)
    richiesta = "Aggiungi in fondo un grafico sulla legge dei rendimenti decrescenti"
    server.piano_modifica = {"parti": [{"n": 1, "azione": "riscrivi", "compito": "Aggiungi un grafico della curva", "unisci": []}], "nota": None,
                             "disegni": [{"n": 1, "azione": "aggiungi", "quale": None, "che_cosa": "La curva della produzione"}]}
    server.disegno = copy.deepcopy(RENDIMENTI)
    prima = len(server.richieste_modifica)
    m = modifica(client, auth, "schema", d["id"], richiesta, [1])
    studio_tutto(servizi)
    m = client.get(f"/api/modifiche/{m['id']}", headers=auth).json()
    assert m["stato"] == "pronta" and m["cambiate"] == [1] and "Ho disegnato «Rendimenti decrescenti»." in m["nota"]
    assert len(server.richieste_modifica) == prima  # nessuna parte riscritta
    dopo = client.get(f"/api/schemi/{d['id']}", headers=auth).json()
    assert senza_disegni(dopo) == senza_disegni(d)
    assert [(n, b["n"], b["titolo"]) for n, b in disegni_di(dopo)] == [(1, 1, "Rendimenti decrescenti")]
    assert "La curva della produzione" in server.richieste_disegni[-1]
    # Cambiarlo: il modello vede com'è adesso e il numero resta.
    server.piano_modifica = {"parti": [], "nota": None, "disegni": [{"n": 1, "azione": "cambia", "quale": 1, "che_cosa": "Titolo più corto"}]}
    server.disegno = {**copy.deepcopy(RENDIMENTI), "titolo": "Rendimenti"}
    m = modifica(client, auth, "schema", d["id"], "Nel disegno «Rendimenti decrescenti» accorcia il titolo", [1])
    studio_tutto(servizi)
    assert "cresce sempre meno" in server.richieste_disegni[-1].split("Com'è adesso")[1][:900]
    dopo = client.get(f"/api/schemi/{d['id']}", headers=auth).json()
    assert [(b["n"], b["titolo"]) for _, b in disegni_di(dopo)] == [(1, "Rendimenti")]
    # Se si riscrive il testo della parte, il disegno resta.
    server.piano_modifica = None
    modifica(client, auth, "schema", d["id"], "Aggiungi le date", [1])
    studio_tutto(servizi)
    dopo = client.get(f"/api/schemi/{d['id']}", headers=auth).json()
    assert [(b["n"], b["titolo"]) for _, b in disegni_di(dopo)] == [(1, "Rendimenti")]
    # Toglierlo con una richiesta, oppure dai tre puntini.
    server.piano_modifica = {"parti": [], "nota": None, "disegni": [{"n": 1, "azione": "togli", "quale": 1, "che_cosa": ""}]}
    modifica(client, auth, "schema", d["id"], "Togli il grafico", [1])
    studio_tutto(servizi)
    assert disegni_di(client.get(f"/api/schemi/{d['id']}", headers=auth).json()) == []
    indietro = client.post(f"/api/schemi/{d['id']}/scambia-versione", headers=auth).json()
    assert len(disegni_di(indietro)) == 1
    r = client.delete(f"/api/schemi/{d['id']}/disegni/1", headers=auth)
    assert r.status_code == 200 and disegni_di(r.json()) == []
    assert client.delete(f"/api/schemi/{d['id']}/disegni/1", headers=auth).status_code == 404


@pagamento
def test_se_il_disegno_non_viene_lo_schema_resta_com_era(client, auth, servizi, server):
    _, d = schema_pronto(client, auth, servizi)
    server.piano_modifica = {"parti": [], "nota": None, "disegni": [{"n": 2, "azione": "aggiungi", "quale": None, "che_cosa": "Un grafico"}]}
    m = modifica(client, auth, "schema", d["id"], "Aggiungi un grafico", [2])
    studio_tutto(servizi)
    m = client.get(f"/api/modifiche/{m['id']}", headers=auth).json()
    assert m["stato"] == "errore" and "non mi è venuto bene" in m["errore"]
    assert client.get(f"/api/schemi/{d['id']}", headers=auth).json()["contenuto"] == d["contenuto"]
    server.disegno = copy.deepcopy(RENDIMENTI)  # con Riprova si rifà solo il disegno
    client.post(f"/api/modifiche/{m['id']}/riprova", headers=auth)
    studio_tutto(servizi)
    assert len(disegni_di(client.get(f"/api/schemi/{d['id']}", headers=auth).json())) == 1


@pagamento
def test_correzione_a_mano_tiene_il_disegno_e_cambia_solo_le_parole(client, auth, servizi, server):
    server.disegni = [{"parte": 1, "dopo": 1, "fonti": [], **CAUSE}]
    _, d = schema_pronto(client, auth, servizi)
    c = copy.deepcopy(d["contenuto"])
    b = next(b for b in c["sezioni"][0]["blocchi"] if b["tipo"] == "disegno")
    b.update(titolo="Le cause", didascalia="Due cause.", disegno={"forma": "torta"})
    b.pop("tavole"), b.pop("parole")
    r = client.put(f"/api/schemi/{d['id']}/testo", json={"titolo": d["titolo"], "contenuto": c}, headers=auth)
    assert r.status_code == 200, r.text
    (_, nuovo), = disegni_di(r.json())
    assert (nuovo["titolo"], nuovo["didascalia"], nuovo["disegno"]["forma"]) == ("Le cause", "Due cause.", "flusso")
    assert "tavole" in nuovo


def test_in_prova_non_si_spende(client, auth, servizi):
    m = materia_pronta(client, auth, servizi)
    s = crea_schema(client, auth, m["id"])
    studio_tutto(servizi)
    assert disegni_di(client.get(f"/api/schemi/{s['id']}", headers=auth).json()) == []
