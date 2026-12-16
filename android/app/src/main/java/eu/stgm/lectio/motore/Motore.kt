package eu.stgm.lectio.motore

import eu.stgm.lectio.rete.Cliente
import eu.stgm.lectio.rete.IndirizzoServer
import eu.stgm.lectio.rete.Risposta
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.NonCancellable
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MultipartBody
import okhttp3.RequestBody
import okhttp3.RequestBody.Companion.toRequestBody
import java.io.File
import java.io.IOException

/** Una risposta per la pagina; [daMemoriaDel] = dati vecchi (millisecondi) perché il server non risponde. */
class RispostaPonte(val stato: Int, val json: String, val daMemoriaDel: Long? = null)

/**
 * Il cuore dell'app, senza schermate: lo stesso mestiere di Motore.cs sul computer. Collegamento al server
 * (abbinamento, token cifrato), richieste della pagina girate al server col token, lezioni e foto sul telefono,
 * novità e avvisi mentre qualcosa è in preparazione.
 *
 * Collegamento (contratto §15.5): su https il token parte sempre; su un indirizzo di casa in chiaro parte SOLO dopo aver
 * visto con `GET /api/salute` (senza token) che `server_id` è quello dell'abbinamento. Se la casa non risponde si usa
 * l'indirizzo da fuori casa; se non c'è, è come senza rete.
 */
