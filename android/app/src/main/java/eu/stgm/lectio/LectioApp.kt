package eu.stgm.lectio

import android.app.Application
import android.net.ConnectivityManager
import android.net.Network
import android.net.NetworkCapabilities
import android.net.Uri
import android.os.Build
import android.os.SystemClock
import android.provider.OpenableColumns
import eu.stgm.lectio.aggiornamento.Aggiornatore
import eu.stgm.lectio.lavori.AggiornamentoWorker
import eu.stgm.lectio.lavori.ControlloWorker
import eu.stgm.lectio.lavori.PreparazioneWorker
import eu.stgm.lectio.lettore.Lettore
import eu.stgm.lectio.lettore.ServizioLettore
import eu.stgm.lectio.motore.ArchivioConfigurazione
import eu.stgm.lectio.motore.CassaforteAndroid
import eu.stgm.lectio.motore.Motore
import eu.stgm.lectio.motore.Ponte
import eu.stgm.lectio.notifiche.Notificatore
import eu.stgm.lectio.pagina.Pagina
import eu.stgm.lectio.pagina.SistemaAndroid
import eu.stgm.lectio.rete.Cliente
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.launch
import kotlinx.coroutines.withTimeoutOrNull
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.buildJsonArray
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import java.io.File
import java.io.IOException
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.atomic.AtomicInteger

/** Gli oggetti condivisi di tutta l'app, creati una volta sola. */
class LectioApp : Application() {
    val ambito = CoroutineScope(SupervisorJob() + Dispatchers.Default)
    private val client by lazy { Cliente() }

    val motore: Motore by lazy {
        Motore(
            cartella = File(filesDir, "lectio"),
            archivio = ArchivioConfigurazione(File(filesDir, "lectio/config.json")),
            cassaforte = CassaforteAndroid,
            client = client,
            ambito = ambito,
            nomeSuggerito = ("Telefono " + Build.MANUFACTURER.replaceFirstChar { it.uppercase() } + " " + Build.MODEL).take(60),
            versione = BuildConfig.VERSION_NAME,
            forseACasa = ::forseACasa,
        )
    }
    val aggiornatore: Aggiornatore by lazy { Aggiornatore(this, motore, client) }
    val ponte: Ponte by lazy { Ponte(motore, SistemaAndroid(this)) }
    val lettore: Lettore by lazy { Lettore(this) }
    val pagina: Pagina by lazy { Pagina(this) }

    /** Lectio è sullo schermo. */
    @Volatile
    var visibile = false
        private set

    val suona: Boolean get() = ServizioLettore.attivo?.staSuonando == true

    private val sveglia = Channel<Unit>(Channel.CONFLATED)
    private var ciclo: Job? = null
    private var lasciatoIl = 0L

    override fun onCreate() {
        super.onCreate()
        Notificatore.creaCanali(this)
        motore.statoAggiornamento = { aggiornatore.stato() }
        motore.suNovita = { json -> pagina.esegui("window.lectioNovita&&window.lectioNovita($json)") }
        // Con Lectio davanti lo dice già la pagina.
        motore.suAvviso = { a -> if (!visibile) Notificatore.avviso(this, a) }
        motore.suPreparazione = { svegliaGiro() }
        motore.suTema = { ambito.launch(Dispatchers.Main) { pagina.attivita?.applicaTema() } }
        motore.suAbbinato = { svegliaGiro() }
        motore.suVisitaFinita = { ambito.launch(Dispatchers.Main) { pagina.attivita?.chiediNotifiche() } }
        ControlloWorker.pianifica(this)
        seguiLaRete()
        ambito.launch(Dispatchers.IO) { pulisci() }
    }

    fun svegliaGiro() {
        sveglia.trySend(Unit)
    }

