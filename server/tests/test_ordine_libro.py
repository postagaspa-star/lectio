"""L'ordine del libro negli schemi (1.13.0, richiesta di Andrea del 17/12: lo schema 22 cominciava da metà capitolo)."""
import pytest
from aiuti import aggiungi_testo, carica_file, crea_materia, sfondo_tutto
from app import finto, ordine_libro, prompt_studio, schema_ripasso
from test_studio import crea_schema, studio_tutto

WA = "WhatsApp Image 2026-12-10 at "


def foto(i: int, nome: str, testo: str = "Testo della pagina.") -> dict:
    return {"id": i, "nome_file": nome, "testo": testo}


@pytest.mark.parametrize("testo, altro", [
    ("Segui la struttura e l'ordine della dispensa: periodo classico, età ellenistica", True), ("in ordine cronologico", True),
    ("segui la scaletta degli appunti", True), ("parti da Lisippo", True), ("comincia con l'Afrodite Cnidia", True),
    ("Segui l'ordine del libro: prima Lévi-Strauss, poi Mead", True), ("Segui l'ordine del libro", False), ("", False), (None, False),
    ("Spiegalo partendo da zero, come se non l'avessi mai studiato", False), ("metti tutto in ordine", False),
    ("una scheda per opera, con la struttura: autore, data", False), ("prima di tutto le date", False),
])
def test_altro_ordine(testo, altro):
    assert ordine_libro.altro_ordine(testo) is altro


def test_fila_dai_nomi_dei_file():
    """WhatsApp carica al contrario, numera dopo AM e scrive l'ora in dodici ore."""
    pagine = [foto(1, WA + "6.39.12 AM10.jpeg"), foto(2, WA + "6.39.12 AM2.jpeg"), foto(3, WA + "6.39.12 AM.jpeg"), foto(4, WA + "6.39.09 AM3.jpeg"),
              foto(5, WA + "12.05.00 AM.jpeg"), foto(6, WA + "1.00.00 PM.jpeg")]
    assert ordine_libro.in_serie(pagine) == [[5, 4, 3, 2, 1, 6]]
    assert ordine_libro.in_serie([foto(1, "IMG_0190.jpg"), foto(2, "IMG_0182.jpg"), foto(3, "IMG_0181.jpg")]) == [[3, 2, 1]]
    caso = [foto(1, "3b06c786-image.jpg"), foto(2, "51968506-image.jpg"), foto(3, "IMG_1.jpg"), foto(4, "IMG_2.jpg"), foto(5, ""), foto(6, None)]
    assert ordine_libro.in_serie(caso) == [[1], [2], [3, 4], [5, 6]] and ordine_libro.nomi_a_caso(caso)
    assert not ordine_libro.nomi_a_caso(caso[1:]) and ordine_libro.in_serie([foto(1, "20261217_184144.jpg"), foto(2, "20261217_184100.jpg")]) == [[2, 1]]


def figure(*numeri: str) -> str:
    return "\n".join(f"{n} | Una statua.\n" for n in numeri)


def test_la_pagina_fotografata_dopo_torna_al_suo_posto():
    """Il caso vero: la p. 141 rifatta in coda, un paragrafo (7.2) che sembra una figura, un capitolo letto male (2.20)."""
    pagine = [foto(1, "IMG_01.jpg", figure("7.1", "7.2", "7.3")), foto(2, "IMG_02.jpg", figure("7.4", "7.5", "7.6")), foto(3, "IMG_03.jpg"),
              foto(4, "IMG_04.jpg", figure("7.10", "7.11", "7.12")), foto(5, "IMG_05.jpg", figure("7.2", "7.4")),
              foto(6, "IMG_06.jpg", figure("7.19", "2.20", "2.21")), foto(7, "IMG_07.jpg", figure("7.22", "7.23")),
              foto(8, "IMG_08.jpg", figure("7.3", "7.17", "7.18"))]
    assert ordine_libro.in_serie(pagine) == [[1, 2, 3, 4, 5, 8, 6, 7]]
    assert ordine_libro.in_serie(pagine[:7]) == [[1, 2, 3, 4, 5, 6, 7]]  # la 5 resta dov'è: 7.2 e 7.4 non sono di seguito


