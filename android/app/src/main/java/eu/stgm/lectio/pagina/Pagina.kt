package eu.stgm.lectio.pagina

import android.annotation.SuppressLint
import android.content.MutableContextWrapper
import android.graphics.Color
import android.net.Uri
import android.os.Handler
import android.os.Looper
import android.util.Base64
import android.util.Log
import android.view.View
import android.view.ViewGroup
import android.webkit.ConsoleMessage
import android.webkit.JavascriptInterface
import android.webkit.RenderProcessGoneDetail
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import eu.stgm.lectio.BuildConfig
import eu.stgm.lectio.LectioApp
import eu.stgm.lectio.MainActivity
import eu.stgm.lectio.motore.Motore
import eu.stgm.lectio.motore.RispostaPonte
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineStart
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.launch
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.JsonPrimitive
import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.io.IOException
import java.io.InputStream
import java.time.Instant
import java.util.concurrent.ConcurrentHashMap

/**
 * La pagina di Lectio: la stessa interfaccia del computer (pc/ui, composta da android/ui/prepara.mjs dentro gli asset) in
 * una WebView. Vive con l'app e non con la schermata: se Android chiude la schermata mentre una lezione suona, la pagina
 * (che decide fermate e domande) resta.
 *
 * La WebView apre solo https://lectio.locale/, che non esiste in rete: ogni richiesta la risponde questo file.
 */
class Pagina(private val app: LectioApp) {
    private val contesto = MutableContextWrapper(app)
    private val principale = Handler(Looper.getMainLooper())
    private var web: WebView? = null
    private var caricata = false
    private val inAttesa = mutableListOf<String>()
    private val lavori = ConcurrentHashMap<Int, Job>()
    private val pezzi = ConcurrentHashMap<Int, ByteArrayOutputStream>()

    @Volatile
    private var margini = "[0,0,0,0,false]"

    var attivita: MainActivity? = null
        private set

    /** La pagina dove siamo (`materia/3`), per ritrovarla se Android ha chiuso l'app. */
    val frammento: String? get() = web?.url?.substringAfter('#', "")?.takeIf { it.isNotEmpty() }

    // --- Schermata ------------------------------------------------------------------------------------

