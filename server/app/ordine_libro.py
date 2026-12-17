"""L'ordine del libro negli schemi (contratto 18.4, richiesta di Andrea del 17/12/2026).

Le pagine fotografate arrivano in disordine: WhatsApp le carica al contrario, una foto rifatta finisce in coda, certi
nomi di file non dicono niente. Qui si rimettono in fila. Le foto di una stessa serie (IMG_0181, IMG_0182…) le mette in
ordine il codice: i nomi, poi i numeri delle figure e delle pagine per quelle fatte dopo. Se ci sono serie diverse (foto,
PDF, testi incollati, nomi a caso) il modello dice come si incastrano, ma dentro una serie non può cambiare niente: nella
prova vera sullo schema 22 aveva scambiato Skopas e Leochares per un numero di paragrafo.

Su quella fila il codice mette in ordine le parti dello schema e i punti dentro ogni parte. Se le indicazioni chiedono un
altro ordine (quello del tempo, quello della dispensa) vale quello; senza pagine di un libro si ordina come prima."""

import re
from collections import Counter
from statistics import median_low

LIBRO, CHIESTO = "libro", "chiesto"
PAGINE_MASSIME = 150  # oltre, al modello non si chiede: resta la fila dei nomi
_SENZA_ORDINE = re.compile(r"^[0-9a-f]{8}(?![0-9a-z])|^[0-9a-f]{12,}|^[0-9a-f]{8}-[0-9a-f]{4}-", re.IGNORECASE)
_GIORNO = re.compile(r"^(?:19|20)\d\d(?:0\d|1[0-2])(?:[0-2]\d|3[01])")
_ORA = re.compile(r"\b(\d{1,2})([.:]\d\d(?:[.:]\d\d)?)\s*([AP])M", re.IGNORECASE)

# "Segui l'ordine della dispensa", "in ordine cronologico", "parti da Lisippo", "prima Mead e poi Boas": comandano le
# indicazioni. I nomi sono riconosciuti dalla maiuscola: "partendo da zero" non chiede nessun ordine.
_ORDINE = r"(?:ordin[ei]|struttura|scaletta|sequenza|successione)"
_DI_ALTRO = re.compile(_ORDINE + r"\s+(?:\w+\s+)?(?:cronologic|temporal|alfabetic|del\s+tempo|di\s+(?:tempo|data|importanza))", re.IGNORECASE)
_DI_DOCUMENTO = re.compile(r"\b(?:dispens|appunt|slide|diapositiv|file|document|prof|pdf|powerpoint|present)", re.IGNORECASE)
_ARTICOLO = r"(?:(?i:il|lo|la|i|gli|le|un|una)\s+|(?i:l|dall|all)['’])?"
_PARTENZA = re.compile(r"\b(?i:comincia|cominciando|inizia|iniziando|parti|partendo)\s+(?i:da|dal|dallo|dalla|dai|dagli|dalle|con|dall['’])\s*"
                       + _ARTICOLO + r"[A-ZÀ-Ü]")
_PRIMA_POI = re.compile(r"\b(?i:prima)\s+" + _ARTICOLO + r"[A-ZÀ-Ü]")


def altro_ordine(indicazioni: str | None) -> bool:
    """Le indicazioni chiedono un ordine che non è quello del libro?"""
    frasi = re.split(r"[.;!?\n]+", indicazioni or "")
    if any(_PARTENZA.search(f) or _PRIMA_POI.search(f) for f in frasi):
        return True
    for frase in frasi:
        parla = re.search(r"\b" + _ORDINE + r"\b", frase, re.IGNORECASE)
        if parla and re.search(r"\blibr[oi]\b", frase, re.IGNORECASE):
            return False
        if _DI_ALTRO.search(frase) or (parla and _DI_DOCUMENTO.search(frase)):
            return True
    return False


# --------------------------------------------------------------------------- la fila delle pagine

def _nome(m: dict) -> str:
    return re.sub(r"\.[a-z0-9]{2,5}$", "", (m.get("nome_file") or "").strip(), flags=re.IGNORECASE)


