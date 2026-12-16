"""I numeri romani per la voce: "Innocenzo III" → "Innocenzo terzo", "l'XI secolo" → "l'undicesimo secolo".

A schermo il testo resta com'è sul libro; qui cambia solo quello che si sente (lo chiama stile.numeri_a_voce). Le voci,
soprattutto quelle gratis, leggono "IX" come due lettere. "I", "V" e "X" da sole possono essere un articolo, una formula o
un'incognita: si leggono come numeri solo vicino a una parola che lo rende sicuro (secolo, guerra, il nome di un re)."""

import re

_PRIMI = ["", "primo", "secondo", "terzo", "quarto", "quinto", "sesto", "settimo", "ottavo", "nono", "decimo"]
_VALORI = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}
_R = r"(?:X{0,3}(?:IX|IV|V?I{1,3}|V)|X{1,3})"  # da I a XXXIX; oltre, le lettere si confondono con le sigle (CD, DC, MI)

# Chi porta un numero. Servono per "Federico I", "Carlo V", "Leone X": con due o più lettere basta l'iniziale maiuscola.
_RE = ("Adriano|Agilulfo|Alberto|Alessandro|Alessio|Alfonso|Amedeo|Anastasio|Antioco|Antonio|Artaserse|Augusto|Baldovino|Basilio"
       "|Benedetto|Berengario|Bonifacio|Callisto|Carlo|Celestino|Cesare|Ciro|Clemente|Clodoveo|Corrado|Cosimo|Costante|Costantino|Costanzo"
       "|Cristiano|Dario|Davide|Desiderio|Edoardo|Emanuele|Enrico|Ercole|Eugenio|Federico|Felice|Ferdinando|Filippo|Francesco|Galeazzo"
       "|Giacomo|Giorgio|Giovanni|Giulio|Giuseppe|Giustiniano|Giustino|Gregorio|Guglielmo|Gustavo|Innocenzo|Isacco|Ivan|Lamberto|Leone"
       "|Leopoldo|Lodovico|Lorenzo|Lotario|Ludovico|Luigi|Manfredi|Manuele|Maometto|Marcello|Martino|Massimiliano|Mehmet|Michele|Murad"
       "|Napoleone|Nerva|Niccolò|Nicola|Onorio|Osman|Ottaviano|Ottone|Paolo|Pasquale|Pietro|Pio|Pipino|Ramses|Ranuccio|Riccardo|Roberto"
       "|Rodolfo|Romolo|Ruggero|Ruggiero|Selim|Serse|Sigismondo|Silvestro|Sisto|Solimano|Stefano|Teodorico|Teodosio|Thutmose|Tolomeo"
       "|Umberto|Urbano|Valentiniano|Venceslao|Vespasiano|Vittore|Vittorio|Vladislao|Zaccaria")
_REGINE = ("Anna|Arsinoe|Beatrice|Berenice|Bianca|Caterina|Cleopatra|Costanza|Cristina|Eleonora|Elisabetta|Giovanna|Giuliana"
           "|Guglielmina|Isabella|Laodice|Margherita|Maria|Matilde|Teresa|Vittoria")

# Parole che si contano. Dopo il numero ("II guerra") o prima ("capitolo III").
_MASCHILI = ("secolo|secoli|millennio|millenni|concilio|concili|reich|congresso|stato|regno|impero|triumvirato|periodo|canto|capitolo|libro"
             "|atto|volume|tomo|titolo|articolo|paragrafo|salmo|principio|teorema|postulato|quadrante|grado|gruppo|piano|anno|ordine")
_FEMMINILI = ("guerra|guerre|crociata|crociate|dinastia|dinastie|repubblica|internazionale|legione|rivoluzione|coalizione|spedizione"
              "|fase|fasi|parte|scena|sezione|tavola|figura|legge|legislatura|sinfonia|edizione|conferenza|declinazione|coniugazione"
              "|armata|flotta|classe|olimpiade|lettera|appendice")
# Prima di una lettera sola ("canto V") valgono solo le parole dei libri e del tempo: "la legge V = R per I" è una formula.
_PRIMA_DI_UNA = r"(?:secol[oi]|sec\.|millennio|canto|capitolo|libro|atto|volume|tomo|titolo|articolo|paragrafo|salmo|parte|scena|sezione|dinastia|legione|appendice)"
_PLURALI = r"(?:secoli|millenni|concili|guerre|crociate|dinastie|fasi)"
_SI_CONTANO = r"(?:tavole)"  # "le XII tavole" sono dodici
_MESI = r"(?:gennaio|febbraio|marzo|aprile|maggio|giugno|luglio|agosto|settembre|ottobre|novembre|dicembre)"

# Fra un numero e l'altro: "XI-XII secolo", "l'XI e il XII secolo", "dall'XI al XIII", "I, II e III guerra punica".
_FRA = r"(?:\s*[-–—/]\s*(?:(?:inizio|inizi|metà|fine)\s+)?|\s*,\s*(?:(?:e|o)\s+)?|\s+(?:e|o|al|alla|ed)\s+)(?:(?:il|la|lo|al|alla|del|della|nel|nella)\s+|(?:l|all|dell|nell)[’'])?"
_CATENA = rf"\b{_R}(?:{_FRA}{_R})*"
_DOPO = re.compile(rf"({_CATENA})(\s+)({_MASCHILI}|{_FEMMINILI}|sec\.)(?![\w])", re.I)
_PRIMA = re.compile(rf"\b({_MASCHILI}|{_FEMMINILI}|sec\.)(\s+)({_CATENA})(?![\w’'])", re.I)
_UNO = re.compile(rf"(?<![\w]){_R}(?![\w])")


