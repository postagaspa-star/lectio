"""Una foto per ogni opera, scheda, autore… (1.13.0, richiesta di Andrea del 17/12: lo schema 22 ne aveva 3 su 18 parti)."""
import pytest

from app import cartine, prompt_studio, schema_ripasso
from test_cartine import immagini_di, senza_immagini
from test_modifiche import modifica
from test_studio import schema_pronto, studio_tutto

pagamento = pytest.mark.pagamento

AUGUSTO = {"sezione": 1, "soggetto": "Augusto", "ricerca": "Augustus Prima Porta Vatican"}
SENATO = {"sezione": 2, "soggetto": "Senato", "ricerca": "Curia Iulia Rome"}
LEGIONI = {"sezione": 2, "soggetto": "Legioni", "ricerca": "Roman legion Trajan column"}


@pytest.mark.parametrize("testo, quante", [
    ("Descrivi bene le opere, come se le avessi davanti. Metti un'immagine per ogni opera. Se sugli appunti non ci sono, usa il libro", 1),
    ("una foto per scheda", 1), ("Voglio una foto a capitolo", 1), ("1 foto per ogni parte", 1), ("un’immagine per ciascuna opera", 1),
    ("due foto per ogni autore", 2), ("3 immagini per scheda", 3), ("Per ogni opera metti una bella foto", 1),
    ("una scheda per ogni opera, con un'immagine", 1), ("ogni capitolo deve avere la sua foto", 1), ("metti le foto di tutte le statue", 1),
    ("fai una scheda per opera e metti una foto per ognuna", 1),
    ("Metti 16 foto, una per ogni opera. Insisti su date e nomi", 1), ("16 foto per ogni opera", 1), ("molte foto, almeno due per ogni opera", 2),
    ("Tutto questo basato sulle foto del libro che hai", 0), ("", 0), (None, 0), ("12 immagini", 0), ("tante foto", 0), ("una foto del Colosseo", 0), ("senza foto, una scheda per ogni opera", 0),
    ("guarda le foto di tutte le pagine", 0), ("una foto a parte", 0), ("una cartina per ogni guerra", 0), ("una scheda per ogni opera", 0),
])
def test_quante_per_ognuna(testo, quante):
    assert cartine.foto_per_ognuna(testo) == quante


def test_quante_immagini_segue_le_parti():
    q = schema_ripasso.quante_immagini
    assert q("completo", "Metti un'immagine per ogni opera", 18) == 18 and q("completo", "due foto per scheda", 30) == 40
    assert q("completo", "Metti un'immagine per ogni opera") == 15 and q("completo", "una scheda per ogni opera", 18) == 3


def parte(titolo: str, *testi: str) -> dict:
    return {"titolo": titolo, "blocchi": [{"tipo": "paragrafo", "testo": t} for t in testi]}


def test_la_foto_va_nella_parte_giusta():
    """Nello schema 22 l'Altare di Pergamo era finito nella parte della Nike, che lo nomina soltanto."""
    sezioni = [parte("Lisippo", "Fece l'Apoxyomenos e l'Ercole Farnese."), parte("Nike di Samotracia", "Il panneggio ricorda l'Altare di Pergamo."),
               parte("Altare di Pergamo", "Fu costruito fra il 166 e il 156 a.C."), parte("Skopas", "La Menade danzante è a Dresda.", "Altro.")]
    dove = schema_ripasso.parte_della_foto
    assert dove(sezioni, 1, "Altare di Pergamo") == 2 and dove(sezioni, 1, "Nike di Samotracia") == 1
    assert dove(sezioni, 0, "Altare di Zeus a Pergamo") == 2  # nel titolo c'è quasi tutto il nome
    assert dove(sezioni, 0, "Ercole Farnese") == 0  # ne parla: resta dove ha detto il modello
    assert dove(sezioni, 0, "Menade danzante") == 3 and dove(sezioni, 99, "Cosa mai nominata") == 3
    assert dove(sezioni, 1, "Re") == 1  # un nome troppo corto non si confronta


def test_prompt_una_foto_per_ognuna():
    parti = [{"n": 3, "titolo": "Apollo sauroctonos", "testo": "Copia al Louvre.", "foto": []},
             {"n": 4, "titolo": "Apoxyomenos", "testo": "Ai Vaticani.", "foto": ["Apoxyomenos"]}]
    testo = prompt_studio.messaggi_foto_ognuna("Arte greca", parti, "Metti un'immagine per ogni opera. Niente Partenone", 1)[1]["content"]
    assert "Niente Partenone" in testo and "PARTE 4: Apoxyomenos (foto che ha già: Apoxyomenos)" in testo and "PARTE 3: Apollo sauroctonos\n" in testo
    assert "il museo o la città dove sta" in testo and "già cercate" not in testo
    di_nuovo = prompt_studio.messaggi_foto_ognuna("Arte greca", parti, "due foto per opera", 2, [{**SENATO, "soggetto": "Agia"}])[1]["content"]
    assert "Agia (parte 2), cercata con «Curia Iulia Rome»" in di_nuovo and "2 foto" in di_nuovo