def test_i_numeri_di_pagina():
    def pagina(i, n): return foto(i, f"IMG_{i:02d}.jpg", f"Testo.\n\n{n}\n" if n else "Testo.")
    rifatta = [pagina(1, 120), pagina(2, None), pagina(3, 122), pagina(4, 124), pagina(5, 125), pagina(6, 126), pagina(7, 123), pagina(8, 127)]
    assert ordine_libro.in_serie(rifatta) == [[1, 2, 3, 7, 4, 5, 6, 8]]
    doppia = [pagina(1, 120), pagina(2, 121), pagina(3, 122), pagina(4, 123), pagina(5, 124), pagina(6, 125), pagina(7, 126), pagina(8, 122)]
    assert ordine_libro.in_serie(doppia) == [[1, 2, 3, 8, 4, 5, 6, 7]]  # la stessa pagina due volte: una dopo l'altra
    strana = [pagina(1, 120), pagina(2, 121), pagina(3, 122), pagina(4, 123), pagina(5, 124), pagina(6, 125), pagina(7, 126), pagina(8, 40)]
    assert ordine_libro.in_serie(strana) == [list(range(1, 9))]  # una nota letta come numero di pagina non sposta niente


def test_indizi_di_una_pagina():
    i = ordine_libro.indizi(foto(1, "IMG_1.jpg", "![a](b)\n7 Grecia ellenistica. L'arte nella crisi della polis 139\n\n# Skopas\nVedi p. 134\n\n7.10 | ← Menade\nFine"))
    assert i["numeri"] == ["7 Grecia ellenistica. L'arte nella crisi della polis 139"] and i["figure"] == ["7.10"]
    assert i["inizio"].startswith("7 Grecia") and i["file"] == "IMG_1" and "![" not in i["inizio"]


def test_le_serie_si_incastrano():
    serie = [[10, 11], [20, 21, 22, 23], [30]]  # L1 L2, L3 L4 L5 L6, L7
    assert ordine_libro.principale(serie) == 1
    f = ordine_libro.incastrate
    assert f(serie, {"incastri": [{"pagina": "L7", "dopo": "L4"}, {"pagina": "L1", "dopo": "inizio"}, {"pagina": "L2", "dopo": "L1"}]}) == [10, 11, 20, 21, 30, 22, 23]
    assert f(serie, {"incastri": [{"pagina": "L2", "dopo": "L4"}, {"pagina": "L1", "dopo": "L4"}]}) == [20, 21, 10, 11, 22, 23, 30]  # dentro la serie no
    assert f(serie, {"incastri": [{"pagina": "L3", "dopo": "L6"}, {"pagina": "L7", "dopo": "L99"}, "x"]}) == [20, 21, 22, 23, 10, 11, 30]  # senza un posto: in fondo
    assert f(serie, {"incastri": [{"pagina": "L1", "dopo": "L2"}, {"pagina": "L2", "dopo": "L1"}]}) == [20, 21, 22, 23, 10, 11, 30]  # in tondo
    sparse = [[1], [2], [3], [4], [5, 6]]
    assert ordine_libro.principale([[n] for n in range(9)]) is None and ordine_libro.principale(sparse) == 4
    caso = [[n] for n in range(1, 6)]
    assert f(caso, {"ordine": ["L3", "L1", "L2", "L5", "L4"]}) == [3, 1, 2, 5, 4] and f(caso, {"ordine": ["L3"]}) == [1, 2, 3, 4, 5]
    assert f(caso, {"ordine": ["L5", "L4", "L3", "L2", "L2"]}) == [5, 4, 3, 2, 1]
    assert ordine_libro.valida({"ordine": []}) == [] and ordine_libro.valida({"incastri": []}) == [] and ordine_libro.valida({"x": 1})


