"""Le foto degli schemi (contratto 18): solo da Wikimedia Commons, solo con licenza libera, e
ognuna va guardata prima di usarla: deve mostrare davvero quello che dice la didascalia.

La richiesta dice solo "Lectio" e il link pubblico del progetto, come Wikimedia chiede a chi usa
le sue API: niente dati dello studente vanno a Commons.

Dalla 1.7.0 da qui passano anche le richieste a Wikipedia per le cartine (cartine.py). Wikimedia risponde 429 a chi
va in fretta: le richieste si fanno una alla volta, con una pausa, e un 429 si ritenta dopo l'attesa che dice lei.
Prima un 429 sembrava "non ho trovato niente"."""

import base64
import io
import logging
import re
import threading
import time
from dataclasses import dataclass

import httpx

from . import ai, prompt_studio
from .rete import ErroreFornitore

log = logging.getLogger("uvicorn.error")

URL = "https://commons.wikimedia.org/w/api.php"
WIKIPEDIA = {"it": "https://it.wikipedia.org/w/api.php", "en": "https://en.wikipedia.org/w/api.php"}
CLIENTE = "Lectio/1.7 (https://github.com/postagaspa-star/lectio)"
LATO_FOTO = 1400
LATO_CONTROLLO = 512
LARGHEZZA_MINIMA = 400
RISULTATI = 8
FOTO_GUARDATE_PER_SOGGETTO = 4
MASSIMO_BYTE = 12 * 1024 * 1024
PAUSA_SECONDI = 1.0  # tra una richiesta e l'altra a Wikimedia
TENTATIVI = 4
ATTESA_MASSIMA = 30
CODICI_DA_RITENTARE = (429, 500, 502, 503, 504)
PAGINE_DI_RISPOSTA = 8  # una risposta lunga arriva a pezzi ("continue"): al massimo tanti
_LICENZA_BUONA = re.compile(r"^(?:cc[ -]by(?:[ -]sa)?\b|cc0|public domain|pd\b|pdm)", re.I)
_LICENZA_NO = re.compile(r"\bnc\b|\bnd\b|fair use|non-free", re.I)
_PAROLE_VUOTE = frozenset("di del dello della dei degli delle il lo la i gli le e ed in nel nello nella con su per a al allo alla da dal dallo dalla un uno una".split())


class NonRisponde(Exception):
    """Wikimedia non ha risposto neanche dopo i ritenti: è diverso da "non c'è"."""


@dataclass
class Trovata:
    titolo: str
    url: str
    credito: str
    descrizione: str = ""
    categorie: str = ""
    tipo: str = ""


def _senza_html(testo: str) -> str:
    return " ".join(re.sub(r"<[^>]+>", " ", testo or "").split())


def ricerche(ricerca: str, soggetto: str) -> list[str]:
    """Commons vuole tutte le parole insieme, quindi una ricerca lunga spesso non trova niente:
    dopo quella intera e il soggetto si riprova con le prime tre parole e con le prime due."""
    piene = [p for p in ricerca.split() if p.lower() not in _PAROLE_VUOTE]
    voci = (ricerca, soggetto, " ".join(piene[:3]), " ".join(piene[:2]))
    return list(dict.fromkeys(v.strip() for v in voci if v.strip()))


def _scheda(p: dict, chi: str = "Foto di", svg: bool = False) -> Trovata | None:
    """Un file di Commons pronto da usare, se la licenza è libera e il formato va bene. Gli SVG (quasi tutte le cartine
    disegnate) vanno bene solo se richiesti: Wikimedia li dà già trasformati in PNG."""
    info = (p.get("imageinfo") or [{}])[0]
    meta = info.get("extmetadata") or {}
    licenza = _senza_html((meta.get("LicenseShortName") or {}).get("value", ""))
    if not _LICENZA_BUONA.search(licenza) or _LICENZA_NO.search(licenza):
        return None
    tipo = info.get("mime")
    vettoriale = svg and tipo == "image/svg+xml" and bool(info.get("thumburl"))
    if not vettoriale and (tipo not in ("image/jpeg", "image/png", "image/webp") or int(info.get("width") or 0) < LARGHEZZA_MINIMA):
        return None
    autore = _senza_html((meta.get("Artist") or {}).get("value", ""))[:80]
    # Su Commons il campo autore a volte è una frase intera: si scrive solo quando sembra un nome.
    nome = f"{chi} {autore}" if autore and len(autore) <= 40 and not re.search(r"[.;:]", autore) else ""
    credito = ", ".join(x for x in (nome, licenza, "Wikimedia Commons") if x)
    return Trovata(str(p.get("title") or ""), info.get("thumburl") or info.get("url"), credito,
                   _senza_html(str((meta.get("ImageDescription") or {}).get("value") or "")),
                   str((meta.get("Categories") or {}).get("value") or ""), str(tipo or ""))


