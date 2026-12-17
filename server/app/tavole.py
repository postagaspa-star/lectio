"""Le tavole dei disegni (contratto 18.2, dalla 1.12.0, richiesta di Andrea del 17/12/2026): dove va ogni linea e ogni scritta.

Il modello dice solo CHE COSA disegnare (disegni.py); qui si decide DOVE, con le misure vere delle lettere. Una tavola è un
elenco di segni semplici (linee, riquadri, cerchi, testi) che il computer, il telefono e il PDF disegnano allo stesso modo.
Così un punto sta sempre sulla sua curva, una scritta non esce dal riquadro e due scritte non si accavallano: se non c'è
modo di farci stare tutto, `difetti` lo dice e il disegno non entra nello schema.

Ogni disegno ha due tavole: "larga" (640) per il computer e il PDF, "stretta" (340) per il telefono.

I segni: ["l", x1, y1, x2, y2, classe] linea · ["p", [x, y, x, y, …], classe] spezzata · ["g", [x, y, …], classe] poligono pieno ·
["r", x, y, w, h, raggio, classe] riquadro · ["c", x, y, raggio, classe] cerchio ·
["t", x, y, testo, "i"|"m"|"f", corpo, peso, classe] testo su una riga (i = da sinistra, m = al centro, f = fino a x)."""

import itertools
import math
import re

LARGA, STRETTA = 640, 340
LARGHEZZE = {"larga": LARGA, "stretta": STRETTA}

# Le larghezze delle lettere di Figtree a 700, in millesimi del corpo (il carattere di Lectio; per i pesi più leggeri è
# qualche centesimo in più del vero: meglio così che corto).
_LETTERE = {
    219: "‘’", 238: " ", 245: "'", 246: "lĺ", 248: ".", 256: "|", 257: ",", 260: "·", 262: "iìíîï", 280: "₁¹", 289: "IÌÍÎ", 291: "j",
    301: ":", 305: ";", 312: "!", 344: "[]", 355: "₃³", 362: "₆₉", 367: "₂₅²", 378: "°", 379: "r", 382: "()", 384: "₈", 393: "f",
    395: "₄⁴", 402: "t", 406: "₀", 408: "-", 412: '"', 415: "“”", 422: "1", 432: "/\\", 434: "_", 466: "s", 468: "•", 477: "z", 481: "ś",
    488: "*", 513: "?", 528: "àáâä", 533: "a", 536: "x", 537: "L", 538: "k", 546: "cç", 550: "–", 552: "J", 554: "$Fe", 556: "37v",
    557: "èéêë", 568: "nuñùúûü", 570: "h", 576: "yý", 579: "2", 580: "69", 581: "5oòóôö", 584: "T", 587: "ß", 589: "EÈÉ", 592: "q", 595: "d£",
    596: "b", 601: "gp", 603: "P", 607: "S", 612: "8B", 632: "+<=>Z«»±×÷−≠≤≥", 633: "4", 645: "R", 647: "&Y", 648: "0", 666: "K", 667: "~",
    679: "X", 695: "€", 700: "D", 704: "UÙ", 709: "…", 714: "AÀ", 722: "V", 725: "C", 733: "↑↓", 743: "G", 750: "H", 751: "←→", 773: "N",
    787: "OÒ", 789: "Q", 813: "%", 835: "w", 857: "M", 872: "m", 985: "W", 1100: "—",
}
_LARGHE = {lettera: peso for peso, lettere in _LETTERE.items() for lettera in lettere}


def misura(testo: str, corpo: float, peso: int = 600) -> float:
    """Quanto è largo un testo nel carattere di Lectio, in px. Una lettera che il carattere non ha conta come una larga."""
    return sum(_LARGHE.get(c, 680) for c in testo) * corpo / 1000


# --------------------------------------------------------------------------- testi

def a_capo(testo: str, massima: float, corpo: float, peso: int = 600, misura=misura) -> list[str]:
    """Le righe di un testo largo al massimo `massima`. Una parola più larga della riga si spezza sul suo trattino
    ("Imprenditori-capitalisti"), se no dove serve, con un trattino in più."""
    righe, riga = [], ""
    parole = []
    for parola in str(testo or "").split():
        pezzi = re.findall(r"[^-/]+[-/]?|[-/]", parola) if misura(parola, corpo, peso) > massima else [parola]
        parole += [(pezzo, i > 0) for i, pezzo in enumerate(pezzi)]
    for parola, attaccata in parole:
        while misura(parola, corpo, peso) > massima and len(parola) > 3:
            taglio = len(parola) - 1
            while taglio > 2 and misura(parola[:taglio] + "-", corpo, peso) > massima:
                taglio -= 1
            if riga:
                righe.append(riga)
                riga = ""
            righe.append(parola[:taglio] + "-")
            parola = parola[taglio:]
        prova = f"{riga}{'' if attaccata else ' '}{parola}".strip()
        if riga and misura(prova, corpo, peso) > massima:
            righe.append(riga)
            riga = parola
        else:
            riga = prova
    if riga:
        righe.append(riga)
    return righe


def _n(x: float) -> float:
    x = round(float(x), 1)
    return int(x) if x == int(x) else x


class Tavola:
    """Raccoglie i segni di una tavola e sa quanto spazio occupano."""

    def __init__(self, larga: float, misura=misura):
        self.w, self.h, self.segni, self.misura = larga, 0.0, [], misura

    def linea(self, x1, y1, x2, y2, classe):
        self.segni.append(["l", _n(x1), _n(y1), _n(x2), _n(y2), classe])

    def spezzata(self, punti, classe):
        self.segni.append(["p", [_n(v) for p in punti for v in p], classe])

    def poligono(self, punti, classe):
        self.segni.append(["g", [_n(v) for p in punti for v in p], classe])

    def riquadro(self, x, y, w, h, raggio, classe):
        self.segni.append(["r", _n(x), _n(y), _n(w), _n(h), _n(raggio), classe])

    def cerchio(self, x, y, raggio, classe):
        self.segni.append(["c", _n(x), _n(y), _n(raggio), classe])

    def testo(self, x, y, testo, ancora="i", corpo=14, peso=600, classe="testo"):
        if testo:
            self.segni.append(["t", _n(x), _n(y), testo, ancora, corpo, peso, classe])

    def righe(self, x, y, righe, ancora="i", corpo=14, peso=600, classe="testo", passo=1.28):
        """Più righe di testo: y è la base della prima."""
        for i, r in enumerate(righe):
            self.testo(x, y + i * corpo * passo, r, ancora, corpo, peso, classe)

    def scheda(self, x, y, w, h, righe, corpo=14, peso=600, classe="scheda", classe_testo="scheda-t", raggio=12):
        """Un riquadro con il suo testo al centro."""
        self.riquadro(x, y, w, h, raggio, classe)
        alto = (len(righe) - 1) * corpo * 1.28
        self.righe(x + w / 2, y + h / 2 - alto / 2 + corpo * 0.35, righe, "m", corpo, peso, classe_testo)

    def freccia(self, punti, classe="freccia", punta=8):
        """Una spezzata con la punta in fondo. La linea si ferma alla base della punta, così non la buca."""
        punti = [tuple(p) for p in punti]
        (xa, ya), (xb, yb) = punti[-2], punti[-1]
        # La direzione si prende un po' prima, se l'ultimo tratto è cortissimo (una curva fatta di tanti pezzetti).
        for p in reversed(punti[:-1]):
            if math.hypot(xb - p[0], yb - p[1]) >= punta:
                xa, ya = p
                break
        d = math.hypot(xb - xa, yb - ya) or 1.0
        ux, uy = (xb - xa) / d, (yb - ya) / d
        base = (xb - ux * punta, yb - uy * punta)
        restano = [p for p in punti[:-1] if (xb - p[0]) * ux + (yb - p[1]) * uy > punta] or [punti[0]]
        self.spezzata(restano + [base], classe)
        m = punta * 0.55
        self.poligono([(xb, yb), (base[0] - uy * m, base[1] + ux * m), (base[0] + uy * m, base[1] - ux * m)], classe + "-punta")

    def fine(self, alta: float) -> dict:
        self.h = alta
        return {"w": _n(self.w), "h": _n(alta), "segni": self.segni}


