"""I corpi delle richieste. Campi in più vengono ignorati (le app più nuove possono
mandarne); i tipi sbagliati diventano un 422 in italiano (errori.py)."""

import re
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, field_validator

from . import clock

Colore = Literal["ambra", "rosa", "petrolio", "viola", "blu", "verde", "arancio", "oliva", "giada", "senape", "orchidea",
                 "prugna", "cacao", "lavagna", "salvia", "lavanda"]
TipoMateriale = Literal["verifica", "interrogazione", "appunti", "libro", "altro"]
TipoEvento = Literal["scritta", "orale"]
TipoLezione = Literal["spiegazione", "ripasso", "interrogazione"]
INDICAZIONI_MASSIME = 600
TipoDomanda = Literal["aperta", "definizione", "date", "esercizio", "vero_falso", "scelta_multipla",
                      "risposta_multipla", "collegamento", "traduzione", "altro"]


class Corpo(BaseModel):
    model_config = ConfigDict(extra="ignore")


def _indicazioni(v):
    """Spazi in più tolti (gli a capo restano, al massimo una riga vuota), poi al massimo 600 caratteri."""
    if v is None:
        return v
    righe = [" ".join(r.split()) for r in str(v).splitlines()]
    testo = re.sub(r"\n{3,}", "\n\n", "\n".join(righe)).strip()
    if len(testo) > INDICAZIONI_MASSIME:
        raise ValueError("indicazioni troppo lunghe")
    return testo


def _data(v):
    if v is None:
        return v
    if not clock.data_valida(v):
        raise ValueError("data non valida")
    return v


class AbbinaIn(Corpo):
    codice: str = Field(min_length=1, max_length=20)
    nome: str = Field(min_length=1, max_length=60)
    tipo: Literal["android", "pc"]


class MateriaIn(Corpo):
    nome: str = Field(min_length=1, max_length=40)
    prof: str = Field(default="", max_length=40)
    colore: Colore | None = None


class MateriaPatch(Corpo):
    nome: str | None = Field(default=None, min_length=1, max_length=40)
    prof: str | None = Field(default=None, max_length=40)
    colore: Colore | None = None


class ConfermaIn(Corpo):
    conferma: StrictBool | None = None


class ArgomentoIn(Corpo):
    nome: str = Field(min_length=1, max_length=80)
    volte: int = Field(default=0, ge=0, le=1000)
    esempio: str = Field(default="", max_length=200)


class TipoDomandaIn(Corpo):
    tipo: TipoDomanda
    quota: float = Field(ge=0, le=1)


TESTO_MODULO = 800  # come scheda.TESTO_MODULO


def _voci(massimo: int):
    def controlla(v):
        if v is not None and any(len(x) > massimo for x in v):
            raise ValueError("voce troppo lunga")
        return v
    return controlla


class VerificheIn(Corpo):
    """Il modulo delle verifiche (contratto 5.1): solo i campi mandati cambiano. I campi di testo possono avere più
    righe, una cosa per riga (dalla sera del 24/11/2026), fino a TESTO_MODULO caratteri."""
    struttura: str | None = Field(default=None, max_length=TESTO_MODULO)
    contesto: str | None = Field(default=None, max_length=TESTO_MODULO)
    consegne: list[str] | None = Field(default=None, max_length=6)
    punti: str | None = Field(default=None, max_length=TESTO_MODULO)
    punti_totali: int | None = Field(default=None, ge=1, le=1000)
    sufficienza: float | None = Field(default=None, gt=0, le=1000)
    regole_punti: list[str] | None = Field(default=None, max_length=6)
    difficolta: str | None = Field(default=None, max_length=TESTO_MODULO)
    approfondimento: str | None = Field(default=None, max_length=TESTO_MODULO)
    cosa_da: str | None = Field(default=None, max_length=TESTO_MODULO)
    richieste: list[str] | None = Field(default=None, max_length=6)

    _consegne = field_validator("consegne")(_voci(300))
    _brevi = field_validator("regole_punti", "richieste")(_voci(200))


class InterrogazioniIn(Corpo):
    inizio: str | None = Field(default=None, max_length=TESTO_MODULO)
    andamento: str | None = Field(default=None, max_length=TESTO_MODULO)
    durata: str | None = Field(default=None, max_length=TESTO_MODULO)
    profondita: str | None = Field(default=None, max_length=TESTO_MODULO)
    cosa_vuole: list[str] | None = Field(default=None, max_length=6)
    esempi: list[str] | None = Field(default=None, max_length=6)

    _brevi = field_validator("cosa_vuole", "esempi")(_voci(200))