def _errore_api(r: httpx.Response) -> str | None:
    try:
        o = r.json()
    except ValueError:
        return "risposta che non si legge"
    if not isinstance(o, dict):
        return "risposta che non si legge"
    return str((o.get("error") or {}).get("code") or "errore") if o.get("error") else None


class Commons:
    """Wikimedia Commons e Wikipedia. `transport` serve alle prove: allora non si aspetta mai."""

    def __init__(self, transport: httpx.BaseTransport | None = None, timeout: float = 25.0, pausa: float | None = None):
        self._transport, self._timeout = transport, timeout
        self._pausa = (0.0 if transport is not None else PAUSA_SECONDI) if pausa is None else pausa
        self._dormi = time.sleep if transport is None else (lambda _: None)
        self._turno, self._ultima = threading.Lock(), 0.0

    def _client(self) -> httpx.Client:
        return httpx.Client(transport=self._transport, timeout=self._timeout, follow_redirects=True,
                            headers={"User-Agent": CLIENTE})

    def _get(self, url: str, params: dict | None = None, api: bool = False) -> httpx.Response:
        """Una richiesta alla volta, con la pausa; 429 e guasti passeggeri si ritentano. NonRisponde se non c'è verso.
        `api`: un errore dell'API arriva con il codice 200 («la ricerca è troppo occupata»): si ritenta anche quello."""
        motivo = ""
        for tentativo in range(TENTATIVI):
            attesa = 0.0
            with self._turno:
                manca = self._pausa - (time.monotonic() - self._ultima)
                if manca > 0:
                    self._dormi(manca)
                try:
                    with self._client() as c:
                        r = c.get(url, params=params)
                    errore = _errore_api(r) if api and r.status_code == 200 else None
                    if r.status_code not in CODICI_DA_RITENTARE and errore is None:
                        r.raise_for_status()
                        return r
                    motivo = errore or str(r.status_code)
                    chiesta = r.headers.get("retry-after") or ""
                    attesa = float(chiesta) if chiesta.isdigit() else 3.0 * (tentativo + 1)
                except httpx.HTTPStatusError as e:
                    raise NonRisponde(str(e.response.status_code)) from e
                except httpx.HTTPError as e:
                    motivo, attesa = type(e).__name__, 3.0 * (tentativo + 1)
                finally:
                    self._ultima = time.monotonic()
            if tentativo < TENTATIVI - 1:
                self._dormi(min(ATTESA_MASSIMA, attesa))
        raise NonRisponde(motivo)

    def _chiedi(self, url: str, tutto: bool = False, **parametri) -> list[dict]:
        """Le pagine di una richiesta con `generator`, nell'ordine della ricerca, unendo i pezzi della risposta.
        `tutto`: anche i risultati oltre il limite chiesto (le immagini di una pagina), se no bastano i primi."""
        parametri = {"action": "query", "format": "json", **parametri}
        pagine: dict[str, dict] = {}
        continua: dict = {}
        for _ in range(PAGINE_DI_RISPOSTA):
            o = self._get(url, {**parametri, **continua}, api=True).json()
            for chiave, p in ((o.get("query") or {}).get("pages") or {}).items():
                pagine[chiave] = {**pagine.get(chiave, {}), **p}
            continua = o.get("continue") or {}
            if not continua or (not tutto and any(k.startswith("g") for k in continua)):
                break
        return sorted(pagine.values(), key=lambda x: x.get("index", 9999))

    def cerca(self, testo: str) -> list[Trovata]:
        """Le foto (mai disegni vettoriali) per una ricerca."""
        try:
            pagine = self._chiedi(URL, generator="search", gsrsearch=f"{testo} filetype:bitmap", gsrnamespace="6",
                                  gsrlimit=str(RISULTATI), prop="imageinfo", iiprop="url|extmetadata|mime|size",
                                  iiurlwidth=str(LATO_FOTO))
        except NonRisponde as e:
            log.warning("Commons non risponde (%s)", e)
            return []
        return [x for x in map(_scheda, pagine) if x is not None]

    # --- per le cartine (cartine.py)

    _INFO = {"prop": "imageinfo", "iiprop": "url|extmetadata|mime|size", "iiurlwidth": "1920"}

    def _file(self, url: str, **parametri) -> list[Trovata]:
        schede = (_scheda(p, chi="Di", svg=True) for p in self._chiedi(url, **self._INFO, **parametri))
        return [x for x in schede if x is not None]

    def della_pagina(self, lingua: str, titolo: str) -> list[Trovata]:
        """Le immagini usate in una pagina di Wikipedia."""
        return self._file(WIKIPEDIA[lingua], tutto=True, generator="images", titles=titolo, redirects="1", gimlimit="50")

    def cerca_file(self, testo: str, quanti: int = 12) -> list[Trovata]:
        return self._file(URL, generator="search", gsrsearch=testo, gsrnamespace="6", gsrlimit=str(quanti))

    def raccolte(self, nome: str, secolo: str = "", quante: int = 8) -> list[str]:
        """Le categorie di Commons con "maps" e questo nome nel titolo ("Maps of the Lombard League"); con `secolo` ("13th
        century") anche quello."""
        nome = re.sub(r'["\\]', " ", nome).strip()
        cerca = f'intitle:maps intitle:"{nome}"' + (f' intitle:"{secolo}"' if secolo else "")
        pagine = self._chiedi(URL, generator="search", gsrsearch=cerca, gsrnamespace="14",
                              gsrlimit=str(quante), prop="info")
        return [str(p.get("title") or "") for p in pagine if p.get("title")]

    def della_raccolta(self, categoria: str) -> list[Trovata]:
        return self._file(URL, generator="categorymembers", gcmtitle=categoria, gcmtype="file", gcmlimit="50")

    def scarica(self, url: str) -> bytes | None:
        try:
            r = self._get(url)
        except NonRisponde as e:
            log.warning("foto non scaricata (%s)", e)
            return None
        return r.content if len(r.content) <= MASSIMO_BYTE else None


