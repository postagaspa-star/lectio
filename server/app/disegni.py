"""I disegni degli schemi (contratto 18.2, dalla 1.12.0, richiesta di Andrea del 17/12/2026).

Fino alla 1.11 Lectio non sapeva disegnare: una modifica che chiedeva il grafico dei rendimenti decrescenti l'aveva fatto
con trattini e sbarre in mezzo al testo. Adesso il modello scrive che cosa disegnare (la forma, gli assi, i nomi, i punti) e il
programma lo disegna (tavole.py): curve, barre, diagrammi a blocchi, cicli, scambi, alberi, piramidi, linee del tempo.

Quando: in ogni schema nuovo, dopo che le parti sono scritte, il modello le rilegge tutte e propone i disegni che spiegano
meglio delle parole (`proponi`); in una modifica, quando la richiesta vuole aggiungere, cambiare o togliere un disegno (`uno`).
Se nelle pagine del libro c'è una figura, il modello vede la foto della pagina: il disegno ha le stesse sigle del libro.

I controlli li fa il programma (`pulisci`): le frecce portano a riquadri che ci sono, le curve che si devono incontrare si
incontrano, le sigle della didascalia ci sono nel disegno, i numeri e gli anni sono scritti nei documenti, nessuna scritta
esce o si accavalla, né sul computer né sul telefono. Quello che non va si dice al modello una volta; se non va ancora, quel
disegno non entra. Un blocco disegno è {"tipo": "disegno", "n", "titolo", "didascalia", "fonti", "disegno": {"forma", …}};
le tavole si calcolano quando lo schema si apre, quindi migliorare tavole.py migliora anche gli schemi già fatti."""

import base64
import json
import math
import logging
import re
from functools import lru_cache
from pathlib import Path

from . import calcolo, immagini, prompt_studio, stile, tavole
from .ai import RispostaNonUsabile
from .rete import ErroreFornitore

log = logging.getLogger("uvicorn.error")

FORME = tuple(tavole.DISEGNA)
DISEGNI_PER_LIVELLO = {"essenziale": 2, "completo": 4, "approfondito": 6}
DISEGNI_MASSIMI = 10
TITOLO, DIDASCALIA = 90, 420
CARATTERI_PARTI = 60_000
CARATTERI_FIGURE = 8_000
FOTO_MASSIME = 3
LATO_FOTO = 1500
TOKEN_DISEGNO = 2_200

_PEDICI = str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉")
# "Schema" da solo no: è lo schema di ripasso. "Mappa" nemmeno: in Lectio è un'altra cosa.
_NOMI = (r"(?:grafic[oi]|diagramm[ai]|disegn[oi]|schemin[oi]|curv[ae]|istogramm[ai]|piramid[ei]|line[ae] del tempo|"
         r"schem[ai] (?:a blocchi|ad albero|con le frecce|con frecce|disegnat[oi]|visiv[oi]))")
_DISEGNO = re.compile(rf"\b{_NOMI}\b", re.I)
_SENZA = re.compile(rf"\b(?:senza|niente|nessun[oa]?)\s+(?:altri\s+|altre\s+)?{_NOMI}\b", re.I)
_TANTI = re.compile(rf"\b(?:tant[ie]|molt[ie]|parecchi|più)\s+{_NOMI}\b", re.I)
_SOLO_DISEGNO = re.compile(r"^(?:aggiung|inseri|mett|disegn|crea|fai|fare|costru|rappresent|includ|sostitui|togl|elimin|rimuov|cambi|"
                           rf"rifai|rifare|rend|colloc|mostra)\w*\b[^.;]{{0,120}}?\b{_NOMI}\b", re.I)
_SUL_TESTO = re.compile(r"\b(?:riscriv|semplific|accorci|allung|corregg|spieg|riassum|approfond|aggiorn|unisc|integr|adatta)\w*", re.I)
_TOGLIERE = re.compile(r"\b(?:togl|elimin|rimuov|cancell)", re.I)
_FIGURA = re.compile(r"!\[|\bfig(?:ura|\.)\s*\d|\bgrafic[oi]\b|\bgraficamente\b|\bdiagramm|\bcurva\b|\basse (?:delle|x|y)\b|\bschema a\b", re.I)


# --------------------------------------------------------------------------- quando e quanti

GRAFICI = ("curve", "barre")  # i disegni con gli assi
GRAFICI_ECONOMIA = 2


def chiesti(testo: str | None) -> bool:
    return bool(_DISEGNO.search(testo or "")) and not _SENZA.search(testo or "")


def quanti(livello: str, indicazioni: str | None) -> int:
    """Quanti ne può avere uno schema nuovo al massimo: se ne servono di meno, ne entrano di meno."""
    if _SENZA.search(indicazioni or ""):
        return 0
    base = DISEGNI_PER_LIVELLO.get(livello, 4)
    return min(DISEGNI_MASSIMI, base + 3) if _TANTI.search(indicazioni or "") else base


def grafici_minimi(materia: str | None) -> tuple[int, bool]:
    """(quanti grafici con gli assi sono obbligatori, se dipende dall'argomento): sempre in Economia, mai in Diritto; in una materia
    che le tiene insieme decide l'argomento dello schema (scelta di Andrea, 17/12/2026)."""
    nome = str(materia or "")
    if not re.search(r"\beconomi[ac]", nome, re.I):
        return 0, False
    return GRAFICI_ECONOMIA, bool(re.search(r"\bdiritto\b|\bgiuridic", nome, re.I))


def solo_disegno(compito: str | None) -> bool:
    """Un compito che chiede solo un disegno: la parte non si riscrive."""
    return bool(_SOLO_DISEGNO.search(compito or "")) and not _SUL_TESTO.search(compito or "")


