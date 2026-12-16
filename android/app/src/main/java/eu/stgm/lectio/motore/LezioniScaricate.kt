package eu.stgm.lectio.motore

import eu.stgm.lectio.rete.Cliente
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Deferred
import kotlinx.coroutines.async
import java.io.File

/**
 * Gli MP3 delle lezioni nella memoria privata dell'app (come CacheAudio sul computer): si scaricano col token, se ne
 * controllano dimensione e impronta, e il nome porta l'impronta (se il server rifà l'audio, il file vecchio si toglie).
 */
class LezioniScaricate(private val cartella: File, private val client: Cliente, private val ambito: CoroutineScope) {
    data class Voce(val id: Long, val file: File)
    data class Esito(val file: File?, val stato: Int, val errore: String?)

    private val inCorso = mutableMapOf<Long, Deferred<Esito>>()
    private val avanzamento = mutableMapOf<Long, Double>()

    init {
        cartella.listFiles()?.filter { it.name.endsWith(".part") || it.name.endsWith(".scaricamento") }?.forEach { it.delete() }
    }

    fun elenco(): List<Voce> = cartella.listFiles().orEmpty()
        .mapNotNull { f -> NOME.matchEntire(f.name)?.let { Voce(it.groupValues[1].toLong(), f) } }
        .filter { it.file.length() > 0 }.sortedBy { it.id }

    fun di(id: Long): Voce? = elenco().filter { it.id == id }.maxByOrNull { it.file.lastModified() }
    fun totale(): Long = elenco().sumOf { it.file.length() }
    fun togli(id: Long): Boolean = elenco().filter { it.id == id }.all { it.file.delete() }
    fun svuota() { cartella.listFiles()?.forEach { it.delete() } }
    fun togliAssenti(sulServer: Set<Long>) = elenco().filter { it.id !in sulServer }.forEach { it.file.delete() }

    /** Il file di un indirizzo dato alla pagina, o null se non è uno dei nostri. */
    fun daNome(nome: String): File? = if (NOME.matches(nome)) File(cartella, nome).takeIf { it.isFile } else null

    /** Quanto è arrivato dello scaricamento in corso (0-1), o null se non se ne sta scaricando una. */
    fun avanzamento(id: Long): Double? = synchronized(inCorso) { if (id in inCorso) avanzamento[id] ?: 0.0 else null }

    /** Due richieste per la stessa lezione aspettano lo stesso scaricamento. */
    suspend fun scarica(server: String, token: String, id: Long, byteAttesi: Long?, sha256: String?): Esito {
        val sha = sha256?.lowercase()?.takeIf { SHA.matches(it) }
        val file = File(cartella, "lezione-$id-${sha?.take(16) ?: "senza-impronta"}.mp3")
        if (file.length() > 0 && (byteAttesi == null || byteAttesi == file.length())) {
            file.setLastModified(System.currentTimeMillis())
            return Esito(file, 200, null)
        }
        val compito = synchronized(inCorso) {
            inCorso.getOrPut(id) { ambito.async { esegui(server, token, id, byteAttesi, sha, file) } }
        }
        return compito.await()
    }

    private suspend fun esegui(server: String, token: String, id: Long, byteAttesi: Long?, sha: String?, file: File): Esito {
        val provvisorio = File(file.path + ".scaricamento")
        try {
            val stato = client.scarica("${server.trimEnd('/')}/api/lezioni/$id/audio", token, provvisorio) { arrivati, totale ->
                val t = totale ?: byteAttesi
                synchronized(inCorso) { avanzamento[id] = if (t != null && t > 0) (arrivati.toDouble() / t).coerceAtMost(1.0) else 0.0 }
            }
            if (stato !in 200..299) {
                return Esito(null, if (stato == 0) 503 else stato, when (stato) {
                    0 -> "Non riesco a scaricare la lezione: controlla la connessione a internet e riprova."
                    404 -> "L'audio di questa lezione non c'è sul server: forse la lezione non è ancora pronta o è stata tolta."
                    else -> Frasi.perRisposta(stato, null)
                })
            }
            val rovinato = provvisorio.length() == 0L || (byteAttesi != null && byteAttesi != provvisorio.length()) || (sha != null && impronta(provvisorio) != sha)
            if (rovinato) return Esito(null, 502, "Il file della lezione è arrivato rovinato, così non lo tengo. Riprova.")
            elenco().filter { it.id == id }.forEach { it.file.delete() }
            if (!provvisorio.renameTo(file)) return Esito(null, 500, "Non riesco a salvare la lezione sul telefono. Controlla che ci sia spazio.")
            pota(id)
            return Esito(file, 200, null)
        } finally {
            provvisorio.delete()
            synchronized(inCorso) {
                inCorso.remove(id)
                avanzamento.remove(id)
            }
        }
    }

    /** Oltre 1 GB si tolgono le lezioni usate meno di recente, mai quella appena chiesta. */
    private fun pota(daTenere: Long) {
        var totale = totale()
        for (v in elenco().sortedBy { it.file.lastModified() }) {
            if (totale <= TETTO_BYTE) break
            if (v.id == daTenere) continue
            val byte = v.file.length()
            if (v.file.delete()) totale -= byte
        }
    }

    private companion object {
        val NOME = Regex("""lezione-(\d{1,12})-([0-9a-f]{16}|senza-impronta)\.mp3""")
        val SHA = Regex("[0-9a-f]{64}")
        const val TETTO_BYTE = 1024L * 1024 * 1024
    }
}