def test_le_parti_seguono_il_libro():
    """Il modello aveva cominciato da metà libro e messo l'età ellenistica, che sta solo nella dispensa, dopo l'Ercole."""
    brani = [{"id": f"B{n}", "tipo": "libro" if n < 6 else "appunti", "testo": "x"} for n in range(1, 8)]
    punti = [{"testo": t, "fonti": f} for t, f in (
        ("Cnidia: statua di Prassitele", ["B1"]), ("Cnidia: il gesto", ["B2", "B6"]), ("Skopas: pathos", ["B3"]), ("Ercole: la posa", ["B4"]),
        ("Ercole: la copia", ["B4"]), ("Laocoonte: i serpenti", ["B5"]), ("Koinè: lingua comune", ["B7"]), ("Età antica: introduzione", ["B7"]),
        ("Laocoonte: gli autori", ["B7", "B5"]), ("Skopas: ricorda la Cnidia", ["B1"]), ("Skopas: la Menade", ["B3"]))]
    o = {"titolo": "Arte", "forma": "schede", "sezioni": [
        {"titolo": "Introduzione", "punti": ["P6"]}, {"titolo": "Ercole Farnese", "punti": ["P3"]}, {"titolo": "Età ellenistica", "punti": ["P5"]},
        {"titolo": "Laocoonte", "punti": ["P4"]}, {"titolo": "Skopas", "punti": ["P2"]}, {"titolo": "Afrodite Cnidia", "punti": ["P1"]}],
        "immagini": [{"sezione": 6, "soggetto": "Afrodite Cnidia", "ricerca": "x"}]}
    argomenti = [a["testo"].split(":")[0] for a in schema_ripasso.raggruppa(punti)]
    assert argomenti == ["Cnidia", "Skopas", "Ercole", "Laocoonte", "Koinè", "Età antica"]
    lettura = {"argomento": "Arte", "brani": brani}
    prima = schema_ripasso.normalizza_piano(o, lettura, punti, "schede", 10)
    assert [s["titolo"] for s in prima["sezioni"]][1] == "Ercole Farnese"  # senza "ordine" resta quello del modello
    piano = schema_ripasso.normalizza_piano(o, {**lettura, "ordine": "libro"}, punti, "schede", 10)
    assert [s["titolo"] for s in piano["sezioni"]] == ["Introduzione", "Afrodite Cnidia", "Skopas", "Ercole Farnese", "Età ellenistica", "Laocoonte"]
    assert piano["immagini"][0]["sezione"] == 2 and sum(len(s["concetti"]) for s in piano["sezioni"]) == len(punti)
    chiesto = schema_ripasso.normalizza_piano(o, {**lettura, "ordine": "chiesto"}, punti, "schede", 10)
    assert [s["titolo"] for s in chiesto["sezioni"]] == [s["titolo"] for s in prima["sezioni"]]


def test_i_punti_dentro_una_parte_e_le_parti_appena_nominate():
    dove = {"B1": 0, "B2": 1, "B3": 2}
    punti = [{"fonti": [f]} for f in ("B3", "X", "B1", "X", "X", "X")]
    posto = ordine_libro.posto_dei_punti
    assert posto([0], punti, dove) == (2, 0) and posto([1], punti, dove) is None and posto([0, 1, 2], punti, dove) == (0, 2)
    assert posto([2, 1, 3, 4, 5], punti, dove) is None  # un punto su cinque: il libro la nomina soltanto
    assert ordine_libro.in_fila([0, 1, 2], lambda i: posto([i], punti, dove)) == [2, 0, 1]