def _intero(v) -> int | None:
    try:
        return int(str(v).strip())
    except (TypeError, ValueError):
        return None


def voluti(o: dict, richiesta: str, numeri: list[int], scelte: list[int], quadro: int | None = None) -> list[dict]:
    """I disegni che vuole una modifica: li dice il piano. Se il piano non ne parla ma la richiesta li nomina chiaramente, uno."""
    ammesse = [n for n in (scelte or numeri) if n != quadro] or numeri
    detti = o.get("disegni") if isinstance(o, dict) and isinstance(o.get("disegni"), list) else []
    uscita = []
    for x in detti:
        if not isinstance(x, dict):
            continue
        azione = str(x.get("azione") or "aggiungi").strip().lower()
        azione = azione if azione in ("aggiungi", "cambia", "togli") else "aggiungi"
        n, quale = _intero(x.get("n")), _intero(x.get("quale"))
        if azione != "aggiungi" and quale is None:
            continue
        uscita.append({"n": n if n in ammesse else ammesse[-1], "azione": azione, "quale": quale,
                       "che_cosa": " ".join(str(x.get("che_cosa") or "").split())[:900] or richiesta[:900]})
    if not uscita and chiesti(richiesta) and not _TOGLIERE.search(richiesta):
        uscita = [{"n": ammesse[0] if scelte else ammesse[-1], "azione": "aggiungi", "quale": None, "che_cosa": richiesta[:900]}]
    return uscita[:6]


# --------------------------------------------------------------------------- i disegni fatti con le lettere

# Un pezzo di "disegno" scritto con i caratteri: solo segni, oppure i bordi dei riquadri dei terminali.
_TRATTI = re.compile(r"[|_/\\=~<>^*+.,:·•─-╿▀-▟←→↑↓↗↘-]+")
_LUNGO = re.compile(r"_{2,}|-{3,}|={3,}|[─-╿▀-▟]{2,}")


def senza_caratteri(testo: str) -> str:
    """Il testo senza i disegni fatti con trattini e sbarre («y ↑ | ___/ | __/ +-----→ N»). Un testo normale resta com'è:
    servono almeno quattro pezzi di soli segni, due dei quali lunghi."""
    parole = (testo or "").split(" ")
    segni = [i for i, p in enumerate(parole) if p and _TRATTI.fullmatch(p)]
    if len(segni) < 4:
        return testo
    gruppi, attuale = [], [segni[0]]
    for i in segni[1:]:
        if all(len(p) <= 3 for p in parole[attuale[-1] + 1:i]):  # in mezzo ai segni ci sta qualche sigla ("y", "N", "O")
            attuale.append(i)
        else:
            gruppi.append(attuale)
            attuale = [i]
    gruppi.append(attuale)

    def sigla(p: str) -> bool:
        return 0 < len(p) <= 2 and p.isalnum()

    via: set[int] = set()
    for g in gruppi:
        if len(g) < 4 or sum(bool(_LUNGO.search(parole[i])) for i in g) < 2:
            continue
        a, b = g[0], g[-1]
        while a > 0 and sigla(parole[a - 1]):
            a -= 1
        while b + 1 < len(parole) and sigla(parole[b + 1]):
            b += 1
        via |= set(range(a, b + 1))
    return " ".join(p for i, p in enumerate(parole) if i not in via).strip() if via else testo


# --------------------------------------------------------------------------- controllo e pulizia

class _Sbagliato(Exception):
    pass


def _testo(v, massimo: int, dove: str, serve: bool = True) -> str | None:
    t = stile.formule_in_testo(" ".join(str(v if v is not None else "").replace("**", "").split()))
    if t.lower() in ("null", "none"):
        t = ""
    if not t:
        if serve:
            raise _Sbagliato(f"manca {dove}")
        return None
    if len(t) > massimo:
        raise _Sbagliato(f"{dove} è troppo lungo («{t[:40]}…»): al massimo {massimo} caratteri")
    return t


def _sigla(v) -> str | None:
    """"N1", "N_1" e "$N_1$" diventano "N₁"."""
    t = _testo(v, 24, "una sigla", serve=False)
    if not t:
        return None
    t = re.sub(r"([^\W\d_]['′*]?)_?(\d{1,2})$", lambda m: m.group(1) + m.group(2).translate(_PEDICI), t.replace(" ", ""))
    if len(t) > 8:
        raise _Sbagliato(f"la sigla «{t}» è troppo lunga: al massimo 8 caratteri")
    return t


def _lista(v, dove: str, minimo: int, massimo: int) -> list:
    if not isinstance(v, list) or not minimo <= len(v) <= massimo:
        raise _Sbagliato(f'"{dove}" deve avere da {minimo} a {massimo} voci' if minimo else f'"{dove}" può avere al massimo {massimo} voci')
    return v


def _numero(v, dove: str) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        try:
            v = float(calcolo.numero(v))
        except (calcolo.ErroreCalcolo, TypeError, ValueError):
            raise _Sbagliato(f"{dove}: «{v}» non è un numero") from None
    if not abs(v) < 1e15:
        raise _Sbagliato(f"{dove}: «{v}» non è un numero")
    return float(v)


_MIGLIAIA = r"\d{1,3}(?:[.   ]\d{3})+(?:,\d+)?(?!\d)"
_NUMERI = re.compile(rf"(?<!\d){_MIGLIAIA}|\d+(?:[.,]\d+)?")


def numeri_scritti(testo: str) -> set[float]:
    """I numeri di un testo italiano: «1.250» vale 1250 (e, per prudenza, anche 1,25), «3,2» e «3.2» sono lo stesso."""
    trovati = set()
    for m in _NUMERI.finditer(testo or ""):
        t = m.group(0)
        if re.fullmatch(_MIGLIAIA, t):
            trovati.add(float(re.sub(r"[.   ]", "", t).replace(",", ".")))
            trovati |= {float(x) for x in re.findall(r"\d+", t)}
        if re.fullmatch(r"\d+(?:[.,]\d+)?", t):
            trovati.add(float(t.replace(",", ".")))
    return trovati