def rettangolo_testo(s: list, misura=misura) -> tuple[float, float, float, float]:
    _, x, y, testo, ancora, corpo, peso, _c = s
    w = misura(testo, corpo, peso)
    sx = x if ancora == "i" else x - w / 2 if ancora == "m" else x - w
    return sx, y - corpo * 0.76, sx + w, y + corpo * 0.22


def _toccano(a, b, aria: float = 0.0) -> bool:
    return a[0] < b[2] + aria and b[0] < a[2] + aria and a[1] < b[3] + aria and b[1] < a[3] + aria


def difetti(tavola: dict, misura=misura) -> list[str]:
    """I testi che escono dalla tavola o che si toccano. Una tavola che va bene non ne ha."""
    testi = [(s[3], rettangolo_testo(s, misura)) for s in tavola["segni"] if s[0] == "t"]
    fuori = []
    for i, (t, r) in enumerate(testi):
        if r[0] < -1 or r[2] > tavola["w"] + 1 or r[1] < -1 or r[3] > tavola["h"] + 1:
            fuori.append(f"«{t}» esce dal disegno")
        fuori += [f"«{t}» e «{u}» si accavallano" for u, q in testi[i + 1:] if _toccano(r, q)]
    return fuori


# --------------------------------------------------------------------------- curve su due assi

def _esp(x: float) -> float:
    return (1 - math.exp(-x / 4)) / (1 - math.exp(-2.5))


# Gli andamenti si dicono a parole e li disegna il programma: x e y vanno da 0 a 10.
ANDAMENTI = {
    "retta che sale": lambda x: 1 + 0.8 * x,
    "retta che sale da zero": lambda x: 0.9 * x,
    "retta che scende": lambda x: 9 - 0.8 * x,
    "costante": lambda x: 5.0,
    "verticale": None,
    "cresce sempre meno": lambda x: 9 * _esp(x),
    "cresce sempre di più": lambda x: 0.4 + 8.6 * (math.exp(x / 3.2) - 1) / (math.exp(10 / 3.2) - 1),
    "scende sempre meno": lambda x: 9.4 - 8.6 * _esp(x),
    "scende sempre di più": lambda x: 9 - 8.6 * (math.exp(x / 3.2) - 1) / (math.exp(10 / 3.2) - 1),
    "sale e poi scende": lambda x: 8.8 * (1 - ((x - 5) / 5) ** 2),
    "scende e poi sale": lambda x: 1.2 + 7.6 * ((x - 5) / 5) ** 2,
    "a S": lambda x: 0.5 + 8.5 / (1 + math.exp(-1.15 * (x - 5))),
    "a onde": lambda x: 4.8 + 3 * math.sin(2 * math.pi * x / 5),
}


def funzione(curva: dict):
    """La funzione di una curva detta a parole, con lo spostamento e l'altezza; None per quella verticale."""
    base = ANDAMENTI[curva["andamento"]]
    if base is None:
        return None
    dx, dy = (curva.get("sposta") or [0, 0])
    scala = (curva.get("altezza") or 9) / 9
    return lambda x: base(min(10.0, max(0.0, x - dx))) * scala + dy if 0 <= x - dx <= 10 else None


def incrocio(a: dict, b: dict) -> tuple[float, float] | None:
    """Dove si incontrano due curve dette a parole."""
    fa, fb = funzione(a), funzione(b)
    if fa is None and fb is None:
        return None
    if fa is None or fb is None:
        x = 5.0 + ((a if fa is None else b).get("sposta") or [0, 0])[0]
        y = (fb or fa)(x)
        return (x, y) if y is not None and 0 <= y <= 10 else None
    prima = None
    for i in range(1001):
        x = i / 100
        ya, yb = fa(x), fb(x)
        if ya is None or yb is None:
            prima = None
            continue
        d = ya - yb
        if prima is not None and (prima[1] <= 0 <= d or prima[1] >= 0 >= d) and prima[1] != d and 0.3 < x < 9.9 and 0 < ya <= 10:
            return x, ya
        prima = (x, d)
    return None


def tacche(a: float, b: float, quante: int = 5) -> list[float]:
    """Tacche "tonde" (1, 2, 2,5, 5 per una potenza di dieci) che coprono da a a b."""
    if a == b:
        a, b = a - 1, b + 1
    grezzo = (b - a) / quante
    scala = 10 ** math.floor(math.log10(grezzo))
    passo = next(m * scala for m in (1, 2, 2.5, 5, 10) if m * scala >= grezzo)
    inizio, fine = math.floor(a / passo) * passo, math.ceil(b / passo) * passo
    return [round(inizio + i * passo, 10) for i in range(int(round((fine - inizio) / passo)) + 1)]


def intervallo(valori: list[float]) -> tuple[float, float]:
    """Un po' di spazio intorno ai punti; dati tutti positivi e vicini allo 0 partono da 0, come sul quaderno."""
    a, b = min(valori), max(valori)
    margine = (b - a) * 0.04
    a, b = a - margine, b + margine
    if min(valori) >= 0 and min(valori) <= 0.5 * max(valori):
        a = 0.0
    return a, b


def numero(v: float) -> str:
    """Un numero all'italiana: 1.250, 0,5."""
    v = float(v)
    testo = f"{v:,.4f}".rstrip("0").rstrip(".") if v != int(v) else f"{int(v):,}"
    if abs(v) < 10_000 and abs(v) == int(abs(v)):
        testo = str(int(v))  # 1929 è un anno: senza il punto
    else:
        testo = testo.replace(",", "§").replace(".", ",").replace("§", ".")
    return testo.replace("-", "−")


