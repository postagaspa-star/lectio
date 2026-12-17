"""Le cartine geografiche degli schemi (contratto 18.1, dalla 1.7.0, richiesta di Andrea del 16/12/2026).

Quando: sempre nelle materie di storia, nelle altre solo se lo studente le chiede. Sono in più rispetto alle foto.
Quali: le sceglie il modello leggendo le parti dello schema: gli stati, gli imperi, le leghe e le guerre che contano.
Tanti comuni insieme diventano il loro gruppo (la Lega lombarda); una città sola non entra mai.
Dove: le pagine di Wikipedia (italiana, poi inglese), le raccolte "Maps of ..." di Commons, la ricerca di Commons.
Solo Wikipedia italiana non basta: per lo Stato Pontificio dà cartine del Settecento e dell'Ottocento.
Come: il codice toglie bandiere, stemmi e alfabeti che non leggiamo e mette in ordine per anni e lingua; il modello
sceglie dai titoli e poi guarda le migliori tutte insieme. Se nessuna mostra quel territorio in quel periodo e si
legge, la cartina non entra e lo schema lo dice."""

import base64
import logging
import re
import unicodedata

from . import ai, immagini, prompt_studio
from .immagini import NonRisponde, Trovata
from .rete import ErroreFornitore

log = logging.getLogger("uvicorn.error")

CARTINE_PER_LIVELLO = {"essenziale": 3, "completo": 6, "approfondito": 8}
CARTINE_MASSIME = 12
LATO_CARTINA = 2000  # più delle foto: sulle cartine ci sono scritte piccole
LATO_SGUARDO = 1000
QUALITA = 88
IN_ELENCO = 24  # i file che il modello legge (titolo e descrizione)
UGUALI = 5  # quanti con lo stesso inizio di titolo ("Delegazione di ..." sono venti)
IN_SGUARDO = 4  # quelli che guarda davvero, tutti insieme
GIRI_DI_SGUARDI = 2
ABBASTANZA = 12  # con tanti file buoni non serve anche la ricerca libera
RACCOLTE_APERTE = 3  # per ogni nome
ANNI_VICINI = 60

_STORIA = re.compile(r"\b(?:storia|geostoria|history)\b", re.I)
_ALTRE_STORIE = re.compile(r"\b(?:art[ei]|music\w*|teatr\w*|cinema|letteratur\w*|danza|moda|design)\b", re.I)
_CARTINE = re.compile(r"\bcartin[ae]\b|\b(?:mapp[ae]|cart[ae])\s+(?:geo)?(?:geografic|politic|storic|territorial)\w*"
                      r"|\b(?:mapp[ae]|cart[ae])\s+(?:de[il]|degli|delle|della|dell')\s*(?:territor|regn|imper|stat|guerr|battagli|conquist)\w*", re.I)
_FOTO = re.compile(r"\b(?:immagin[ei]|foto(?:grafi[ae])?|illustrazion[ei]|figur[ae])\b", re.I)
_SENZA = re.compile(r"\b(?:senza|niente|nessuna)\s+(?:le\s+|altre\s+)?(?:cartin|immagin|mapp|foto)", re.I)
_SENZA_CARTINE = re.compile(r"\b(?:senza|niente|nessuna)\s+(?:le\s+|altre\s+)?(?:cartin|immagin|mapp)", re.I)
_TANTE = re.compile(r"\b(?:tant[ei]|molt[ei]|parecchie|numerose|tutt[ei])\b|\bpiù\s+(?:cartin|immagin|foto|mapp)", re.I)
TIPI = ("stato", "regno", "impero", "alleanza", "guerra", "battaglia", "territorio", "città")
TIPI_FUORI = ("città", "comune")

# I file che non sono cartine da studiare, anche se ci somigliano.
_SCARTA = re.compile(r"flag|bandier|\bcoa\b|coat[ _]of|stemma|wappen|blason|\blogo\b|\bicon|\bpog\b|relief|rilievo|locator|"
                     r"location[ _]map|orthographic|\bblank\b|\bmuta\b|ethno|linguist|languages?\b|dialet|railway|ferrovi|"
                     r"diocesi|dioceses|ecclesias", re.I)