def _scritti(valori: list[float], scritti: set[float] | None, che_cosa: str) -> None:
    if scritti is None:
        return
    fuori = [v for v in valori if not any(abs(abs(v) - x) < 1e-6 for x in scritti)]
    if fuori:
        raise _Sbagliato(f"{che_cosa}: {', '.join(tavole.numero(v) for v in fuori[:4])} non è scritto nei documenti. Usa solo i numeri che "
                         "ci sono; se non ce ne sono, fai un grafico con l'andamento a parole oppure un'altra forma")


def _asse(v, nome: str) -> dict:
    v = v if isinstance(v, dict) else {"nome": v}
    asse = {"sigla": _sigla(v.get("sigla")), "nome": _testo(v.get("nome"), 34, f"il nome dell'asse {nome}", serve=False)}
    if not asse["sigla"] and not asse["nome"]:
        raise _Sbagliato(f"l'asse {nome} non ha né sigla né nome")
    return asse


def _in_radianti(albero):
    """Il calcolatore legge gli angoli in gradi; un grafico di seno e coseno fra 0 e 2π ha la x in radianti."""
    if not isinstance(albero, tuple):
        return albero
    if albero[0] == "fun" and albero[1] in ("sin", "cos", "tan"):
        return ("fun", albero[1], ("op", "*", _in_radianti(albero[2]), ("num", calcolo.numero(f"{math.degrees(1):.12f}"))))
    return tuple(_in_radianti(x) for x in albero)


def _con_formula(c: dict, dove: str) -> list:
    """I punti di una curva data con la formula; None in mezzo dove la funzione non esiste (1/x nello zero)."""
    formula = str(c.get("formula") or "").replace("−", "-").split("=", 1)[-1].strip()
    da, a = _numero(c.get("da", -5), f'{dove}, "da"'), _numero(c.get("a", 5), f'{dove}, "a"')
    if not da < a:
        raise _Sbagliato(f'{dove}: "da" deve essere più piccolo di "a"')
    try:
        albero = calcolo.leggi(formula, {"x"})
    except calcolo.ErroreCalcolo as e:
        raise _Sbagliato(f"{dove}: non capisco la formula «{formula}» ({e})") from None
    if max(abs(da), abs(a)) <= 13:  # fino a circa 4π
        albero = _in_radianti(albero)
    punti = []
    for i in range(121):
        x = da + (a - da) * i / 120
        try:
            y = float(calcolo.calcola(albero, {"x": calcolo.numero(f"{x:.6f}")}))
        except (calcolo.ErroreCalcolo, OverflowError, TypeError, ValueError, ZeroDivisionError):
            punti.append(None)
            continue
        punti.append([round(x, 4), round(y, 4)])
    if None in punti[1:-1]:  # vicino a un asintoto i valori scappano: si tiene la parte che si legge
        limite = 2.2 * max(abs(da), abs(a))
        punti = [p if p and abs(p[1]) <= limite else None for p in punti]
    puliti = [p for i, p in enumerate(punti) if p or (i and punti[i - 1])]
    while puliti and puliti[-1] is None:
        puliti.pop()
    if sum(p is not None for p in puliti) < 2:
        raise _Sbagliato(f"{dove}: la formula non dà punti tra {tavole.numero(da)} e {tavole.numero(a)}")
    return puliti


def _una_curva(c: dict, i: int, piu: bool, scritti) -> dict:
    if not isinstance(c, dict):
        raise _Sbagliato(f"la curva {i} non è scritta bene")
    dove = f"la curva {i}"
    nome = _testo(c.get("nome"), 26, f"il nome della curva {i}", serve=piu)
    if c.get("formula"):
        return {"nome": nome, "formula": str(c["formula"])[:80], "punti": _con_formula(c, dove)}
    if c.get("punti"):
        punti = [[_numero(p[0], dove), _numero(p[1], dove)] for p in _lista(c["punti"], "punti", 2, 40) if isinstance(p, (list, tuple)) and len(p) == 2]
        if len(punti) < 2:
            raise _Sbagliato(f"{dove}: ogni punto è [x, y]")
        _scritti([v for p in punti for v in p if v not in (0, 1)], scritti, dove)
        return {"nome": nome, "punti": sorted(punti), **({"solo_punti": True} if c.get("solo_punti") else {})}
    andamento = " ".join(str(c.get("andamento") or "").split())
    per = {a.casefold(): a for a in tavole.ANDAMENTI}
    if andamento.casefold() not in per:
        raise _Sbagliato(f"{dove}: l'andamento «{andamento}» non esiste. Scegline uno tra: {', '.join(tavole.ANDAMENTI)}")
    uscita = {"nome": nome, "andamento": per[andamento.casefold()]}
    if isinstance(c.get("sposta"), list) and len(c["sposta"]) == 2:
        sposta = [max(-5.0, min(5.0, _numero(v, dove))) for v in c["sposta"]]
        if any(sposta):
            uscita["sposta"] = sposta
    if c.get("altezza") not in (None, ""):
        uscita["altezza"] = max(2.0, min(10.0, _numero(c["altezza"], dove)))
    return uscita