def _ore_24(m: re.Match) -> str:
    ora = int(m.group(1)) % 12 + (12 if m.group(3).lower() == "p" else 0)
    return f"{ora}{m.group(2)} "


def chiave(m: dict) -> tuple[str, tuple]:
    """(la serie di foto, il posto nella serie). Un testo incollato sta nell'ordine di arrivo, un nome a caso ("3b06c786-image")
    pure, ma lì l'ordine non vuol dire niente."""
    nome = _nome(m)
    if not nome:
        return "", (m["id"],)
    if _SENZA_ORDINE.match(nome) and not _GIORNO.match(nome):
        return "?", (m["id"],)
    nome = _ORA.sub(_ore_24, nome)
    numeri = tuple(int(x) for x in re.findall(r"\d+", nome))
    return re.sub(r"[\W\d_]+", "", nome.lower()) or "#", (*numeri, -1, m["id"]) if numeri else (m["id"],)


def in_serie(materiali: list[dict]) -> list[list[int]]:
    """Gli id dei materiali del libro divisi per serie, ognuna in fila dai nomi dei file; le serie com'è arrivata la prima
    pagina. Le foto con un nome a caso fanno una serie ciascuna: del loro ordine non si sa niente."""
    serie: dict[str, list[tuple]] = {}
    for m in materiali:
        s, posto = chiave(m)
        serie.setdefault(f"?{m['id']}" if s == "?" else s, []).append((posto, m["id"]))
    di_chi = {m["id"]: indizi(m) for m in materiali}
    gruppi = sorted(serie.values(), key=lambda g: min(i for _, i in g))
    return [_ultime_al_posto([i for _, i in sorted(g)], di_chi) for g in gruppi]


def nomi_a_caso(materiali: list[dict]) -> bool:
    """Foto con nomi che non dicono l'ordine: senza il controllo del modello la fila non vale niente."""
    return sum(chiave(m)[0] == "?" for m in materiali) > 1


def _righe(testo: str) -> list[str]:
    testo = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", testo or "")
    righe = (" ".join(re.sub(r"[#*_|]+", " ", x).split()) for x in testo.splitlines())
    return [r for r in righe if r]


def indizi(m: dict) -> dict:
    """Quello che il modello vede di una pagina: il nome del file, le righe con un numero di pagina possibile, i numeri
    delle figure e dei paragrafi, come comincia e come finisce."""
    righe = _righe(m.get("testo"))
    numeri = [r for r in righe if len(r) <= 90 and not re.search(r"\bpp?\. ?\d+$", r)
              and (re.fullmatch(r"\d{1,3}", r) or re.match(r"\d{1,3}\s+[A-ZÀ-Ü«]", r) or re.search(r"[a-zà-ü.]\s+\d{1,3}$", r))]
    figure = [x for r in righe for x in re.findall(r"^\W*(\d{1,2}[.,]\d{1,3})\b", r)]
    corpo = " ".join(righe)
    return {"file": _nome(m) or "testo incollato", "numeri": numeri[:4] + numeri[4:][-2:], "figure": list(dict.fromkeys(figure))[:8],
            "inizio": corpo[:170], "fine": corpo[170:][-170:]}


def _crescente(voci: list[tuple[int, tuple]]) -> list[tuple[int, tuple]]:
    """La sequenza più lunga di (posto nella fila, numeri) con i numeri che crescono: un numero letto male resta fuori."""
    migliore: list[list] = []
    for k, v in enumerate(voci):
        prima = max((migliore[j] for j in range(k) if voci[j][1][-1] < v[1][0]), key=len, default=[])
        migliore.append([*prima, v])
    return max(migliore, key=len, default=[])


def _figure(pagine: dict[int, dict]) -> dict[int, tuple]:
    """Le figure di ogni pagina, (dalla, alla): solo se almeno due sono di seguito, se no può essere un paragrafo («7.2
    Leochares»). Un capitolo che compare in una pagina sola è quello accanto letto male (2.20 al posto di 7.20)."""
    viste = {i: [tuple(map(int, re.split("[.,]", x))) for x in p["figure"]] for i, p in pagine.items()}
    quante = Counter(c for v in viste.values() for c in {a for a, _ in v})
    uscita = {}
    for i, v in viste.items():
        if not v:
            continue
        buono = max((a for a, _ in v), key=lambda a: quante[a])
        numeri = sorted({b for a, b in v if a == buono or quante[a] == 1})
        di_seguito = [x for a, b in zip(numeri, numeri[1:]) if b - a == 1 for x in (a, b)]
        if di_seguito:
            uscita[i] = ((buono, di_seguito[0]), (buono, di_seguito[-1]))
    return uscita