class SchedaPut(Corpo):
    argomenti: list[ArgomentoIn] | None = Field(default=None, max_length=30)
    tipi_domanda: list[TipoDomandaIn] | None = Field(default=None, max_length=10)
    cosa_corregge: list[str] | None = Field(default=None, max_length=20)
    cosa_premia: list[str] | None = Field(default=None, max_length=20)
    lunghezza_risposte: str | None = Field(default=None, max_length=200)
    consigli: list[str] | None = Field(default=None, max_length=20)
    note_mie: str | None = Field(default=None, max_length=5000)
    verifiche: VerificheIn | None = None
    interrogazioni: InterrogazioniIn | None = None

    @field_validator("cosa_corregge", "cosa_premia", "consigli")
    @classmethod
    def _voci_brevi(cls, v):
        if v is not None and any(len(x) > 200 for x in v):
            raise ValueError("voce troppo lunga")
        return v


class MaterialeTestoIn(Corpo):
    tipo: TipoMateriale | None = None
    titolo: str | None = Field(default=None, max_length=120)
    data: str | None = None
    testo: str = Field(min_length=1)
    # Contratto 27: la cartella scelta da Andrea; se manca, la sceglie Lectio dopo averlo letto.
    cartella_id: StrictInt | None = None

    _d = field_validator("data")(classmethod(lambda cls, v: _data(v)))


class CartellaIn(Corpo):
    nome: str = Field(max_length=200)


class EliminaCartellaIn(Corpo):
    conferma: StrictBool | None = None
    con_i_file: StrictBool = False


class SpostaIn(Corpo):
    materiali: list[StrictInt] = Field(min_length=1, max_length=500)
    # null = fuori dalle cartelle
    cartella_id: StrictInt | None = None


class EventoIn(Corpo):
    tipo: TipoEvento
    argomento: str = Field(default="", max_length=200)
    data: str

    _d = field_validator("data")(classmethod(lambda cls, v: _data(v)))


class EventoPatch(Corpo):
    tipo: TipoEvento | None = None
    argomento: str | None = Field(default=None, max_length=200)
    data: str | None = None

    _d = field_validator("data")(classmethod(lambda cls, v: _data(v)))


class AltraDomandaIn(Corpo):
    testo: str = Field(max_length=4000)
    tipo: Literal["aperta", "scelta_multipla", "vero_falso", "risposta_multipla"] | None = None


class EsitoIn(Corpo):
    domande_uscite: list[StrictInt] = Field(default_factory=list, max_length=200)
    voci_uscite: list[Annotated[str, Field(max_length=60)]] = Field(default_factory=list, max_length=300)
    altre_domande: str = Field(default="", max_length=4000)
    # 1.10.0: le stesse domande una per una, con il tipo detto da Andrea; se c'è, vale al posto di `altre_domande`.
    altre: list[AltraDomandaIn] | None = Field(default=None, max_length=100)
    voto: str | None = Field(default=None, max_length=20)
    # 1.6.6: i file della verifica corretta caricati insieme al racconto (id del materiale della stessa materia).
    materiali: list[StrictInt] = Field(default_factory=list, max_length=20)


class StimaIn(Corpo):
    materia_id: StrictInt
    durata_min: StrictInt = Field(ge=15, le=60)
    voce: str | None = Field(default=None, max_length=120)
    materiali: list[StrictInt] | None = Field(default=None, max_length=500)
    tipo: TipoLezione | None = None


class LezioneIn(Corpo):
    materia_id: StrictInt
    evento_id: StrictInt | None = None
    argomento: str = Field(default="", max_length=200)
    # Manca = tutto il materiale della materia; una lista = solo quello; [] = errore (contratto 15.1).
    materiali: list[StrictInt] | None = Field(default=None, max_length=500)
    durata_min: StrictInt | None = Field(default=None, ge=15, le=60)
    voce: str | None = Field(default=None, max_length=120)
    domande_saltabili: StrictBool | None = None
    # Contratto 16.1: com'è fatta la lezione e le indicazioni libere di Andrea.
    tipo: TipoLezione | None = None
    indicazioni: str | None = Field(default=None, max_length=4000)

    _i = field_validator("indicazioni")(classmethod(lambda cls, v: _indicazioni(v)))


class MaterialePatch(Corpo):
    titolo: str | None = Field(default=None, max_length=400)
    tipo: TipoMateriale | None = None
    # Contratto 27: se c'è (anche null = fuori dalle cartelle) lo sposta; se manca non cambia niente.
    cartella_id: StrictInt | None = None
    data: str | None = None  # 1.6.6: il giorno della verifica (o degli appunti)

    _d = field_validator("data")(classmethod(lambda cls, v: _data(v)))

    @field_validator("titolo")
    @classmethod
    def _titolo(cls, v):
        if v is None:
            return v
        v = " ".join(v.split())
        if not v or len(v) > 120:
            raise ValueError("titolo non valido")
        return v


class LezionePatch(Corpo):
    domande_saltabili: StrictBool | None = None