def _curve(o: dict, scritti) -> dict:
    grezze = _lista(o.get("curve"), "curve", 1, 3)
    curve = [_una_curva(c, i, len(grezze) > 1, scritti) for i, c in enumerate(grezze, start=1)]
    nomi = [c["nome"] for c in curve]
    if len(set(nomi)) < len(nomi):
        raise _Sbagliato("due curve hanno lo stesso nome")
    con_numeri = ["punti" in c for c in curve]
    if any(con_numeri) and not all(con_numeri):
        raise _Sbagliato("in un grafico le curve sono tutte con i numeri (punti o formula) o tutte con l'andamento a parole")
    a_numeri = all(con_numeri)
    uguali = [(c.get("andamento"), tuple(c.get("sposta") or (0, 0)), c.get("altezza")) for c in curve]
    if not a_numeri and len(set(uguali)) < len(uguali):
        raise _Sbagliato('due curve hanno lo stesso andamento e finiscono una sull\'altra: usa "sposta" o "altezza"')
    per_nome = {c["nome"]: c for c in curve}

    def trova(nome) -> dict:
        nome = " ".join(str(nome or "").split())
        if nome in per_nome:
            return per_nome[nome]
        if len(curve) == 1:
            return curve[0]
        raise _Sbagliato(f"la curva «{nome}» non c'è tra le curve del grafico")

    segni = []
    for x in _lista(o.get("segni") or [], "segni", 0, 5):
        if not isinstance(x, dict):
            continue
        c = trova(x.get("curva"))
        s = {"curva": c["nome"], "x": _numero(x.get("x"), "un punto segnato"), "sigla_x": _sigla(x.get("sigla_x")),
             "sigla_y": _sigla(x.get("sigla_y")), "nome": _testo(x.get("nome"), 28, "il nome di un punto segnato", serve=False)}
        if a_numeri:
            veri = [p for p in c["punti"] if p]
            vicino = min(veri, key=lambda p: abs(p[0] - s["x"]))
            if abs(vicino[0] - s["x"]) > (veri[-1][0] - veri[0][0] or 1) / 60:
                raise _Sbagliato(f"il punto segnato con x = {tavole.numero(s['x'])} non è sulla curva")
            s.update(x=vicino[0], y=vicino[1])
        else:
            f = tavole.funzione(c)
            y = f(s["x"]) if f and 0 <= s["x"] <= 10 else None
            if y is None or not 0 <= y <= 10:
                raise _Sbagliato(f"il punto segnato con x = {tavole.numero(s['x'])} esce dal grafico: x va da 0 a 10")
        segni.append(s)
    incroci = []
    for x in (_lista(o.get("incroci") or [], "incroci", 0, 3) if not a_numeri else []):
        if not isinstance(x, dict) or not isinstance(x.get("curve"), list) or len(x["curve"]) != 2:
            raise _Sbagliato('ogni incrocio ha "curve" con due nomi')
        a, b = trova(x["curve"][0]), trova(x["curve"][1])
        if a is b or not tavole.incrocio(a, b):
            raise _Sbagliato(f"le curve «{a['nome']}» e «{b['nome']}» non si incontrano dentro il grafico: cambia l'altezza o lo spostamento "
                             "di una delle due, oppure togli l'incrocio")
        incroci.append({"curve": [a["nome"], b["nome"]], "nome": _testo(x.get("nome"), 28, "il nome dell'incrocio", serve=False),
                        "sigla_x": _sigla(x.get("sigla_x")), "sigla_y": _sigla(x.get("sigla_y"))})
    return {"asse_x": _asse(o.get("asse_x"), "x"), "asse_y": _asse(o.get("asse_y"), "y"), "curve": curve, "segni": segni,
            "incroci": incroci, "gradini": o.get("gradini") is True and len(segni) > 1}


def _barre(o: dict, scritti) -> dict:
    categorie = [_testo(c, 40, "il nome di una barra") for c in _lista(o.get("categorie"), "categorie", 2, 8)]
    serie = []
    for x in _lista(o.get("serie"), "serie", 1, 3):
        if not isinstance(x, dict) or not isinstance(x.get("valori"), list) or len(x["valori"]) != len(categorie):
            raise _Sbagliato('ogni serie ha "valori" con un numero per ogni categoria')
        valori = [_numero(v, "un valore delle barre") for v in x["valori"]]
        if min(valori) < 0:
            raise _Sbagliato("le barre non possono avere valori sotto zero: usa una curva con i punti")
        _scritti([v for v in valori if v], scritti, "le barre")
        serie.append({"nome": _testo(x.get("nome"), 26, "il nome di una serie", serve=len(o["serie"]) > 1), "valori": valori})
    return {"unita": _testo(o.get("unita"), 40, "l'unità", serve=False), "categorie": categorie, "serie": serie}


def _nodi(o: dict, minimo: int, massimo: int, lungo: int) -> tuple[list[dict], dict]:
    nodi, visti = [], {}
    for x in _lista(o.get("nodi"), "nodi", minimo, massimo):
        if not isinstance(x, dict) or not str(x.get("id") or "").strip():
            raise _Sbagliato('ogni nodo ha "id" e "testo"')
        ident = str(x["id"]).strip()[:20]
        if ident in visti:
            raise _Sbagliato(f"due nodi hanno lo stesso id «{ident}»")
        visti[ident] = _testo(x.get("testo"), lungo, "il testo di un riquadro")
        nodi.append({"id": ident, "testo": visti[ident]})
    return nodi, visti


def _frecce(o: dict, ids, minimo: int, massimo: int, lungo: int, serve: bool) -> list[dict]:
    frecce, viste = [], set()
    for x in _lista(o.get("frecce"), "frecce", minimo, massimo):
        if not isinstance(x, dict):
            raise _Sbagliato('ogni freccia ha "da" e "a"')
        da, a = str(x.get("da") or "").strip()[:20], str(x.get("a") or "").strip()[:20]
        if da not in ids or a not in ids or da == a:
            raise _Sbagliato(f"la freccia da «{da}» a «{a}» non unisce due riquadri diversi del disegno")
        testo = _testo(x.get("testo"), lungo, "la scritta di una freccia", serve=serve)
        if (da, a, testo if serve else None) in viste:
            continue
        viste.add((da, a, testo if serve else None))
        frecce.append({"da": da, "a": a, "testo": testo})
    return frecce