def _stampati(pagine: dict[int, dict]) -> dict[int, tuple]:
    """Il numero di pagina stampato, quando in una pagina ce n'è uno solo credibile (o due vicini: 60 e 61)."""
    uscita = {}
    for i, p in pagine.items():
        numeri = {int(x) for r in p["numeri"] for x in re.findall(r"^\d{1,3}$|(?<=\s)\d{1,3}$|^\d{1,3}(?=\s)", r)} - set(range(10))
        if numeri and max(numeri) - min(numeri) <= 1:
            uscita[i] = (min(numeri), max(numeri))
    return uscita


def _dove(x: int, fila: list[int], numeri: dict[int, tuple], figure: bool) -> int | None:
    """Il posto nella fila di una pagina fotografata dopo, se i suoi numeri non vanno d'accordo con quello che ha e ne
    indicano uno solo. None: resta dov'è."""
    qui = fila.index(x)
    catena = _crescente([(k, numeri[i]) for k, i in enumerate(fila) if i in numeri and i != x])
    if x not in numeri or len(catena) < 4:
        return None
    mio = numeri[x]
    prima, dopo = [v for k, v in catena if k < qui], [v for k, v in catena if k > qui]
    if (not prima or prima[-1][1] < mio[0]) and (not dopo or mio[1] < dopo[0][0]):
        return None
    for (k, v), (k2, v2) in zip(catena, catena[1:]):
        if v[0] <= mio[0] and mio[1] <= v[1]:
            return k + 1  # la stessa pagina fotografata due volte: una dopo l'altra
        if not v[1] < mio[0] <= mio[1] < v2[0]:
            continue
        if figure:
            return k2 if v2[0] == (mio[1][0], mio[1][1] + 1) else k + 1
        if v2[0] - v[1] > k2 - k:  # lì in mezzo manca davvero una pagina
            return min(k + mio[0] - v[1], k2)
    return None


