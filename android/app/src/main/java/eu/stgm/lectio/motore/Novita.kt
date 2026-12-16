package eu.stgm.lectio.motore

import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import java.time.OffsetDateTime

/** Una notifica; [frammento] = la pagina che apre il tocco. */
data class Avviso(val id: Int, val titolo: String, val testo: String, val frammento: String?)

/** Una voce di `GET /api/novita` (contratto §11). */
data class Novita(val id: Long, val tipo: String, val testo: String?, val lezioneId: Long?, val materiaId: Long?, val quando: String?) {

    /** Recente = meno di un'ora; senza data si considera recente. */
    fun recente(adesso: Long): Boolean = try {
        quando == null || adesso - OffsetDateTime.parse(quando).toInstant().toEpochMilli() <= 3_600_000
    } catch (e: Exception) {
        true
    }

    /** Le novità che diventano una notifica (le stesse del computer); le altre si vedono nella pagina. */
    fun avviso(): Avviso? {
        val lezione = lezioneId?.let { "lezione/$it" }
        val materia = materiaId?.let { "materia/$it" }
        val schemi = materia?.plus("/schemi")
        val simulate = materia?.plus("/simulate")
        val errore = "Tocca per vedere cosa è successo."
        fun a(titolo: String, sotto: String, dove: String?) =
            Avviso((id % 1_000_000).toInt() + 10_000, testo?.trim()?.takeIf { it.isNotEmpty() } ?: titolo, sotto, dove)
        return when (tipo) {
            "modifica_pronta" -> a("La modifica è pronta", "Tocca per aprirla.", lezione ?: materia)
            "modifica_errore" -> a("La modifica non è riuscita", errore, lezione ?: materia)
            "schema_pronto" -> a("Lo schema è pronto", "Tocca per aprirlo.", schemi)
            "schema_errore" -> a("Lo schema non è riuscito", errore, schemi)
            "riassunto_pronto" -> a("Il riassunto è pronto", "Tocca per aprire gli schemi.", schemi)
            "riassunto_errore" -> a("Il riassunto non è riuscito", "Tocca per aprire gli schemi.", schemi)
            "mappa_pronta" -> a("La mappa è pronta", "Tocca per aprire gli schemi.", schemi)
            "mappa_errore" -> a("La mappa non è riuscita", "Tocca per aprire gli schemi.", schemi)
            "simulata_pronta" -> a("La verifica di prova è pronta", "Tocca per aprirla.", simulate)
            "simulata_corretta" -> a("Ho corretto la verifica di prova", "Tocca per vedere com'è andata.", simulate)
            "simulata_errore" -> a("La verifica di prova non è riuscita", errore, simulate)
            "lezione_pronta" -> a("La lezione è pronta", "Tocca per ascoltarla.", lezione)
            "lezione_errore" -> a("La lezione non è riuscita", errore, lezione)
            "materiale_errore" -> a("Un file non si è letto", errore, null)
            "tetto_vicino" -> a("Hai quasi raggiunto il tetto del mese", "Con la voce gratis le lezioni costano solo il testo.", "impostazioni")
            else -> null
        }
    }

    companion object {
        fun da(e: JsonElement): Novita? {
            val o = e as? JsonObject ?: return null
            return Novita(o.numero("id") ?: return null, o.testo("tipo").orEmpty(), o.testo("testo"), o.numero("lezione_id"), o.numero("materia_id"), o.testo("quando"))
        }
    }
}