@pagamento
def test_schema_con_una_foto_per_ogni_scheda(client, auth, servizi, server):
    # Primo giro: una foto c'è, una no. Secondo giro: solo la parte rimasta senza, con parole diverse.
    server.foto_ognuna = [[AUGUSTO, SENATO], [{**SENATO, "ricerca": "Cicero denounces Catiline Maccari"}]]
    server.foto_mancanti = {"Curia Iulia"}
    _, d = schema_pronto(client, auth, servizi, indicazioni="Metti un'immagine per ogni scheda")
    assert [(n, b["didascalia"]) for n, b in immagini_di(d)] == [(1, "Augusto"), (2, "Senato")]
    assert not any("foto" in x for x in d["contenuto"]["avvisi"])
    primo, secondo = server.richieste_ognuna
    assert "PARTE 1:" in primo and "PARTE 2:" in primo and "Metti un'immagine per ogni scheda" in primo
    assert "PARTE 1:" not in secondo and "PARTE 2:" in secondo and "Senato (parte 2), cercata con «Curia Iulia Rome»" in secondo
    # Le foto del piano (una scelta a caso prima di scrivere le parti) non si cercano.
    assert not any("Augusto statua" in str(c["messages"][1]["content"]) for p, c in server.chiamate if p == "/v1/chat/completions"
                   and "Guarda la foto." in str(c["messages"][1]["content"]))


@pagamento
def test_un_opera_nominata_in_due_parti_sta_nella_sua(client, auth, servizi, server):
    """Nella prova sullo schema 22 l'Afrodite Cnidia era proposta anche nella parte della Venere di Milo, che la cita."""
    server.foto_ognuna = [[{**SENATO, "sezione": 1}, AUGUSTO, SENATO]]
    _, d = schema_pronto(client, auth, servizi, indicazioni="una foto per ogni opera")
    assert [(n, b["didascalia"]) for n, b in immagini_di(d)] == [(1, "Augusto"), (2, "Senato")]
    assert len(server.richieste_ognuna) == 1 and not any("foto" in x for x in d["contenuto"]["avvisi"])


@pagamento
def test_schema_dice_quali_foto_mancano(client, auth, servizi, server):
    server.foto_ognuna, server.foto_mancanti = [[AUGUSTO, SENATO, LEGIONI], [SENATO]], {"Curia Iulia", "Trajan column"}
    _, d = schema_pronto(client, auth, servizi, indicazioni="una foto per ogni opera")
    assert [b["didascalia"] for _, b in immagini_di(d)] == ["Augusto"]
    assert "Non ho trovato una foto giusta per: Senato e Legioni." in d["contenuto"]["avvisi"]


@pagamento
def test_stima_una_foto_per_scheda(client, auth, servizi, server):
    m, _ = schema_pronto(client, auth, servizi)
    corpo = {"materia_id": m["id"], "argomento": "Augusto", "livello": "completo"}
    poche = client.post("/api/schemi/stima", json=corpo, headers=auth).json()
    una = client.post("/api/schemi/stima", json={**corpo, "indicazioni": "una foto per scheda"}, headers=auth).json()
    assert una["immagini"] > poche["immagini"] and una["costo_eur"] >= poche["costo_eur"]


@pagamento
def test_modifica_una_foto_per_ogni_scheda(client, auth, servizi, server):
    """Prima "una foto per ogni scheda" con Modifica ne aggiungeva una sola."""
    _, d = schema_pronto(client, auth, servizi)
    assert [b["didascalia"] for _, b in immagini_di(d)] == ["Augusto"]
    # Il piano della modifica si dimentica delle foto: la richiesta è chiara e vale lo stesso.
    server.piano_modifica = {"parti": [], "immagini": {"cartine": False, "foto": False}, "nota": None}
    server.foto_ognuna, server.foto_mancanti = [[AUGUSTO, SENATO, LEGIONI], []], {"Trajan column"}
    m = modifica(client, auth, "schema", d["id"], "Metti una foto per ogni scheda")
    studio_tutto(servizi)
    m = client.get(f"/api/modifiche/{m['id']}", headers=auth).json()
    assert m["stato"] == "pronta" and m["cambiate"] == [2], m
    assert m["nota"] == "Ho aggiunto una foto: Senato. Non ho trovato una foto giusta per: Legioni."
    assert "PARTE 1: Il principato (foto che ha già: Augusto)" in server.richieste_ognuna[0]
    dopo = client.get(f"/api/schemi/{d['id']}", headers=auth).json()
    assert senza_immagini(dopo) == senza_immagini(d) and [b["didascalia"] for _, b in immagini_di(dopo)] == ["Augusto", "Senato"]