_MAPPA = re.compile(r"\b(?:maps?|mapp[ae]|cartin[ae]|carta|cartes?|karten?|mapas?)\b|[_ -]map\b|\bmap[_ -]", re.I)
_VECCHIA = re.compile(r"\bold maps?\b|geographicus|spruner|homann|droysen|\batlas\b|handatlas|btv1b|rumsey|\b1[5-9]\d\dth|"
                      r"century maps of|maps made in|\bIA \w|\b\d+ of \d+\b", re.I)
_ALTRO_ALFABETO = re.compile(r"[-_ (](?:ar|arabic|he|heb|hebrew|zh|chinese|ja|jp|ru|fa|el|hy|ko|uk|bg|sr|ka|hi|th|mk|be)\)?\.\w{3,4}$", re.I)
_ITALIANO = re.compile(r"[-_ (](?:it|ita|italian[oa]?)\)?\.\w{3,4}$|\b(?:regno|impero|lega|leghe|città|stato|guerra|battaglia|italia nel|"
                       r"mappa|cartina|nel secolo|domini|conquista|spedizione)\b", re.I)
_ANNO = re.compile(r"(?<!\d)(?<!\d\.)(\d{3,4})(?:\s*[-–]\s*(\d{3,4}))?(?!\d|\.\d)\s*(b\.?\s?c\.?e?\b|a\.\s?c\.|aC\b)?", re.I)
_SECOLO = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)\b", re.I)
_ROMANO = re.compile(r"\b([IVX]{1,5})\b")
_ROMANI = {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6, "VII": 7, "VIII": 8, "IX": 9, "X": 10, "XI": 11, "XII": 12, "XIII": 13,
           "XIV": 14, "XV": 15, "XVI": 16, "XVII": 17, "XVIII": 18, "XIX": 19, "XX": 20, "XXI": 21}
_AVANTI = re.compile(r"\bb\.?\s?c\b|\ba\.\s?c\.", re.I)
# Come può essere scritto il periodo in una didascalia: "1154", "1167 e 1226", "218-201 a.C.", "XIII secolo", "VIII-XIII secolo".
_PERIODO = re.compile(r"(?:\d{3,4}(?:\s*(?:-|e)\s*\d{3,4})?|[IVX]{1,5}(?:\s*(?:-|e)\s*[IVX]{1,5})?\s+secolo)(?:\s+a\.C\.)?")
_PAROLE_VUOTE = frozenset("della delle dello degli dell nella sulla alla contro the of and maps map".split())


# --------------------------------------------------------------------------- quando e quante

def e_storia(nome_materia: str | None) -> bool:
    nome = str(nome_materia or "")
    return bool(_STORIA.search(nome)) and not _ALTRE_STORIE.search(nome)


def chieste(testo: str | None) -> bool:
    """Lo studente chiede cartine geografiche ("mappa" da sola no: in Lectio è la mappa dei concetti)."""
    return bool(_CARTINE.search(testo or "")) and not _SENZA_CARTINE.search(testo or "")


def foto_chieste(testo: str | None) -> bool:
    return bool(_FOTO.search(testo or "")) and not _SENZA.search(testo or "")


# "Una foto per ogni opera", "un'immagine per scheda", "ogni capitolo con la sua foto" (1.13.0: lo schema 22 ne aveva 3 su 18 parti).
_FIGURA = r"(?:immagin[ei]|foto(?:grafi[ae])?|illustrazion[ei]|figur[ae])"
_QUANTA = r"(\d{1,2}|un[oa]?|due|tre|quattro)(?:\s+|\s*['’]\s*)(?:\w+\s+)?"
_OGNI = r"(?:ogni|ciascun[oa]?|tutt[ei]\s+(?:le|i|gli))"
_NON_COSE = r"(?:pagin|document|material|file|lezion|appunt|slide|dispens|volta)"  # "le foto di tutte le pagine" sono quelle del libro
_COSA = (r"(?:oper[ae]|sched[ae]|part[ei]|capitol[oi]|sezion[ei]|argoment[oi]|autor[ei]|autric[ei]|artist[aei]|scultor[ei]|pittor[ei]|scultur[ae]|"
         r"statu[ae]|quadr[oi]|dipint[oi]|monument[oi]|edifici[o]?|personaggi[o]?|filosof[oi]|paragraf[oi]|concett[oi]|popol[oi]|luog[oh]i?)")
