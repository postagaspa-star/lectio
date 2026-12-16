package eu.stgm.lectio.motore

import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.longOrNull

/** Le frasi che il programma mostra quando qualcosa non va: se il server ne manda una, vale la sua. */
object Frasi {
    const val SERVER_IRRAGGIUNGIBILE = "Lectio non riesce a raggiungere il server di casa. Controlla la connessione a internet e riprova."
    const val NON_COLLEGATO = "Questo telefono non è ancora collegato al server di casa."
    const val NON_RICONOSCIUTO = "Il server di casa non riconosce più questo telefono. Collegalo di nuovo con un codice nuovo."
    const val RICHIESTA_SCONOSCIUTA = "L'app ha chiesto una cosa che il server non conosce. Forse uno dei due va aggiornato."
    const val RISPOSTA_STRANA = "Il server ha risposto in modo strano. Riprova tra poco."

    fun perRisposta(stato: Int, corpo: String?): String {
        if (stato == 0) return SERVER_IRRAGGIUNGIBILE
        corpo.oggetto()?.testo("errore")?.takeIf { it.isNotBlank() }?.let { return it }
        return when (stato) {
            401 -> NON_RICONOSCIUTO
            402 -> "Questa lezione sforerebbe il tetto del mese: usa la voce gratis."
            403 -> "Il server di casa non permette questa operazione."
            404 -> "Quello che cerchi non c'è più sul server: forse è stato tolto nel frattempo."
            409 -> "Non si può fare adesso: la situazione è cambiata nel frattempo. Ricarica e riprova."
            413 -> "Il file è troppo grande: il massimo è 20 MB."
            422 -> "Il server non ha accettato i dati: controlla i campi e riprova."
            429 -> "Troppi tentativi in poco tempo. Aspetta qualche minuto e riprova."
            502, 503, 504 -> "Il server di casa in questo momento non risponde bene. Riprova tra poco."
            else -> if (stato >= 500) "Il server di casa ha avuto un problema. Riprova tra poco." else "L'operazione non è riuscita. Riprova tra poco."
        }
    }
}

/** Il testo letto come JSON, o null se non lo è. */
fun String?.json(): JsonElement? = if (isNullOrBlank()) null else try { Json.parseToJsonElement(this) } catch (e: Exception) { null }

fun String?.oggetto(): JsonObject? = json() as? JsonObject

fun JsonObject.testo(nome: String): String? = (this[nome] as? JsonPrimitive)?.contentOrNull

fun JsonObject.numero(nome: String): Long? = (this[nome] as? JsonPrimitive)?.longOrNull