class _Posti:
    """Trova un posto libero per una scritta: mai su una curva, su una guida, su un punto o su un'altra scritta."""

    def __init__(self, t: Tavola, dentro: tuple[float, float, float, float]):
        self.t, self.dentro, self.punti, self.guide, self.rettangoli = t, dentro, [], [], []

    def occupa_linea(self, punti, guida: bool = False):
        for (xa, ya), (xb, yb) in zip(punti, punti[1:]):
            passi = max(1, int(math.hypot(xb - xa, yb - ya) / 3))
            (self.guide if guida else self.punti).extend([(xa + (xb - xa) * i / passi, ya + (yb - ya) * i / passi) for i in range(passi + 1)])

    def occupa(self, r):
        self.rettangoli.append(r)

    def libero(self, r, aria=3.0, guide: bool = True) -> bool:
        a, b, c, d = self.dentro
        if r[0] < a or r[1] < b or r[2] > c or r[3] > d or any(_toccano(r, q, aria) for q in self.rettangoli):
            return False
        return not any(r[0] - aria < x < r[2] + aria and r[1] - aria < y < r[3] + aria for x, y in self.punti + (self.guide if guide else []))

    def metti(self, testo, candidati, corpo, peso, classe) -> bool:
        """Al primo giro non tocca niente; al secondo può coprire una guida tratteggiata, con lo sfondo sotto la scritta."""
        for guide in (True, False):
            for x, y, ancora in candidati:
                r = rettangolo_testo(["t", x, y, testo, ancora, corpo, peso, classe], self.t.misura)
                if self.libero(r, guide=guide):
                    if not guide:
                        self.t.riquadro(r[0] - 3, r[1] - 1, r[2] - r[0] + 6, r[3] - r[1] + 2, 4, "lastra")
                    self.t.testo(x, y, testo, ancora, corpo, peso, classe)
                    self.occupa(r)
                    return True
        return False


def _distanzia(valori: list[float], minimo: float) -> list[float]:
    """Allarga le scritte troppo vicine su un asse senza spostarle più del necessario (stesso ordine)."""
    ordine = sorted(range(len(valori)), key=lambda i: valori[i])
    nuovi = [valori[i] for i in ordine]
    for _ in range(60):
        mossa = False
        for i in range(len(nuovi) - 1):
            manca = minimo - (nuovi[i + 1] - nuovi[i])
            if manca > 0.05:
                nuovi[i] -= manca / 2
                nuovi[i + 1] += manca / 2
                mossa = True
        if not mossa:
            break
    uscita = [0.0] * len(valori)
    for i, v in zip(ordine, nuovi):
        uscita[i] = v
    return uscita


def _nome_asse(asse: dict) -> list[tuple[str, int, str]]:
    """I pezzi del nome di un asse: la sigla in evidenza, poi il nome."""
    pezzi = []
    if asse.get("sigla"):
        pezzi.append((asse["sigla"], 800, "sigla"))
    if asse.get("nome"):
        pezzi.append((asse["nome"], 600, "tenue"))
    return pezzi


def _scrivi_asse(t: Tavola, asse: dict, x: float, y: float, fino: bool, corpo: float):
    pezzi = _nome_asse(asse)
    larghi = [t.misura(p, corpo, peso) for p, peso, _ in pezzi]
    totale = sum(larghi) + 6 * max(0, len(pezzi) - 1)
    cx = x - totale if fino else x
    for (testo, peso, classe), w in zip(pezzi, larghi):
        t.testo(cx, y, testo, "i", corpo, peso, classe)
        cx += w + 6


