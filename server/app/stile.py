"""Il linguaggio (contratto 17.1): schemi e lezioni devono sembrare un normale ripasso fatto
da una persona. Il prompt lo chiede, ma non basta: qui si controlla con delle regole fisse.

- `problemi(testo)` dice cosa suona finto: serve per far riscrivere il pezzo una volta;
- `ripulisci(testo)` sistema da solo quello che resta (e non costa niente): toglie le frasi a
  effetto, gli attacchi inutili, il trattino lungo e le emoji."""

import re

from . import romani

ELENCO_PER_PROMPT = """Lingua: deve sembrare scritto da una persona normale, mai da un programma. Non usare mai:
- "è importante notare", "vale la pena", "va sottolineato", "in conclusione", "in sintesi", "per riassumere";
- "cruciale", "un vero e proprio", "a tutti gli effetti", "gioca un ruolo", "svolge un ruolo chiave", "affonda le \
radici", "getta le basi", "nel cuore di";
- la formula "non è X, è Y", "non si tratta di X ma di Y", "non solo X ma anche Y";
- "ecco perché", "ed è qui che", "il punto è", "la chiave è", "la verità è";
- domande a effetto e aperture del tipo "ti sei mai chiesto", "immagina", "scopriamo insieme", "facciamo un viaggio";
- aggettivi da pubblicità: "affascinante", "straordinario", "incredibile", "sorprendente", "rivoluzionario", "iconico";
- gruppi di tre parole messi lì per fare effetto;
- frasi finali di incoraggiamento o offerte di aiuto: "buono studio", "in bocca al lupo", "se vuoi", "fammi sapere", \
"spero";
- ogni riferimento a chi ha scritto il testo o a "i documenti", "il materiale", "il testo fornito": parla delle cose, \
e se serve di' "sul libro", "nei tuoi appunti", "nella verifica";
- il trattino lungo, le emoji, i punti esclamativi."""

# Frasi intere da togliere: aperture a effetto, offerte finali, saluti.
_FRASI_DA_TOGLIERE = [re.compile(p, re.I) for p in (
    r"\bti sei mai chiest[oa]\b", r"\bhai mai (?:pensato|notato|visto|sentito|provato)\b", r"\bimmagin(?:a|iamo|ate)\b",
    r"\bprova a immaginare\b", r"\bfacciamo un (?:viaggio|salto|tuffo)\b", r"\bscopriamo insieme\b",
    r"\bentriamo nel vivo\b", r"\btuffiamoci\b", r"\bsei pront[oa]\b", r"\bsiete pronti\b", r"\bbuono studio\b",
    r"\bbuon ripasso\b", r"\bbuon ascolto\b", r"\bin bocca al lupo\b", r"\bce la (?:puoi fare|farai)\b",
    r"\bfammi sapere\b", r"\bse (?:vuoi|hai bisogno|desideri|preferisci)\b.{0,60}\b(?:posso|possiamo|chiedi|dimmi|fammi)\b",
    r"\bposso (?:aiutarti|anche|prepararti)\b", r"\bspero (?:che|di)\b", r"\bnon esitare\b", r"\bsono qui per\b",
    r"\bbenvenut[oaie]\b", r"\bin questa puntata\b", r"\bintelligenza artificiale\b", r"\bmodello linguistico\b",
    r"\bcome ai?\b.{0,20}\bnon posso\b",
)]

