package eu.stgm.lectio

import eu.stgm.lectio.motore.ArchivioConfigurazione
import eu.stgm.lectio.motore.Avviso
import eu.stgm.lectio.motore.Cassaforte
import eu.stgm.lectio.motore.Motore
import eu.stgm.lectio.motore.impronta
import eu.stgm.lectio.motore.numero
import eu.stgm.lectio.motore.oggetto
import eu.stgm.lectio.motore.testo
import eu.stgm.lectio.rete.Cliente
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.runBlocking
import okhttp3.mockwebserver.Dispatcher
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import okhttp3.mockwebserver.RecordedRequest
import okio.Buffer
import org.junit.After
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File
import java.util.Collections

/** Il cuore dell'app contro un server finto vero (HTTP): quello che la pagina chiede e quello che parte davvero. */
class MotoreTest {
    @get:Rule
    val cartella = TemporaryFolder()

    private val casa = MockWebServer()
    private val viste = Collections.synchronizedList(mutableListOf<RecordedRequest>())
    private val risposte = Collections.synchronizedMap(mutableMapOf<String, MockResponse>())
    private var serverId = ID
    private var tempo = 1_000_000L
    private val avvisi = mutableListOf<Avviso>()
    private val novita = mutableListOf<String>()

    private object SenzaChiave : Cassaforte {
        override fun cifra(testo: String) = "chiuso:" + testo.reversed()
        override fun decifra(cifrato: String) = cifrato.removePrefix("chiuso:").reversed()
    }

    @Before
    fun accendi() {
        casa.dispatcher = object : Dispatcher() {
            override fun dispatch(request: RecordedRequest): MockResponse {
                viste += request
                val chiave = request.method + " " + request.path
                return risposte[chiave]?.clone() ?: when (chiave) {
                    "GET /api/salute" -> json("""{"ok":true,"server_id":"$serverId"}""")
                    "POST /api/abbina" -> json("""{"token":"segreto","dispositivo_id":7,"server_id":"$ID"}""")
                    else -> json("""{"errore":"Non c'è.","codice":"non_trovato"}""", 404)
                }
            }
        }
        casa.start()
    }

    @After
    fun spegni() {
        try {
            casa.shutdown()
        } catch (e: java.io.IOException) {
            // Già spento da una prova.
        }
    }

    private fun json(corpo: String, stato: Int = 200) =
        MockResponse().setResponseCode(stato).setHeader("Content-Type", "application/json").setBody(corpo)

    private val indirizzo get() = "http://127.0.0.1:${casa.port}"
    private val fileConfig get() = File(cartella.root, "config.json")

    private fun motore() = Motore(
        cartella.root, ArchivioConfigurazione(fileConfig), SenzaChiave, Cliente(),
        CoroutineScope(SupervisorJob() + Dispatchers.IO), "Telefono", "2.0.0", adesso = { tempo },
    ).also {
        it.suAvviso = avvisi::add
        it.suNovita = novita::add
    }

    private fun abbinato() = motore().also { m ->
        runBlocking { assertEquals("true", m.abbina(indirizzo, "1234 5678", "").testo("ok")) }
        viste.clear()
    }

    private fun chieste() = viste.map { it.method + " " + it.path }

    @Test
    fun `abbinando si manda il codice e il token si tiene cifrato`() = runBlocking {
        val m = motore()
        assertEquals("true", m.abbina(indirizzo, "1234 5678", " ").testo("ok"))
        val corpo = viste.first { it.path == "/api/abbina" }.body.readUtf8().oggetto()!!
        assertEquals("12345678", corpo.testo("codice"))
        assertEquals("android", corpo.testo("tipo"))
        assertEquals("Telefono", corpo.testo("nome"))
        assertTrue(m.abbinato)
        assertFalse(fileConfig.readText().contains("segreto"))
        // Riaprendo l'app il collegamento c'è ancora.
        assertTrue(motore().abbinato)
    }

    @Test
    fun `un codice corto non parte e un codice sbagliato si dice`() = runBlocking {
        val m = motore()
        assertEquals("codice", m.abbina(indirizzo, "1234", null).testo("codice"))
        assertTrue(viste.isEmpty())
        risposte["POST /api/abbina"] = json("""{"errore":"no"}""", 401)
        assertTrue(m.abbina(indirizzo, "12345678", null).testo("errore")!!.contains("scaduto"))
        assertFalse(m.abbinato)
    }