    fun attacca(a: MainActivity, dove: ViewGroup, frammento: String?) {
        contesto.baseContext = a
        attivita = a
        val w = web ?: crea(frammento).also { web = it }
        (w.parent as? ViewGroup)?.removeView(w)
        dove.addView(w, ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
    }

    fun stacca(a: MainActivity) {
        if (attivita !== a) return
        (web?.parent as? ViewGroup)?.removeView(web)
        contesto.baseContext = app
        attivita = null
    }

    @SuppressLint("SetJavaScriptEnabled")
    private fun crea(frammento: String?): WebView {
        if (BuildConfig.DEBUG) WebView.setWebContentsDebuggingEnabled(true)
        caricata = false
        return WebView(contesto).apply {
            setBackgroundColor(Color.TRANSPARENT)
            overScrollMode = View.OVER_SCROLL_NEVER
            isVerticalScrollBarEnabled = false
            isHorizontalScrollBarEnabled = false
            settings.apply {
                javaScriptEnabled = true
                domStorageEnabled = true
                allowFileAccess = false
                setSupportZoom(false)
                setGeolocationEnabled(false)
                cacheMode = WebSettings.LOAD_NO_CACHE
                // Il carattere grande scelto nel telefono vale anche qui, fino a dove le schermate reggono.
                textZoom = (app.resources.configuration.fontScale * 100).toInt().coerceIn(85, 130)
            }
            // A schermo spento la pagina deve restare viva: è lei che ferma la lezione alle domande.
            setRendererPriorityPolicy(WebView.RENDERER_PRIORITY_IMPORTANT, false)
            addJavascriptInterface(Cancello(), "LectioAndroid")
            webViewClient = Risponde()
            webChromeClient = Finestre()
            loadUrl("$ORIGINE/" + if (frammento.isNullOrEmpty()) "" else "#$frammento")
        }
    }

    fun esegui(js: String) {
        principale.post {
            if (caricata) web?.evaluateJavascript(js, null) else inAttesa += js
        }
    }

    /** Il tasto Indietro: [nienteDaFare] se la pagina è già all'inizio. */
    fun indietro(nienteDaFare: () -> Unit) {
        val w = web
        if (w == null || !caricata) return nienteDaFare()
        w.evaluateJavascript("window.lectioIndietro?window.lectioIndietro():false") { if (it != "true") nienteDaFare() }
    }

    /** In pixel della pagina: barra di stato, gesti, lati; [tastiera] = la tastiera è aperta. */
    fun margini(sopra: Int, sotto: Int, sinistra: Int, destra: Int, tastiera: Boolean) {
        val d = app.resources.displayMetrics.density
        fun px(v: Int) = Math.round(v / d)
        val nuovi = "[${px(sopra)},${px(sotto)},${px(sinistra)},${px(destra)},$tastiera]"
        if (nuovi == margini) return
        margini = nuovi
        if (caricata) esegui("window.lectioMargini&&window.lectioMargini.apply(null,$nuovi)")
    }

    /** La WebView per la stampa di Android (il PDF della mappa). */
    val perLaStampa: WebView? get() = web

    // --- Quello che la pagina chiede al programma (ponte.js) --------------------------------------------

    @Suppress("unused")
    private inner class Cancello {
        @JavascriptInterface
        fun margini(): String = margini

        /** Un pezzo di un file in partenza, in base64; l'ultimo è seguito da [chiama]. */
        @JavascriptInterface
        fun pezzo(id: Int, base64: String) {
            val p = pezzi.getOrPut(id) { ByteArrayOutputStream() }
            // Oltre il massimo non si accumula: il programma risponde "troppo grande".
            if (p.size() <= Motore.MASSIMO_BYTE) p.write(Base64.decode(base64, Base64.DEFAULT))
        }

        @JavascriptInterface
        fun chiama(id: Int, metodo: String, percorso: String, corpo: String?) {
            val byte = pezzi.remove(id)?.toByteArray()
            val lavoro = app.ambito.launch(Dispatchers.IO, CoroutineStart.LAZY) {
                val r = try {
                    app.ponte.gestisci(metodo, percorso, corpo, byte)
                } catch (e: CancellationException) {
                    throw e
                } catch (e: Exception) {
                    Log.e(LOG, "richiesta non riuscita: $metodo ${percorso.substringBefore('?')}", e)
                    Motore.errore(500, "L'operazione non è riuscita. Riprova tra poco.", "errore")
                }
                rispondi(id, r)
                lavori.remove(id)
            }
            lavori[id] = lavoro
            lavoro.start()
        }

        @JavascriptInterface
        fun annulla(id: Int) {
            pezzi.remove(id)
            lavori.remove(id)?.cancel()
        }

        @JavascriptInterface
        fun audioApri(giro: Int, url: String, titolo: String, sotto: String) {
            val file = app.motore.audio.daNome(url.substringAfterLast('/'))
            app.lettore.fai { it.apri(giro, file, titolo, sotto) }
        }

        @JavascriptInterface
        fun audioVai(giro: Int, salto: Int, secondi: Double) = app.lettore.fai { it.vai(giro, salto, secondi) }

        @JavascriptInterface
        fun audioVelocita(giro: Int, v: Double) = app.lettore.fai { it.velocita(giro, v) }

        @JavascriptInterface
        fun audioSuona(giro: Int, comando: Int) = app.lettore.fai { it.suona(giro, comando) }

        @JavascriptInterface
        fun audioPausa(giro: Int, comando: Int) = app.lettore.fai { it.pausa(giro, comando) }

        @JavascriptInterface
        fun audioChiudi(giro: Int) = app.lettore.chiudi(giro)
    }

    private fun rispondi(id: Int, r: RispostaPonte) {
        val quando = r.daMemoriaDel?.let { "'" + Instant.ofEpochMilli(it) + "'" } ?: "null"
        esegui("window.lectioRisposta($id,${r.stato},$quando,${JsonPrimitive(r.json)})")
    }

    // --- I file della pagina ----------------------------------------------------------------------------

    private inner class Risponde : WebViewClient() {
        override fun shouldInterceptRequest(view: WebView, request: WebResourceRequest): WebResourceResponse {
            val u = request.url
            if (u.scheme != "https" || u.host != OSPITE) return niente()
            val percorso = u.path.orEmpty()
            CONDIVISO.matchEntire(percorso)?.let { m ->
                val c = app.condivisi[m.groupValues[1].toInt()] ?: return niente()
                return risposta(c.tipo, c.file.inputStream())
            }
            FOTO.matchEntire(percorso)?.let { m ->
                // Il server si chiede solo quando la WebView comincia a leggere: qui non si può aspettare la rete.
                return risposta("image/jpeg", FlussoPigro {
                    runBlocking { app.motore.immagineSchema(m.groupValues[1].toLong(), m.groupValues[2].toInt()) }
                })
            }
            val nome = percorso.trimStart('/').ifEmpty { "index.html" }
            return try {
                risposta(TIPI[nome.substringAfterLast('.')] ?: "application/octet-stream", app.assets.open("ui/$nome"))
            } catch (e: IOException) {
                niente()
            }
        }

        override fun onPageFinished(view: WebView, url: String) {
            caricata = true
            view.evaluateJavascript("window.lectioMargini&&window.lectioMargini.apply(null,$margini)", null)
            inAttesa.forEach { view.evaluateJavascript(it, null) }
            inAttesa.clear()
        }

        /** Nessun collegamento porta fuori da Lectio: Gemini lo apre il programma quando lo chiede la pagina. */
        override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean = request.url.host != OSPITE

        override fun onRenderProcessGone(view: WebView, detail: RenderProcessGoneDetail): Boolean {
            Log.w(LOG, "la pagina si è chiusa, la riapro")
            (view.parent as? ViewGroup)?.removeView(view)
            view.destroy()
            web = null
            caricata = false
            inAttesa.clear()
            lavori.values.forEach { it.cancel() }
            lavori.clear()
            attivita?.recreate()
            return true
        }
    }

    private fun risposta(tipo: String, dati: InputStream) = WebResourceResponse(
        tipo, if (tipo.startsWith("text/")) "utf-8" else null, 200, "OK",
        mapOf("Cache-Control" to "no-store", "X-Content-Type-Options" to "nosniff"), dati,
    )

    private fun niente() = WebResourceResponse("text/plain", "utf-8", 404, "Non trovato", emptyMap(), ByteArrayInputStream(ByteArray(0)))

    private inner class Finestre : WebChromeClient() {
        override fun onShowFileChooser(webView: WebView, callback: ValueCallback<Array<Uri>>, params: FileChooserParams): Boolean {
            val a = attivita ?: return false
            a.scegliFile(callback, params)
            return true
        }

        override fun onConsoleMessage(m: ConsoleMessage): Boolean {
            if (m.messageLevel() == ConsoleMessage.MessageLevel.ERROR) Log.e(LOG, "${m.message()} (${m.sourceId().substringAfterLast('/')}:${m.lineNumber()})")
            return true
        }
    }

    /** Un flusso che prende i suoi byte solo alla prima lettura (su un filo della WebView, non su quello delle richieste). */
    private class FlussoPigro(private val leggi: () -> ByteArray?) : InputStream() {
        private val dentro by lazy { ByteArrayInputStream(leggi() ?: throw IOException("foto non disponibile")) }
        override fun read(): Int = dentro.read()
        override fun read(b: ByteArray, off: Int, len: Int): Int = dentro.read(b, off, len)
        override fun available(): Int = 0
    }

    companion object {
        private const val LOG = "Lectio"
        private const val OSPITE = "lectio.locale"
        private const val ORIGINE = "https://$OSPITE"
        private val FOTO = Regex("""/server/api/schemi/(\d{1,12})/immagini/(\d{1,6})""")
        private val CONDIVISO = Regex("""/condivisi/(\d{1,6})""")
        private val TIPI = mapOf(
            "html" to "text/html", "js" to "text/javascript", "css" to "text/css", "json" to "application/json",
            "svg" to "image/svg+xml", "png" to "image/png", "ttf" to "font/ttf", "txt" to "text/plain",
        )
    }
}