def in_jpeg(dati: bytes, lato: int, qualita: int = 85) -> bytes | None:
    """Una foto in JPEG con il lato lungo al massimo `lato`. None se il file non è una foto vera."""
    from PIL import Image, UnidentifiedImageError

    try:
        with Image.open(io.BytesIO(dati)) as im:
            if im.mode in ("RGBA", "LA", "P"):  # le parti trasparenti diventano bianche, non nere
                con_alfa = im.convert("RGBA")
                im = Image.new("RGB", con_alfa.size, "white")
                im.paste(con_alfa, mask=con_alfa.getchannel("A"))
            else:
                im = im.convert("RGB")
            im.thumbnail((lato, lato))
            uscita = io.BytesIO()
            im.save(uscita, "JPEG", quality=qualita, optimize=True)
            return uscita.getvalue()
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        return None


def _valida_sguardo(o: dict) -> list[str]:
    return [] if isinstance(o.get("mostra"), bool) else ['serve "mostra", vero o falso']


# 1.6.4: il controllo aveva detto sì alla foto di una pagina di dizionario (con il disegno di Vulcano) per "Mitologiche".
# Se dice di vedere una pagina, la foto non entra, a meno che il soggetto sia proprio uno scritto (un codice, una lettera…).
_PAGINA = re.compile(r"\b(?:pagin[ae]|dizionari|enciclopedi|vocabolari|giornal[ei]|quotidian|libr[oi] apert|testo stampat)", re.I)
_SOGGETTO_SCRITTO = re.compile(r"\b(?:codic|manoscritt|bibbi|minia|giornal|pagin|libr[oi]\b|papir|pergamen|edit|letter|"
                               r"document|dizionar|enciclopedi|vocabolari|incunabol|stamp)", re.I)


def e_una_pagina(cosa_si_vede: str, soggetto: str) -> bool:
    return bool(_PAGINA.search(cosa_si_vede or "")) and not _SOGGETTO_SCRITTO.search(soggetto or "")


def trova_foto(ctx, soggetto: str, ricerca: str, escluse: set[str], *, materia_id, riferimento, prima=None) -> dict | None:
    """La prima foto con licenza libera che mostra davvero il soggetto: {"jpeg", "url", "credito"}."""
    foto = ctx.foto
    if foto is None:
        return None
    guardate = 0
    for domanda in ricerche(ricerca or soggetto, soggetto):
        for voce in foto.cerca(domanda):
            if voce.url in escluse:
                continue
            escluse.add(voce.url)
            dati = foto.scarica(voce.url)
            jpeg = in_jpeg(dati, LATO_FOTO) if dati else None
            piccola = in_jpeg(jpeg, LATO_CONTROLLO) if jpeg else None
            if piccola is None:
                continue
            guardate += 1
            try:
                risposta = ai.chiedi_json(
                    cassa=ctx.cassa, fornitore=ctx.testo, compito="foto",
                    messaggi=prompt_studio.messaggi_guarda_foto(soggetto, base64.b64encode(piccola).decode("ascii"), ricerca),
                    modello=ctx.settings.modello_piano, valida=_valida_sguardo, max_token=80, cosa="Controllo di una foto",
                    dati={}, materia_id=materia_id, prima_di_ogni_chiamata=prima, riferimento=riferimento,
                )
            except (ErroreFornitore, ai.RispostaNonUsabile) as e:
                log.warning("foto non controllata (%s)", type(e).__name__)
                return None
            vista = str(risposta.get("cosa_si_vede") or "")
            if risposta["mostra"] and e_una_pagina(vista, soggetto):
                log.info("foto scartata: è una pagina (%s)", vista[:60])
            elif risposta["mostra"]:
                return {"jpeg": jpeg, "url": voce.url, "credito": voce.credito[:160]}
            if guardate >= FOTO_GUARDATE_PER_SOGGETTO:
                return None
    return None