    @Test
    fun `le richieste della pagina partono col token`() = runBlocking {
        val m = abbinato()
        risposte["GET /api/materie?tutte=1"] = json("[1]")
        val r = m.inoltra("GET", "api/materie", "tutte=1", null)
        assertEquals(200, r.stato)
        assertEquals("[1]", r.json)
        assertNull(r.daMemoriaDel)
        assertEquals("Bearer segreto", viste.first { it.path == "/api/materie?tutte=1" }.getHeader("Authorization"))
    }

    @Test
    fun `in chiaro a un server diverso il token non parte`() = runBlocking {
        abbinato()
        serverId = "f".repeat(32)
        val m = motore()
        assertEquals(503, m.inoltra("GET", "api/materie", null, null).stato)
        assertEquals(listOf("GET /api/salute"), chieste())
        assertNull(viste.single().getHeader("Authorization"))
    }

    @Test
    fun `i percorsi che non sono del server non passano`() = runBlocking {
        val m = abbinato()
        for (p in listOf("api/../docs", "docs", "api//materie", "api/abbina", "http://altro/api")) {
            assertEquals(p, 404, m.inoltra("GET", p, null, null).stato)
        }
        assertEquals(405, m.inoltra("TRACE", "api/materie", null, null).stato)
        assertTrue(viste.isEmpty())
    }

    @Test
    fun `senza rete si vedono gli ultimi dati, ma le modifiche dicono che non sono partite`() = runBlocking {
        val m = abbinato()
        risposte["GET /api/materie"] = json("""[{"id":1}]""")
        m.inoltra("GET", "api/materie", null, null)
        casa.shutdown()
        val r = m.inoltra("GET", "api/materie", null, null)
        assertEquals("""[{"id":1}]""", r.json)
        assertEquals(tempo, r.daMemoriaDel)
        assertEquals("rete", m.inoltra("GET", "api/schemi", null, null).json.oggetto()!!.testo("codice"))
        assertEquals("rete", m.inoltra("POST", "api/lezioni", null, "{}").json.oggetto()!!.testo("codice"))
        assertEquals(false, m.raggiungibile)
    }

    @Test
    fun `un 502 del proxy e come senza rete, uno di Lectio no`() = runBlocking {
        val m = abbinato()
        risposte["GET /api/uno"] = MockResponse().setResponseCode(502).setBody("<html>")
        risposte["GET /api/due"] = json("""{"errore":"Il modello non risponde.","codice":"modello"}""", 502)
        assertEquals("rete", m.inoltra("GET", "api/uno", null, null).json.oggetto()!!.testo("codice"))
        val due = m.inoltra("GET", "api/due", null, null)
        assertEquals(502, due.stato)
        assertEquals("Il modello non risponde.", due.json.oggetto()!!.testo("errore"))
    }

    @Test
    fun `un token tolto dal server si riconosce`() = runBlocking {
        val m = abbinato()
        risposte["GET /api/materie"] = json("{}", 401)
        assertEquals(401, m.inoltra("GET", "api/materie", null, null).stato)
        assertEquals("true", m.stato().testo("non_riconosciuto"))
    }

    @Test
    fun `una modifica partita senza risposta ha l'esito sconosciuto`() = runBlocking {
        risposte["POST /api/lenta"] = json("{}").setHeadersDelay(3, java.util.concurrent.TimeUnit.SECONDS)
        val r = Cliente().inviaJson("POST", indirizzo, "api/lenta", null, "{}", 300)
        assertTrue(r.scaduta)
        assertFalse(r.maiPartita)
    }

    @Test
    fun `un file va al server con il suo tipo, gli altri si fermano prima`() = runBlocking {
        val m = abbinato()
        risposte["POST /api/materie/3/materiale"] = json("""{"id":9}""", 201)
        val campi = mapOf("materia_id" to "3", "tipo" to "verifica", "nome" to "C:\\foto\\Compito.JPG", "titolo" to "Prima")
        assertEquals(201, m.caricaFile(campi, byteArrayOf(1, 2, 3)).stato)
        val corpo = viste.single { it.method == "POST" }.body.readUtf8()
        assertTrue(corpo.contains("filename=\"Compito.JPG\""))
        assertTrue(corpo.contains("image/jpeg"))
        assertTrue(corpo.contains("name=\"titolo\""))
        viste.clear()
        assertEquals(422, m.caricaFile(campi + ("nome" to "virus.exe"), byteArrayOf(1)).stato)
        assertEquals(422, m.caricaFile(campi, ByteArray(0)).stato)
        assertEquals(413, m.caricaFile(campi, ByteArray(Motore.MASSIMO_BYTE + 1)).stato)
        assertEquals(422, m.caricaAllegato(mapOf("simulata_id" to "1", "n" to "1", "nome" to "a.docx"), byteArrayOf(1)).stato)
        assertTrue(viste.isEmpty())
    }

