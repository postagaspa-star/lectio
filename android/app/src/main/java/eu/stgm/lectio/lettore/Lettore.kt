package eu.stgm.lectio.lettore

import android.content.ComponentName
import android.content.Context
import android.os.Handler
import android.os.Looper
import androidx.core.content.ContextCompat
import androidx.media3.session.MediaController
import androidx.media3.session.SessionToken
import com.google.common.util.concurrent.ListenableFuture

/**
 * I comandi della pagina al servizio che suona. Il MediaController accende il servizio e lo tiene legato finché c'è una
 * lezione aperta; i comandi arrivati mentre si accende aspettano in fila.
 */
class Lettore(private val context: Context) {
    private val principale = Handler(Looper.getMainLooper())
    private var legame: ListenableFuture<MediaController>? = null
    private val inFila = mutableListOf<(ServizioLettore) -> Unit>()

    fun fai(comando: (ServizioLettore) -> Unit) {
        principale.post {
            val s = ServizioLettore.attivo
            if (s != null && legame != null && inFila.isEmpty()) comando(s) else {
                inFila += comando
                accendi()
            }
        }
    }

    fun chiudi(giro: Int) {
        principale.post {
            inFila.clear()
            ServizioLettore.attivo?.chiudi(giro)
            legame?.let(MediaController::releaseFuture)
            legame = null
        }
    }

    private fun accendi() {
        if (legame?.isDone == false) return
        legame?.let(MediaController::releaseFuture)
        val nuovo = MediaController.Builder(context, SessionToken(context, ComponentName(context, ServizioLettore::class.java))).buildAsync()
        legame = nuovo
        nuovo.addListener({
            val s = ServizioLettore.attivo ?: return@addListener
            val fila = inFila.toList()
            inFila.clear()
            fila.forEach { it(s) }
        }, ContextCompat.getMainExecutor(context))
    }
}
