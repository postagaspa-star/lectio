package eu.stgm.lectio.motore

import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import java.net.URLDecoder

/** Quello che serve dal telefono (appunti, PDF, stampa, aggiornamento): nelle prove si passa un finto. */
interface Sistema {
    fun copia(testo: String): Boolean
    fun apriGemini(): Boolean

    /** Salva il PDF nei Download: (id per riaprirlo, nome) o null. */
    suspend fun salvaPdf(nome: String, dati: ByteArray): Pair<String, String>?
    fun apriPdf(id: String): Boolean

    /** La stampa di Android della pagina com'è adesso; torna quando la finestra di stampa si chiude. */
    suspend fun stampa(nome: String): Boolean
    suspend fun controllaAggiornamento(): JsonObject
    fun scaricaAggiornamento(): JsonObject
    suspend fun installaAggiornamento(): JsonObject
    fun sveglia()
}

/**
 * L'accordo fra la pagina e il programma: le stesse richieste di Ponte.cs sul computer, `/locale/…` per il programma e
 * `/server/…` per il server di casa. La pagina non vede mai il token.
 */
class Ponte(private val motore: Motore, private val sistema: Sistema) {

    suspend fun gestisci(metodo: String, indirizzo: String, testo: String?, byte: ByteArray?): RispostaPonte {
        val percorso = indirizzo.substringBefore('?')
        val query = indirizzo.substringAfter('?', "")
        if (percorso.startsWith("/server/")) return motore.inoltra(metodo, percorso.removePrefix("/server/"), query, testo)
        if (!percorso.startsWith("/locale/")) return sconosciuta(404)
        val nome = percorso.removePrefix("/locale/").trimEnd('/')
        if (nome == "carica" || nome == "allegato") {
            if (metodo != "POST") return sconosciuta(405)
            return if (nome == "carica") motore.caricaFile(campi(query), byte) else motore.caricaAllegato(campi(query), byte)
        }
        LEZIONE.matchEntire(nome)?.let { return lezione(it.groupValues[1].toLong(), it.groupValues[2], metodo) }
        val esito = locale(metodo, nome, testo.oggetto()) ?: return sconosciuta(404)
        return RispostaPonte(if ("errore" in esito) 422 else 200, esito.toString())
    }

    private fun sconosciuta(stato: Int) = Motore.errore(stato, Frasi.RICHIESTA_SCONOSCIUTA, if (stato == 405) "non_valido" else "non_trovato")

    private suspend fun lezione(id: Long, cosa: String, metodo: String): RispostaPonte = when {
        cosa == "/scarica" && metodo == "POST" -> motore.scaricaLezione(id)
        cosa == "/scaricamento" && metodo == "GET" -> RispostaPonte(200, motore.statoScaricamento(id).toString())
        cosa == "" && metodo == "DELETE" ->
            if (motore.audio.togli(id)) RispostaPonte(200, OK.toString())
            else Motore.errore(409, "Non riesco a toglierla adesso: chiudi la lezione nel lettore e riprova.", "in_uso")
        else -> sconosciuta(405)
    }

    private suspend fun locale(metodo: String, nome: String, o: JsonObject?): JsonObject? = when ("$metodo $nome") {
        "GET stato" -> motore.stato()
        "GET lezioni/scaricate" -> scaricate()
        "POST abbina" -> motore.abbina(o?.testo("server"), o?.testo("codice"), o?.testo("nome"))
        "POST scollega" -> motore.scollega()
        "POST tutorial-visto" -> {
            motore.cambiaConfigurazione { it.copy(tutorialVisto = true) }
            motore.suVisitaFinita()
            OK
        }
        "POST tutorial-novita-visto" -> {
            motore.cambiaConfigurazione { it.copy(tutorialNovitaVisto = true, novitaViste = Configurazione.GIRO_NOVITA) }
            OK
        }
        "POST fuori-casa" -> motore.impostaFuoriCasa(o?.testo("indirizzo"))
        "POST tema" -> motore.impostaTema(o?.testo("tema"))
        "POST aggiorna-adesso" -> {
            sistema.sveglia()
            OK
        }
        // I tasti multimediali sul telefono li ha sempre chi suona: qui non c'è niente da accendere.
        "POST tasti" -> OK
        "POST copia" -> copia(o?.testo("testo"))
        "POST apri-gemini" -> if (sistema.apriGemini()) OK else Motore.errore("Non riesco ad aprire Gemini da qui.", "non_disponibile")
        "POST salva-pdf" -> salvaPdf(o?.testo("percorso"), o?.testo("nome"))
        "POST apri-pdf" ->
            if (o?.testo("id")?.let(sistema::apriPdf) == true) OK
            else Motore.errore("Questo PDF non si apre da qui: lo trovi nei Download.", "non_disponibile")
        // La stampa di Android chiede lei dove salvare il PDF: finita quella, la pagina non ha altro da dire.
        "POST stampa-pdf" ->
            if (sistema.stampa(nomePdf(o?.testo("nome")))) buildJsonObject { put("annullato", true) }
            else Motore.errore("Non sono riuscito a fare il PDF.", "non_salvato")
        "POST controlla-aggiornamento" -> sistema.controllaAggiornamento()
        "POST scarica-aggiornamento" -> sistema.scaricaAggiornamento()
        "POST aggiorna-e-riavvia" -> sistema.installaAggiornamento()
        else -> null
    }

    private fun copia(testo: String?): JsonObject = when {
        testo.isNullOrEmpty() -> Motore.errore("Non c'è niente da copiare.", "non_valido")
        sistema.copia(testo) -> OK
        else -> Motore.errore("Non sono riuscito a copiarlo: seleziona il testo qui sotto e copialo.", "appunti")
    }

    private fun scaricate() = buildJsonObject {
        val voci = motore.audio.elenco().map { v ->
            buildJsonObject {
                put("id", v.id)
                put("byte", v.file.length())
            }
        }
        put("lezioni", JsonArray(voci))
        put("byte", motore.audio.totale())
    }

    private suspend fun salvaPdf(percorso: String?, nome: String?): JsonObject {
        val (dati, errore) = motore.leggiPdf(percorso)
        if (dati == null) return errore!!
        val (id, salvato) = sistema.salvaPdf(nomePdf(nome), dati)
            ?: return Motore.errore("Non sono riuscito a salvarlo nei Download. Controlla che ci sia spazio.", "non_salvato")
        return buildJsonObject {
            put("ok", true)
            put("id", id)
            put("nome", salvato)
        }
    }

    companion object {
        private val OK = buildJsonObject { put("ok", true) }
        private val LEZIONE = Regex("""lezioni/(\d{1,12})(/scarica|/scaricamento)?""")

        /** I parametri della query, già decodificati. */
        fun campi(query: String): Map<String, String> = query.split('&').filter { it.isNotEmpty() }.associate {
            decodifica(it.substringBefore('=')) to decodifica(it.substringAfter('=', ""))
        }

        private fun decodifica(s: String): String = try {
            URLDecoder.decode(s, "UTF-8")
        } catch (e: IllegalArgumentException) {
            s
        }

        /** Un nome di file pulito, sempre .pdf in fondo. */
        fun nomePdf(nome: String?): String {
            val pulito = nome.orEmpty().map { if (it in "\\/:*?\"<>|" || it < ' ') '-' else it }.joinToString("")
                .trim().trimEnd('.').removeSuffix(".pdf").trimEnd().take(80).trimEnd()
            return pulito.ifEmpty { "Lectio" } + ".pdf"
        }
    }
}