def test_prompt_con_il_libro():
    base = {"argomento": "Arte", "materia": {"nome": "Arte", "prof": None}, "evento": None, "indicazioni": None, "scheda": None}
    piano = {"titolo": "Arte", "sezioni": [{"titolo": "Cnidia", "concetti": ["x"], "fonti": []}]}
    def del_piano(**x): return prompt_studio.messaggi_schema_piano({**base, **x}, ["Uno"], "auto", "completo", 1, 3, 3)[1]["content"]
    def della_parte(**x): return prompt_studio.messaggi_schema_sezione({**base, **x}, piano, 1, piano["sezioni"][0], [], 100, "schede")[1]["content"]
    assert "quello del libro, sempre" in del_piano(ordine="libro") and "l'ordine del tempo" not in del_piano(ordine="libro")
    assert "quello chiesto nelle indicazioni" in del_piano(ordine="chiesto") and "segui l'ordine del tempo" in del_piano()
    assert "quello del libro, sempre" in prompt_studio.messaggi_schema_piano_rivisto({**base, "ordine": "libro"}, "S1. Cnidia", 1, "completo")[1]["content"]
    assert "che è quello del libro" in della_parte(ordine="libro") and "del tempo o della logica" in della_parte()
    gruppi = [[ordine_libro.indizi(foto(1, "IMG_1.jpg")), ordine_libro.indizi(foto(2, "IMG_2.jpg"))], [ordine_libro.indizi(foto(3, "pagina 128.jpg"))]]
    testo = prompt_studio.messaggi_schema_pagine("Comuni", "Storia", gruppi, 0)[1]["content"]
    assert "ognuna delle altre (L3)" in testo and "L3. File: pagina 128" in testo and '"incastri"' in testo and '"ordine"' not in testo
    assert '"ordine"' in prompt_studio.messaggi_schema_pagine("Comuni", "Storia", gruppi, None)[1]["content"]


PAGINE = {"IMG_0003.txt": "Le crociate partirono nel 1096 da Clermont con papa Urbano II. I cavalieri presero Gerusalemme nel 1099.",
          "IMG_0001.txt": "La riforma gregoriana liberò la Chiesa dal controllo dei laici. Gregorio VII scrisse il Dictatus papae.",
          "IMG_0002.txt": "Enrico IV andò a Canossa nel 1077 a chiedere perdono. Il concordato di Worms chiuse la lotta nel 1122."}


def schema_dal_libro(client, auth, servizi, **altro) -> tuple[list[str], dict]:
    m = crea_materia(client, auth)
    aggiungi_testo(client, auth, m["id"], "Ripasso: il papato e l'impero si scontrarono a lungo nel Medioevo.")
    for nome, testo in PAGINE.items():
        assert carica_file(client, auth, m["id"], nome, testo.encode(), tipo="libro").status_code == 201
    sfondo_tutto(servizi)
    s = crea_schema(client, auth, m["id"], **altro)
    studio_tutto(servizi)
    d = client.get(f"/api/schemi/{s['id']}", headers=auth).json()
    assert d["stato"] == "pronto", d
    c = schema_ripasso.Cartella(schema_ripasso.cartella(servizi.settings.dati_dir, s["id"]))
    return [" ".join(x["concetti"]) for x in c.leggi("piano.json")["sezioni"]], c.leggi("lettura.json")


def test_schema_intero_nell_ordine_del_libro(client, auth, servizi, monkeypatch):
    """Anche se il modello rovescia tutto, e anche se le pagine sono state caricate in un altro ordine."""
    originale = finto.TestoFinto._schema_piano

    def rovescio(self, d):
        o = originale(self, d)
        return {**o, "sezioni": o["sezioni"][::-1]}

    monkeypatch.setattr(finto.TestoFinto, "_schema_piano", rovescio)
    parti, lettura = schema_dal_libro(client, auth, servizi)
    assert lettura["ordine"] == "libro" and [b["id"] for b in lettura["brani"]] == ["B1", "B2", "B3", "B4"]
    assert "gregoriana" in lettura["brani"][0]["testo"] and "crociate" in lettura["brani"][2]["testo"] and lettura["brani"][3]["tipo"] == "appunti"
    tutto = " ".join(parti)
    assert tutto.index("riforma gregoriana") < tutto.index("Canossa") < tutto.index("Clermont")


def test_comanda_l_ordine_chiesto(client, auth, servizi):
    _, lettura = schema_dal_libro(client, auth, servizi, indicazioni="Segui l'ordine degli appunti.")
    assert lettura["ordine"] == "chiesto" and "pagine" not in lettura