class Motore(
    cartella: File,
    private val archivio: ArchivioConfigurazione,
    private val cassaforte: Cassaforte,
    private val client: Cliente,
    ambito: CoroutineScope,
    private val nomeSuggerito: String,
    private val versione: String,
    /** false quando il telefono è solo su rete mobile: lì il server di casa non può rispondere, inutile aspettarlo. */
    private val forseACasa: () -> Boolean = { true },
    private val adesso: () -> Long = System::currentTimeMillis,
) {
    private val blocco = Any()
    private var config: Configurazione = archivio.leggi()
    private var token: String? = config.tokenProtetto?.let(cassaforte::decifra)
    private val memoria = Memoria(File(cartella, "memoria"))
    private val immagini = File(cartella, "immagini")
    val audio = LezioniScaricate(File(cartella, "audio"), client, ambito)

    /** A che punto è la versione nuova (lo riempie Aggiornatore). */
    var statoAggiornamento: () -> JsonObject = { buildJsonObject { put("attivo", false) } }

    /** Novità per la pagina, già in JSON. */
    var suNovita: (String) -> Unit = {}
    var suAvviso: (Avviso) -> Unit = {}
    var suTema: () -> Unit = {}
    var suAbbinato: () -> Unit = {}

    /** Finita (o saltata) la visita guidata. */
    var suVisitaFinita: () -> Unit = {}

    /** È partito un lavoro sul server: il giro deve guardare spesso. */
    var suPreparazione: () -> Unit = {}

    @Volatile
    var nonRiconosciuto = false
        private set

    @Volatile
    var raggiungibile: Boolean? = null
        private set

    @Volatile
    var inPreparazione = false
        private set

    /** Fino a quando si guarda se un riassunto chiesto è arrivato (non ha un elenco da controllare). */
    private val riassuntiAttesi = mutableListOf<Long>()
    private var primoGiroFatto = false

    init {
        if (token == null && config.server != null) config = config.scollegata()
    }

    val abbinato: Boolean get() = synchronized(blocco) { config.server != null && token != null }
    val configurazione: Configurazione get() = synchronized(blocco) { config }

    fun cambiaConfigurazione(come: (Configurazione) -> Configurazione) = synchronized(blocco) {
        config = come(config)
        archivio.scrivi(config)
    }

    // ---------------- Collegamento: quale indirizzo, e quando il token può partire ----------------

    private class Casa(val ok: Boolean, val fino: Long)

    @Volatile
    private var casa: Casa? = null
    private val verifica = Mutex()

    private fun inChiaro(server: String?) = server != null && server.startsWith("http://", ignoreCase = true)

    private fun fuori(c: Configurazione): String? =
        (c.indirizzoFuori ?: c.indirizzoFuoriServer)?.takeIf { !inChiaro(it) && !it.equals(c.server, ignoreCase = true) }

    /** La rete del telefono è cambiata (Wi-Fi di casa, rete mobile): si riguarda chi risponde. */
    fun reteCambiata() {
        casa = null
    }

    private suspend fun leggiServerId(server: String, tempoMs: Long): String? {
        val r = client.inviaJson("GET", server, "api/salute", null, null, tempoMs)
        return if (r.ok) r.corpo.oggetto()?.testo("server_id")?.lowercase()?.takeIf { SERVER_ID.matches(it) } else null
    }

    /** (indirizzo, token) da usare adesso, o null: come senza rete. */
    suspend fun collegamento(): Pair<String, String>? {
        val (c, tok) = synchronized(blocco) { config to token }
        val server = c.server ?: return null
        if (tok == null) return null
        if (!inChiaro(server)) return server to tok
        val ripiego = fuori(c)
        if (ripiego != null && !forseACasa()) return ripiego to tok
        val ok = verifica.withLock {
            casa?.takeIf { adesso() < it.fino }?.ok ?: run {
                val visto = leggiServerId(server, if (ripiego != null) 2_500 else 6_000)
                val giusto = visto != null && visto == c.serverId?.lowercase()
                // Fuori casa non si aspetta la casa a ogni richiesta: per un minuto si va diritti fuori.
                casa = when {
                    giusto -> Casa(true, adesso() + 5 * 60_000)
                    ripiego != null -> Casa(false, adesso() + 60_000)
                    else -> null
                }
                giusto
            }
        }
        return if (ok) server to tok else ripiego?.let { it to tok }
    }

    /** Un 502/503/504 senza la frase di Lectio viene da Tailscale o da un proxy: il server non c'è, come senza rete. */
    private fun comeSenzaRete(r: Risposta): Boolean =
        r.stato == 0 || (r.stato in 502..504 && r.corpo.oggetto()?.testo("codice").isNullOrEmpty())

    private fun annota(r: Risposta, base: String) {
        if (comeSenzaRete(r)) {
            raggiungibile = false
            if (inChiaro(base)) casa = null
            return
        }
        raggiungibile = true
        nonRiconosciuto = r.stato == 401
    }

    /**
     * Manda una richiesta col token. Se la casa non risponde più (siamo appena usciti) si riprova una volta da fuori: le
     * letture sempre, le modifiche solo se non sono nemmeno partite.
     */
    private suspend fun conToken(metodo: String, percorso: String, corpo: RequestBody?, tempoMs: Long): Risposta {
        val (base, tok) = collegamento() ?: run {
            raggiungibile = false
            return Risposta.SENZA_RETE
        }
        val r = client.invia(metodo, base, percorso, tok, corpo, tempoMs)
        annota(r, base)
        if (!inChiaro(base) || !comeSenzaRete(r) || !(metodo == "GET" || r.maiPartita)) return r
        val (base2, tok2) = collegamento() ?: return r
        if (base2 == base) return r
        return client.invia(metodo, base2, percorso, tok2, corpo, tempoMs).also { annota(it, base2) }
    }

    // ---------------- Le richieste della pagina ----------------

    suspend fun inoltra(metodo: String, percorsoGrezzo: String, query: String?, corpo: String?): RispostaPonte {
        val percorso = percorsoGrezzo.trimStart('/')
        if (!PERCORSO_AMMESSO.matches(percorso) || "//" in percorso || percorso.startsWith("api/abbina")) {
            return errore(404, Frasi.RICHIESTA_SCONOSCIUTA, "non_trovato")
        }
        if (metodo !in METODI) return errore(405, Frasi.RICHIESTA_SCONOSCIUTA, "non_valido")
        if (!abbinato) return errore(401, Frasi.NON_COLLEGATO, "non_abbinato")
        val completo = percorso + if (query.isNullOrEmpty()) "" else "?$query"
        val chiave = "GET $completo"
        val daMandare = when (metodo) {
            "GET" -> null
            "DELETE" -> corpo?.takeIf { it.isNotBlank() }
            else -> corpo?.takeIf { it.isNotBlank() } ?: "{}"
        }
        val r = conToken(metodo, completo, daMandare?.toRequestBody(JSON), tempoPer(metodo, percorso))
        if (r.scaduta && metodo != "GET") {
            return errore(504, "Il server ci sta mettendo troppo e non so se ha ricevuto la richiesta. Controllo prima di riprovare.", "esito_sconosciuto")
        }
        if (comeSenzaRete(r)) {
            if (metodo == "GET") memoria.leggi(chiave)?.let { return RispostaPonte(200, it.corpo, it.salvataIl) }
            return errore(503, Frasi.SERVER_IRRAGGIUNGIBILE, "rete")
        }
        if (!r.ok) return RispostaPonte(r.stato, erroreLeggibile(r).toString())
        val testo = r.corpo.ifBlank { "{}" }
        if (metodo == "GET") {
            memoria.salva(chiave, testo, adesso())
            if (percorso == "api/salute") {
                testo.oggetto()?.takeIf { "indirizzo_fuori_casa" in it }?.let { adottaFuoriCasa(it.testo("indirizzo_fuori_casa")) }
            }
            if (completo == "api/lezioni") idDi(testo.json())?.let(audio::togliAssenti)
        } else {
            togliFotoCambiate(metodo, percorso)
            val riassunto = RIASSUNTO.matches(percorso)
            if (metodo == "POST" && (riassunto || LAVORO.matches(percorso))) {
                if (riassunto && testo.oggetto()?.testo("stato") in IN_LAVORAZIONE) {
                    synchronized(riassuntiAttesi) { riassuntiAttesi += adesso() + ATTESA_RIASSUNTO_MS }
                }
                inPreparazione = true
                suPreparazione()
            }
        }
        return RispostaPonte(r.stato, testo)
    }

    private fun idDi(elenco: JsonElement?): Set<Long>? =
        (elenco as? JsonArray)?.mapNotNull { (it as? JsonObject)?.numero("id") }?.toSet()

    // ---------------- Foto degli schemi e PDF ----------------

    private fun fileFoto(schema: Long, n: Int) = File(immagini, "schema-$schema-$n.jpg")

    /** La foto di uno schema: dal server, tenendone una copia; se il server non risponde, la copia. null = non c'è. */
    suspend fun immagineSchema(schema: Long, n: Int): ByteArray? {
        if (!abbinato) return null
        val file = fileFoto(schema, n)
        val r = conToken("GET", "api/schemi/$schema/immagini/$n", null, Cliente.TEMPO_MS)
        if (r.ok && r.byte.isNotEmpty()) {
            try {
                immagini.mkdirs()
                file.writeBytes(r.byte)
            } catch (e: IOException) {
                // Senza spazio si vede lo stesso, ma non resta per quando manca la rete.
            }
            return r.byte
        }
        if (!comeSenzaRete(r)) {
            if (r.stato == 404) file.delete()
            return null
        }
        return try {
            if (file.isFile) file.readBytes() else null
        } catch (e: IOException) {
            null
        }
    }

    private fun togliFotoCambiate(metodo: String, percorso: String) {
        FOTO_SCHEMA.matchEntire(percorso)?.let { m ->
            if (metodo == "DELETE" || (metodo == "POST" && m.groupValues[3].isNotEmpty())) {
                fileFoto(m.groupValues[1].toLong(), m.groupValues[2].toInt()).delete()
            }
            return
        }
        if (metodo != "DELETE") return
        val id = SCHEMA.matchEntire(percorso)?.groupValues?.get(1) ?: return
        immagini.listFiles()?.filter { it.name.startsWith("schema-$id-") }?.forEach { it.delete() }
    }

    /** I byte di un PDF del server (schema, verifica, riassunto), oppure l'errore da mostrare. Solo quei percorsi. */
    suspend fun leggiPdf(percorso: String?): Pair<ByteArray?, JsonObject?> {
        if (percorso == null || !PDF.matches(percorso)) return null to errore(Frasi.RICHIESTA_SCONOSCIUTA, "non_trovato")
        if (!abbinato) return null to errore(Frasi.NON_COLLEGATO, "non_abbinato")
        val r = conToken("GET", percorso, null, TEMPO_FILE_MS)
        return when {
            comeSenzaRete(r) -> null to errore(Frasi.SERVER_IRRAGGIUNGIBILE, "rete")
            !r.ok -> null to erroreLeggibile(r)
            r.byte.isEmpty() -> null to errore(Frasi.RISPOSTA_STRANA, "errore")
            else -> r.byte to null
        }
    }

    // ---------------- File in andata ----------------

    private fun estensione(nome: String) = nome.substringAfterLast('.', "").lowercase()

    private fun controllaFile(nome: String, dati: ByteArray?, ammessi: Map<String, String>, frase: String): RispostaPonte? = when {
        dati == null || dati.isEmpty() -> errore(422, "Il file è vuoto oppure non è arrivato all'app. Riprova.", "non_valido")
        dati.size > MASSIMO_BYTE -> errore(413, "Il file è troppo grande: il massimo è 20 MB.", "troppo_grande")
        nome.isEmpty() || estensione(nome) !in ammessi -> errore(422, frase, "non_valido")
        else -> null
    }

    private fun nomePulito(nome: String?) = nome.orEmpty().trim().substringAfterLast('/').substringAfterLast('\\')

    private fun parteFile(nome: String, dati: ByteArray) = dati.toRequestBody(TIPI_FILE.getValue(estensione(nome)).toMediaType())

    private suspend fun manda(percorso: String, corpo: MultipartBody, scaduta: String): RispostaPonte {
        val r = conToken("POST", percorso, corpo, TEMPO_FILE_MS)
        return when {
            r.scaduta -> errore(504, scaduta, "esito_sconosciuto")
            comeSenzaRete(r) -> errore(503, "Il file non è arrivato al server di casa. Controlla la connessione e riprova.", "rete")
            r.ok -> RispostaPonte(r.stato, r.corpo.ifBlank { "{}" })
            else -> RispostaPonte(r.stato, erroreLeggibile(r).toString())
        }
    }

    /** Un file per una materia (contratto §6 e §27): [campi] sono quelli della query della pagina. */
    suspend fun caricaFile(campi: Map<String, String>, dati: ByteArray?): RispostaPonte {
        if (!abbinato) return errore(401, Frasi.NON_COLLEGATO, "non_abbinato")
        val materia = campi["materia_id"]?.toLongOrNull()?.takeIf { it > 0 } ?: return errore(422, "Scegli prima la materia.", "non_valido")
        val cartella = campi["cartella_id"]?.trim()?.takeIf { it.isNotEmpty() }
        if (cartella != null && (cartella.toLongOrNull() ?: 0) <= 0) return errore(422, "Questa cartella non c'è nella materia.", "non_valido")
        val tipo = campi["tipo"]?.takeIf { it.isNotBlank() }
        if (tipo != null && tipo !in TIPI_MATERIALE) return errore(422, "Scegli che cos'è: verifica, interrogazione, appunti o libro.", "non_valido")
        val nome = nomePulito(campi["nome"])
        controllaFile(nome, dati, TIPI_FILE, "Questo tipo di file non lo leggo. Usa PDF, Word, ODT, RTF, testo o una foto JPG, PNG, WEBP o HEIC.")?.let { return it }
        val corpo = MultipartBody.Builder().setType(MultipartBody.FORM).addFormDataPart("file", nome, parteFile(nome, dati!!))
        if (tipo != null) corpo.addFormDataPart("tipo", tipo)
        for (c in listOf("titolo", "data")) campi[c]?.trim()?.takeIf { it.isNotEmpty() }?.let { corpo.addFormDataPart(c, it) }
        if (cartella != null) corpo.addFormDataPart("cartella_id", cartella)
        return manda("api/materie/$materia/materiale", corpo.build(), "Il server ci sta mettendo troppo: guarda tra poco nel materiale se il file è arrivato prima di rimandarlo.")
    }

    /** Una foto o un PDF per una risposta della verifica di prova (contratto §21.1). */
    suspend fun caricaAllegato(campi: Map<String, String>, dati: ByteArray?): RispostaPonte {
        if (!abbinato) return errore(401, Frasi.NON_COLLEGATO, "non_abbinato")
        val simulata = campi["simulata_id"]?.toLongOrNull()?.takeIf { it > 0 }
        val n = campi["n"]?.toIntOrNull()?.takeIf { it > 0 }
        if (simulata == null || n == null) return errore(422, "Questa domanda non c'è nella verifica.", "non_valido")
        val nome = nomePulito(campi["nome"])
        val ammessi = TIPI_FILE.filterValues { it.startsWith("image/") || it == "application/pdf" }
        controllaFile(nome, dati, ammessi, "Questo tipo di file non lo leggo. Usa una foto JPG, PNG, WEBP o HEIC, oppure un PDF.")?.let { return it }
        val corpo = MultipartBody.Builder().setType(MultipartBody.FORM)
            .addFormDataPart("n", n.toString())
            .addFormDataPart("file", nome, parteFile(nome, dati!!))
            .build()
        return manda("api/simulate/$simulata/allegati", corpo, "Il server ci sta mettendo troppo: riapri la verifica e guarda se il file è arrivato prima di rimandarlo.")
    }

    // ---------------- Audio delle lezioni ----------------

    suspend fun scaricaLezione(id: Long): RispostaPonte {
        if (!abbinato) return errore(401, Frasi.NON_COLLEGATO, "non_abbinato")
        val percorso = "api/lezioni/$id"
        val r = conToken("GET", percorso, null, Cliente.TEMPO_MS)
        if (comeSenzaRete(r)) {
            audio.di(id)?.let { return audioPronto(it.file) }
            return errore(503, "Senza rete puoi ascoltare solo le lezioni già scaricate sul telefono.", "rete")
        }
        if (!r.ok) return RispostaPonte(r.stato, erroreLeggibile(r).toString())
        memoria.salva("GET $percorso", r.corpo, adesso())
        val lezione = r.corpo.oggetto() ?: return errore(502, Frasi.RISPOSTA_STRANA, "errore")
        if (lezione.testo("stato") != "pronta") return errore(409, "Questa lezione non è ancora pronta da ascoltare.", "conflitto")
        val (base, tok) = collegamento() ?: return errore(503, Frasi.SERVER_IRRAGGIUNGIBILE, "rete")
        val info = lezione["audio"] as? JsonObject
        val e = audio.scarica(base, tok, id, info?.numero("byte"), info?.testo("sha256"))
        if (e.file != null) return audioPronto(e.file)
        // L'audio non arriva ma ce n'è una copia: si ascolta quella.
        if (e.stato in 502..504) audio.di(id)?.let { return audioPronto(it.file) }
        return errore(e.stato, e.errore ?: "Non riesco a scaricare la lezione. Riprova.", if (e.stato == 503) "rete" else "errore")
    }

    private fun audioPronto(f: File) = RispostaPonte(
        200,
        buildJsonObject {
            put("ok", true)
            put("url", "$ORIGINE_AUDIO/${f.name}")
            put("byte", f.length())
        }.toString(),
    )

    fun statoScaricamento(id: Long): JsonObject {
        val parte = audio.avanzamento(id)
        val gia = audio.di(id) != null
        return buildJsonObject {
            put("in_corso", parte != null)
            put("percentuale", if (parte != null) Math.round(parte * 100).toInt() else if (gia) 100 else 0)
            put("scaricata", gia)
        }
    }

    // ---------------- Stato, abbinamento, scelte ----------------

    fun stato(): JsonObject {
        val c = configurazione
        val scaricate = audio.elenco()
        return buildJsonObject {
            put("abbinato", abbinato)
            put("server", c.server)
            put("esempio_indirizzo", IndirizzoServer.ESEMPIO)
            put("indirizzo_fuori", c.indirizzoFuori ?: c.indirizzoFuoriServer)
            put("indirizzo_fuori_a_mano", c.indirizzoFuori != null)
            put("casa_in_chiaro", inChiaro(c.server))
            put("nome_dispositivo", c.nomeDispositivo)
            put("nome_suggerito", nomeSuggerito)
            put("non_riconosciuto", nonRiconosciuto)
            put("raggiungibile", raggiungibile)
            put("in_preparazione", inPreparazione)
            put("versione", versione)
            put("tutorial_visto", c.tutorialVisto)
            put("tutorial_novita_visto", c.tutorialNovitaVisto)
            put("novita_nuove", c.tutorialNovitaVisto && c.novitaViste < Configurazione.GIRO_NOVITA)
            put("novita_viste", c.novitaViste)
            put("tema", c.tema ?: "sistema")
            put("diagnosi", false)
            put("scaricate", JsonArray(scaricate.map { JsonPrimitive(it.id) }))
            put("byte_scaricate", scaricate.sumOf { it.file.length() })
            put("aggiornamento", statoAggiornamento())
        }
    }

    /** `POST /api/abbina` col codice di 8 cifre. Non si interrompe: il codice vale una volta sola. */
    suspend fun abbina(indirizzo: String?, codice: String?, nome: String?): JsonObject = withContext(NonCancellable) {
        val server = when (val r = IndirizzoServer.normalizza(indirizzo.orEmpty())) {
            is IndirizzoServer.Risultato.Valido -> r.url.removeSuffix("/api")
            is IndirizzoServer.Risultato.NonValido -> return@withContext errore(r.motivo, "indirizzo")
        }
        val cifre = codice.orEmpty().filter { it in '0'..'9' }
        if (cifre.length != 8) return@withContext errore("Il codice ha 8 cifre: controlla di averle scritte tutte.", "codice")
        val nomeDispositivo = (nome?.trim()?.takeIf { it.isNotEmpty() } ?: nomeSuggerito).take(60)
        val corpo = buildJsonObject {
            put("codice", cifre)
            put("nome", nomeDispositivo)
            put("tipo", "android")
        }
        val r = client.inviaJson("POST", server, "api/abbina", null, corpo.toString())
        val rifiuto = when {
            comeSenzaRete(r) -> errore("Non riesco a raggiungere il server a questo indirizzo. Controlla l'indirizzo e la connessione a internet, poi riprova.", "rete")
            r.stato == 401 -> errore("Il codice non è giusto oppure è scaduto (vale 15 minuti). Creane uno nuovo e riprova.", "codice")
            r.stato == 429 -> errore("Troppi codici sbagliati di fila. Aspetta un quarto d'ora, crea un codice nuovo e riprova.", "codice")
            !r.ok -> errore(Frasi.perRisposta(r.stato, r.corpo), "server")
            else -> null
        }
        if (rifiuto != null) return@withContext rifiuto
        val risposta = r.corpo.oggetto()
        val nuovo = risposta?.testo("token")?.takeIf { it.isNotBlank() } ?: return@withContext errore(Frasi.RISPOSTA_STRANA, "server")
        val serverId = risposta.testo("server_id")?.lowercase()?.takeIf { SERVER_ID.matches(it) } ?: leggiServerId(server, 6_000)
        val protetto = cassaforte.cifra(nuovo)
        synchronized(blocco) {
            token = nuovo
            cambiaConfigurazione {
                it.scollegata().copy(
                    server = server, tokenProtetto = protetto, dispositivoId = risposta.numero("dispositivo_id"),
                    nomeDispositivo = nomeDispositivo, serverId = serverId,
                )
            }
        }
        casa = if (serverId != null) Casa(true, adesso() + 5 * 60_000) else null
        primoGiroFatto = false
        adottaFuoriCasa(risposta.testo("indirizzo_fuori_casa"))
        memoria.svuota()
        immagini.deleteRecursively()
        nonRiconosciuto = false
        raggiungibile = true
        suAbbinato()
        buildJsonObject { put("ok", true) }
    }

    /** Prova a revocare il token sul server, poi dimentica collegamento, dati e lezioni scaricate. */
    suspend fun scollega(): JsonObject {
        val id = configurazione.dispositivoId
        val revocato = id != null && conToken("DELETE", "api/dispositivi/$id", null, 8_000).let { it.ok || it.stato == 401 || it.stato == 404 }
        synchronized(blocco) {
            token = null
            cambiaConfigurazione { it.scollegata() }
        }
        inPreparazione = false
        casa = null
        synchronized(riassuntiAttesi) { riassuntiAttesi.clear() }
        memoria.svuota()
        immagini.deleteRecursively()
        audio.svuota()
        nonRiconosciuto = false
        return buildJsonObject {
            put("ok", true)
            put("revocato_sul_server", revocato)
            put("lezioni_rimaste", 0)
            if (!revocato) put("avviso", "Questo telefono è scollegato, ma il server di casa non ha risposto: lì risulta ancora collegato.")
        }
    }

    /** L'indirizzo mandato dal server (abbinamento, salute): solo https; null lo toglie. */
    private fun adottaFuoriCasa(indirizzo: String?) {
        val nuovo = IndirizzoServer.fuoriCasaDalServer(indirizzo)
        if (nuovo == null && !indirizzo.isNullOrBlank()) return
        if (configurazione.server != null && configurazione.indirizzoFuoriServer != nuovo) {
            cambiaConfigurazione { it.copy(indirizzoFuoriServer = nuovo) }
        }
    }

    /** L'indirizzo da fuori casa scritto a mano: https. Vuoto = si torna a quello del server. */
    fun impostaFuoriCasa(indirizzo: String?): JsonObject {
        var scelto: String? = null
        if (!indirizzo.isNullOrBlank()) {
            scelto = when (val r = IndirizzoServer.normalizza(indirizzo)) {
                is IndirizzoServer.Risultato.Valido -> r.url
                is IndirizzoServer.Risultato.NonValido -> return errore(r.motivo, "indirizzo")
            }
            if (inChiaro(scelto)) return errore("L'indirizzo da fuori casa deve essere sicuro, cioè cominciare con https.", "indirizzo")
        }
        cambiaConfigurazione { it.copy(indirizzoFuori = scelto) }
        casa = null
        val c = configurazione
        return buildJsonObject {
            put("ok", true)
            put("indirizzo_fuori", c.indirizzoFuori ?: c.indirizzoFuoriServer)
            put("indirizzo_fuori_a_mano", scelto != null)
        }
    }

    fun impostaTema(tema: String?): JsonObject {
        if (tema !in listOf("sistema", "chiaro", "scuro")) return errore("Il tema può essere come il telefono, chiaro o scuro.", "non_valido")
        cambiaConfigurazione { it.copy(tema = tema.takeIf { t -> t != "sistema" }) }
        suTema()
        return buildJsonObject {
            put("ok", true)
            put("tema", tema)
        }
    }

    // ---------------- Il giro: novità e avvisi ----------------

    private val unGiro = Mutex()

    /**
     * `GET /api/novita` → avvisi per quello che è pronto o non riuscito; poi si guarda se c'è ancora qualcosa in
     * lavorazione. Al primo giro senza cursore si prende solo il cursore: niente avvisi vecchi. false = senza rete.
     */
    suspend fun giro(): Boolean {
        if (!abbinato || !unGiro.tryLock()) return true
        try {
            val cursore = configurazione.cursoreNovita
            val r = conToken("GET", "api/novita?dopo_id=${cursore ?: 0}", null, Cliente.TEMPO_MS)
            if (comeSenzaRete(r)) return false
            if (r.stato == 401) return true
            val voci = if (r.ok) r.corpo.json() as? JsonArray else null
            if (voci != null) leggiNovita(voci, cursore)
            val l = conToken("GET", "api/lezioni", null, Cliente.TEMPO_MS)
            val lezioni = if (l.ok) l.corpo.json() as? JsonArray else null
            if (lezioni != null) {
                memoria.salva("GET api/lezioni", l.corpo, adesso())
                idDi(lezioni)?.let(audio::togliAssenti)
                inPreparazione = inLavorazione(lezioni) || studioInLavorazione()
            }
            return !comeSenzaRete(l)
        } finally {
            unGiro.unlock()
        }
    }

    private fun leggiNovita(voci: JsonArray, cursore: Long?) {
        val lette = voci.mapNotNull { Novita.da(it) }
        val soloCursore = cursore == null || (cursore == 0L && !primoGiroFatto)
        primoGiroFatto = true
        val massimo = maxOf(cursore ?: 0, lette.maxOfOrNull { it.id } ?: 0)
        if (cursore == null || massimo != cursore) cambiaConfigurazione { it.copy(cursoreNovita = massimo) }
        val nuove = if (soloCursore) emptyList() else lette.filter { it.id > (cursore ?: 0) }.sortedBy { it.id }
        if (nuove.isEmpty()) return
        for (v in nuove) {
            if (v.recente(adesso())) v.avviso()?.let(suAvviso)
            if (v.tipo in ESITI_RIASSUNTO) synchronized(riassuntiAttesi) { if (riassuntiAttesi.isNotEmpty()) riassuntiAttesi.removeAt(0) }
        }
        val id = nuove.map { it.id }.toSet()
        suNovita(JsonArray(voci.filter { (it as? JsonObject)?.numero("id") in id }).toString())
    }

    private fun inLavorazione(elenco: JsonElement?) =
        (elenco as? JsonArray)?.any { (it as? JsonObject)?.testo("stato") in IN_LAVORAZIONE } == true

    /** Schemi, verifiche, riassunti e modifiche tengono acceso il giro come le lezioni. */
    private suspend fun studioInLavorazione(): Boolean {
        val attesi = synchronized(riassuntiAttesi) {
            riassuntiAttesi.removeAll { it <= adesso() }
            riassuntiAttesi.isNotEmpty()
        }
        if (attesi) return true
        for (p in listOf("api/schemi", "api/simulate", "api/modifiche?attive=1")) {
            val r = conToken("GET", p, null, Cliente.TEMPO_MS)
            if (r.ok && inLavorazione(r.corpo.json())) return true
        }
        return false
    }

    companion object {
        const val ORIGINE_AUDIO = "https://audio.lectio.locale"
        const val MASSIMO_BYTE = 20 * 1024 * 1024
        private const val TEMPO_FILE_MS = 180_000L
        private const val ATTESA_RIASSUNTO_MS = 10 * 60_000L
        private val JSON = "application/json; charset=utf-8".toMediaType()
        private val METODI = setOf("GET", "POST", "PUT", "PATCH", "DELETE")
        private val SERVER_ID = Regex("[0-9a-f]{32}")
        private val PERCORSO_AMMESSO = Regex("""api/[A-Za-z0-9_\-/]*""")
        private val RISPOSTA = Regex("""api/lezioni/\d+/domande/\d+/risposta/?""")
        private val CHIARIMENTI = Regex("""api/(chiarimenti|eventi/\d{1,12}/proposte)/?""")
        private val LAVORO = Regex("""api/(lezioni|schemi|simulate|modifiche)(/\d+/riprova)?/?|api/simulate/\d+/consegna/?""")
        private val RIASSUNTO = Regex("""api/schemi/\d+/(riassunti|mappe)/?|api/(riassunti|mappe)/\d+/riprova/?""")
        private val FOTO_SCHEMA = Regex("""api/schemi/(\d{1,12})/immagini/(\d{1,6})(/cambia)?/?""")
        private val SCHEMA = Regex("""api/schemi/(\d{1,12})/?""")
        private val PDF = Regex("""api/(schemi|simulate|riassunti)/\d{1,12}/pdf""")
        private val IN_LAVORAZIONE = setOf("in_coda", "in_preparazione", "in_correzione")
        private val ESITI_RIASSUNTO = setOf("riassunto_pronto", "riassunto_errore", "mappa_pronta", "mappa_errore")
        private val TIPI_MATERIALE = setOf("verifica", "interrogazione", "appunti", "libro", "altro")
        private val TIPI_FILE = mapOf(
            "txt" to "text/plain", "md" to "text/markdown", "pdf" to "application/pdf",
            "docx" to "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "odt" to "application/vnd.oasis.opendocument.text", "rtf" to "application/rtf",
            "jpg" to "image/jpeg", "jpeg" to "image/jpeg", "png" to "image/png",
            "webp" to "image/webp", "heic" to "image/heic", "heif" to "image/heif",
        )

        /** Le correzioni e le spiegazioni passano da un modello: possono metterci di più. */
        fun tempoPer(metodo: String, percorso: String): Long = when {
            metodo != "POST" -> Cliente.TEMPO_MS
            RISPOSTA.matches(percorso) -> 200_000
            CHIARIMENTI.matches(percorso) -> 65_000
            FOTO_SCHEMA.matchEntire(percorso)?.groupValues?.get(3)?.isNotEmpty() == true -> 120_000
            else -> Cliente.TEMPO_MS
        }

        fun errore(frase: String, codice: String): JsonObject = buildJsonObject {
            put("errore", frase)
            put("codice", codice)
        }

        fun errore(stato: Int, frase: String, codice: String) = RispostaPonte(stato, errore(frase, codice).toString())

        /** Gli errori arrivano alla pagina sempre nella stessa forma: la frase e il `codice`, più quello che manda il server. */
        private fun erroreLeggibile(r: Risposta): JsonObject {
            val originale = r.corpo.oggetto() ?: JsonObject(emptyMap())
            return JsonObject(originale + errore(Frasi.perRisposta(r.stato, r.corpo), originale.testo("codice") ?: "errore"))
        }
    }
}