def _flusso(o: dict, scritti) -> dict:
    nodi, ids = _nodi(o, 3, 10, 64)
    frecce = _frecce(o, ids, 2, 14, 26, False)
    livelli = tavole.piani(list(ids), [(f["da"], f["a"]) for f in frecce])
    if livelli is None:
        raise _Sbagliato('le frecce fanno un giro: usa la forma "ciclo" (passaggi che tornano all\'inizio) o "scambi" (chi dà che cosa a chi)')
    soli = [n for n in ids if not any(n in (f["da"], f["a"]) for f in frecce)]
    if soli:
        raise _Sbagliato(f"il riquadro «{ids[soli[0]]}» non ha nessuna freccia")
    valori = list(livelli.values())
    if max(valori.count(k) for k in set(valori)) > 3:
        raise _Sbagliato('più di tre riquadri sulla stessa riga non si leggono sul telefono: raggruppane qualcuno o usa la forma "albero"')
    if max(valori) > 6:
        raise _Sbagliato("al massimo sette riquadri uno sotto l'altro")
    return {"nodi": nodi, "frecce": frecce}


def _ciclo(o: dict, scritti) -> dict:
    return {"voci": [_testo(v, 64, "un passaggio del ciclo") for v in _lista(o.get("voci"), "voci", 3, 7)]}


def _scambi(o: dict, scritti) -> dict:
    nodi, ids = _nodi(o, 2, 4, 34)
    massimo = 4 if len(nodi) == 2 else 2
    frecce = _frecce(o, ids, 2, 4 if len(nodi) == 2 else 7, 46, True)
    for n in ids:
        if not any(n in (f["da"], f["a"]) for f in frecce):
            raise _Sbagliato(f"«{ids[n]}» non dà e non riceve niente")
        for m in ids:
            if n < m and sum({f["da"], f["a"]} == {n, m} for f in frecce) > massimo:
                raise _Sbagliato(f"troppe frecce tra «{ids[n]}» e «{ids[m]}»: al massimo {massimo}, unisci le scritte")
    return {"nodi": nodi, "frecce": frecce}


def _albero(o: dict, scritti) -> dict:
    r = o.get("radice") if isinstance(o.get("radice"), dict) else {}
    rami = []
    for x in _lista(r.get("figli"), "figli", 2, 7):
        x = x if isinstance(x, dict) else {"testo": x}
        foglie = [{"testo": _testo(f.get("testo") if isinstance(f, dict) else f, 70, "una foglia dell'albero")}
                  for f in _lista(x.get("figli") or [], "figli", 0, 5)]
        rami.append({"testo": _testo(x.get("testo"), 48, "un ramo dell'albero"), "figli": foglie})
    return {"radice": {"testo": _testo(r.get("testo"), 48, "la radice dell'albero"), "figli": rami}}


def _piramide(o: dict, scritti) -> dict:
    voci = [x if isinstance(x, dict) else {"testo": x} for x in _lista(o.get("voci"), "voci", 3, 6)]
    return {"voci": [{"testo": _testo(x.get("testo"), 42, "un gradino della piramide"),
                      "nota": _testo(x.get("nota"), 80, "la nota di un gradino", serve=False)} for x in voci]}


def _tempo(o: dict, scritti) -> dict:
    voci = []
    for x in _lista(o.get("voci"), "voci", 3, 9):
        if not isinstance(x, dict):
            raise _Sbagliato('ogni voce ha "quando" e "cosa"')
        quando = _testo(x.get("quando"), 24, "una data")
        _scritti([float(v) for v in re.findall(r"\d{3,4}", quando)], scritti, "la linea del tempo")
        voci.append({"quando": quando, "cosa": _testo(x.get("cosa"), 100, "un fatto della linea del tempo")})
    return {"voci": voci}


_PULISCI = {"curve": _curve, "barre": _barre, "flusso": _flusso, "ciclo": _ciclo, "scambi": _scambi, "albero": _albero,
            "piramide": _piramide, "tempo": _tempo}
_CON_PEDICE = re.compile(r"(?<![\w₀-₉])[^\W\d_]{1,2}[₀-₉]+")


def sigle(disegno: dict) -> set[str]:
    if disegno["forma"] != "curve":
        return set()
    assi = {disegno["asse_x"]["sigla"], disegno["asse_y"]["sigla"]}
    return {s for s in assi | {x.get(k) for x in disegno["segni"] + disegno["incroci"] for k in ("sigla_x", "sigla_y", "nome")} if s}


def _didascalia(v, disegno: dict) -> str | None:
    """La didascalia, con le sigle scritte come nel disegno; una sigla che nel disegno non c'è è un errore."""
    t = _testo(v, DIDASCALIA, "la didascalia", serve=False)
    if not t or disegno["forma"] != "curve":
        return t
    ci_sono = sigle(disegno)

    def come_nel_disegno(m: re.Match) -> str:
        sigla = m.group(1) + m.group(2).translate(_PEDICI)
        return sigla if sigla in ci_sono else m.group(0)

    t = re.sub(r"(?<![^\W\d_])([^\W\d_])_?(\d)(?!\d)", come_nel_disegno, t)
    tutte = set(_CON_PEDICE.findall(re.sub(r"([₀-₉])(?=[^\W\d_])", r"\1 ", t)))  # "N₁N₂" è un tratto: due sigle
    mancano = sorted(s for s in tutte if s not in ci_sono)
    if mancano:
        raise _Sbagliato(f"la didascalia nomina {', '.join(mancano)}, che nel disegno non c'è: mettilo tra i segni o toglilo")
    return t


