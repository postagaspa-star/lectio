package eu.stgm.lectio

import android.Manifest
import android.app.Activity
import android.content.ActivityNotFoundException
import android.content.Intent
import android.content.res.Configuration
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.provider.MediaStore
import android.webkit.MimeTypeMap
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.widget.FrameLayout
import androidx.activity.ComponentActivity
import androidx.activity.OnBackPressedCallback
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.core.content.FileProvider
import androidx.core.content.IntentCompat
import androidx.core.view.ViewCompat
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import eu.stgm.lectio.notifiche.Notificatore
import java.io.File

/** L'unica schermata: ci sta dentro la pagina di Lectio. Qui ci sono solo le cose che vuole Android. */
class MainActivity : ComponentActivity() {
    private val app get() = application as LectioApp
    private lateinit var radice: FrameLayout

    private var attesaFile: ValueCallback<Array<Uri>>? = null
    private var fotoInCorso: File? = null

    private val scelta = registerForActivityResult(ActivityResultContracts.StartActivityForResult()) { r ->
        val uri = if (r.resultCode == Activity.RESULT_OK) tuttiGli(r.data) else emptyList()
        consegna(uri)
    }

    private val fotocamera = registerForActivityResult(ActivityResultContracts.StartActivityForResult()) { r ->
        val foto = fotoInCorso
        fotoInCorso = null
        consegna(if (r.resultCode == Activity.RESULT_OK && foto != null && foto.length() > 0) listOf(indirizzo(foto)) else emptyList())
    }

    private val permessoNotifiche = registerForActivityResult(ActivityResultContracts.RequestPermission()) {}