    @Test
    fun `la lezione si scarica, si controlla e resta senza rete`() = runBlocking {
        val m = abbinato()
        val mp3 = ByteArray(200_000) { (it % 251).toByte() }
        fun lezione(sha: String) = json("""{"id":12,"stato":"pronta","audio":{"byte":${mp3.size},"sha256":"$sha"}}""")
        risposte["GET /api/lezioni/12/audio"] = MockResponse().setBody(Buffer().write(mp3))
        risposte["GET /api/lezioni/12"] = lezione("0".repeat(64))
        assertEquals(502, m.scaricaLezione(12).stato)
        assertNull(m.audio.di(12))
        risposte["GET /api/lezioni/12"] = lezione(impronta(mp3))
        val url = m.scaricaLezione(12).json.oggetto()!!.testo("url")!!
        assertTrue(url.startsWith(Motore.ORIGINE_AUDIO + "/lezione-12-"))
        assertArrayEquals(mp3, m.audio.daNome(url.substringAfterLast('/'))!!.readBytes())
        assertEquals(100L, m.statoScaricamento(12).numero("percentuale"))
        assertNull(m.audio.daNome("../config.json"))
        casa.shutdown()
        assertEquals(200, m.scaricaLezione(12).stato)
        assertEquals(503, m.scaricaLezione(13).stato)
    }

    @Test
    fun `le novita di prima non avvisano, quelle dopo una volta sola`() = runBlocking {
        val m = abbinato()
        risposte["GET /api/lezioni"] = json("[]")
        risposte["GET /api/schemi"] = json("""[{"id":1,"stato":"in_preparazione"}]""")
        risposte["GET /api/novita?dopo_id=0"] = json("""[{"id":4,"tipo":"lezione_pronta","lezione_id":12}]""")
        assertTrue(m.giro())
        assertTrue(avvisi.isEmpty())
        assertTrue(m.inPreparazione)
        val nuova = json("""[{"id":5,"tipo":"schema_pronto","testo":"Lo schema sul Rinascimento è pronto","materia_id":2}]""")
        risposte["GET /api/novita?dopo_id=4"] = nuova
        risposte["GET /api/novita?dopo_id=5"] = json("[]")
        assertTrue(m.giro())
        assertTrue(m.giro())
        assertEquals("Lo schema sul Rinascimento è pronto", avvisi.single().titolo)
        assertEquals("materia/2/schemi", avvisi.single().frammento)
        assertEquals(1, novita.size)
    }

    @Test
    fun `scollegando si dimentica tutto tranne le scelte`() = runBlocking {
        val m = abbinato()
        m.impostaTema("scuro")
        risposte["GET /api/materie"] = json("[]")
        m.inoltra("GET", "api/materie", null, null)
        risposte["DELETE /api/dispositivi/7"] = json("{}")
        assertEquals("true", m.scollega().testo("revocato_sul_server"))
        assertFalse(m.abbinato)
        assertEquals("scuro", m.stato().testo("tema"))
        assertEquals(401, m.inoltra("GET", "api/materie", null, null).stato)
        assertFalse(File(cartella.root, "memoria").exists())
        assertNotNull(fileConfig.readText())
        assertFalse(motore().abbinato)
    }

    @Test
    fun `fuori casa si accetta solo un indirizzo sicuro`() {
        val m = motore()
        assertEquals("indirizzo", m.impostaFuoriCasa("http://192.168.0.10:8500").testo("codice"))
        assertEquals("https://casa.esempio.it", m.impostaFuoriCasa("https://casa.esempio.it/").testo("indirizzo_fuori"))
        assertEquals("false", m.impostaFuoriCasa("").testo("indirizzo_fuori_a_mano"))
    }

    private companion object {
        const val ID = "0123456789abcdef0123456789abcdef"
    }
}