def _fila(disegno: dict) -> bool:
    """Un diagramma a blocchi dove ogni riquadro ha al massimo una freccia che entra e una che esce."""
    if disegno["forma"] != "flusso":
        return False
    da, a = [f["da"] for f in disegno["frecce"]], [f["a"] for f in disegno["frecce"]]
    return len(set(da)) == len(da) and len(set(a)) == len(a)


def pulisci(o, testo_documenti: str | None = None, fila: bool = True) -> tuple[dict | None, str | None]:
    """({"titolo", "didascalia", "disegno"}, None) oppure (None, che cosa non va). Con `testo_documenti` i numeri e gli anni
    devono esserci scritti. `fila`: va bene anche un diagramma a blocchi che è solo una fila (se lo chiede lo studente)."""
    if not isinstance(o, dict):
        return None, "non è un disegno"
    dentro = {**o["disegno"], **{k: v for k, v in o.items() if k != "disegno"}} if isinstance(o.get("disegno"), dict) else o
    forma = str(dentro.get("forma") or "").strip().lower()
    if forma not in FORME:
        return None, f"la forma «{forma}» non esiste: scegli tra {', '.join(FORME)}"
    scritti = numeri_scritti(testo_documenti) if testo_documenti is not None else None
    try:
        titolo = _testo(dentro.get("titolo"), TITOLO, "il titolo")
        disegno = {"forma": forma, **_PULISCI[forma](dentro, scritti)}
        if not fila and _fila(disegno):
            raise _Sbagliato("è una fila semplice, uno dopo l'altro: lo schema la dice già a parole. Toglilo, oppure scegli una relazione che si "
                             "divide, si riunisce o torna indietro")
        fatto = {"titolo": titolo, "didascalia": _didascalia(dentro.get("didascalia"), disegno), "disegno": disegno}
        for nome, t in tavole.tavole(disegno).items():
            if guai := tavole.difetti(t):
                dove = "sul telefono" if nome == "stretta" else "sul computer"
                return None, f"le scritte non ci stanno ({dove}: {guai[0]}): accorcia i testi o togli qualcosa"
    except _Sbagliato as e:
        return None, str(e)
    except (KeyError, TypeError, ValueError, ZeroDivisionError, IndexError, AttributeError) as e:
        log.warning("disegno scritto male (%s): %s", type(e).__name__, str(o)[:300])
        return None, "è scritto male: segui lo schema della sua forma"
    return fatto, None


# --------------------------------------------------------------------------- a parole, per le app e per il modello

def _segnati(s: dict) -> str:
    return ", ".join(x for x in (s.get("nome"), " e ".join(y for y in (s.get("sigla_x"), s.get("sigla_y")) if y)) if x)


def a_parole(b: dict) -> str:
    """Il disegno raccontato: per chi non lo vede, per «Non ho capito» e per il modello che decide una modifica."""
    d, righe = b["disegno"], []
    forma = d["forma"]
    if forma == "curve":
        nomi = [" = ".join(p for p in (d[a].get("sigla"), d[a].get("nome")) if p) for a in ("asse_x", "asse_y")]
        righe.append(f"Grafico con due assi: in orizzontale {nomi[0]}, in verticale {nomi[1]}.")
        for c in d["curve"]:
            nome = f"La curva «{c['nome']}»" if c.get("nome") else "La curva"
            if c.get("formula"):
                righe.append(f"{nome} è {c['formula']}.")
            elif c.get("punti"):
                righe.append(f"{nome} passa per " + "; ".join(f"({tavole.numero(x)}; {tavole.numero(y)})" for x, y in filter(None, c["punti"])) + ".")
            else:
                righe.append(f"{nome}: {c['andamento']}{', spostata' if c.get('sposta') else ''}.")
        righe += [f"Punto segnato: {x}." for x in map(_segnati, d["segni"]) if x]
        righe += [f"«{s['curve'][0]}» e «{s['curve'][1]}» si incontrano{': ' + _segnati(s) if _segnati(s) else ''}." for s in d["incroci"]]
    elif forma == "barre":
        unita = f" ({d['unita']})" if d.get("unita") else ""
        for s in d["serie"]:
            righe.append((f"{s['nome']}: " if s.get("nome") else "Barre: ")
                         + "; ".join(f"{c} {tavole.numero(v)}" for c, v in zip(d["categorie"], s["valori"])) + f"{unita}.")
    elif forma in ("flusso", "scambi"):
        testi = {n["id"]: n["testo"] for n in d["nodi"]}
        righe += [f"{testi[f['da']]} → {testi[f['a']]}" + (f" ({f['testo']})" if f.get("testo") else "") + "." for f in d["frecce"]]
    elif forma == "ciclo":
        righe.append("Ciclo: " + " → ".join(d["voci"]) + " → e si ricomincia.")
    elif forma == "albero":
        righe.append(d["radice"]["testo"] + ": " + "; ".join(
            x["testo"] + (" (" + ", ".join(f["testo"] for f in x["figli"]) + ")" if x["figli"] else "") for x in d["radice"]["figli"]) + ".")
    elif forma == "piramide":
        righe.append("Piramide, dall'alto: " + "; ".join(x["testo"] + (f" ({x['nota']})" if x.get("nota") else "") for x in d["voci"]) + ".")
    else:
        righe.append("Linea del tempo: " + "; ".join(f"{x['quando']} {x['cosa']}" for x in d["voci"]) + ".")
    return " ".join([*righe, b.get("didascalia") or ""]).strip()


