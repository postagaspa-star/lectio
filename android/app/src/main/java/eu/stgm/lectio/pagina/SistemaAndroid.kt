package eu.stgm.lectio.pagina

import android.content.ActivityNotFoundException
import android.content.ClipData
import android.content.ClipboardManager
import android.content.ContentValues
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.CancellationSignal
import android.os.Environment
import android.os.ParcelFileDescriptor
import android.print.PageRange
import android.print.PrintAttributes
import android.print.PrintDocumentAdapter
import android.print.PrintManager
import android.provider.MediaStore
import androidx.core.content.FileProvider
import eu.stgm.lectio.LectioApp
import eu.stgm.lectio.motore.Motore
import eu.stgm.lectio.motore.Sistema
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.withContext
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import java.io.File
import java.io.IOException
import java.util.UUID
import java.util.concurrent.ConcurrentHashMap
import kotlin.coroutines.resume

/** Quello che la pagina chiede al telefono. */
class SistemaAndroid(private val app: LectioApp) : Sistema {

    /** I PDF salvati in questa sessione: "Apri" può aprire solo questi. */
    private val pdf = ConcurrentHashMap<String, Uri>()

    override fun copia(testo: String): Boolean = runBlocking(Dispatchers.Main) {
        try {
            app.getSystemService(ClipboardManager::class.java).setPrimaryClip(ClipData.newPlainText("Lectio", testo))
            true
        } catch (e: RuntimeException) {
            false
        }
    }

    /** L'app Gemini se c'è, altrimenti il sito. */
    override fun apriGemini(): Boolean {
        val gemini = app.packageManager.getLaunchIntentForPackage("com.google.android.apps.bard")
        return (gemini != null && apri(gemini)) || apri(Intent(Intent.ACTION_VIEW, Uri.parse("https://gemini.google.com/app")))
    }

    private fun apri(i: Intent): Boolean = try {
        app.startActivity(i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
        true
    } catch (e: ActivityNotFoundException) {
        false
    }

    override suspend fun salvaPdf(nome: String, dati: ByteArray): Pair<String, String>? = withContext(Dispatchers.IO) {
        try {
            val (uri, nomeVero) = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) neiDownload(nome, dati) else nellApp(nome, dati)
            val id = UUID.randomUUID().toString()
            pdf[id] = uri
            id to nomeVero
        } catch (e: IOException) {
            null
        }
    }

    private fun neiDownload(nome: String, dati: ByteArray): Pair<Uri, String> {
        val r = app.contentResolver
        val voce = ContentValues().apply {
            put(MediaStore.Downloads.DISPLAY_NAME, nome)
            put(MediaStore.Downloads.MIME_TYPE, "application/pdf")
            put(MediaStore.Downloads.IS_PENDING, 1)
        }
        val uri = r.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, voce) ?: throw IOException("Download non disponibili")
        try {
            r.openOutputStream(uri)?.use { it.write(dati) } ?: throw IOException("non si scrive")
        } catch (e: IOException) {
            r.delete(uri, null, null)
            throw e
        }
        r.update(uri, ContentValues().apply { put(MediaStore.Downloads.IS_PENDING, 0) }, null, null)
        // Se c'era già un file con lo stesso nome Android aggiunge (1).
        val vero = r.query(uri, arrayOf(MediaStore.Downloads.DISPLAY_NAME), null, null, null)?.use { if (it.moveToFirst()) it.getString(0) else null }
        return uri to (vero ?: nome)
    }

    /** Android 8 e 9: la cartella Download comune vorrebbe un permesso in più, si usa quella dell'app. */
    private fun nellApp(nome: String, dati: ByteArray): Pair<Uri, String> {
        val f = File(app.getExternalFilesDir(Environment.DIRECTORY_DOWNLOADS), nome)
        f.writeBytes(dati)
        return FileProvider.getUriForFile(app, "${app.packageName}.file", f) to nome
    }

    override fun apriPdf(id: String): Boolean {
        val uri = pdf[id] ?: return false
        return apri(Intent(Intent.ACTION_VIEW).setDataAndType(uri, "application/pdf").addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION))
    }

    /**
     * La finestra di stampa di Android, che salva anche in PDF. Il foglio resta nella pagina finché la finestra non si
     * chiude: la stampa lo ridisegna se si cambia formato.
     */
    override suspend fun stampa(nome: String): Boolean = withContext(Dispatchers.Main) {
        val a = app.pagina.attivita ?: return@withContext false
        val web = app.pagina.perLaStampa ?: return@withContext false
        suspendCancellableCoroutine { c ->
            val vero = web.createPrintDocumentAdapter(nome.removeSuffix(".pdf"))
            val seguito = object : PrintDocumentAdapter() {
                override fun onStart() = vero.onStart()
                override fun onLayout(o: PrintAttributes?, n: PrintAttributes?, s: CancellationSignal?, r: LayoutResultCallback?, e: Bundle?) = vero.onLayout(o, n, s, r, e)
                override fun onWrite(p: Array<out PageRange>?, d: ParcelFileDescriptor?, s: CancellationSignal?, r: WriteResultCallback?) = vero.onWrite(p, d, s, r)
                override fun onFinish() {
                    vero.onFinish()
                    if (c.isActive) c.resume(true)
                }
            }
            try {
                a.getSystemService(PrintManager::class.java).print(
                    nome, seguito,
                    PrintAttributes.Builder().setMediaSize(PrintAttributes.MediaSize.ISO_A4.asLandscape()).setMinMargins(PrintAttributes.Margins.NO_MARGINS).build(),
                )
            } catch (e: RuntimeException) {
                if (c.isActive) c.resume(false)
            }
        }
    }

    override suspend fun controllaAggiornamento(): JsonObject {
        app.aggiornatore.controlla()?.let { return Motore.errore(it, "rete") }
        app.aggiornatore.avvia()
        return buildJsonObject {
            put("ok", true)
            put("aggiornamento", app.aggiornatore.stato())
        }
    }

    override fun scaricaAggiornamento(): JsonObject {
        if (!app.aggiornatore.disponibile) return Motore.errore("Non c'è una versione nuova da scaricare.", "non_disponibile")
        app.aggiornatore.avvia()
        return buildJsonObject { put("ok", true) }
    }

    override suspend fun installaAggiornamento(): JsonObject =
        if (app.aggiornatore.installa()) buildJsonObject { put("ok", true) }
        else Motore.errore("Non c'è una versione nuova pronta da installare.", "non_disponibile")

    override fun sveglia() = app.svegliaGiro()
}