# Attacchi inutili: si tolgono e la frase resta.
_ATTACCHI = re.compile(
    r"\b(?:è (?:importante|fondamentale|essenziale|bene) (?:notare|ricordare|sottolineare|capire|sapere|evidenziare) che"
    r"|vale la pena (?:di )?(?:notare|ricordare|sottolineare) che"
    r"|occorre (?:notare|sottolineare) che|bisogna (?:notare|sottolineare) che"
    r"|va (?:notato|sottolineato|ricordato|detto) che"
    r"|in (?:conclusione|sintesi|definitiva|ultima analisi|poche parole)"
    r"|per (?:riassumere|concludere)"
    r"|secondo (?:i documenti|il materiale)(?: forniti?)?"
    r"|come (?:emerge|si evince|risulta) dai? (?:documenti|materiale)"
    r"|in base (?:ai documenti|al materiale)(?: forniti?)?"
    # 1.3.5: Small 4 lo ripete in ogni paragrafo ("Sul libro è scritto chiaro: …"); "sul libro trovi X" invece resta.
    r"|sul libro (?:è|c[’']è) scritto(?: chiaro)?(?: che)?"
    r"|(?:è )?un esempio che trovi sul libro)\s*[,:]?\s*", re.I)

_SOSTITUZIONI = [
    (re.compile(r"\b(un|una) ver[oa] e propri[oa]\s+", re.I), r"\1 "),
    (re.compile(r"\bver[ei] e propri[ei]\s+", re.I), ""),
    (re.compile(r",?\s*a tutti gli effetti\b", re.I), ""),
    (re.compile(r"\bcruciale\b", re.I), "importante"),
    (re.compile(r"\bcruciali\b", re.I), "importanti"),
    (re.compile(r"\b(giocano|svolgono|ricoprono|rivestono)\s+un\s+ruolo\s+(?:\w+\s+)?"
                r"(?:fondamentale|chiave|centrale|importante|decisivo)\b", re.I), "sono importanti"),
    (re.compile(r"\b(gioca|svolge|ricopre|riveste)\s+un\s+ruolo\s+(?:\w+\s+)?"
                r"(?:fondamentale|chiave|centrale|importante|decisivo)\b", re.I), "è importante"),
    (re.compile(r"\bnon solo\s+([^,.;:]{1,70}?),?\s+ma anche\s+", re.I), r"\1 e anche "),
]

_EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F\u200D]")
_TRATTINO_LUNGO = re.compile(r"\s*[—―]\s*|\s+–\s+")

# Da far riscrivere (qui non c'è un rimedio automatico senza rovinare la frase).
_STRUTTURE = [
    (re.compile(r"\bnon (?:è|sono|era|erano)\b[^.;:?]{1,60}[,;:]\s*(?:è|sono|era|erano)\b", re.I),
     'la formula "non è X, è Y"'),
    (re.compile(r"\bnon si tratta (?:solo |soltanto |semplicemente )?di\b", re.I), '"non si tratta di"'),
    (re.compile(r"\bnon solo\b", re.I), '"non solo... ma anche"'),
    (re.compile(r"\becco perché\b", re.I), '"ecco perché"'),
    (re.compile(r"\b(?:ed )?è (?:proprio )?qui che\b", re.I), '"è qui che"'),
    (re.compile(r"\b(?:il punto|la chiave|la verità|il segreto) è\b", re.I), '"il punto è" e simili'),
    (re.compile(r"\baffonda le (?:sue )?radici\b|\bgetta le basi\b|\bnel cuore d[ie]l?\b|\bpanorama\b", re.I),
     "frasi fatte da articolo"),
    (re.compile(r"\?\s+(?:semplice|la risposta)\b", re.I), "una domanda seguita subito dalla risposta a effetto"),
    (re.compile(r"\b(?:i documenti|il materiale|il testo fornito|nei documenti|nel materiale)\b", re.I),
     'le parole "documenti" e "materiale" (scrivi "sul libro", "nei tuoi appunti", "nella verifica")'),
    (re.compile(r"\b(?:fregar\w*|ti frega|figata|roba da matti)\b", re.I), 'parole da chat come "fregare"'),
    # 1.3.5: Small 4 inventava dettagli col "magari" ("un santo patrono, magari san Biagio"); Medium non lo usa mai.
    (re.compile(r"\bmagari\b", re.I), '"magari" con un dettaglio che non è nei materiali (togli il dettaglio)'),
]
# "Non solo X." senza il "ma anche": succede quando il modello toglie mezza formula per ubbidire alla riscrittura.
_NON_SOLO_A_META = re.compile(r"^non solo\s+", re.I)
_DOCUMENTI = re.compile(r"(?:i|nei) documenti$", re.I)
_AGGETTIVI = re.compile(
    r"\b(?:affascinant[ei]|straordinari[oaie]|incredibil[ei]|sorprendent[ei]|rivoluzionari[oaie]|iconic[oaih]e?"
    r"|magistral[ei]|sapientemente|fondamental[ei]|essenzial[ei]|significativ[oaie]|emblematic[oaih]e?)\b", re.I)
