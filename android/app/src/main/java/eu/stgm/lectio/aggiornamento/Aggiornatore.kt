package eu.stgm.lectio.aggiornamento

import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.pm.PackageInstaller
import android.os.Build
import androidx.core.content.IntentCompat
import eu.stgm.lectio.BuildConfig
import eu.stgm.lectio.LectioApp
import eu.stgm.lectio.motore.Motore
import eu.stgm.lectio.motore.impronta
import eu.stgm.lectio.motore.numero
import eu.stgm.lectio.motore.oggetto
import eu.stgm.lectio.motore.testo
import eu.stgm.lectio.notifiche.Notificatore
import eu.stgm.lectio.rete.Cliente
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import java.io.File
import java.io.IOException
import java.util.concurrent.atomic.AtomicBoolean

/**
 * Lectio si aggiorna da sé: se `android.codice` di `GET /api/versione` è più alto del nostro scarica
 * `/scarica/lectio.apk`, ne controlla dimensione e impronta e lo passa a PackageInstaller. Android lo accetta solo se è
 * firmato con la stessa chiave dell'app installata.
 */
class Aggiornatore(private val app: LectioApp, private val motore: Motore, private val client: Cliente) {
    private data class Versione(val codice: Int, val nome: String, val sha256: String, val byte: Long?)

    @Volatile
    private var nuova: Versione? = null

    @Volatile
    private var errore: String? = null
    private val inCorso = AtomicBoolean(false)
    private val cartella = File(app.cacheDir, "aggiornamenti")

    private fun file(v: Versione) = File(cartella, "lectio-${v.codice}.apk")

    /** Il file c'è solo dopo il controllo dell'impronta: si rinomina alla fine. */
    private val pronta: Versione? get() = nuova?.takeIf { v -> file(v).isFile && (v.byte == null || file(v).length() == v.byte) }

    val disponibile: Boolean get() = nuova != null

    fun stato(): JsonObject = buildJsonObject {
        put("attivo", true)
        put("disponibile", nuova?.nome)
        put("in_corso", inCorso.get())
        put("pronta", pronta?.nome)
        put("errore", if (pronta == null) errore else null)
    }

    /** null = controllato; altrimenti la frase da mostrare. */
    suspend fun controlla(): String? {
        // La versione non è un segreto e l'APK lo protegge la firma: il token non serve.
        val base = motore.collegamento()?.first ?: return NON_RISPONDE
        val r = client.inviaJson("GET", base, "api/versione", null, null)
        val android = (if (r.ok) r.corpo.oggetto() else null)?.get("android") as? JsonObject ?: return NON_RISPONDE
        val codice = android.numero("codice")?.toInt() ?: 0
        val sha = android.testo("sha256")?.lowercase()?.takeIf { it.length == 64 }
        nuova = if (codice > BuildConfig.VERSION_CODE && sha != null) Versione(codice, android.testo("nome") ?: codice.toString(), sha, android.numero("byte")) else null
        return null
    }

    suspend fun prepara(): Boolean {
        val v = nuova ?: return false
        if (pronta != null) return true
        return inCorso.compareAndSet(false, true) && scarica(v)
    }

    /** Come [prepara], senza aspettare: lo stato dice "in corso" già alla risposta che riceve la pagina. */
    fun avvia() {
        val v = nuova ?: return
        if (pronta == null && inCorso.compareAndSet(false, true)) app.ambito.launch { scarica(v) }
    }

    private suspend fun scarica(v: Versione): Boolean {
        errore = null
        try {
            return withContext(Dispatchers.IO) {
                val base = motore.collegamento()?.first
                cartella.mkdirs()
                cartella.listFiles()?.forEach { it.delete() }
                val provvisorio = File(cartella, "scaricamento")
                val scaricato = base != null && client.scarica("$base/scarica/lectio.apk", null, provvisorio) in 200..299
                val giusto = scaricato && (v.byte == null || v.byte == provvisorio.length()) && impronta(provvisorio) == v.sha256
                if (giusto && provvisorio.renameTo(file(v))) return@withContext true
                provvisorio.delete()
                errore = "Lo scaricamento non è riuscito. Riprova più tardi."
                false
            }
        } finally {
            inCorso.set(false)
        }
    }

    /** Passa l'APK pronto ad Android, che chiude Lectio e lo aggiorna (la prima volta chiede conferma). */
    suspend fun installa(): Boolean {
        val v = pronta ?: return false
        return withContext(Dispatchers.IO) {
            val installer = app.packageManager.packageInstaller
            installer.mySessions.forEach { runCatching { installer.abandonSession(it.sessionId) } }
            val parametri = PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL).apply {
                setAppPackageName(app.packageName)
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) setRequireUserAction(PackageInstaller.SessionParams.USER_ACTION_NOT_REQUIRED)
            }
            var id = -1
            try {
                id = installer.createSession(parametri)
                installer.openSession(id).use { s ->
                    s.openWrite("lectio.apk", 0, file(v).length()).use { u ->
                        file(v).inputStream().use { it.copyTo(u) }
                        s.fsync(u)
                    }
                    s.commit(esito(id, v).intentSender)
                }
                true
            } catch (e: IOException) {
                if (id >= 0) runCatching { installer.abandonSession(id) }
                false
            } catch (e: SecurityException) {
                if (id >= 0) runCatching { installer.abandonSession(id) }
                false
            }
        }
    }

    /** Due volte al giorno e quando si lascia l'app: mai mentre Lectio si usa o una lezione suona. */
    suspend fun inSottofondo() {
        if (!motore.abbinato || controlla() != null) return
        val v = nuova ?: return
        if (!prepara() || app.visibile || app.suona) return
        val c = motore.configurazione
        if (c.aggiornamentoRimandato == v.codice && System.currentTimeMillis() - c.aggiornamentoRimandatoIl < 24 * 3_600_000) return
        rimanda(v.codice)
        installa()
    }

    fun rimanda(codice: Int) = motore.cambiaConfigurazione { it.copy(aggiornamentoRimandato = codice, aggiornamentoRimandatoIl = System.currentTimeMillis()) }

    private fun esito(id: Int, v: Versione): PendingIntent {
        val intent = Intent(app, AggiornamentoReceiver::class.java).setPackage(app.packageName).putExtra(AggiornamentoReceiver.NOME, v.nome)
        val mutabile = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) PendingIntent.FLAG_MUTABLE else 0
        return PendingIntent.getBroadcast(app, id, intent, mutabile or PendingIntent.FLAG_UPDATE_CURRENT)
    }

    private companion object {
        const val NON_RISPONDE = "Non riesco a controllare: il server di casa non risponde. Riprova tra poco."
    }
}

/** L'esito di PackageInstaller: se Android vuole la conferma, finestra subito (Lectio davanti) o notifica. */
class AggiornamentoReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        if (intent.getIntExtra(PackageInstaller.EXTRA_STATUS, PackageInstaller.STATUS_FAILURE) != PackageInstaller.STATUS_PENDING_USER_ACTION) return
        val conferma = IntentCompat.getParcelableExtra(intent, Intent.EXTRA_INTENT, Intent::class.java) ?: return
        if ((context.applicationContext as LectioApp).visibile) {
            context.startActivity(conferma.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
        } else {
            Notificatore.aggiornamento(context, intent.getStringExtra(NOME), conferma)
        }
    }

    companion object {
        const val NOME = "nome"
    }
}