_PER_OGNUNA = (
    re.compile(rf"\b(?:{_QUANTA})?{_FIGURA}\b[^.;:!?\n]{{0,30}}?\b(?:(un[oa]|due|tre|quattro|\d)\s+)?(?:(?:per|di|a|in|su|x)\s+(?:{_OGNI}\s+(?!{_NON_COSE})|ognun[oa]\b|ciascun[oa]\b)|"
               rf"ciascun[oa]\b(?!\s+{_NON_COSE}))", re.I),
    re.compile(rf"\b{_QUANTA}{_FIGURA}\s+(?:per|x|a(?!\s+parte))\s+{_COSA}\b", re.I),
    re.compile(rf"\b{_OGNI}\s+{_COSA}\b[^.;!?\n]{{0,60}}?\b(?:{_QUANTA}|la\s+sua\s+){_FIGURA}\b", re.I),
)
_A_PAROLE = {"due": 2, "tre": 3, "quattro": 4}


def foto_per_ognuna(testo: str | None) -> int:
    """Quante foto per ogni opera (o scheda, autore, parte…) chiede lo studente; 0 se non le chiede così."""
    testo = testo or ""
    if _SENZA.search(testo):
        return 0
    trovati = [m for r in _PER_OGNUNA for m in r.finditer(testo)]

    def quante(m: re.Match) -> int:
        # In "16 foto, una per ogni opera" vale "una"; un numero grande è il totale, non quante per ciascuna.
        detta = (m.group(m.lastindex) if m.lastindex else "").lower()
        numero = int(detta) if detta.isdigit() else _A_PAROLE.get(detta, 1)
        return numero if 1 <= numero <= 4 else 1

    return max((quante(m) for m in trovati), default=0)


def _numero(testo: str, cosa: str) -> int | None:
    m = re.search(rf"(\d{{1,3}})\s+(?:\w+\s+)?(?:{cosa})", testo, re.I)
    return int(m.group(1)) if m else None


def quante_cartine(livello: str, indicazioni: str | None, nome_materia: str | None) -> int:
    """Quante ne può avere uno schema al massimo: se ne contano di meno, ne entrano di meno."""
    testo = indicazioni or ""
    if _SENZA_CARTINE.search(testo) or not (e_storia(nome_materia) or chieste(testo)):
        return 0
    numero = _numero(testo, r"cartin\w+|mapp\w+|cart[ae] ")
    if numero is not None:
        return min(CARTINE_MASSIME, numero)
    if re.search(r"\b(?:una|un'altra|un’altra)\s+(?:\w+\s+)?cartina\b(?!\s+(?:per|di)\s+(?:ogni|ciascun))", testo, re.I):
        return 1
    di_base = CARTINE_PER_LIVELLO.get(livello, 6)
    return min(CARTINE_MASSIME, di_base + 2) if chieste(testo) and _TANTE.search(testo) else di_base


_TOGLIERE = re.compile(r"\b(?:togl|elimin|rimuov|cancell|lev)\w*\b[^.;]{0,40}\b(?:cartin|immagin|foto|mapp)", re.I)
_SOLO_IMMAGINI = re.compile(r"^(?:aggiung|inseri|mett|colloc|cerc|trov|includ|sostitui)\w*\b[^.;]{0,80}?\b(?:cartin|immagin|foto|mapp|didascali|illustrazion)", re.I)
_SUL_TESTO = re.compile(r"\b(?:riscriv|semplific|più semplic|accorci|allung|corregg|spieg|togl|elimin|riassum|approfond|aggiorn|unisc|integr)\w*", re.I)


def volute(o: dict, richiesta: str) -> dict:
    """Che immagini vuole una modifica: lo dice il piano; una richiesta di cartine scritta chiara vale comunque."""
    dette = o.get("immagini") if isinstance(o.get("immagini"), dict) else None
    togliere = bool(_TOGLIERE.search(richiesta))
    carte, foto = chieste(richiesta) and not togliere, foto_chieste(richiesta) and not togliere
    if dette is None:
        return {"cartine": carte, "foto": foto and not carte}
    return {"cartine": dette.get("cartine") is True or carte, "foto": dette.get("foto") is True or (foto and foto_per_ognuna(richiesta) > 0)}