def valore(romano: str) -> int:
    v = [_VALORI[c] for c in romano]
    return sum(-a if a < b else a for a, b in zip(v, v[1:] + [0]))


def ordinale(n: int, femminile: bool = False) -> str:
    from .stile import in_parole  # stile chiama questo modulo

    if n <= 10:
        parola = _PRIMI[n]
    else:
        c = in_parole(n)
        if c.endswith("tré"):
            c = c[:-1] + "e"  # ventitreesimo
        elif not c.endswith("sei"):  # ventiseiesimo
            c = c[:-1]
        parola = c + "esimo"
    return parola[:-1] + "a" if femminile else parola


def _tutti(pezzo: str, femminile: bool) -> str:
    """Tutti i numeri di una catena. Il trattino fra due numeri diventa una pausa, come per 1096-1099."""
    pezzo = re.sub(rf"(?<=[IVX])\s*[-–—/]\s*(?=[IVX]|inizi|metà|fine)", ", ", pezzo)
    return _UNO.sub(lambda m: ordinale(valore(m.group(0)), femminile), pezzo)


def _maiuscolo(pezzo: str) -> bool:
    """Le parole si cercano senza badare alle maiuscole, i numeri no: "vi" e "i secoli" non sono numeri."""
    return all(m.group(0).isupper() for m in re.finditer(rf"\b{_R}\b", pezzo, re.I))


def a_voce(testo: str) -> str:
    t = testo or ""
    if not re.search(r"\b[IVX]+\b", t):
        return t

    def dopo(m: re.Match) -> str:
        catena, spazio, parola = m.groups()
        bassa = parola.lower()
        if not _maiuscolo(catena):
            return m.group(0)
        if catena == "I" and re.fullmatch(_PLURALI, bassa):  # "I secoli", "I concili": è l'articolo
            return m.group(0)
        return _tutti(catena, bool(re.fullmatch(_FEMMINILI, bassa))) + spazio + ("secolo" if bassa == "sec." else parola)

    def prima(m: re.Match) -> str:
        parola, spazio, catena = m.groups()
        if not _maiuscolo(catena):
            return m.group(0)
        resto = m.string[m.end():]
        if len(catena) == 1 and (not re.fullmatch(_PRIMA_DI_UNA, parola, re.I) or re.match(r"\s*[=+<>·×^]", resto)):
            return m.group(0)
        if re.search(r"(?:^|[^\w])I$", catena) and not re.match(r"\s*(?:$|[.,;:!?)»]|(?:di|del|della|dei|dell[’']|e|a\.C|d\.C)\b)", resto):
            return m.group(0)  # "nel libro I promessi sposi"
        bassa = parola.lower()
        return ("secolo" if bassa == "sec." else parola) + spazio + _tutti(catena, bool(re.fullmatch(_FEMMINILI, bassa)))

    # "ferro (III)", "diabete di tipo II", "XXV aprile", "le XII tavole": qui il numero si conta, non si ordina.
    from .stile import in_parole

    t = re.sub(rf"\(({_R})\)", lambda m: in_parole(valore(m.group(1))) if len(m.group(1)) > 1 else m.group(0), t)
    t = re.sub(rf"\b([Tt]ipo\s+)({_R})\b(?!\s+[a-zà-ù]+i\b)", lambda m: m.group(1) + in_parole(valore(m.group(2))), t)
    t = re.sub(rf"\b({_R})(\s+{_MESI})\b", lambda m: ("primo" if m.group(1) == "I" else in_parole(valore(m.group(1)))) + m.group(2), t)
    t = re.sub(rf"\b({_R})(\s+{_SI_CONTANO})\b", lambda m: in_parole(valore(m.group(1))) + m.group(2) if len(m.group(1)) > 1 else m.group(0), t)
    # "Inferno, V" e "Purgatorio XXIV": il canto.
    t = re.sub(rf"\b(Inferno|Purgatorio|Paradiso)(,?\s+)({_R})\b(?=\s*(?:$|[.,;:)]))", lambda m: m.group(1) + m.group(2) + ordinale(valore(m.group(3))), t)
    t = _DOPO.sub(dopo, t)
    t = _PRIMA.sub(prima, t)
    # "Enrico IV", "Federico I ed Enrico VI", "Giovanni Paolo II", "Elisabetta II".
    t = re.sub(rf"\b({_REGINE})(\s+)({_R})\b(?!’|')", lambda m: m.group(1) + m.group(2) + ordinale(valore(m.group(3)), True), t)
    t = re.sub(rf"\b({_RE})(\s+)({_R})\b(?!’|')", lambda m: m.group(1) + m.group(2) + ordinale(valore(m.group(3))), t)
    # Gli altri con almeno due lettere sono quasi sempre ordinali. "XX" accanto a "XY" sono cromosomi.
    cromosomi = re.search(r"\bXY\b", t) is not None

    def altro(m: re.Match) -> str:
        r = m.group(0)
        return r if len(r) < 2 or (cromosomi and r == "XX") else ordinale(valore(r))

    return re.sub(rf"(?<![\w.\-/]){_R}(?![\w\-/]|\.\w)", altro, t)