def _curve(d: dict, t: Tavola) -> dict:
    stretta = t.w < 500
    a_numeri = any(c.get("punti") for c in d["curve"])
    incroci = []
    for i in d.get("incroci") or []:
        per = {c["nome"]: c for c in d["curve"]}
        p = incrocio(per[i["curve"][0]], per[i["curve"][1]]) if not a_numeri else (i["x"], i["y"])
        if p:
            incroci.append({**i, "x": p[0], "y": p[1]})
    segnati = [{**s, "y": s["y"] if a_numeri else funzione(next(c for c in d["curve"] if c["nome"] == s["curva"]))(s["x"])}
               for s in d.get("segni") or []] + incroci
    corpo_asse = 13 if stretta else 14
    sigle_y = [s["sigla_y"] for s in segnati if s.get("sigla_y")]
    sigle_x = [s["sigla_x"] for s in segnati if s.get("sigla_x")]
    if a_numeri:
        xs = [p[0] for c in d["curve"] for p in c["punti"] if p]
        ys = [p[1] for c in d["curve"] for p in c["punti"] if p]
        tx, ty = tacche(min(xs), max(xs), 4 if stretta else 6), tacche(*intervallo(ys), 4 if stretta else 5)
        x_min, x_max, y_min, y_max = tx[0], tx[-1], ty[0], ty[-1]
    else:
        tx, ty, x_min, x_max, y_min, y_max = [], [], 0.0, 10.0, 0.0, 10.0
    largo_y = max([t.misura(s, 15, 700) for s in sigle_y] + [t.misura(numero(v), 12.5, 600) for v in ty] + [12])
    x0 = largo_y + 16
    # I nomi delle curve stanno in fondo alla loro linea: sul computer c'è il margine, sul telefono si cercano un posto.
    nomi = [c["nome"] for c in d["curve"] if c.get("nome")]
    largo_nomi = max([t.misura(x, 14, 700) for x in nomi] + [0])
    destra = min(largo_nomi + 14, 170) if not stretta else 12
    x1, alto_asse = t.w - destra - 8, 30
    y1 = alto_asse
    y0 = y1 + (230 if stretta else 280)

    def X(v):
        return x0 + (v - x_min) / (x_max - x_min) * (x1 - 22 - x0)

    def Y(v):
        return y0 - (v - y_min) / (y_max - y_min) * (y0 - y1 - 14)

    posti = _Posti(t, (x0 + 2, y1 - 4, t.w - 1, y0 - 3))
    for v in ty:
        t.linea(x0, Y(v), x1, Y(v), "griglia")
        t.testo(x0 - 8, Y(v) + 4.5, numero(v), "f", 12.5, 600, "tenue")
    for v in tx:
        t.linea(X(v), y0, X(v), y1 + 14, "griglia")
        t.testo(X(v), y0 + 18, numero(v), "m", 12.5, 600, "tenue")
    asse_x_y = Y(0) if y_min < 0 < y_max else y0
    asse_y_x = X(0) if x_min < 0 < x_max else x0
    # Le guide tratteggiate, dai punti agli assi.
    for s in segnati:
        px, py = X(s["x"]), Y(s["y"])
        if s.get("sigla_y"):
            t.linea(asse_y_x, py, px, py, "guida")
            posti.occupa_linea([(asse_y_x, py), (px, py)], guida=True)
        if s.get("sigla_x"):
            t.linea(px, py, px, asse_x_y, "guida")
            posti.occupa_linea([(px, py), (px, asse_x_y)], guida=True)
    # I gradini: di quanto cambia la curva da un punto all'altro.
    if d.get("gradini") and not a_numeri:
        in_fila = sorted((s for s in segnati if s.get("curva")), key=lambda s: s["x"])
        for a, b in zip(in_fila, in_fila[1:]):
            if a["curva"] == b["curva"]:
                t.linea(X(a["x"]), Y(a["y"]), X(b["x"]), Y(a["y"]), "guida")
                t.linea(X(b["x"]), Y(a["y"]), X(b["x"]), Y(b["y"]), "salto")
                posti.occupa_linea([(X(a["x"]), Y(a["y"])), (X(b["x"]), Y(a["y"]))], guida=True)
    t.freccia([(x0 if y_min < 0 < y_max else asse_y_x, asse_x_y), (x1, asse_x_y)], "asse", 9)
    t.freccia([(asse_y_x, y0), (asse_y_x, y1)], "asse", 9)
    posti.occupa_linea([(x0, asse_x_y), (x1, asse_x_y)])
    posti.occupa_linea([(asse_y_x, y0), (asse_y_x, y1)])
    disegnate = []
    for k, c in enumerate(d["curve"]):
        if a_numeri:
            # None in mezzo = la funzione lì non esiste: la linea si interrompe.
            tratti = [[(X(p[0]), Y(p[1])) for p in pezzo] for c_e, pezzo in itertools.groupby(c["punti"], bool) if c_e]
        elif c["andamento"] == "verticale":
            x = 5.0 + (c.get("sposta") or [0, 0])[0]
            tratti = [[(X(x), y0), (X(x), Y(9.4))]]
        else:
            f, tratti, pezzo = funzione(c), [], []
            for i in range(101):
                y = f(i / 10)
                if y is not None and 0 <= y <= 10:
                    pezzo.append((X(i / 10), Y(y)))
                elif pezzo:
                    tratti.append(pezzo)
                    pezzo = []
            tratti += [pezzo] if pezzo else []
        tratti = [x for x in tratti if len(x) > 1] or tratti[:1]
        for pezzo in tratti:
            if c.get("solo_punti"):
                for p in pezzo:
                    t.cerchio(*p, 4.5, f"punto-{k % 3}")
                posti.punti += pezzo
            else:
                t.spezzata(pezzo, f"linea-{k % 3}")
                posti.occupa_linea(pezzo)
                if a_numeri and len(pezzo) <= 12:
                    for p in pezzo:
                        t.cerchio(*p, 3.5, f"punto-{k % 3}")
        disegnate.append(tratti)
    for s in segnati:
        t.cerchio(X(s["x"]), Y(s["y"]), 5, "punto")
        posti.occupa((X(s["x"]) - 6, Y(s["y"]) - 6, X(s["x"]) + 6, Y(s["y"]) + 6))
    # Le sigle sugli assi, allargate se sono troppo vicine.
    con_y = [s for s in segnati if s.get("sigla_y")]
    for s, y in zip(con_y, _distanzia([Y(s["y"]) for s in con_y], 17)):
        t.testo(asse_y_x - 8, y + 5, s["sigla_y"], "f", 15, 700, "sigla")
        posti.occupa(rettangolo_testo(t.segni[-1], t.misura))
    con_x = [s for s in segnati if s.get("sigla_x")]
    largo_x = max([t.misura(s, 15, 700) for s in sigle_x] + [0]) + 8
    for s, x in zip(con_x, _distanzia([X(s["x"]) for s in con_x], largo_x)):
        t.testo(x, asse_x_y + 19, s["sigla_x"], "m", 15, 700, "sigla")
        posti.occupa(rettangolo_testo(t.segni[-1], t.misura))
    legenda = []
    for s in segnati:
        if not s.get("nome"):
            continue
        x, y = X(s["x"]), Y(s["y"])
        candidati = [(x + a * r, y + b * r + 5, "i" if a > 0 else "f" if a < 0 else "m")
                     for r in (12, 18, 26, 36) for a, b in ((1, 0), (1, -0.7), (0, -1), (1, 0.8), (-1, -0.7), (0, 1.1), (-1, 0.8), (-1, 0))]
        if not posti.metti(s["nome"], candidati, 14, 700, "testo"):
            legenda.append(("punto", s["nome"]))
    for k, (c, tratti) in enumerate(zip(d["curve"], disegnate)):
        if not c.get("nome"):
            continue
        linea = [p for pezzo in tratti for p in pezzo]
        fine = linea[-1]
        candidati = [(fine[0] + 9, fine[1] + 5, "i")]
        n = len(linea)
        for q in [i / 20 for i in range(19, 3, -1)]:
            x, y = linea[min(n - 1, int(n * q))]
            candidati += [(x, y + s * r + (0 if s < 0 else 10), a) for r in (12, 18, 26, 34) for s in (-1, 1) for a in ("f", "i", "m")]
        if not posti.metti(c["nome"], candidati, 14, 700, f"nome-{k % 3}"):
            legenda.append((f"linea-{k % 3}", c["nome"]))
    if d.get("origine", True) and not a_numeri:
        t.testo(x0 - 8, y0 + 17, "0", "f", 12.5, 600, "tenue")
    in_mezzo = asse_y_x > x0 + 1
    _scrivi_asse(t, d["asse_y"], asse_y_x + 11 if in_mezzo else 0, y1 + 8 if in_mezzo else 14, False, corpo_asse)
    y = y0 + (44 if sigle_x or a_numeri else 22)
    _scrivi_asse(t, d["asse_x"], t.w if stretta else x1 + 4, y, True, corpo_asse)
    x, y = x0, y + (24 if legenda else 8)
    for classe, nome in legenda:
        largo = t.misura(nome, 13, 600) + 34
        if x + largo > t.w and x > x0:
            x, y = x0, y + 22
        if classe == "punto":
            t.cerchio(x + 8, y - 4, 5, "punto")
        else:
            t.linea(x, y - 4, x + 18, y - 4, classe)
        t.testo(x + 25, y, nome, "i", 13, 600, "testo")
        x += largo + 12
    return t.fine(y + (8 if legenda else 0))


# --------------------------------------------------------------------------- barre