def solo_immagini(compito: str | None) -> bool:
    """Un compito che chiede solo di mettere immagini: la parte non si riscrive (la modifica 12 ne aveva rifatte nove)."""
    return bool(_SOLO_IMMAGINI.search(compito or "")) and not _SUL_TESTO.search(compito or "")


def quante_foto_in_piu(richiesta: str) -> int:
    """Per una modifica che chiede foto."""
    numero = _numero(richiesta, r"immagin\w+|foto\w*|illustrazion\w+|figur\w+")
    if numero is not None:
        return max(1, min(15, numero))
    if re.search(r"\b(?:una|un'altra|un’altra)\s+(?:immagine|foto|illustrazione|figura)\b", richiesta, re.I):
        return 1
    return 6 if _TANTE.search(richiesta) else 3


# --------------------------------------------------------------------------- quali

def _pulito(v, massimo: int = 100) -> str:
    return " ".join(str(v).split())[:massimo] if isinstance(v, (str, int)) and not isinstance(v, bool) else ""


def _semplice(testo: str) -> str:
    t = unicodedata.normalize("NFD", (testo or "").lower())
    return "".join(c for c in t if not unicodedata.combining(c))


def _parole(testo: str) -> set[str]:
    return {p for p in re.findall(r"[a-z]{4,}", _semplice(testo)) if p not in _PAROLE_VUOTE}


def _anno(v) -> int | None:
    try:
        n = int(v)
    except (TypeError, ValueError):
        return None
    return n if -4000 <= n <= 2100 and n != 0 else None


def valida_scelta(o: dict) -> list[str]:
    return [] if isinstance(o.get("cartine"), list) else ['serve "cartine", una lista (anche vuota)']


def _stessa_cosa(x: dict, y: dict) -> bool:
    """La stessa pagina di Wikipedia in anni vicini darebbe due volte la stessa cartina (la Lega lombarda del 1167 e quella
    del 1226, prova del 16/12). In epoca moderna i confini cambiano in fretta: lì bastano dieci anni di distanza."""
    pagine = [(x[k], y[k]) for k in ("pagina_it", "pagina_en")]
    if not any(a and _semplice(a) == _semplice(b) for a, b in pagine):
        return False
    if x["da"] is None or y["da"] is None:
        return True
    distanza = max(x["da"] - y["a"], y["da"] - x["a"], 0)
    return distanza < (10 if max(x["a"], y["a"]) >= 1700 else 100)


def pulisci_scelta(o: dict, numeri: list[int], nominata, gia: list[str], massimo: int, citta: bool = False) -> list[dict]:
    """Le cartine scelte dal modello, ripulite: parti che esistono, cose nominate davvero nei documenti, mai due volte la
    stessa, mai una città sola (`citta`: lo studente l'ha chiesta)."""
    viste = {_semplice(x) for x in gia}
    uscita = []
    for x in o.get("cartine") or []:
        if not isinstance(x, dict) or len(uscita) >= massimo:
            continue
        nome, tipo = _pulito(x.get("nome"), 80), _pulito(x.get("tipo"), 20).lower()
        if not nome or _semplice(nome) in viste or not nominata(nome) or (tipo in TIPI_FUORI and not citta):
            continue
        try:
            sezione = int(x.get("sezione"))
        except (TypeError, ValueError):
            continue
        if sezione not in numeri:
            continue
        da, a = _anno(x.get("da")), _anno(x.get("a"))
        if da is not None and a is not None and da > a:
            da, a = a, da
        raccolte = x.get("raccolte") if isinstance(x.get("raccolte"), list) else [x.get("raccolte")]
        nuova = {"sezione": sezione, "nome": nome, "tipo": tipo or "territorio", "da": da if da is not None else a,
                       "a": a if a is not None else da, "pagina_it": _pulito(x.get("pagina_it")), "pagina_en": _pulito(x.get("pagina_en")),
                       "raccolte": [r for r in (re.sub(r"^maps of (?:the )?", "", _pulito(r), flags=re.I) for r in raccolte) if r][:2]}
        viste.add(_semplice(nome))
        if not any(_stessa_cosa(nuova, y) for y in uscita):
            uscita.append(nuova)
    return uscita


