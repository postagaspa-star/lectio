"""Le regole del prof valgono per la prossima verifica, che è su un altro argomento (contratto 5.1, server 1.6.7).

Andrea, 16/12/2026: "l'AI estrae dalle verifiche non delle regole generali, ma i concetti specifici: in questo modo le
istruzioni vengono compromesse, perché vengono citati argomenti di altre verifiche che magari per le verifiche successive
non ci saranno". Qui ci sono i controlli fatti dal programma, senza AI:

- una regola che nomina un argomento, un autore o un luogo delle verifiche lette non è una regola (`nominati`);
- nelle consegne copiate l'argomento diventa «…» e il resto deve essere scritto davvero nel documento (`pezzi`);
- gli argomenti già chiesti arrivano a chi prepara lezioni e prove solo se c'entrano con quello di adesso (`adatta`)."""

import re
import unicodedata

SEGNAPOSTO = "…"
DEL_PROF = ("verifica", "interrogazione")

_PAROLA = re.compile(r"[^\W\d_]+")
_PUNTINI = re.compile(r"\[\s*(?:…|\.{3,})\s*\]|…|\.{3,}")
# Un nome proprio dentro la frase: maiuscola dopo una parola minuscola o una virgola, mai a inizio frase.
_NOME = re.compile(r"(?:(?<=[a-zà-ÿ,] )|(?<=[a-zà-ÿ]['’]))[A-ZÀ-Ý][a-zà-ÿ]{2,}")


def _radice(parola: str) -> str:
    """«equazioni» e «equazione», «densità» e «densita»: la stessa cosa."""
    p = "".join(c for c in unicodedata.normalize("NFKD", parola.lower()) if not unicodedata.combining(c))
    return p[:-1] if len(p) > 4 and p[-1] in "aeiou" else p


def _radici(testo: str) -> set[str]:
    return {_radice(p) for p in _PAROLA.findall(str(testo or ""))}


_VUOTE = _radici("""degli della dello delle dell nella nello nelle negli nell alla allo alle agli dalla dallo dalle dagli dall
sulla sullo sulle sugli sull come dove quando perché cosa quale quali quanto quanti anche senza sono essere questo questa
quello quella loro suoi ogni tutto tutti altro altri primo secondo terzo with from that this what nach über eine einen""")

# Parole del modo di chiedere: da sole non dicono di quale argomento si parla.
_DI_FORMA = _radici("""verifica verifiche interrogazione domanda risposta esercizio problema testo brano frase parola lessico
vocabolo vocabolario grammatica grammaticale traduzione tradurre lettura leggere scrittura scrivere comprensione produzione
analisi commento tema riassunto confronto definizione definizioni concetto termine autore autrice opera opere periodo secolo epoca
teoria regola formula calcolo calcoli operazione risultato misura misure numero dato dati grafico tabella figura immagine disegno
data evento fatto causa conseguenza esempio collegamento punto voto griglia lingua italiano tedesco inglese francese spagnolo
latino greco storia filosofia matematica fisica scienze umane arte letteratura argomento argomentativo parte passaggio
ragionamento spiegazione spazio voce riga colonna elenco lista titolo tempo minuto situazione reale personaggio vita quotidiana
famiglia scuola casa oggetto lettera mail email dialogo racconto errore correzione metodo procedimento unità capitolo libro
logico logica corretto situazioni semplice completa breve lungo generale specifico contesto contestualizzazione studente prof professore classe programma""")


def significative(espressione: str) -> set[str]:
    """Le parole che dicono di quale argomento si parla («Grafico della densità» → densità)."""
    return {_radice(p) for p in _PAROLA.findall(str(espressione or "")) if len(p) >= 4} - _VUOTE - _DI_FORMA


def lista(v) -> list[str]:
    """`argomenti_visti` com'è arrivato dall'AI, ripulito."""
    return [" ".join(x.split())[:80] for x in v if isinstance(x, str) and x.strip()][:60] if isinstance(v, list) else []


def nominati(frase: str, visti, documenti: str | None = None) -> list[str]:
    """Gli argomenti delle verifiche lette che la frase nomina (lista vuota = la regola è generale). Con `documenti`
    (il loro testo) anche i nomi propri che vengono da lì: «un'uscita a Lisbona con Marta»."""
    radici = _radici(frase)
    trovati = []
    for v in visti:
        s = significative(v)
        if s and s <= radici and v not in trovati:
            trovati.append(v)
    if documenti:
        scritte = _radici(documenti)
        for nome in _NOME.findall(str(frase or "")):
            if significative(nome) & scritte and nome not in trovati:
                trovati.append(nome)
    return trovati


def con_segnaposto(voce: str) -> str:
    """«[...]», «...» e «[…]» diventano tutti «…», uno solo se sono in fila, con gli spazi giusti intorno."""
    t = " ".join(_PUNTINI.sub(f" {SEGNAPOSTO} ", str(voce or "")).split())
    t = re.sub(rf"\(\s*{SEGNAPOSTO}\s*\)", "", t)  # «Traduci (…)»: i puntini da soli tra parentesi non dicono niente
    t = re.sub(rf"{SEGNAPOSTO}(?:\s*[:,;]?\s*{SEGNAPOSTO})+", SEGNAPOSTO, t)
    t = re.sub(rf"^{SEGNAPOSTO}\s*[:.,;]?\s+(?=\w)", "", t)  # e nemmeno davanti a tutto
    t = re.sub(rf"{SEGNAPOSTO} (?=[?!.,;:)])", SEGNAPOSTO, t)
    t = re.sub(rf"(?<=['’(]) {SEGNAPOSTO}", SEGNAPOSTO, t).strip()
    return t[:1].upper() + t[1:]


def pezzi(voce: str) -> list[str]:
    """Le parti di una consegna tra un segnaposto e l'altro: sono quelle da ritrovare nel documento. Lista vuota se,
    tolto l'argomento, non resta abbastanza per dire come chiede."""
    parti = [p.strip() for p in voce.split(SEGNAPOSTO) if _PAROLA.search(p)]
    return parti if sum(len(_PAROLA.findall(p)) for p in parti) >= 2 else []


def adatta(scheda: dict | None, argomento: str, indicazioni: str = "", brani=()) -> dict | None:
    """La scheda per preparare qualcosa su `argomento`: degli argomenti già chiesti restano solo quelli che c'entrano.
    Uno c'entra se almeno metà delle sue parole è nel titolo o nelle indicazioni, oppure se c'è tutto in `brani`: il
    materiale di studio scelto apposta da Andrea. Le verifiche vecchie lì dentro non contano, sono su altro; e con tutto il
    materiale della materia chi chiama non passa `brani`, se no ci sarebbero sempre tutti."""
    if not scheda or not scheda.get("argomenti"):
        return scheda
    titolo = _radici(f"{argomento or ''} {indicazioni or ''}")
    studio = _radici(" ".join(str(b.get("testo") or "") for b in brani or () if b.get("tipo") not in DEL_PROF))
    tenuti = []
    for a in scheda["argomenti"]:
        nome = a.get("nome") if isinstance(a, dict) else None
        parole = significative(nome) or _radici(nome) - _VUOTE
        if parole and (2 * len(parole & titolo) >= len(parole) or parole <= studio):
            tenuti.append(a)
    return {**scheda, "argomenti": tenuti}


def senza_argomenti(scheda: dict | None) -> dict | None:
    """Per correggere una prova contano le regole del prof, non gli argomenti delle verifiche di prima."""
    return {**scheda, "argomenti": []} if scheda else scheda