_TRIADE = re.compile(r"\b[a-zàèéìòù]{4,}, [a-zàèéìòù]{4,} e [a-zàèéìòù]{4,}\b", re.I)
_INIZI_IN_SERIE = re.compile(r"(?:^|[.!?]\s+)(Inoltre|Tuttavia|Pertanto|Infatti|Quindi|Dunque)\b")


def dividi_frasi(testo: str) -> list[str]:
    """Le frasi di un testo (senza spezzare "a.C.", "pag. 3", "S. Pietro" e simili)."""
    testo = " ".join((testo or "").split())
    if not testo:
        return []
    uscita: list[str] = []
    for pezzo in re.split(r"(?<=[.!?…])\s+", testo):
        if uscita and re.search(r"(?:\b(?:a\.C|d\.C|sec|pag|pagg|ecc|es|cfr|art|prof|dott|sig|vol|cap|fig|n|p)\.|\b[A-Z]\.)$",
                                uscita[-1]):
            uscita[-1] += " " + pezzo
        else:
            uscita.append(pezzo)
    return uscita


def problemi(testo: str, fonti: str = "") -> list[str]:
    """Cosa suona finto in questo testo. Un aggettivo usato anche nei documenti va bene."""
    testo = testo or ""
    trovati: list[str] = []
    fonti_minuscole = (fonti or "").lower()
    for regola, nome in _STRUTTURE:
        # "I Comuni conservarono i propri documenti": se la parola è nelle fonti parla della materia, non di noi (16/12/2026).
        if any(not (_DOCUMENTI.match(m.group(0)) and "documenti" in fonti_minuscole) for m in regola.finditer(testo)):
            trovati.append(nome)
    if any(r.search(f) for f in dividi_frasi(testo) for r in _FRASI_DA_TOGLIERE):
        trovati.append("aperture a effetto o frasi finali di incoraggiamento")
    if _ATTACCHI.search(testo):
        trovati.append('attacchi inutili come "è importante notare" o "in sintesi"')
    usati = sorted({m.group(0).lower() for m in _AGGETTIVI.finditer(testo) if m.group(0).lower() not in fonti_minuscole})
    if usati:
        trovati.append("aggettivi gonfiati: " + ", ".join(usati[:6]))
    if len(_TRIADE.findall(testo)) >= 3:
        trovati.append("troppi gruppi di tre parole")
    # In proporzione: in un testo lungo tre "Infatti" sono normali, e farli togliere stacca le frasi (16/12/2026).
    if len(_INIZI_IN_SERIE.findall(testo)) >= max(3, len(dividi_frasi(testo)) // 8):
        trovati.append('troppe frasi che iniziano con "Inoltre", "Tuttavia", "Infatti"')
    return trovati


def _maiuscola(frase: str) -> str:
    for i, c in enumerate(frase):
        if c.isalpha():
            return frase[:i] + c.upper() + frase[i + 1:]
    return frase


def ripulisci(testo: str, parlato: bool = False) -> str:
    """Il rimedio che non costa niente, frase per frase. Una frase a effetto si toglie, se resta
    almeno qualcosa: un testo fatto solo di quella frase resta com'è."""
    testo = _EMOJI.sub("", testo or "")
    testo = _TRATTINO_LUNGO.sub(", ", testo).replace("!", ".")
    testo = re.sub(r"\.{2,}", ".", testo.replace("…", "."))
    frasi = dividi_frasi(testo)
    uscita = []
    for frase in frasi:
        if any(r.search(frase) for r in _FRASI_DA_TOGLIERE):
            continue
        nuova = _ATTACCHI.sub("", frase)
        for regola, sostituto in _SOSTITUZIONI:
            nuova = regola.sub(sostituto, nuova)
        if _NON_SOLO_A_META.match(nuova.strip()) and not re.search(r"\bma\b", nuova, re.I):
            nuova = _NON_SOLO_A_META.sub("", nuova.strip())
        nuova = re.sub(r"\s+([,.;:?])", r"\1", " ".join(nuova.split())).strip(" ,;")
        if nuova:
            uscita.append(_maiuscola(nuova) if nuova != frase else nuova)
    if not uscita and frasi:
        return " ".join(frasi)
    testo = " ".join(uscita)
    if parlato:
        testo = re.sub(r"[;:]\s+", ", ", testo) if testo.count(":") > 3 else testo
    return testo


# --------------------------------------------------------------------------- formule

_GRECHE = {"alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ", "theta": "θ", "lambda": "λ", "mu": "μ", "pi": "π",
           "rho": "ρ", "sigma": "σ", "phi": "φ", "omega": "ω", "Delta": "Δ", "Omega": "Ω", "Sigma": "Σ"}
_SIMBOLI = {"cdot": "·", "times": "×", "div": "÷", "pm": "±", "leq": "≤", "le": "≤", "geq": "≥", "ge": "≥", "neq": "≠",
            "ne": "≠", "approx": "≈", "infty": "∞", "rightarrow": "→", "to": "→", "Rightarrow": "⇒", "in": "∈",
            "sum": "Σ", "int": "∫", "circ": "°", "degree": "°", "ldots": "...", "dots": "...", "%": "%"}
_APICI = str.maketrans("0123456789+-n", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻ⁿ")
_PEDICI = str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉")


def _intero(x: str) -> str:
    return x if re.fullmatch(r"[\w.,²³√⁰¹⁴-⁹⁻]+", x) else f"({x})"


def formule_in_testo(testo: str) -> str:
    """Il LaTeX che arriva dalla lettura delle foto diventa testo normale: x², √2, (x+3)/(x−1)."""
    t = testo or ""
    if "\\" not in t and "$" not in t and "^" not in t and "_{" not in t:
        return t
    t = re.sub(r"\\\[|\\\]|\\\(|\\\)|\$+", "", t)
    t = t.replace("\\left", "").replace("\\right", "").replace("\\,", " ").replace("\\;", " ").replace("\\ ", " ")
    frazione = re.compile(r"\\[dt]?frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}")
    radice = re.compile(r"\\sqrt\s*\{([^{}]*)\}")
    # Gli esponenti e i pedici con i numeri prima delle frazioni: le loro graffe fermavano la frazione
    # ("\frac{1,2 \cdot 10^{-18}}{…}" restava "frac1,2 · 10⁻¹⁸…", consegna di fisica del 24/11/2026).
    t = re.sub(r"\^\{([0-9+\-n]+)\}", lambda m: m.group(1).translate(_APICI), t)
    t = re.sub(r"\^(-?\d+)", lambda m: m.group(1).translate(_APICI), t)
    t = re.sub(r"_\{([0-9]+)\}", lambda m: m.group(1).translate(_PEDICI), t)
    for _ in range(4):  # frazioni e radici una dentro l'altra
        t = frazione.sub(lambda m: f"{_intero(m.group(1).strip())}/{_intero(m.group(2).strip())}", t)
        t = radice.sub(lambda m: f"√{_intero(m.group(1).strip())}", t)
    t = re.sub(r"\\sqrt\s*(\w)", r"√\1", t)
    t = re.sub(r"\\(?:text|mathrm|mathbf)\s*\{([^{}]*)\}", r"\1", t)

    def simbolo(m: re.Match) -> str:
        nome = m.group(1)
        return _GRECHE.get(nome) or _SIMBOLI.get(nome) or nome

    t = re.sub(r"\\([A-Za-z]+)", simbolo, t)
    t = re.sub(r"\^\{([0-9+\-n]+)\}", lambda m: m.group(1).translate(_APICI), t)
    t = re.sub(r"\^(-?\d+|n)", lambda m: m.group(1).translate(_APICI), t)
    t = re.sub(r"\^\{([^{}]*)\}", r"^(\1)", t)
    t = re.sub(r"_\{?([0-9]+)\}?", lambda m: m.group(1).translate(_PEDICI), t)
    t = t.replace("{", "").replace("}", "")
    return " ".join(t.split(" ")).strip()


# --------------------------------------------------------------------------- numeri a voce

_UNITA = ["zero", "uno", "due", "tre", "quattro", "cinque", "sei", "sette", "otto", "nove", "dieci", "undici", "dodici",
          "tredici", "quattordici", "quindici", "sedici", "diciassette", "diciotto", "diciannove"]
_DECINE = {2: "venti", 3: "trenta", 4: "quaranta", 5: "cinquanta", 6: "sessanta", 7: "settanta", 8: "ottanta", 9: "novanta"}


def _sotto_cento(n: int) -> str:
    if n < 20:
        return _UNITA[n]
    decine, unita = divmod(n, 10)
    parola = _DECINE[decine]
    if unita in (1, 8):  # ventuno, ventotto
        parola = parola[:-1]
    return parola + ("" if unita == 0 else "tré" if unita == 3 else _UNITA[unita])


def _sotto_mille(n: int) -> str:
    centinaia, resto = divmod(n, 100)
    testa = "" if centinaia == 0 else "cento" if centinaia == 1 else _UNITA[centinaia] + "cento"
    if not resto:
        return testa
    coda = _sotto_cento(resto)
    if testa and coda.startswith("ott"):  # centottanta, centotto
        testa = testa[:-1]
    return testa + coda


def in_parole(n: int) -> str:
    """Un numero intero in parole, come si dice in italiano: 1082 → milleottantadue."""
    if n < 0:
        return "meno " + in_parole(-n)
    if n < 1000:
        return _sotto_mille(n) or "zero"
    if n < 1_000_000:
        migliaia, resto = divmod(n, 1000)
        testa = "mille" if migliaia == 1 else _sotto_mille(migliaia) + "mila"
        return testa + (_sotto_mille(resto) if resto else "")
    if n < 1_000_000_000:
        milioni, resto = divmod(n, 1_000_000)
        testa = "un milione" if milioni == 1 else _sotto_mille(milioni) + " milioni"
        return testa + (" " + in_parole(resto) if resto else "")
    return str(n)


def numeri_a_voce(testo: str) -> str:
    """Per la voce: le cifre del testo scritto diventano parole (1.3.5). Il testo si scrive in cifre
    perché così si controlla con il libro; a voce, la conversione fatta qui non sbaglia."""
    t = romani.a_voce(testo or "")  # 1.9.1: "Innocenzo III" → "Innocenzo terzo"
    t = re.sub(r"(?<![\w.,])(\d{1,4})\s*-\s*(\d{1,4})(?!\w|[.,]\d)", r"\1, \2", t)  # 1096-1099: mai letto "meno"
    t = re.sub(r"(\d)\s*%", r"\1 per cento", t)

    def numero(m: re.Match) -> str:
        intero, decimali = m.group(1).replace(".", ""), m.group(2)
        parole = in_parole(int(intero))
        if not decimali:
            return parole
        if len(decimali) <= 2 and not decimali.startswith("0"):
            return f"{parole} virgola {in_parole(int(decimali))}"  # 3,25 → tre virgola venticinque
        return f"{parole} virgola " + " ".join(_UNITA[int(c)] for c in decimali)  # 0,05 → zero virgola zero cinque

    return re.sub(r"(?<![\w.,])(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d+))?(?![\w])", numero, t)