def scegli(chiedi, *, materia: str, argomento: str, parti: list[dict], massimo: int, nominata, gia: list[str],
           richiesta: str | None = None, scelte: list[int] | None = None) -> list[dict]:
    """Quali cartine servono. `parti`: {"n", "titolo", "testo"}; `richiesta`: quello che ha chiesto lo studente."""
    if massimo <= 0 or not parti:
        return []
    ammesse = [p for p in parti if not scelte or p["n"] in scelte]
    o = chiedi("cartine_scelta", prompt_studio.messaggi_scegli_cartine(materia, argomento, ammesse, massimo, gia, richiesta),
               valida_scelta, 1800, "Cartine · quali servono", {"parti": ammesse, "massimo": massimo})
    return pulisci_scelta(o, [p["n"] for p in ammesse], nominata, gia, massimo, citta=bool(re.search(r"\bcitt[àa]\b", richiesta or "", re.I)))


# --------------------------------------------------------------------------- dove

def anni_in(testo: str) -> list[int]:
    """Gli anni scritti in un titolo o in una descrizione (quelli avanti Cristo sono negativi)."""
    anni = []
    for m in _ANNO.finditer(testo or ""):
        segno = -1 if m.group(3) else 1
        anni += [segno * int(x) for x in (m.group(1), m.group(2)) if x and 100 <= int(x) <= 2100]
    return anni


def _secoli_in(testo: str) -> list[int]:
    """I secoli nominati ("13th century", "XIII secolo", "8th - 13th century")."""
    testo = testo or ""
    secoli = [int(x) for x in _SECOLO.findall(testo)] if re.search(r"\bcentur", testo, re.I) else []
    if re.search(r"\bsecol[oi]\b", testo, re.I):
        secoli += [_ROMANI[x] for x in _ROMANO.findall(testo) if x in _ROMANI]
    segno = -1 if _AVANTI.search(testo) else 1
    return [s for s in (segno * n for n in secoli) if 1 <= abs(s) <= 21]


def _centro(secolo: int) -> int:
    return secolo * 100 + 50 if secolo < 0 else secolo * 100 - 50


def _altro_alfabeto(titolo: str) -> bool:
    lettere = [c for c in titolo if c.isalpha()]
    strane = sum(1 for c in lettere if "LATIN" not in unicodedata.name(c, "LATIN"))
    return bool(_ALTRO_ALFABETO.search(titolo)) or strane > len(lettere) * 0.2


def e_cartina(f: Trovata, sicura: bool) -> bool:
    """`sicura`: viene da una raccolta di cartine, quindi lo è; per gli altri lo dicono il titolo o le categorie."""
    nome = f.titolo.removeprefix("File:").replace("_", " ")
    if f.tipo == "image/gif" or _SCARTA.search(nome) or _altro_alfabeto(nome):
        return False
    return sicura or bool(_MAPPA.search(nome) or _MAPPA.search(f.categorie.replace("|", " ")))


def punteggio(f: Trovata, voce: dict) -> int:
    """Prima di chiedere al modello: il territorio nel titolo, gli anni giusti, l'italiano, i disegni moderni."""
    nome = f.titolo.removeprefix("File:").replace("_", " ")
    testo = f"{nome} {f.descrizione[:300]}"
    parole = _parole(testo)
    cercate = [_parole(x) for x in (voce["nome"], voce["pagina_it"], voce["pagina_en"], *voce["raccolte"]) if x]
    p = 4 if any(c and c <= parole for c in cercate) else (2 if any(c & parole for c in cercate) else 0)
    if voce["da"] is not None:
        anni = anni_in(testo) + [_centro(s) for s in _secoli_in(testo)]
        anni = [x for x in anni if x < 1950 or voce["a"] >= 1900]  # l'anno in cui è stata disegnata non conta
        if anni:
            lontani = min(max(voce["da"] - x, x - voce["a"], 0) for x in anni)
            p += 4 if lontani <= 10 else 2 if lontani <= ANNI_VICINI else -4 if lontani > 150 else -2
    p += 2 if _ITALIANO.search(nome) else 0
    p += 1 if f.tipo == "image/svg+xml" else 0
    p -= 4 if vecchio_atlante(f) else 0
    return p


