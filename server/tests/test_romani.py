"""I numeri romani a voce (1.9.1): cambiano solo dove sono davvero numeri."""

import pytest

from app import romani, stile

DICE = {
    "Innocenzo III fu papa dal 1198.": "Innocenzo terzo fu papa dal millecentonovantotto.",
    "Gregorio IX scomunicò Federico II.": "Gregorio nono scomunicò Federico secondo.",
    "Nel 1077 Enrico IV andò a Canossa da Gregorio VII.": "Nel millesettantasette Enrico quarto andò a Canossa da Gregorio settimo.",
    "Federico I Barbarossa, Filippo II Augusto e Luigi IX.": "Federico primo Barbarossa, Filippo secondo Augusto e Luigi nono.",
    "Carlo V e Leone X.": "Carlo quinto e Leone decimo.",
    "L’imperatore Enrico V e il papa Callisto II.": "L’imperatore Enrico quinto e il papa Callisto secondo.",
    "Giovanni Paolo II, Giovanni XXIII e Luigi XVI.": "Giovanni Paolo secondo, Giovanni ventitreesimo e Luigi sedicesimo.",
    "Elisabetta II e Caterina II.": "Elisabetta seconda e Caterina seconda.",
    "Tra il X e il XIII secolo il clima cambia.": "Tra il decimo e il tredicesimo secolo il clima cambia.",
    "Fu la più forte tra l’XI e il XII secolo.": "Fu la più forte tra l’undicesimo e il dodicesimo secolo.",
    "Dall'VIII al X secolo.": "Dall'ottavo al decimo secolo.",
    "Nell'XI-XII secolo.": "Nell'undicesimo, dodicesimo secolo.",
    "Fine XII-inizio XIII secolo.": "Fine dodicesimo, inizio tredicesimo secolo.",
    "Paolo e Francesca (Inferno, V).": "Paolo e Francesca (Inferno, quinto).",
    "Nei secoli XI e XII.": "Nei secoli undicesimo e dodicesimo.",
    "Nel V sec. a.C.": "Nel quinto secolo a.C.",
    "Nel secolo V a.C. Atene è forte.": "Nel secolo quinto a.C. Atene è forte.",
    "Nel I secolo.": "Nel primo secolo.",
    "Il IV Concilio lateranense.": "Il quarto Concilio lateranense.",
    "La II guerra mondiale e la III crociata.": "La seconda guerra mondiale e la terza crociata.",
    "La I, la II e la III guerra punica.": "La prima, la seconda e la terza guerra punica.",
    "Atto III, scena II.": "Atto terzo, scena seconda.",
    "Nel canto V dell'Inferno.": "Nel canto quinto dell'Inferno.",
    "Le leggi delle XII tavole.": "Le leggi delle dodici tavole.",
    "Il XXV aprile e il I maggio.": "Il venticinque aprile e il primo maggio.",
    "Diabete di tipo II.": "Diabete di tipo due.",
    "Il cloruro di ferro (III) è giallo.": "Il cloruro di ferro tre è giallo.",
    "Equazioni di II grado.": "Equazioni di secondo grado.",
    "Il I principio della dinamica.": "Il primo principio della dinamica.",
}

UGUALI = [
    "I Comuni nascono nell'undicesimo secolo.", "I secoli passano. I concili si tengono a Roma.", "Nel libro I promessi sposi si legge in fretta.",
    "Barbarossa scende in Italia. I Comuni resistono.", "L'incognita X e il numero V.", "Se X vale due, I diminuisce.",
    "Malcolm X parlò a New York.", "Le femmine hanno XX, i maschi XY.", "Ascolta il CD, vi piacerà.", "Il DNA e la MI minore.",
    "Nel 1226 vi furono due papi.", "Il gruppo I Nomadi.", "La corrente I è data da V diviso R.", "L'arengo e I popolari.",
    "Vi sono molti papi.",
    "Scrivi vero (V) o falso (F).", "La legge V = R per I.", "La parte X + 2 dell'equazione.",
]


@pytest.mark.parametrize("scritto, detto", DICE.items())
def test_i_numeri_romani_si_dicono_in_parole(scritto, detto):
    assert stile.numeri_a_voce(scritto) == detto


@pytest.mark.parametrize("testo", UGUALI)
def test_quello_che_non_e_un_numero_resta_com_e(testo):
    assert romani.a_voce(testo) == testo


def test_ordinali():
    detti = {1: "primo", 10: "decimo", 11: "undicesimo", 16: "sedicesimo", 21: "ventunesimo", 23: "ventitreesimo", 26: "ventiseiesimo",
             28: "ventottesimo", 30: "trentesimo", 39: "trentanovesimo"}
    assert {n: romani.ordinale(n) for n in detti} == detti
    assert romani.ordinale(3, True) == "terza" and romani.ordinale(12, True) == "dodicesima"


def test_a_schermo_resta_il_numero_romano():
    from app import lezione

    capitoli = [{"n": 1, "titolo": "Papi", "segmenti": [lezione._segmento("paragrafo", "spiegazione", "Arriva Innocenzo III.", "Arriva Innocenzo III.")]}]
    assert [p["testo"] for p in lezione.copione(capitoli)] == ["Arriva Innocenzo terzo."]
    assert capitoli[0]["segmenti"][0]["testo"] == "Arriva Innocenzo III."