    /**
     * Con Lectio davanti: le novità ogni 20 secondi mentre qualcosa è in preparazione (contratto §11), altrimenti ogni
     * mezz'ora. Lasciando l'app, se qualcosa è in preparazione continua PreparazioneWorker con la sua notifica.
     */
    fun davanti(si: Boolean) {
        visibile = si
        ciclo?.cancel()
        if (!si) {
            lasciatoIl = SystemClock.elapsedRealtime()
            if (motore.abbinato) {
                if (motore.inPreparazione) PreparazioneWorker.pianifica(this)
                AggiornamentoWorker.pianifica(this)
            }
            return
        }
        PreparazioneWorker.ferma(this)
        if (lasciatoIl > 0 && SystemClock.elapsedRealtime() - lasciatoIl > 60_000) pagina.esegui("window.lectioTornato&&window.lectioTornato()")
        ciclo = ambito.launch(Dispatchers.IO) {
            while (true) {
                motore.giro()
                withTimeoutOrNull(if (motore.inPreparazione) OGNI_MS else 30 * 60_000L) { sveglia.receive() }
            }
        }
    }

    // --- Rete -----------------------------------------------------------------------------------------

    private val rete by lazy { getSystemService(ConnectivityManager::class.java) }

    private fun forseACasa(): Boolean {
        val c = rete.activeNetwork?.let(rete::getNetworkCapabilities) ?: return true
        return listOf(NetworkCapabilities.TRANSPORT_WIFI, NetworkCapabilities.TRANSPORT_ETHERNET, NetworkCapabilities.TRANSPORT_VPN).any(c::hasTransport)
    }

    private fun seguiLaRete() {
        rete.registerDefaultNetworkCallback(object : ConnectivityManager.NetworkCallback() {
            override fun onAvailable(network: Network) {
                motore.reteCambiata()
                if (visibile) pagina.esegui("window.lectioRete&&window.lectioRete()")
            }
        })
    }

    // --- "Condividi → Lectio" ----------------------------------------------------------------------------

    class Condiviso(val file: File, val nome: String, val tipo: String)

    /** I file arrivati da un'altra app, finché la pagina non li ha letti (numero → file). */
    val condivisi = ConcurrentHashMap<Int, Condiviso>()
    private val numero = AtomicInteger()

    fun riceviCondivisi(uri: List<Uri>, testo: String?) {
        if (uri.isEmpty() && testo.isNullOrBlank()) return
        ambito.launch(Dispatchers.IO) {
            val voci = buildJsonArray {
                for (u in uri.take(40)) {
                    val (n, c) = copia(u) ?: continue
                    add(buildJsonObject {
                        put("id", n)
                        put("nome", c.nome)
                        put("tipo", c.tipo)
                    })
                }
            }
            pagina.esegui("window.lectioCondivisi&&window.lectioCondivisi($voci,${if (testo == null) "null" else JsonPrimitive(testo).toString()})")
        }
    }

    /** Si copia subito: il permesso di leggere il file di un'altra app dura poco. Solo indirizzi content://, mai percorsi. */
    private fun copia(u: Uri): Pair<Int, Condiviso>? {
        if (u.scheme != "content" || u.authority == "$packageName.file") return null
        return try {
            val n = numero.incrementAndGet()
            val nome = contentResolver.query(u, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use { if (it.moveToFirst()) it.getString(0) else null }
            val tipo = contentResolver.getType(u) ?: "application/octet-stream"
            val file = File(File(cacheDir, "condivisi").apply { mkdirs() }, "$n")
            contentResolver.openInputStream(u)?.use { i -> file.outputStream().use { i.copyTo(it) } } ?: return null
            val c = Condiviso(file, nome?.takeIf { it.isNotBlank() } ?: "File $n", tipo)
            condivisi[n] = c
            n to c
        } catch (e: IOException) {
            null
        } catch (e: SecurityException) {
            null
        }
    }

    /** I file delle condivisioni di prima e quello che resta della vecchia app (fino alla 1.3.3). */
    private fun pulisci() {
        val avvio = System.currentTimeMillis()
        File(cacheDir, "condivisi").listFiles()?.filter { it.lastModified() < avvio - 3_600_000 }?.forEach { it.delete() }
        for (n in listOf("ultimi-dati", "lezioni", "studio", "datastore")) File(filesDir, n).deleteRecursively()
    }

    companion object {
        const val OGNI_MS = 20_000L
    }
}
