package eu.stgm.lectio.rete

import eu.stgm.lectio.BuildConfig
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.withContext
import okhttp3.Call
import okhttp3.Callback
import okhttp3.ConnectionPool
import okhttp3.HttpUrl.Companion.toHttpUrlOrNull
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody
import okhttp3.RequestBody.Companion.toRequestBody
import okhttp3.Response
import java.io.File
import java.io.IOException
import java.io.InterruptedIOException
import java.net.ConnectException
import java.net.NoRouteToHostException
import java.net.SocketTimeoutException
import java.net.UnknownHostException
import java.util.concurrent.TimeUnit
import kotlin.coroutines.resume

/**
 * Una risposta del server. [stato] 0 = il server non ha risposto. [scaduta] = la richiesta è partita ma il tempo è
 * finito prima della risposta: per una modifica l'esito è sconosciuto, non "senza rete". [maiPartita] = non c'è stato
 * nemmeno il collegamento: si può riprovare da un altro indirizzo senza rischiare di fare la cosa due volte.
 */
class Risposta(
    val stato: Int,
    val byte: ByteArray = VUOTO,
    val tipo: String? = null,
    val scaduta: Boolean = false,
    val maiPartita: Boolean = false,
) {
    val corpo: String by lazy { byte.toString(Charsets.UTF_8) }
    val ok: Boolean get() = stato in 200..299

    companion object {
        private val VUOTO = ByteArray(0)
        val SENZA_RETE = Risposta(0)
        val MAI_PARTITA = Risposta(0, maiPartita = true)
    }
}

/** Il client HTTP verso il server di Lectio (come ClientLectio sul computer). Mai eccezioni: un problema è una [Risposta]. */
class Cliente {
    private val letture = OkHttpClient.Builder()
        .connectTimeout(10, TimeUnit.SECONDS)
        .readTimeout(0, TimeUnit.SECONDS)
        .writeTimeout(0, TimeUnit.SECONDS)
        .addInterceptor { c -> c.proceed(c.request().newBuilder().header("User-Agent", "Lectio-Android/" + BuildConfig.VERSION_NAME).build()) }
        .build()

    /** Senza ritentativi e con connessioni sempre nuove: una lezione a pagamento non deve mai partire due volte. */
    private val modifiche = letture.newBuilder()
        .retryOnConnectionFailure(false)
        .connectionPool(ConnectionPool(0, 1, TimeUnit.SECONDS))
        .build()

    /** [percorso] è relativo alla base del server (es. `api/materie`). */
    suspend fun invia(metodo: String, server: String, percorso: String, token: String?, corpo: RequestBody? = null, tempoMs: Long = TEMPO_MS): Risposta {
        val url = (server.trimEnd('/') + "/" + percorso.trimStart('/')).toHttpUrlOrNull() ?: return Risposta.MAI_PARTITA
        // In chiaro solo dentro la rete di casa, anche se l'indirizzo salvato fosse sbagliato.
        if (!url.isHttps && !IndirizzoServer.httpConsentito(url.host)) return Risposta.MAI_PARTITA
        val richiesta = Request.Builder().url(url).method(metodo, corpo).header("Accept", "application/json")
            .apply { if (token != null) header("Authorization", "Bearer $token") }
            .build()
        val client = (if (metodo == "GET") letture else modifiche).newBuilder().callTimeout(tempoMs, TimeUnit.MILLISECONDS).build()
        return suspendCancellableCoroutine { c ->
            val chiamata = client.newCall(richiesta)
            c.invokeOnCancellation { chiamata.cancel() }
            chiamata.enqueue(object : Callback {
                override fun onFailure(call: Call, e: IOException) {
                    if (c.isActive) c.resume(daErrore(e))
                }

                override fun onResponse(call: Call, response: Response) {
                    val letta = try {
                        response.use { Risposta(it.code, it.body?.bytes() ?: ByteArray(0), it.body?.contentType()?.let { t -> t.type + "/" + t.subtype }) }
                    } catch (e: IOException) {
                        daErrore(e)
                    }
                    if (c.isActive) c.resume(letta)
                }
            })
        }
    }

    suspend fun inviaJson(metodo: String, server: String, percorso: String, token: String?, corpo: String?, tempoMs: Long = TEMPO_MS): Risposta =
        invia(metodo, server, percorso, token, corpo?.toRequestBody(JSON), tempoMs)

    /** Scarica un file (prima in un `.part`, poi rinominato). Torna lo stato HTTP, 0 = rete. */
    suspend fun scarica(url: String, token: String?, destinazione: File, progresso: (Long, Long?) -> Unit = { _, _ -> }): Int = withContext(Dispatchers.IO) {
        val indirizzo = url.toHttpUrlOrNull() ?: return@withContext 0
        if (!indirizzo.isHttps && !IndirizzoServer.httpConsentito(indirizzo.host)) return@withContext 0
        val richiesta = Request.Builder().url(indirizzo).apply { if (token != null) header("Authorization", "Bearer $token") }.build()
        val parziale = File(destinazione.path + ".part")
        val client = modifiche.newBuilder().readTimeout(60, TimeUnit.SECONDS).callTimeout(15, TimeUnit.MINUTES).build()
        try {
            client.newCall(richiesta).execute().use { r ->
                if (!r.isSuccessful) return@withContext r.code
                val corpo = r.body ?: return@withContext 0
                val attesi = corpo.contentLength().takeIf { it > 0 }
                destinazione.parentFile?.mkdirs()
                var arrivati = 0L
                parziale.outputStream().use { uscita ->
                    val ingresso = corpo.byteStream()
                    val pezzo = ByteArray(81920)
                    while (true) {
                        val n = ingresso.read(pezzo)
                        if (n < 0) break
                        uscita.write(pezzo, 0, n)
                        arrivati += n
                        progresso(arrivati, attesi)
                    }
                }
                destinazione.delete()
                if (parziale.renameTo(destinazione)) r.code else 0
            }
        } catch (e: IOException) {
            0
        } finally {
            parziale.delete()
        }
    }

    companion object {
        const val TEMPO_MS = 30_000L
        private val JSON = "application/json; charset=utf-8".toMediaType()

        internal fun daErrore(e: IOException): Risposta = when {
            e is ConnectException || e is NoRouteToHostException || e is UnknownHostException -> Risposta.MAI_PARTITA
            e is SocketTimeoutException -> Risposta.MAI_PARTITA // solo il collegamento ha un tempo suo
            e is InterruptedIOException -> Risposta(0, scaduta = true)
            else -> Risposta.SENZA_RETE
        }
    }
}