def _barre(d: dict, t: Tavola) -> dict:
    stretta = t.w < 500
    serie, categorie = d["serie"], d["categorie"]
    unita = d.get("unita") or ""
    in_coda = unita if len(unita) <= 2 else ""  # "%" e "€" stanno accanto al numero, il resto in alto

    def scritto(v):
        return numero(v) + (in_coda if in_coda in ("%", "°") else f" {in_coda}" if in_coda else "")

    massimo = max([v for s in serie for v in s["valori"]] + [0]) or 1
    y = 0.0
    if unita and not in_coda:
        t.testo(0, 13, unita[0].upper() + unita[1:], "i", 13, 600, "tenue")
        y = 24
    nomi = [s["nome"] for s in serie if s.get("nome")] if len(serie) > 1 else []
    if nomi:
        x = 0.0
        for k, nome in enumerate(nomi):
            largo = t.misura(nome, 13, 600) + 22
            if x + largo > t.w and x:
                x, y = 0.0, y + 22
            t.riquadro(x, y + 2, 13, 13, 4, f"barra-{k % 3}")
            t.testo(x + 20, y + 13, nome, "i", 13, 600, "testo")
            x += largo + 14
        y += 28
    corte = max(t.misura(c, 13, 600) for c in categorie)
    n, k = len(categorie), len(serie)
    fascia = t.w / n
    largo_valori = max(t.misura(scritto(v), 13, 700) for s in serie for v in s["valori"])
    if corte <= fascia - 8 and largo_valori <= min(52, fascia * 0.72 / k) + 10 and max(len(c) for c in categorie) <= 12:
        alto = 190 if stretta else 220
        base = y + 22 + alto
        barra = min(52, fascia * 0.72 / k)
        for i, c in enumerate(categorie):
            cx = fascia * (i + 0.5)
            for j, s in enumerate(serie):
                h = max(2, s["valori"][i] / massimo * alto)
                bx = cx - barra * k / 2 + barra * j
                t.riquadro(bx + 1.5, base - h, barra - 3, h, min(5, h / 2), f"barra-{j % 3}")
                t.testo(bx + barra / 2, base - h - 7, scritto(s["valori"][i]), "m", 13, 700, "testo")
            t.testo(cx, base + 19, c, "m", 13, 600, "tenue")
        t.linea(0, base, t.w, base, "asse")
        return t.fine(base + 26)
    # Nomi lunghi: barre in orizzontale, con il nome sopra (telefono) o a sinistra (computer).
    sopra = stretta or corte > t.w * 0.34
    x0 = 0 if sopra else min(corte, t.w * 0.34) + 14
    lunga = t.w - x0 - largo_valori - 12
    for i, c in enumerate(categorie):
        righe = a_capo(c, t.w if sopra else x0 - 12, 13.5, 600, t.misura)
        if sopra:
            t.righe(0, y + 13, righe, "i", 13.5, 600, "testo")
            y += len(righe) * 17.3 + 3
        blocco = 20 * k + 3 * (k - 1)
        alto = blocco if sopra else max(blocco, len(righe) * 17.3)
        if not sopra:
            t.righe(x0 - 12, y + alto / 2 - (len(righe) - 1) * 8.65 + 4.7, righe, "f", 13.5, 600, "testo")
        for j, s in enumerate(serie):
            by = y + (alto - blocco) / 2 + 23 * j
            w = max(3, s["valori"][i] / massimo * lunga)
            t.riquadro(x0, by, w, 20, 5, f"barra-{j % 3}")
            t.testo(x0 + w + 8, by + 14.8, scritto(s["valori"][i]), "i", 13, 700, "testo")
        y += alto + 12
    return t.fine(y - 4)


# --------------------------------------------------------------------------- riquadri e frecce

def _bezier(p0, p1, p2, p3, n=18) -> list[tuple[float, float]]:
    punti = []
    for i in range(n + 1):
        u = i / n
        a, b, c, e = (1 - u) ** 3, 3 * u * (1 - u) ** 2, 3 * u * u * (1 - u), u ** 3
        punti.append((a * p0[0] + b * p1[0] + c * p2[0] + e * p3[0], a * p0[1] + b * p1[1] + c * p2[1] + e * p3[1]))
    return punti


def _giu(a, b) -> list[tuple[float, float]]:
    """Da un punto a uno più in basso: dritto se sono in colonna, se no una curva morbida che parte e arriva in verticale."""
    if abs(a[0] - b[0]) < 1.5:
        return [a, b]
    m = (b[1] - a[1]) * 0.55
    return _bezier(a, (a[0], a[1] + m), (b[0], b[1] - m), b)


def piani(nodi: list[str], frecce: list[tuple[str, str]]) -> dict[str, int] | None:
    """Il piano di ogni riquadro (0 = in alto): sotto a tutto quello che gli punta. None se le frecce fanno un giro."""
    entra: dict[str, list[str]] = {n: [] for n in nodi}
    for a, b in frecce:
        entra[b].append(a)
    livello: dict[str, int] = {}
    in_corso: set[str] = set()

    def di(n: str) -> int | None:
        if n in livello:
            return livello[n]
        if n in in_corso:
            return None
        in_corso.add(n)
        sopra = [di(m) for m in entra[n]]
        in_corso.discard(n)
        if None in sopra:
            return None
        livello[n] = max([x + 1 for x in sopra], default=0)
        return livello[n]

    return None if any(di(n) is None for n in nodi) else livello


def _meno_incroci(file: list[list], passi: list[list]) -> None:
    """L'ordine di ogni piano con meno frecce che si incrociano; a parità, ogni riquadro vicino a quelli a cui è legato.
    Si parte da più ordini (i passaggi vuoti tutti a sinistra, tutti a destra, com'erano) e si tiene il migliore."""
    legami = [(x, y) for via in passi for x, y in zip(via, via[1:])]
    piano = {x: k for k, fila in enumerate(file) for x in fila}

    def peso(tutte: list[list], k: int | None = None) -> tuple[int, float]:
        dove = {x: (i, len(fila)) for fila in tutte for i, x in enumerate(fila)}
        incroci, lontani = 0, 0.0
        for a in range(len(tutte) - 1):
            if k is not None and k not in (a, a + 1):
                continue
            tratti = [(dove[x], dove[y]) for x, y in legami if piano[x] == a]
            incroci += sum((p[0][0] - q[0][0]) * (p[1][0] - q[1][0]) < 0 for n, p in enumerate(tratti) for q in tratti[n + 1:])
            lontani += sum(abs((p[0] + 0.5) / p[1] - (q[0] + 0.5) / q[1]) for p, q in tratti)
        return incroci, round(lontani, 4)

    def vuoti(fila: list, chiave) -> list:
        return sorted(fila, key=chiave)

    partenze = [[list(f) for f in file], [vuoti(f, lambda x: not isinstance(x, tuple)) for f in file],
                [vuoti(f, lambda x: isinstance(x, tuple)) for f in file]]
    migliore = None
    for tutte in partenze:
        for _ in range(3):
            for k, fila in enumerate(tutte):
                if 1 < len(fila) <= 6:
                    tutte[k] = list(min(itertools.permutations(fila), key=lambda f: peso(tutte[:k] + [list(f)] + tutte[k + 1:], k)))
        p = peso(tutte)
        if migliore is None or p < migliore[0]:
            migliore = (p, tutte)
    file[:] = migliore[1]


