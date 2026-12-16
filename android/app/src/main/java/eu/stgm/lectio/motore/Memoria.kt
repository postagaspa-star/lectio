package eu.stgm.lectio.motore

import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json
import java.io.File
import java.io.IOException
import java.security.MessageDigest

/**
 * Gli ultimi dati visti, per quando il server non risponde: ogni lettura riuscita si tiene, un file per richiesta,
 * nella memoria privata dell'app (fuori dai backup).
 */
class Memoria(private val cartella: File) {
    @Serializable
    data class Voce(val chiave: String, val salvataIl: Long, val corpo: String)

    private var scritture = 0

    @Synchronized
    fun salva(chiave: String, corpo: String, adesso: Long) {
        try {
            cartella.mkdirs()
            val f = file(chiave)
            val nuovo = File(f.path + ".nuovo")
            nuovo.writeText(Json.encodeToString(Voce.serializer(), Voce(chiave, adesso, corpo)))
            if (!nuovo.renameTo(f)) nuovo.delete()
            if (++scritture >= 50) {
                scritture = 0
                cartella.listFiles()?.sortedByDescending { it.lastModified() }?.drop(MASSIMO_FILE)?.forEach { it.delete() }
            }
        } catch (e: IOException) {
            // Senza spazio si perde solo la copia per quando manca la rete.
        }
    }

    fun leggi(chiave: String): Voce? = try {
        val f = file(chiave)
        if (f.isFile) Json.decodeFromString(Voce.serializer(), f.readText()).takeIf { it.chiave == chiave } else null
    } catch (e: Exception) {
        null
    }

    @Synchronized
    fun svuota() {
        cartella.deleteRecursively()
    }

    private fun file(chiave: String) = File(cartella, impronta(chiave.toByteArray()).take(32) + ".json")

    private companion object {
        const val MASSIMO_FILE = 500
    }
}

fun impronta(dati: ByteArray): String = MessageDigest.getInstance("SHA-256").digest(dati).esadecimale()

fun impronta(file: File): String {
    val d = MessageDigest.getInstance("SHA-256")
    file.inputStream().use { i ->
        val pezzo = ByteArray(64 * 1024)
        while (true) {
            val n = i.read(pezzo)
            if (n < 0) break
            d.update(pezzo, 0, n)
        }
    }
    return d.digest().esadecimale()
}

private fun ByteArray.esadecimale() = joinToString("") { "%02x".format(it) }