@lru_cache(maxsize=256)
def _tavole(chiave: str) -> dict:
    return tavole.tavole(json.loads(chiave))


def con_tavole(contenuto: dict | None) -> dict | None:
    """Il contenuto di uno schema come lo vogliono le app: a ogni disegno le sue tavole e il racconto a parole."""
    for s in (contenuto or {}).get("sezioni") or []:
        for b in s.get("blocchi") or []:
            if b.get("tipo") == "disegno":
                try:
                    b["tavole"] = _tavole(json.dumps(b["disegno"], ensure_ascii=False))
                    b["parole"] = a_parole(b)
                except Exception:  # un disegno che non si disegna più non deve chiudere lo schema
                    log.exception("disegno %s non disegnato", b.get("n"))
    return contenuto


def numero_nuovo(contenuto: dict) -> int:
    usati = [int(b.get("n") or 0) for s in contenuto.get("sezioni") or [] for b in s["blocchi"] if b.get("tipo") == "disegno"]
    return max(usati, default=0) + 1


def blocco(n: int, pulito: dict, fonti: list[str] | None = None) -> dict:
    return {"tipo": "disegno", "n": n, "fonti": list(fonti or []), **pulito}


def a_blocchi(sezione: dict) -> str:
    """La parte con i blocchi numerati, per dire al modello dove può stare il disegno ("dopo")."""
    from . import schema_ripasso  # qui per non girare in tondo

    righe = []
    for i, b in enumerate(sezione["blocchi"], start=1):
        if b.get("tipo") == "immagine":
            righe.append(f"[{i}] (una foto: {b.get('didascalia') or ''})")
        else:
            righe.append(f"[{i}] " + schema_ripasso.testo_a_righe({"blocchi": [b]}, con_disegni=True).replace("\n", "\n    "))
    return "\n".join(righe)


def _dopo(v, quanti_blocchi: int) -> int:
    """Dopo quale blocco va il disegno. Mai prima del primo: prima si legge di che cosa si parla."""
    n = _intero(v)
    return quanti_blocchi if n is None else max(min(1, quanti_blocchi), min(quanti_blocchi, n))


# --------------------------------------------------------------------------- le figure del libro

def figure(brani: list[dict]) -> str:
    """Quello che i documenti dicono intorno alle loro figure: il modello ne prende sigle, assi e nomi."""
    pezzi, totale = [], 0
    for b in brani:
        if not _FIGURA.search(b["testo"]):
            continue
        pezzo = f"[{b['id']}] {b.get('titolo') or ''}\n{b['testo']}"[:2_500]
        if totale + len(pezzo) > CARATTERI_FIGURE:
            break
        pezzi.append(pezzo)
        totale += len(pezzo)
    return "\n\n".join(pezzi)


def foto_pagine(conn, dati_dir: str, brani: list[dict], massimo: int = FOTO_MASSIME) -> list[str]:
    """Le foto (jpeg in base64) delle pagine che hanno una figura o un grafico, nell'ordine dei brani."""
    viste, uscita = set(), []
    for b in brani:
        m = b.get("materiale_id")
        if len(uscita) >= massimo or not m or m in viste or not _FIGURA.search(b["testo"]):
            continue
        viste.add(m)
        r = conn.execute("SELECT percorso, formato FROM materiali WHERE id = ?", (m,)).fetchone()
        if r is None or str(r["formato"] or "").lower() not in ("jpg", "jpeg", "png", "webp") or not r["percorso"]:
            continue
        try:
            jpeg = immagini.in_jpeg((Path(dati_dir) / r["percorso"]).read_bytes(), LATO_FOTO)
        except OSError:
            continue
        if jpeg:
            uscita.append(base64.b64encode(jpeg).decode())
    return uscita


# --------------------------------------------------------------------------- chiedere i disegni al modello

def _prova(chiedi, compito: str, fai_messaggi, foto: list[str], valida, max_token: int, cosa: str, dati: dict) -> dict | None:
    """Con le foto delle pagine; se non va (la riserva le foto non le vede) ancora una volta senza."""
    for viste in ([foto, []] if foto else [[]]):
        try:
            return chiedi(compito, fai_messaggi(viste), valida(), max_token, cosa, dati)
        except (RispostaNonUsabile, ErroreFornitore) as e:
            log.warning("%s: %s%s", cosa, getattr(e, "frase", e), " (riprovo senza le foto)" if viste else "")
    return None


def _fonti(v, validi: set[str]) -> list[str]:
    return list(dict.fromkeys(str(x) for x in (v if isinstance(v, list) else []) if str(x) in validi))[:4]


def uno(chiedi, *, parte: dict, che_cosa: str, richiesta: str, brani: list[dict], foto: list[str], attuale: dict | None = None,
        cosa: str = "Modifica · disegno") -> tuple[dict | None, int, list[str]]:
    """Un disegno per una parte: (blocco pulito o None, dopo quale blocco, fonti). `attuale`: quello da cambiare."""
    com_e = a_blocchi(parte)
    scritto = "\n".join([com_e, *(b["testo"] for b in brani), richiesta])

    def valida():
        giro = []

        def controlla(o: dict) -> list[str]:
            giro.append(1)
            if "disegno" not in o:
                return ['serve "disegno"']
            guaio = pulisci(o["disegno"], scritto)[1] if o["disegno"] is not None else None
            return [guaio] if guaio and len(giro) == 1 else []
        return controlla

    prima = None
    if attuale:
        prima = {"titolo": attuale["titolo"], "didascalia": attuale.get("didascalia"), **json.loads(json.dumps(attuale["disegno"]))}
        for c in prima.get("curve") or []:
            if c.get("formula"):  # i punti li ricava il programma
                c.pop("punti", None)
    o = _prova(chiedi, "schema_disegno", lambda viste: prompt_studio.messaggi_disegno(
        parte["titolo"], com_e, che_cosa, richiesta, figure(brani), json.dumps(prima, ensure_ascii=False) if prima else None, viste),
        foto, valida, TOKEN_DISEGNO, cosa, {"parte": parte, "che_cosa": che_cosa})
    quanti_blocchi = len(parte["blocchi"])
    if not o or not o.get("disegno"):
        return None, quanti_blocchi, []
    pulito, guaio = pulisci(o["disegno"], scritto)
    if guaio:
        log.warning("%s: disegno scartato, %s", cosa, guaio)
    return pulito, _dopo(o.get("dopo"), quanti_blocchi), _fonti(o.get("fonti"), {b["id"] for b in brani})