def _flusso(d: dict, t: Tavola) -> dict:
    testi = {n["id"]: n["testo"] for n in d["nodi"]}
    frecce = [(f["da"], f["a"], f.get("testo")) for f in d["frecce"]]
    livello = piani(list(testi), [(a, b) for a, b, _ in frecce])
    quanti = max(livello.values()) + 1
    file: list[list] = [[n for n in testi if livello[n] == k] for k in range(quanti)]
    # Una freccia che salta un piano passa per un posto vuoto, così non attraversa i riquadri.
    passi: list[list] = []
    for i, (a, b, _) in enumerate(frecce):
        via = [a]
        for k in range(livello[a] + 1, livello[b]):
            file[k].append(("vuoto", i, k))
            via.append(("vuoto", i, k))
        passi.append(via + [b])
    _meno_incroci(file, passi)
    GAP = 12 if t.w < 500 else 22
    corpo = 13 if t.w < 500 else 14
    cx, scatola = {}, {}
    y = 0.0
    con_testo = any(x for _, _, x in frecce)
    for k, fila in enumerate(file):
        veri = [x for x in fila if isinstance(x, str)]
        vuoti = len(fila) - len(veri)
        largo = min(250, (t.w - GAP * (len(fila) - 1) - 26 * vuoti) / len(veri))
        righe = {x: a_capo(testi[x], largo - 24, corpo, 600, t.misura) for x in veri}
        alto = max(len(r) for r in righe.values()) * corpo * 1.28 + 22
        totale = largo * len(veri) + 26 * vuoti + GAP * (len(fila) - 1)
        x = (t.w - totale) / 2
        for v in fila:
            w = largo if isinstance(v, str) else 26
            cx[v], scatola[v] = x + w / 2, (x, y, w, alto)
            if isinstance(v, str):
                primo = k == 0 and len(veri) == 1 and quanti > 1
                t.scheda(x, y, w, alto, righe[v], corpo, 700 if primo else 600, "scheda-capo" if primo else "scheda",
                         "scheda-capo-t" if primo else "scheda-t")
            x += w + GAP
        y += alto + (58 if con_testo else 36)
    alta = y - (58 if con_testo else 36)
    # Più frecce dallo stesso riquadro partono da punti diversi, nell'ordine in cui arrivano.
    escono, entrano = {}, {}
    for i, via in enumerate(passi):
        escono.setdefault(via[0], []).append((cx[via[1]], i))
        entrano.setdefault(via[-1], []).append((cx[via[-2]], i))

    def porta(tutte, nodo, i):
        in_fila = [j for _, j in sorted(tutte[nodo])]
        spazio = min(26, scatola[nodo][2] / (len(in_fila) + 1))
        return cx[nodo] + (in_fila.index(i) - (len(in_fila) - 1) / 2) * spazio

    scritte = []
    for i, via in enumerate(passi):
        xa, ya, _, ha = scatola[via[0]]
        punti = [(porta(escono, via[0], i), ya + ha)]
        for v in via[1:-1]:
            _, yv, _, hv = scatola[v]
            punti += [(cx[v], yv), (cx[v], yv + hv)]
        punti.append((porta(entrano, via[-1], i), scatola[via[-1]][1] - 1))
        linea = []
        for j in range(0, len(punti) - 1):
            pezzo = _giu(punti[j], punti[j + 1])
            linea += pezzo if not linea else pezzo[1:]
        t.freccia(linea, "freccia", 8)
        if frecce[i][2]:
            primo = _giu(punti[0], punti[1])
            scritte.append((i, primo[len(primo) // 2] if len(primo) > 2 else tuple((p + q) / 2 for p, q in zip(*primo)), frecce[i][2]))
    messe = []
    for i, (x, y), testo in scritte:
        righe = a_capo(testo, 120 if t.w > 500 else 92, 12.5, 600, t.misura)[:2]
        w, h = max(t.misura(r, 12.5, 600) for r in righe) + 10, len(righe) * 16
        x = min(max(x, w / 2), t.w - w / 2)
        messe.append(((x - w / 2, y - h / 2 - 1, x + w / 2, y + h / 2 + 1), righe, x, y))
    for r, righe, x, y in messe:
        t.riquadro(r[0], r[1], r[2] - r[0], r[3] - r[1], 4, "lastra")
        t.righe(x, y - (len(righe) - 1) * 8 + 4.4, righe, "m", 12.5, 600, "tenue")
    return t.fine(alta)


def _ciclo(d: dict, t: Tavola) -> dict:
    """I passaggi in giro, in senso orario: due file sul computer, due colonne sul telefono."""
    voci, n = d["voci"], len(d["voci"])
    stretta = t.w < 500
    colonne = 2 if stretta else max(2, math.ceil(n / 2))
    gap_x, gap_y = (30 if stretta else 38), 40
    w = min(220, (t.w - gap_x * (colonne - 1)) / colonne)
    corpo = 13 if stretta else 14
    righe = [a_capo(v, w - 22, corpo, 600, t.misura) for v in voci]
    h = max(len(r) for r in righe) * corpo * 1.28 + 24
    if stretta or colonne == 2:
        piani_ = math.ceil(n / 2)
        posti = [(0, 0)] + [(1, k) for k in range(n // 2)]
        sotto = n - len(posti)
        if n % 2:  # l'ultimo in mezzo, sotto a tutti
            posti += [(0.5, piani_ - 1)] + [(0, k) for k in range(piani_ - 2, 0, -1)]
        else:
            posti += [(0, k) for k in range(sotto, 0, -1)]
        totale = 2 * w + gap_x
    else:
        giu = n - colonne
        scarto = (colonne - giu) / 2
        posti = [(k, 0) for k in range(colonne)] + [(colonne - 1 - scarto - k, 1) for k in range(giu)]
        piani_ = 2
        totale = colonne * w + gap_x * (colonne - 1)
    x0 = (t.w - totale) / 2
    scatole = [(x0 + cx * (w + gap_x), r * (h + gap_y)) for cx, r in posti]
    for i in range(n):
        (xa, ya), (xb, yb) = scatole[i], scatole[(i + 1) % n]
        ca, cb = xa + w / 2, xb + w / 2
        if abs(ya - yb) < 1:
            verso = 1 if xb > xa else -1
            t.freccia([(ca + verso * w / 2, ya + h / 2), (cb - verso * (w / 2 + 2), yb + h / 2)])
        elif abs(xa - xb) < 1:
            verso = 1 if yb > ya else -1
            t.freccia([(ca, ya + (h if verso > 0 else 0)), (cb, yb + (-2 if verso > 0 else h + 2))])
        elif yb > ya:  # scende e rientra di lato
            lato = 1 if ca > cb else -1
            arrivo = (cb + lato * (w / 2 + 2), yb + h / 2)
            via = min(max(ca, arrivo[0] + 20), t.w - 12) if lato > 0 else max(min(ca, arrivo[0] - 20), 12)
            t.freccia(_angolo([(via, ya + h), (via, arrivo[1]), arrivo]))
        else:  # esce di lato e risale
            lato = -1 if cb < ca else 1
            partenza = (ca + lato * w / 2, ya + h / 2)
            via = max(min(cb, partenza[0] - 20), 12) if lato < 0 else min(max(cb, partenza[0] + 20), t.w - 12)
            t.freccia(_angolo([partenza, (via, partenza[1]), (via, yb + h + 2)]))
    for i, (x, y) in enumerate(scatole):
        t.scheda(x, y, w, h, righe[i], corpo, 600)
    return t.fine(piani_ * h + (piani_ - 1) * gap_y)


def _angolo(punti, raggio: float = 12) -> list[tuple[float, float]]:
    """Una spezzata ad angolo retto con l'angolo arrotondato."""
    a, b, c = punti
    r = min(raggio, math.hypot(b[0] - a[0], b[1] - a[1]) / 2, math.hypot(c[0] - b[0], c[1] - b[1]) / 2)

    def verso(p, q):
        d = math.hypot(q[0] - p[0], q[1] - p[1]) or 1
        return p[0] + (q[0] - p[0]) / d * r, p[1] + (q[1] - p[1]) / d * r

    p, q = verso(b, a), verso(b, c)
    curva = [((1 - u) ** 2 * p[0] + 2 * u * (1 - u) * b[0] + u * u * q[0], (1 - u) ** 2 * p[1] + 2 * u * (1 - u) * b[1] + u * u * q[1])
             for u in [i / 6 for i in range(7)]]
    return [a, *curva, c]


def _bordo(scatola, verso) -> tuple[float, float]:
    """Dove una linea dal centro di un riquadro verso un punto ne attraversa il bordo."""
    x, y, w, h = scatola
    cx, cy = x + w / 2, y + h / 2
    dx, dy = verso[0] - cx, verso[1] - cy
    k = min((w / 2) / abs(dx) if dx else 1e9, (h / 2) / abs(dy) if dy else 1e9)
    return cx + dx * k, cy + dy * k


def _scambi(d: dict, t: Tavola) -> dict:
    """Chi dà che cosa a chi. Due: uno in alto e uno in basso, con le frecce in mezzo. Tre o quattro: frecce numerate, e sotto
    che cosa sono (le scritte sulle frecce oblique si accavallerebbero)."""
    testi, frecce = {n["id"]: n["testo"] for n in d["nodi"]}, d["frecce"]
    stretta, ids = t.w < 500, [n["id"] for n in d["nodi"]]
    if len(ids) == 2:
        corpo, largo = 15, min(t.w, 520)
        x0 = (t.w - largo) / 2
        righe = {i: a_capo(testi[i], largo - 24, corpo, 700, t.misura) for i in ids}
        alto = max(len(r) for r in righe.values()) * corpo * 1.28 + 22
        passo = largo / len(frecce)
        scritte = [a_capo(f["testo"], passo - 12, 13, 600, t.misura) for f in frecce]
        mezzo = max(len(r) for r in scritte) * 16.6 + 62
        for k, i in enumerate(ids):
            t.scheda(x0, k * (alto + mezzo), largo, alto, righe[i], corpo, 700, "scheda-capo", "scheda-capo-t")
        for k, (f, r) in enumerate(zip(frecce, scritte)):
            x, sopra, sotto = x0 + passo * (k + 0.5), alto, alto + mezzo
            meta, alto_r = (sopra + sotto) / 2, len(r) * 16.6
            if f["da"] == ids[0]:
                t.linea(x, sopra + 2, x, meta - alto_r / 2 - 4, "freccia")
                t.freccia([(x, meta + alto_r / 2 + 4), (x, sotto - 2)])
            else:
                t.linea(x, sotto - 2, x, meta + alto_r / 2 + 4, "freccia")
                t.freccia([(x, meta - alto_r / 2 - 4), (x, sopra + 2)])
            t.righe(x, meta - alto_r / 2 + 12.5, r, "m", 13, 600, "testo")
        return t.fine(2 * alto + mezzo)
    corpo = 13 if stretta else 14
    w = 130 if stretta else 180
    righe = {i: a_capo(testi[i], w - 20, corpo, 700, t.misura) for i in ids}
    h = max(len(r) for r in righe.values()) * corpo * 1.28 + 22
    largo = min(t.w, 560)
    x0 = (t.w - largo) / 2
    vuoto = 120 if stretta else 130
    if len(ids) == 3:
        posti = [(t.w / 2 - w / 2, 0), (x0 + largo - w, h + vuoto), (x0, h + vuoto)]
    else:
        posti = [(x0, 0), (x0 + largo - w, 0), (x0 + largo - w, h + vuoto), (x0, h + vuoto)]
    scatole = {i: (*p, w, h) for i, p in zip(ids, posti)}
    coppie: dict[frozenset, list[int]] = {}
    for k, f in enumerate(frecce):
        coppie.setdefault(frozenset((f["da"], f["a"])), []).append(k)
    numeri = []
    for coppia, quali in coppie.items():
        a, b = sorted(coppia, key=ids.index)
        ca = (scatole[a][0] + w / 2, scatole[a][1] + h / 2)
        cb = (scatole[b][0] + w / 2, scatole[b][1] + h / 2)
        d_ = math.hypot(cb[0] - ca[0], cb[1] - ca[1])
        nx, ny = -(cb[1] - ca[1]) / d_, (cb[0] - ca[0]) / d_
        obliqua = len(ids) == 4 and abs(ids.index(a) - ids.index(b)) == 2
        for j, k in enumerate(quali):
            s = (j - (len(quali) - 1) / 2) * 30
            p = _bordo(scatole[a], (cb[0] + nx * s, cb[1] + ny * s)) if not s else _taglio(scatole[a], (ca[0] + nx * s, ca[1] + ny * s), (cb[0] + nx * s, cb[1] + ny * s))
            q = _bordo(scatole[b], (ca[0] + nx * s, ca[1] + ny * s)) if not s else _taglio(scatole[b], (cb[0] + nx * s, cb[1] + ny * s), (ca[0] + nx * s, ca[1] + ny * s))
            if frecce[k]["da"] != a:
                p, q = q, p
            lunga = math.hypot(q[0] - p[0], q[1] - p[1]) or 1
            q = (q[0] - (q[0] - p[0]) / lunga * 2, q[1] - (q[1] - p[1]) / lunga * 2)
            t.freccia([p, q])
            u = (0.3 if obliqua else 0.5)
            numeri.append((k, p[0] + (q[0] - p[0]) * u, p[1] + (q[1] - p[1]) * u))
    for i in ids:
        t.scheda(*scatole[i][:2], w, h, righe[i], corpo, 700, "scheda-capo", "scheda-capo-t")
    for k, x, y in sorted(numeri):
        t.cerchio(x, y, 11, "bollo")
        t.testo(x, y + 4.6, str(k + 1), "m", 13, 800, "bollo-t")
    y = 2 * h + vuoto + 30
    for k, f in enumerate(frecce):
        testo = f"{testi[f['da']]} → {testi[f['a']]}: {f['testo']}"
        righe_ = a_capo(testo, t.w - 34, 13.5, 600, t.misura)
        t.cerchio(11, y - 4.5, 11, "bollo")
        t.testo(11, y, str(k + 1), "m", 13, 800, "bollo-t")
        t.righe(32, y, righe_, "i", 13.5, 600, "testo")
        y += len(righe_) * 17.3 + 9
    return t.fine(y - 12)


def _taglio(scatola, dentro, fuori) -> tuple[float, float]:
    """Dove il segmento da un punto vicino al centro a uno lontano esce dal riquadro."""
    x, y, w, h = scatola
    a, b = 0.0, 1.0
    for _ in range(30):
        m = (a + b) / 2
        px, py = dentro[0] + (fuori[0] - dentro[0]) * m, dentro[1] + (fuori[1] - dentro[1]) * m
        if x <= px <= x + w and y <= py <= y + h:
            a = m
        else:
            b = m
    return dentro[0] + (fuori[0] - dentro[0]) * b, dentro[1] + (fuori[1] - dentro[1]) * b


# --------------------------------------------------------------------------- albero, piramide, linea del tempo

def _albero(d: dict, t: Tavola) -> dict:
    radice = d["radice"]
    rami = radice["figli"]
    stretta = t.w < 500
    corpo = 13 if stretta else 14
    if not stretta and len(rami) <= 4:
        largo_r = min(t.w, t.misura(radice["testo"], 15, 800) + 44, 420)
        righe = a_capo(radice["testo"], largo_r - 24, 15, 800, t.misura)
        alto_r = len(righe) * 19.2 + 22
        t.scheda((t.w - largo_r) / 2, 0, largo_r, alto_r, righe, 15, 800, "scheda-capo", "scheda-capo-t")
        gap = 20
        w = min(230, (t.w - gap * (len(rami) - 1)) / len(rami))
        x0 = (t.w - w * len(rami) - gap * (len(rami) - 1)) / 2
        y1 = alto_r + 36
        bus = alto_r + 18
        centri = [x0 + i * (w + gap) + w / 2 for i in range(len(rami))]
        t.linea(t.w / 2, alto_r, t.w / 2, bus if len(rami) > 1 else y1, "ramo")
        if len(rami) > 1:
            t.spezzata([(centri[0], y1), (centri[0], bus), (centri[-1], bus), (centri[-1], y1)], "ramo")
        for c in centri[1:-1]:
            t.linea(c, bus, c, y1, "ramo")
        per = [a_capo(r["testo"], w - 22, corpo, 700, t.misura) for r in rami]
        alto = max(len(p) for p in per) * corpo * 1.28 + 20
        fondo = y1 + alto
        for i, r in enumerate(rami):
            x, y = x0 + i * (w + gap), y1 + alto
            t.scheda(x, y1, w, alto, per[i], corpo, 700, "scheda", "scheda-t")
            ultimo = None
            for f in r.get("figli") or []:
                figlie = a_capo(f["testo"], w - 40, 13, 600, t.misura)
                alto_f = len(figlie) * 16.7 + 14
                y += 8
                t.riquadro(x + 20, y, w - 20, alto_f, 10, "foglia")
                t.righe(x + 30, y + 19, figlie, "i", 13, 600, "testo")
                ultimo = y + alto_f / 2
                t.linea(x + 8, ultimo, x + 20, ultimo, "ramo")
                y += alto_f
            if ultimo:
                t.linea(x + 8, y1 + alto, x + 8, ultimo, "ramo")
            fondo = max(fondo, y)
        return t.fine(fondo)
    # Telefono, o tanti rami: uno sotto l'altro, rientrati.
    righe = a_capo(radice["testo"], t.w - 28, 15, 800, t.misura)
    y = len(righe) * 19.2 + 22
    t.scheda(0, 0, t.w, y, righe, 15, 800, "scheda-capo", "scheda-capo-t")
    inizio, ultimo = y, y
    for r in rami:
        y += 10
        per = a_capo(r["testo"], t.w - 24 - 26, 14, 700, t.misura)
        alto = len(per) * 17.9 + 18
        t.riquadro(24, y, t.w - 24, alto, 12, "scheda")
        t.righe(38, y + 22, per, "i", 14, 700, "scheda-t")
        ultimo = y + alto / 2
        t.linea(10, ultimo, 24, ultimo, "ramo")
        y += alto
        sotto, fine = y, None
        for f in r.get("figli") or []:
            y += 7
            figlie = a_capo(f["testo"], t.w - 48 - 22, 13, 600, t.misura)
            alto_f = len(figlie) * 16.7 + 14
            t.riquadro(48, y, t.w - 48, alto_f, 10, "foglia")
            t.righe(59, y + 19, figlie, "i", 13, 600, "testo")
            fine = y + alto_f / 2
            t.linea(36, fine, 48, fine, "ramo")
            y += alto_f
        if fine:
            t.linea(36, sotto, 36, fine, "ramo")
    t.linea(10, inizio, 10, ultimo, "ramo")
    return t.fine(y)


def _piramide(d: dict, t: Tavola) -> dict:
    voci, n = d["voci"], len(d["voci"])
    stretta = t.w < 500
    largo = 124 if stretta else 290
    x_testo = largo + (20 if stretta else 34)
    per = [(a_capo(v["testo"], t.w - x_testo, 14, 700, t.misura), a_capo(v.get("nota") or "", t.w - x_testo, 13, 600, t.misura)) for v in voci]
    alto = max(44 if stretta else 50, max(len(a) * 18 + len(b) * 16.7 + 14 for a, b in per))
    totale = alto * n
    for i, (righe, note) in enumerate(per):
        a, b = i * alto + (0 if i == 0 else 1.5), (i + 1) * alto - 1.5
        wa, wb = largo * a / totale, largo * b / totale
        t.poligono([(largo / 2 - wa / 2, a), (largo / 2 + wa / 2, a), (largo / 2 + wb / 2, b), (largo / 2 - wb / 2, b)], f"livello-{min(4, i * 5 // n if n > 5 else i)}")
        m = (a + b) / 2
        t.linea(largo / 2 + largo * m / totale / 2 + 5, m, x_testo - 7, m, "guida")
        y = m - (len(righe) * 18 + len(note) * 16.7) / 2 + 14
        t.righe(x_testo, y, righe, "i", 14, 700, "testo")
        t.righe(x_testo, y + len(righe) * 18 - 0.6, note, "i", 13, 600, "tenue")
    return t.fine(totale)


def _tempo(d: dict, t: Tavola) -> dict:
    voci = d["voci"]
    quando = max(t.misura(v["quando"], 14, 800) for v in voci)
    accanto = quando <= (96 if t.w < 500 else 150)
    x = quando + 20 if accanto else 8
    y, centri = 0.0, []
    for v in voci:
        righe = a_capo(v["cosa"], t.w - x - 20, 14, 600, t.misura)
        if accanto:
            t.testo(quando, y + 15, v["quando"], "f", 14, 800, "quando")
            t.righe(x + 20, y + 15, righe, "i", 14, 600, "testo")
            centri.append(y + 10)
            y += len(righe) * 17.9 + 18
        else:
            t.testo(x + 20, y + 15, v["quando"], "i", 14, 800, "quando")
            t.righe(x + 20, y + 33.5, righe, "i", 14, 600, "testo")
            centri.append(y + 10)
            y += len(righe) * 17.9 + 36
    t.segni.insert(0, ["l", _n(x), _n(centri[0]), _n(x), _n(centri[-1]), "ramo"])
    for c in centri:
        t.cerchio(x, c, 6, "punto-0")
    return t.fine(y - 10)


DISEGNA = {"curve": _curve, "barre": _barre, "flusso": _flusso, "ciclo": _ciclo, "scambi": _scambi, "albero": _albero,
           "piramide": _piramide, "tempo": _tempo}


def tavola(disegno: dict, larga: float = LARGA, misura=misura) -> dict:
    """La tavola di un disegno già pulito (disegni.pulisci), larga quanto si chiede."""
    return DISEGNA[disegno["forma"]](disegno, Tavola(larga, misura))


def tavole(disegno: dict) -> dict:
    return {nome: tavola(disegno, w) for nome, w in LARGHEZZE.items()}
