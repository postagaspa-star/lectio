package eu.stgm.lectio

import eu.stgm.lectio.motore.ArchivioConfigurazione
import eu.stgm.lectio.motore.Cassaforte
import eu.stgm.lectio.motore.Motore
import eu.stgm.lectio.motore.Novita
import eu.stgm.lectio.motore.Ponte
import eu.stgm.lectio.motore.Sistema
import eu.stgm.lectio.motore.json
import eu.stgm.lectio.motore.oggetto
import eu.stgm.lectio.motore.testo
import eu.stgm.lectio.rete.Cliente
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File
import java.time.Instant

/** Le richieste `/locale/…`: stesse risposte del programma sul computer. */
class PonteTest {
    @get:Rule
    val cartella = TemporaryFolder()

    private val copiati = mutableListOf<String>()

    private inner class Finto : Sistema {
        override fun copia(testo: String) = copiati.add(testo)
        override fun apriGemini() = false
        override suspend fun salvaPdf(nome: String, dati: ByteArray) = "1" to nome
        override fun apriPdf(id: String) = id == "1"
        override suspend fun stampa(nome: String) = true
        override suspend fun controllaAggiornamento(): JsonObject = buildJsonObject { put("ok", true) }
        override fun scaricaAggiornamento(): JsonObject = buildJsonObject { put("ok", true) }
        override suspend fun installaAggiornamento(): JsonObject = buildJsonObject { put("ok", true) }
        override fun sveglia() = Unit
    }

    private object Aperta : Cassaforte {
        override fun cifra(testo: String) = testo
        override fun decifra(cifrato: String) = cifrato
    }

    private val ponte by lazy {
        Ponte(Motore(cartella.root, ArchivioConfigurazione(File(cartella.root, "config.json")), Aperta, Cliente(), CoroutineScope(Dispatchers.IO), "Telefono", "2.0.0"), Finto())
    }

    private fun chiedi(metodo: String, dove: String, corpo: String? = null) = runBlocking { ponte.gestisci(metodo, dove, corpo, null) }

    @Test
    fun `lo stato di un telefono nuovo`() {
        val s = chiedi("GET", "/locale/stato").json.oggetto()!!
        assertEquals("false", s.testo("abbinato"))
        assertEquals("sistema", s.testo("tema"))
        assertEquals("Telefono", s.testo("nome_suggerito"))
    }

    @Test
    fun `le scelte restano`() {
        assertEquals(200, chiedi("POST", "/locale/tema", """{"tema":"scuro"}""").stato)
        assertEquals(422, chiedi("POST", "/locale/tema", """{"tema":"viola"}""").stato)
        chiedi("POST", "/locale/tutorial-visto")
        val s = chiedi("GET", "/locale/stato").json.oggetto()!!
        assertEquals("scuro", s.testo("tema"))
        assertEquals("true", s.testo("tutorial_visto"))
    }

    @Test
    fun `richieste sconosciute e testo da copiare`() {
        assertEquals(404, chiedi("GET", "/locale/altro").stato)
        assertEquals(404, chiedi("GET", "/niente").stato)
        assertEquals(405, chiedi("GET", "/locale/carica?materia_id=1").stato)
        assertEquals(401, chiedi("GET", "/server/api/materie").stato)
        assertEquals(422, chiedi("POST", "/locale/copia", """{"testo":""}""").stato)
        assertEquals(200, chiedi("POST", "/locale/copia", """{"testo":"ciao"}""").stato)
        assertEquals(listOf("ciao"), copiati)
        assertEquals(422, chiedi("POST", "/locale/salva-pdf", """{"percorso":"api/dispositivi"}""").stato)
    }

    @Test
    fun `nomi dei PDF e parametri`() {
        assertEquals("Lectio.pdf", Ponte.nomePdf(null))
        assertEquals("a-b.pdf", Ponte.nomePdf(" a/b.pdf "))
        assertEquals(mapOf("nome" to "Verità & co.pdf", "x" to ""), Ponte.campi("nome=Verit%C3%A0%20%26%20co.pdf&x="))
    }

    @Test
    fun `un avviso vecchio non e recente e un tipo nuovo non avvisa`() {
        val ora = Instant.parse("2026-12-16T22:00:00Z").toEpochMilli()
        fun voce(tipo: String, quando: String) = Novita.da("""{"id":1,"tipo":"$tipo","lezione_id":3,"quando":"$quando"}""".json()!!)!!
        assertTrue(voce("lezione_pronta", "2026-12-16T22:30:00+01:00").recente(ora))
        assertEquals(false, voce("lezione_pronta", "2026-12-16T20:00:00+00:00").recente(ora))
        assertEquals("lezione/3", voce("lezione_pronta", "2026-12-16T22:30:00+01:00").avviso()!!.frammento)
        assertNull(voce("cosa_nuova", "2026-12-16T22:30:00+01:00").avviso())
    }
}
