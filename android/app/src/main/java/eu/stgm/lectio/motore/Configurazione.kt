package eu.stgm.lectio.motore

import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json
import java.io.File
import java.io.IOException
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/** Il collegamento al server e le scelte di questo telefono. Il token c'è solo cifrato. */
@Serializable
data class Configurazione(
    val server: String? = null,
    val tokenProtetto: String? = null,
    val dispositivoId: Long? = null,
    val nomeDispositivo: String? = null,
    /** Chi è il server (32 esadecimali), salvato all'abbinamento: su http il token parte solo se coincide. */
    val serverId: String? = null,
    /** L'indirizzo da fuori casa scritto a mano: vale sopra quello mandato dal server. */
    val indirizzoFuori: String? = null,
    val indirizzoFuoriServer: String? = null,
    val tutorialVisto: Boolean = false,
    val tutorialNovitaVisto: Boolean = false,
    val novitaViste: Int = 0,
    /** "chiaro", "scuro" oppure null (come il telefono). */
    val tema: String? = null,
    val cursoreNovita: Long? = null,
    val notificheChieste: Boolean = false,
    /** Una versione nuova che Android non ha installato: in sottofondo si riprova dopo un giorno. */
    val aggiornamentoRimandato: Int = 0,
    val aggiornamentoRimandatoIl: Long = 0,
) {
    /** Quello che resta scollegando: tema, visita guidata, indirizzo scritto a mano. */
    fun scollegata() = Configurazione(
        tutorialVisto = tutorialVisto, tutorialNovitaVisto = tutorialNovitaVisto, novitaViste = novitaViste,
        tema = tema, indirizzoFuori = indirizzoFuori, notificheChieste = notificheChieste,
    )

    companion object {
        /** Va alzato insieme a `giro` dei passi nuovi in pc/ui/visita.js (Configurazione.GiroNovita sul computer). */
        const val GIRO_NOVITA = 3
    }
}

/** Chi protegge il token: nell'app il Keystore di Android, nelle prove niente. */
interface Cassaforte {
    fun cifra(testo: String): String
    fun decifra(cifrato: String): String?
}

/** `config.json` nella memoria privata dell'app. */
class ArchivioConfigurazione(private val file: File) {
    private val json = Json { ignoreUnknownKeys = true; encodeDefaults = false }

    fun leggi(): Configurazione = try {
        if (file.isFile) json.decodeFromString(Configurazione.serializer(), file.readText()) else Configurazione()
    } catch (e: Exception) {
        Configurazione()
    }

    fun scrivi(c: Configurazione) {
        try {
            file.parentFile?.mkdirs()
            val nuovo = File(file.path + ".nuovo")
            nuovo.writeText(json.encodeToString(Configurazione.serializer(), c))
            if (!nuovo.renameTo(file)) { file.delete(); nuovo.renameTo(file) }
        } catch (e: IOException) {
            // Senza spazio resta quella di prima.
        }
    }
}

/** AES-GCM con una chiave dell'Android Keystore, che non esce mai dal telefono. */
object CassaforteAndroid : Cassaforte {
    private const val ALIAS = "lectio_token"
    private const val TRASFORMAZIONE = "AES/GCM/NoPadding"

    private fun chiave(): SecretKey {
        val keyStore = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        (keyStore.getKey(ALIAS, null) as? SecretKey)?.let { return it }
        val generatore = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore")
        generatore.init(
            KeyGenParameterSpec.Builder(ALIAS, KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .setKeySize(256)
                .build(),
        )
        return generatore.generateKey()
    }

    override fun cifra(testo: String): String {
        val cifrario = Cipher.getInstance(TRASFORMAZIONE).apply { init(Cipher.ENCRYPT_MODE, chiave()) }
        val dati = cifrario.doFinal(testo.toByteArray(Charsets.UTF_8))
        return Base64.encodeToString(cifrario.iv + dati, Base64.NO_WRAP)
    }

    /** null se non si decifra (chiave persa): si rifà l'abbinamento. */
    override fun decifra(cifrato: String): String? = try {
        val tutto = Base64.decode(cifrato, Base64.NO_WRAP)
        val cifrario = Cipher.getInstance(TRASFORMAZIONE).apply { init(Cipher.DECRYPT_MODE, chiave(), GCMParameterSpec(128, tutto.copyOfRange(0, 12))) }
        String(cifrario.doFinal(tutto.copyOfRange(12, tutto.size)), Charsets.UTF_8)
    } catch (e: Exception) {
        null
    }
}