def _ultime_al_posto(fila: list[int], di_chi: dict[int, dict]) -> list[int]:
    """Le foto fatte dopo le altre (in coda alla serie) tornano al loro posto nel libro."""
    pagine = {i: di_chi[i] for i in fila}
    figure, stampati = _figure(pagine), _stampati(pagine)
    for x in fila[-(len(fila) // 4):] if len(fila) > 3 else []:
        k = _dove(x, fila, figure, True) if x in figure else _dove(x, fila, stampati, False)
        if k is not None:
            fila = [*[i for i in fila[:k] if i != x], x, *[i for i in fila[k:] if i != x]]
    return fila


def principale(serie: list[list[int]]) -> int | None:
    """La serie a cui si attaccano le altre pagine. None se le pagine sparse sono troppe: allora si chiede la fila intera."""
    k = max(range(len(serie)), key=lambda n: len(serie[n]))
    altre = sum(map(len, serie)) - len(serie[k])
    return k if len(serie[k]) > 1 and altre <= max(6, len(serie[k])) else None


def valida(o: dict) -> list[str]:
    return [] if isinstance(o.get("incastri"), list) or isinstance(o.get("ordine"), list) else ['serve la lista chiesta nello schema JSON']


def incastrate(serie: list[list[int]], o: dict) -> list[int]:
    """La fila intera dopo la risposta del modello (L1 è la prima pagina della prima serie). Nessuna pagina si può perdere, e
    dentro una serie resta l'ordine di prima: del modello si guarda solo dove la mette."""
    prima = [i for g in serie for i in g]

    def pagina(v) -> int | None:
        m = re.match(r"\s*[Ll]?\s*(\d+)\s*$", str(v))
        return prima[int(m.group(1)) - 1] if m and 1 <= int(m.group(1)) <= len(prima) else None

    k = principale(serie)
    if k is not None:
        nuova = list(serie[k])
        da_mettere = []
        for x in o.get("incastri") or []:
            chi = pagina(x.get("pagina")) if isinstance(x, dict) else None
            if chi is not None and chi not in serie[k] and chi not in [c for c, _ in da_mettere]:
                inizio = re.match(r"\s*inizio", str(x.get("dopo")), re.IGNORECASE)
                da_mettere.append((chi, None if inizio else pagina(x.get("dopo")) or chi))
        ultima: dict[int | None, int] = {}  # due pagine dopo la stessa: una dopo l'altra, come le ha dette il modello
        while da_mettere:
            pronta = next((c for c in da_mettere if c[1] is None or c[1] in nuova), None)
            if pronta is None:
                break
            da_mettere.remove(pronta)
            chi, dopo = pronta
            davanti = ultima.get(dopo, dopo)
            nuova.insert(nuova.index(davanti) + 1 if davanti is not None else 0, chi)
            ultima[dopo] = chi
    else:
        nuova = list(dict.fromkeys(i for x in o.get("ordine") or [] if (i := pagina(x)) is not None))
        if len(nuova) < 0.8 * len(prima):
            return prima
    for n, x in enumerate(prima):
        if x not in nuova:  # dimenticata: dopo quella che aveva davanti, o in fondo se apriva la sua serie
            inizio_serie = any(g[0] == x for g in serie)
            nuova.insert(len(nuova) if inizio_serie else nuova.index(prima[n - 1]) + 1, x)
    for g in serie:
        for posto, x in zip([n for n, y in enumerate(nuova) if y in g], g):
            nuova[posto] = x
    return nuova


def rimetti(brani: list[dict], pagine: list[int]) -> list[dict]:
    """I pezzi del libro nell'ordine delle pagine, gli altri documenti dopo com'erano. I numeri (B1, B2…) si rifanno:
    così anche i punti segnati dal modello escono nell'ordine del libro."""
    posto = {m: k for k, m in enumerate(pagine)}
    libro = sorted((b for b in brani if b["materiale_id"] in posto), key=lambda b: (posto[b["materiale_id"]], b["n"]))
    conti: dict[str, int] = {}
    uscita = []
    for b in libro + [b for b in brani if b["materiale_id"] not in posto]:
        lettera = b["id"][0]
        conti[lettera] = conti.get(lettera, 0) + 1
        uscita.append({**b, "id": f"{lettera}{conti[lettera]}"})
    return uscita


# --------------------------------------------------------------------------- le parti dello schema

def posti(lettura: dict) -> dict[str, int]:
    """Il posto nel libro di ogni pezzo del libro. Vuoto se lo schema segue un altro ordine."""
    if lettura.get("ordine") != LIBRO:
        return {}
    return {b["id"]: j for j, b in enumerate(b for b in lettura["brani"] if b.get("tipo") == "libro")}


def posto_dei_punti(indici: list[int], punti: list[dict], dove: dict[str, int]) -> tuple[int, int] | None:
    """Dove il libro spiega questi punti: quello di mezzo, così un rimando a una pagina lontana non sposta tutto. A parità
    di pagina decide chi viene prima. None se il libro non ne parla, o li nomina soltanto (meno di uno su tre)."""
    visti = sorted((min(dove[f] for f in punti[i]["fonti"] if f in dove), i) for i in indici
                   if any(f in dove for f in punti[i]["fonti"]))
    return median_low(visti) if 3 * len(visti) >= len(indici) and visti else None


def in_fila(cose: list, posto) -> list:
    """Le cose nell'ordine del libro. Quella di cui il libro non parla (posto None) resta attaccata a quella che aveva
    davanti; se stava all'inizio, resta all'inizio."""
    gruppi: list[tuple[tuple, list]] = []
    for x in cose:
        p = posto(x)
        if p is None and gruppi:
            gruppi[-1][1].append(x)
        else:
            gruppi.append((p or (-1, -1), [x]))
    return [x for _, g in sorted(gruppi, key=lambda g: g[0]) for x in g]