class RispostaIn(Corpo):
    testo: str = Field(default="", max_length=2000)
    saltata: StrictBool = False


class AscoltoIn(Corpo):
    posizione_s: float = Field(ge=0, le=100_000)
    finita: StrictBool = False
    aggiornato_il: str | None = Field(default=None, max_length=40)


class ImpostazioniPatch(Corpo):
    tetto_eur: float | None = Field(default=None, ge=0.5, le=10)
    voce_predefinita: str | None = Field(default=None, min_length=3, max_length=120)
    durata_predefinita: StrictInt | None = Field(default=None, ge=15, le=60)
    fermati_alle_domande: StrictBool | None = None
    velocita: float | None = Field(default=None, ge=0.5, le=2.0)
    nome: str | None = Field(default=None, max_length=40)
    risposte_scritte: StrictBool | None = None
    domande_saltabili: StrictBool | None = None


# --- schemi, "Non ho capito", ripasso lampo, verifica simulata (contratto 18-21)

FormaSchema = Literal["auto", "capitoli", "schede"]
LivelloSchema = Literal["essenziale", "completo", "approfondito"]


class SchemaStimaIn(Corpo):
    materia_id: StrictInt
    argomento: str = Field(default="", max_length=200)
    materiali: list[StrictInt] | None = Field(default=None, max_length=500)
    forma: FormaSchema = "auto"
    livello: LivelloSchema = "completo"
    indicazioni: str | None = Field(default=None, max_length=4000)

    _i = field_validator("indicazioni")(classmethod(lambda cls, v: _indicazioni(v)))


class SchemaIn(SchemaStimaIn):
    evento_id: StrictInt | None = None


class ChiarimentoIn(Corpo):
    materia_id: StrictInt
    schema_id: StrictInt | None = None
    sezione: StrictInt | None = None
    passaggio: str = Field(default="", max_length=4000)
    lezione_id: StrictInt | None = None
    posizione_s: float | None = Field(default=None, ge=0, le=100_000)
    domanda: str = Field(default="", max_length=300)


class RiassuntoIn(Corpo):
    forma: Literal["punti", "discorsivo", "misto"]


class MappaIn(Corpo):
    tipo: Literal["date", "concetti"]


class LampoIn(Corpo):
    esito: Literal["sapevo", "quasi", "non_sapevo"]


class SimulataStimaIn(Corpo):
    materia_id: StrictInt
    argomento: str = Field(default="", max_length=200)
    materiali: list[StrictInt] | None = Field(default=None, max_length=500)
    minuti: StrictInt = Field(default=50, ge=10, le=180)
    indicazioni: str | None = Field(default=None, max_length=4000)

    _i = field_validator("indicazioni")(classmethod(lambda cls, v: _indicazioni(v)))


class SimulataIn(SimulataStimaIn):
    evento_id: StrictInt | None = None


class SimulataPatch(Corpo):
    risposte: dict[str, str] | None = None
    risultati: dict[str, list[str]] | None = None
    iniziata: StrictBool | None = None

    @field_validator("risposte")
    @classmethod
    def _risposte(cls, v):
        if v is not None and (len(v) > 200 or any(len(x) > 20_000 for x in v.values())):
            raise ValueError("risposte troppo lunghe")
        return v

    @field_validator("risultati")
    @classmethod
    def _risultati(cls, v):
        if v is not None and (len(v) > 200 or any(len(x) > 6 or any(len(s) > 200 for s in x) for x in v.values())):
            raise ValueError("risultati troppo lunghi")
        return v


# --- modifiche dopo (contratto 28) ---------------------------------------------------------------------------

class ModificaIn(Corpo):
    tipo: Literal["lezione", "schema", "riassunto", "simulata", "mappa"]
    id: StrictInt
    richiesta: str = Field(min_length=1, max_length=4000)
    parti: list[StrictInt] = Field(default_factory=list, max_length=200)
    # Contratto 28.5: i file aggiunti per questa modifica (già caricati come materiali della stessa materia).
    materiali: list[StrictInt] = Field(default_factory=list, max_length=20)

    @field_validator("richiesta")
    @classmethod
    def _richiesta(cls, v):
        testo = re.sub(r"\n{3,}", "\n\n", "\n".join(" ".join(r.split()) for r in str(v).splitlines())).strip()
        if not testo or len(testo) > INDICAZIONI_MASSIME:
            raise ValueError("richiesta vuota o troppo lunga")
        return testo


class TestoSchemaIn(Corpo):
    titolo: str = Field(default="", max_length=120)
    contenuto: dict


class TestoRiassuntoIn(Corpo):
    titolo: str = Field(default="", max_length=120)
    contenuto: dict


class TestoMappaIn(Corpo):
    titolo: str = Field(default="", max_length=120)
    contenuto: dict