def proponi(chiedi, *, argomento: str, materia: str, sezioni: list[dict], massimo: int, indicazioni: str | None, brani: list[dict],
            foto: list[str]) -> tuple[list[dict], list[str]]:
    """I disegni di uno schema appena scritto: [{"sezione", "dopo", "fonti", "pulito"}], al massimo due per parte, e gli avvisi."""
    servono, mista = grafici_minimi(materia)
    if servono:
        massimo = max(massimo, servono + 1)
    parti = "\n\n".join(f"PARTE {s['n']} — {s['titolo']}\n{a_blocchi(s)}" for s in sezioni)[:CARATTERI_PARTI]
    scritto = "\n".join([parti, *(b["testo"] for b in brani)])
    per_numero, validi = {s["n"]: s for s in sezioni}, {b["id"] for b in brani}
    uscita, per_parte = [], {}

    def obbligatori(o: dict) -> int:
        return servono if not mista or o.get("economia") is True else 0

    def scelti(o: dict, quanti_posti: int, quanti_grafici: int) -> list[dict]:
        """Al massimo quelli che ci stanno; dove i grafici sono obbligatori passano per primi."""
        voci = [d for d in o["disegni"] if isinstance(d, dict)] if isinstance(o.get("disegni"), list) else []
        return sorted(voci, key=lambda d: d.get("forma") not in GRAFICI)[:quanti_posti] if quanti_grafici else voci[:quanti_posti]

    def valida(quanti_posti: int, grafici: int):
        giro = []

        def controlla(o: dict) -> list[str]:
            giro.append(1)
            if not isinstance(o.get("disegni"), list):
                return ['serve "disegni", una lista (anche vuota)']
            if len(giro) > 1:  # al secondo giro si tengono quelli che vanno bene
                return []
            minimo = min(grafici, obbligatori(o))
            provati = [(i, d.get("forma"), pulisci(d, scritto, fila=False)[1]) for i, d in enumerate(scelti(o, quanti_posti, minimo), start=1)]
            guai = [f"disegno {i}: {g}" for i, _, g in provati if g]
            if sum(forma in GRAFICI for _, forma, _ in provati) < minimo:
                guai.append(f'servono almeno {minimo} grafici con gli assi ("curve" o "barre"): è obbligatorio')
            return guai
        return controlla

    def chiedi_disegni(quanti_posti: int, grafici: int, gia: list[str]) -> dict:
        o = _prova(chiedi, "schema_disegni", lambda viste: prompt_studio.messaggi_disegni(
            argomento, materia, parti, quanti_posti, indicazioni if chiesti(indicazioni) else None, figure(brani), viste, grafici, mista, gia),
            foto, lambda: valida(quanti_posti, grafici), min(14_000, 2_000 + 60 * len(sezioni) + 1_100 * quanti_posti), "Schema · disegni",
            {"sezioni": sezioni}) or {}
        for d in scelti(o, quanti_posti, min(grafici, obbligatori(o))):
            pulito, guaio = pulisci(d, scritto, fila=False)
            if guaio:
                log.warning("Schema · disegni: scartato, %s", guaio)
                continue
            n = _intero(d.get("parte"))
            doppio = pulito["titolo"].casefold() in (x["pulito"]["titolo"].casefold() for x in uscita)
            if n not in per_numero or per_parte.get(n, 0) >= (3 if gia else 2) or doppio:
                continue
            per_parte[n] = per_parte.get(n, 0) + 1
            uscita.append({"sezione": n, "dopo": _dopo(d.get("dopo"), len(per_numero[n]["blocchi"])),
                           "fonti": _fonti(d.get("fonti"), validi), "pulito": pulito})
        return o

    def mancano(minimo: int) -> int:
        return max(0, minimo - sum(x["pulito"]["disegno"]["forma"] in GRAFICI for x in uscita))

    minimo = obbligatori(chiedi_disegni(massimo, servono, []))
    if mancano(minimo):  # obbligatori: si chiede ancora una volta, solo i grafici che mancano
        mista = False
        chiedi_disegni(mancano(minimo), mancano(minimo), [x["pulito"]["titolo"] for x in uscita] or ["nessuno"])
    avvisi = []
    if mancano(minimo):
        fatti = minimo - mancano(minimo)
        avvisi.append(f"{'Ho fatto solo 1 grafico' if fatti == 1 else 'Non ho fatto grafici'}: nei documenti non ho trovato altro da mettere "
                      "su un grafico.")
    return uscita, avvisi


def frasi(fatti: list[dict]) -> list[str]:
    """Che cosa dire nella nota di una modifica."""
    detto = {"aggiungi": "Ho disegnato", "cambia": "Ho rifatto il disegno", "togli": "Ho tolto il disegno"}
    uscita = [f"{detto[x['azione']]} «{x['titolo']}»." for x in fatti if x.get("ok")]
    if any(not x.get("ok") for x in fatti):
        uscita.append("Un disegno non mi è venuto bene e non l'ho messo: scrivi che cosa deve mostrare.")
    return uscita