def secoli_di(voce: dict) -> list[str]:
    """I secoli di una voce come nelle categorie di Commons: 1152-1250 → "12th century", "13th century"."""
    if voce["da"] is None or voce["da"] < 0:
        return []
    uscita = []
    for s in dict.fromkeys(((voce["da"] - 1) // 100 + 1, (voce["a"] - 1) // 100 + 1)):
        fine = "th" if 10 <= s % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(s % 10, "th")
        uscita.append(f"{s}{fine} century")
    return uscita


def _ordine_raccolta(categoria: str, secoli: list[str]) -> tuple:
    """Prima le raccolte del secolo giusto, poi quelle senza secolo; in fondo cartine vecchie e di altri secoli."""
    nome = categoria.lower()
    giusta = any(s in nome for s in secoli)
    altra = bool(re.search(r"\d(?:st|nd|rd|th)[- ]century|\b1\d{3}s?\b", nome)) and not giusta
    return (bool(re.search(r"\bold\b|century maps|locator|flag maps", nome)), altra, not giusta, len(nome))


def vecchio_atlante(f: Trovata) -> bool:
    """Una pagina di un atlante dell'Ottocento, fittissima: libera da diritti e in JPEG vuol dire quasi sempre quello."""
    testi = (f.titolo.replace("_", " "), f.descrizione[:300], f.credito, f.categorie.replace("|", " "))
    return any(_VECCHIA.search(x) for x in testi) or (f.tipo == "image/jpeg" and "public domain" in f.credito.lower())


def riga(f: Trovata) -> str:
    """Un file raccontato al modello."""
    testo = f"{f.titolo.removeprefix('File:')} — {f.descrizione[:220] or 'senza descrizione'}"
    return testo + (" [pagina di un vecchio atlante]" if vecchio_atlante(f) else "")


def candidate(foto, voce: dict, escluse: set[str]) -> tuple[list[Trovata], bool]:
    """I file che possono andare, i migliori prima, e se qualche richiesta è rimasta senza risposta."""
    trovate: dict[str, tuple[Trovata, int]] = {}
    senza_risposta = False

    def aggiungi(lista: list[Trovata], sicura: bool) -> None:
        for f in lista:
            if f.url and f.titolo not in escluse and f.titolo not in trovate and e_cartina(f, sicura):
                trovate[f.titolo] = (f, punteggio(f, voce))

    def prova(fare, sicura: bool) -> None:
        nonlocal senza_risposta
        try:
            aggiungi(fare(), sicura)
        except NonRisponde as e:
            senza_risposta = True
            log.warning("cartine: Wikimedia non risponde (%s)", e)

    for lingua in ("it", "en"):
        if voce[f"pagina_{lingua}"]:
            prova(lambda: foto.della_pagina(lingua, voce[f"pagina_{lingua}"]), False)
    aperte: set[str] = set()
    secoli = secoli_di(voce)
    for i, nome in enumerate(voce["raccolte"] or [voce["pagina_en"]] * bool(voce["pagina_en"])):
        raccolte: list[str] = []
        # La prima è la cosa stessa: si cerca anche con il suo secolo ("Maps of the Holy Roman Empire in the 13th century").
        for secolo in [*(secoli if i == 0 and "centur" not in nome.lower() else []), ""]:
            try:
                raccolte += [x for x in foto.raccolte(nome, secolo) if x not in raccolte and x not in aperte]
            except NonRisponde as e:
                senza_risposta = True
                log.warning("cartine: Wikimedia non risponde (%s)", e)
        raccolte.sort(key=lambda x: _ordine_raccolta(x, secoli))
        for categoria in raccolte[:RACCOLTE_APERTE]:
            aperte.add(categoria)
            prova(lambda: foto.della_raccolta(categoria), True)
    if sum(1 for _, p in trovate.values() if p >= 6) < ABBASTANZA:
        for testo in dict.fromkeys(x for x in (f"{voce['pagina_en']} map" if voce["pagina_en"] else "", f"{voce['nome']} mappa") if x):
            prova(lambda: foto.cerca_file(testo), False)
    uscita, inizi = [], {}
    for f, p in sorted(trovate.values(), key=lambda x: -x[1]):
        inizio = " ".join(_semplice(f.titolo.removeprefix("File:")).split()[:2])
        inizi[inizio] = inizi.get(inizio, 0) + 1
        if p > -2 and inizi[inizio] <= UGUALI:
            uscita.append(f)
    return uscita[:IN_ELENCO], senza_risposta


# --------------------------------------------------------------------------- quella giusta

def _numeri_scelti(valori, quanti: int) -> list[int]:
    uscita = []
    for v in valori if isinstance(valori, list) else [valori]:
        m = re.fullmatch(r"\s*[Ff]?\s*(\d{1,2})\s*", str(v)) if not isinstance(v, bool) else None
        if m and 1 <= int(m.group(1)) <= quanti and int(m.group(1)) - 1 not in uscita:
            uscita.append(int(m.group(1)) - 1)
    return uscita


def didascalia(voce: dict, f: Trovata, periodo=None) -> str:
    """Il nome della cosa e il periodo che la cartina mostra. Il periodo lo dice il modello, ma entra solo se gli stessi
    anni (o lo stesso secolo) stanno scritti nel titolo o nella descrizione del file: niente di inventato."""
    detto = re.sub(r"^(?:circa|verso il|nel|c\.)\s+", "", re.sub(r"[–—]", "-", _pulito(periodo, 40)), flags=re.I)
    detto = re.sub(r"\ba\.?\s?[cC]\.?(?=\s|$)", "a.C.", detto)
    testo = f"{f.titolo.removeprefix('File:').replace('_', ' ')} {f.descrizione}"
    if not _PERIODO.fullmatch(detto):
        return voce["nome"]
    anni, secoli = {int(x) for x in re.findall(r"\d{3,4}", detto)}, {_ROMANI.get(x, 0) for x in _ROMANO.findall(detto)}
    if anni <= {abs(x) for x in anni_in(testo)} and secoli <= {abs(x) for x in _secoli_in(testo)} and detto not in voce["nome"]:
        return f"{voce['nome']}, {detto}"
    return voce["nome"]


def trova(ctx, chiedi, voce: dict, escluse: set[str]) -> dict | None:
    """La cartina giusta per questa voce: {"jpeg", "url", "credito", "file", "didascalia"}. None se non ce n'è una sicura;
    NonRisponde se Wikimedia non ha risposto e quindi non si può dire. `escluse` (titoli dei file) si allunga con quelle
    guardate e scartate."""
    lista, senza_risposta = candidate(ctx.foto, voce, escluse)
    if len(lista) > IN_SGUARDO:
        o = chiedi("cartine_elenco", prompt_studio.messaggi_elenco_cartine(voce, [riga(f) for f in lista], IN_SGUARDO * GIRI_DI_SGUARDI),
                   lambda x: [] if isinstance(x.get("ordine"), list) else ['serve "ordine", una lista (anche vuota)'],
                   200, "Cartine · quali guardare", {"quante": len(lista)})
        lista = [lista[i] for i in _numeri_scelti(o["ordine"], len(lista))][:IN_SGUARDO * GIRI_DI_SGUARDI]
    while lista:
        gruppo, lista = lista[:IN_SGUARDO], lista[IN_SGUARDO:]
        viste = []
        for f in gruppo:
            dati = ctx.foto.scarica(f.url)
            grande = immagini.in_jpeg(dati, LATO_CARTINA, QUALITA) if dati else None
            piccola = immagini.in_jpeg(grande, LATO_SGUARDO) if grande else None
            if piccola is None:
                senza_risposta = senza_risposta or dati is None
                continue
            viste.append((f, grande, base64.b64encode(piccola).decode("ascii")))
        if not viste:
            continue
        o = chiedi("cartine_sguardo", prompt_studio.messaggi_guarda_cartine(voce, [(riga(f), b64) for f, _, b64 in viste]),
                   lambda x: [] if "scelta" in x else ['serve "scelta", il numero di una cartina oppure null'], 200,
                   "Controllo di una cartina", {"quante": len(viste)})
        scelta = _numeri_scelti(o.get("scelta"), len(viste)) if o.get("scelta") is not None else []
        if scelta:
            f, grande, _ = viste[scelta[0]]
            return {"jpeg": grande, "url": f.url, "credito": f.credito[:160], "file": f.titolo,
                    "didascalia": didascalia(voce, f, o.get("periodo"))}
        log.info("cartine: nessuna va bene per «%s» (%s)", voce["nome"], _pulito(o.get("perche"), 120))
        escluse.update(f.titolo for f, _, _ in viste)
    if senza_risposta:
        raise NonRisponde(voce["nome"])
    return None


def cerca_tutte(ctx, chiedi, voci: list[dict], escluse: set[str], fatto, avanza) -> None:
    """Una cartina per voce. `fatto(voce, trovata | None, motivo)` salva ogni risultato appena c'è: un Riprova non
    ripaga quelle già cercate. Una voce andata male non ferma le altre."""
    for i, voce in enumerate(voci, start=1):
        avanza(i, len(voci), voce)
        try:
            trovata, motivo = trova(ctx, chiedi, voce, escluse), None
        except NonRisponde:
            trovata, motivo = None, "senza_risposta"
        except (ErroreFornitore, ai.RispostaNonUsabile) as e:
            log.warning("cartina non controllata (%s)", type(e).__name__)
            trovata, motivo = None, "non_controllata"
        if trovata:
            escluse.add(trovata["file"])
        fatto(voce, trovata, motivo)


# --------------------------------------------------------------------------- dove va e che cosa si dice

def citata(blocchi: list[dict], nome: str) -> int | None:
    """Il primo blocco di testo che parla di questa cosa (None = nessuno)."""
    cercate = _parole(nome)
    if cercate:
        for i, b in enumerate(blocchi):
            testo = " ".join([str(b.get(k) or "") for k in ("titolo", "termine", "testo")] + [str(v) for v in b.get("voci") or []])
            if b.get("tipo") != "immagine" and cercate <= _parole(testo):
                return i
    return None


def posto(blocchi: list[dict], nome: str) -> int:
    """Dopo il primo blocco che parla di questa cosa; se nessuno la nomina, dopo il primo."""
    i = citata(blocchi, nome)
    if i is None:
        return min(1, len(blocchi))
    i += 1
    while i < len(blocchi) and blocchi[i].get("tipo") == "immagine":
        i += 1
    return i


def elenco(nomi: list[str]) -> str:
    return nomi[0] if len(nomi) == 1 else ", ".join(nomi[:-1]) + " e " + nomi[-1] if nomi else ""


def aggiunte(nomi_cartine: list[str], nomi_foto: list[str]) -> str:
    """La frase per la nota della modifica: che cosa è entrato."""
    frasi = []
    if nomi_cartine:
        quante = "una cartina" if len(nomi_cartine) == 1 else f"{len(nomi_cartine)} cartine"
        frasi.append(f"Ho aggiunto {quante}: {elenco(nomi_cartine)}.")
    if nomi_foto:
        quante = "una foto" if len(nomi_foto) == 1 else f"{len(nomi_foto)} foto"
        frasi.append(f"Ho aggiunto {quante}: {elenco(nomi_foto)}.")
    return " ".join(frasi)


def avvisi(mancate: list[dict]) -> list[str]:
    """Quello che manca, detto con i nomi."""
    foto = [m["nome"] for m in mancate if m.get("foto")]
    no = [m["nome"] for m in mancate if not m.get("motivo") and not m.get("foto")]
    dopo = [m["nome"] for m in mancate if m.get("motivo")]
    uscita = []
    if no:
        uscita.append(f"Non ho trovato una cartina giusta per: {elenco(no)}.")
    if dopo:
        uscita.append(f"Wikipedia non rispondeva e manca la cartina di: {elenco(dopo)}. Chiedila più tardi con Modifica.")
    if foto:
        uscita.append(f"Non ho trovato una foto giusta per: {elenco(foto)}.")
    return uscita