    override fun onCreate(savedInstanceState: Bundle?) {
        enableEdgeToEdge()
        super.onCreate(savedInstanceState)
        radice = FrameLayout(this)
        setContentView(radice)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) window.isNavigationBarContrastEnforced = false
        ViewCompat.setOnApplyWindowInsetsListener(radice) { v, ins ->
            val barre = ins.getInsets(WindowInsetsCompat.Type.systemBars() or WindowInsetsCompat.Type.displayCutout())
            val tastiera = ins.getInsets(WindowInsetsCompat.Type.ime()).bottom
            // Con la tastiera aperta la pagina si accorcia: il campo che si scrive resta visibile.
            v.setPadding(0, 0, 0, tastiera)
            app.pagina.margini(barre.top, barre.bottom, barre.left, barre.right, tastiera > 0)
            WindowInsetsCompat.CONSUMED
        }
        onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) {
            override fun handleOnBackPressed() = app.pagina.indietro { moveTaskToBack(true) }
        })
        val daIntent = if (savedInstanceState == null) frammentoDi(intent) else savedInstanceState.getString(FRAMMENTO)
        val nuova = app.pagina.frammento == null
        app.pagina.attacca(this, radice, daIntent)
        applicaTema()
        if (savedInstanceState == null) {
            if (!nuova) apri(daIntent)
            condividi(intent)
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        apri(frammentoDi(intent))
        condividi(intent)
    }

    override fun onSaveInstanceState(outState: Bundle) {
        super.onSaveInstanceState(outState)
        outState.putString(FRAMMENTO, app.pagina.frammento)
    }

    override fun onStart() {
        super.onStart()
        app.davanti(true)
        chiediNotifiche()
    }

    override fun onStop() {
        app.davanti(false)
        super.onStop()
    }

    override fun onDestroy() {
        consegna(emptyList())
        app.pagina.stacca(this)
        super.onDestroy()
    }

    /** Lo sfondo dietro la pagina e le icone delle barre di sistema, come il tema scelto in Lectio. */
    fun applicaTema() {
        val scuro = when (app.motore.configurazione.tema) {
            "scuro" -> true
            "chiaro" -> false
            else -> resources.configuration.uiMode and Configuration.UI_MODE_NIGHT_MASK == Configuration.UI_MODE_NIGHT_YES
        }
        radice.setBackgroundColor(if (scuro) 0xFF111114.toInt() else 0xFFF5F4F0.toInt())
        WindowCompat.getInsetsController(window, radice).apply {
            isAppearanceLightStatusBars = !scuro
            isAppearanceLightNavigationBars = !scuro
        }
    }

    // --- Notifiche --------------------------------------------------------------------------------------

    /** Una volta sola, dopo la visita guidata: senza, "La lezione è pronta" non arriverebbe. */
    fun chiediNotifiche() {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU || Notificatore.puoNotificare(this)) return
        val c = app.motore.configurazione
        if (!app.motore.abbinato || !c.tutorialVisto || c.notificheChieste) return
        app.motore.cambiaConfigurazione { it.copy(notificheChieste = true) }
        permessoNotifiche.launch(Manifest.permission.POST_NOTIFICATIONS)
    }

    private fun frammentoDi(i: Intent?): String? = when {
        i == null -> null
        i.getBooleanExtra(LETTORE, false) -> LETTORE
        else -> i.getStringExtra(FRAMMENTO)
    }

    /** Il tocco su una notifica: la pagina della lezione, dello schema… o il lettore com'è. */
    private fun apri(frammento: String?) {
        if (frammento == null) return
        if (frammento == LETTORE) {
            app.pagina.esegui("(function(){var A=window.LectioApp;if(A&&A.lettore&&A.lettore.id&&A.S.rotta.vista!=='lettore')A.vai('#lettore/'+A.lettore.id);})()")
        } else if (Regex("[a-z0-9/]{1,60}").matches(frammento)) {
            app.pagina.esegui("window.lectioApri&&window.lectioApri('$frammento')")
        }
    }

    // --- File scelti, foto scattate, "Condividi → Lectio" -------------------------------------------------

    fun scegliFile(callback: ValueCallback<Array<Uri>>, params: WebChromeClient.FileChooserParams) {
        consegna(emptyList())
        attesaFile = callback
        try {
            if (params.isCaptureEnabled) {
                val cartella = File(cacheDir, "foto").apply { mkdirs() }
                // Le foto già mandate non servono più.
                cartella.listFiles()?.filter { System.currentTimeMillis() - it.lastModified() > 24 * 3_600_000 }?.forEach { it.delete() }
                val file = File(cartella, "Foto ${java.text.SimpleDateFormat("yyyy-MM-dd HH.mm.ss", java.util.Locale.ITALY).format(java.util.Date())}.jpg")
                fotoInCorso = file
                fotocamera.launch(
                    Intent(MediaStore.ACTION_IMAGE_CAPTURE).putExtra(MediaStore.EXTRA_OUTPUT, indirizzo(file))
                        .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_GRANT_WRITE_URI_PERMISSION),
                )
                return
            }
            val tipi = params.acceptTypes.orEmpty().flatMap { it.split(',') }.map { it.trim().lowercase() }.filter { it.isNotEmpty() }.map(::tipoMime)
            scelta.launch(
                Intent(Intent.ACTION_GET_CONTENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*")
                    .putExtra(Intent.EXTRA_ALLOW_MULTIPLE, params.mode == WebChromeClient.FileChooserParams.MODE_OPEN_MULTIPLE)
                    // Se di un'estensione Android non sa il tipo, si mostra tutto: ci pensa la pagina a rifiutare.
                    .apply { if (tipi.isNotEmpty() && null !in tipi) putExtra(Intent.EXTRA_MIME_TYPES, tipi.filterNotNull().distinct().toTypedArray()) },
            )
        } catch (e: ActivityNotFoundException) {
            consegna(emptyList())
        }
    }

    private fun tipoMime(accetta: String): String? = when {
        '/' in accetta -> accetta
        accetta == ".md" -> "text/*"
        accetta == ".heic" || accetta == ".heif" -> "image/*"
        else -> MimeTypeMap.getSingleton().getMimeTypeFromExtension(accetta.removePrefix("."))
    }

    private fun indirizzo(f: File): Uri = FileProvider.getUriForFile(this, "$packageName.file", f)

    private fun consegna(uri: List<Uri>) {
        attesaFile?.onReceiveValue(if (uri.isEmpty()) null else uri.toTypedArray())
        attesaFile = null
    }

    private fun tuttiGli(i: Intent?): List<Uri> {
        val molti = i?.clipData?.let { c -> (0 until c.itemCount).mapNotNull { c.getItemAt(it).uri } }.orEmpty()
        return molti.ifEmpty { listOfNotNull(i?.data) }
    }

    private fun condividi(i: Intent?) {
        if (i == null || (i.action != Intent.ACTION_SEND && i.action != Intent.ACTION_SEND_MULTIPLE)) return
        val uri = if (i.action == Intent.ACTION_SEND) {
            listOfNotNull(IntentCompat.getParcelableExtra(i, Intent.EXTRA_STREAM, Uri::class.java))
        } else {
            IntentCompat.getParcelableArrayListExtra(i, Intent.EXTRA_STREAM, Uri::class.java).orEmpty()
        }
        app.riceviCondivisi(uri, if (uri.isEmpty()) i.getStringExtra(Intent.EXTRA_TEXT) else null)
        // Riaprendo Lectio dai recenti non si condivide una seconda volta.
        i.action = Intent.ACTION_MAIN
    }

    companion object {
        /** Quale pagina aprire (extra delle notifiche). */
        const val FRAMMENTO = "frammento"
        const val LETTORE = "lettore"
    }
}
