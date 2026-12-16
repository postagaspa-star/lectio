package eu.stgm.lectio.lavori

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.ExistingWorkPolicy
import androidx.work.ForegroundInfo
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import eu.stgm.lectio.LectioApp
import eu.stgm.lectio.notifiche.Notificatore
import kotlinx.coroutines.delay
import java.util.concurrent.TimeUnit

private val conRete = Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build()

/**
 * Lasciata l'app mentre il server prepara qualcosa: un giro ogni 20 secondi con la notifica fissa, finché è pronto
 * ("La lezione di Storia è pronta"). Riaprendo Lectio continua la pagina.
 */
class PreparazioneWorker(context: Context, params: WorkerParameters) : CoroutineWorker(context, params) {
    override suspend fun getForegroundInfo(): ForegroundInfo {
        val n = Notificatore.inPreparazione(applicationContext)
        return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            ForegroundInfo(Notificatore.ID_PREPARAZIONE, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC)
        } else {
            ForegroundInfo(Notificatore.ID_PREPARAZIONE, n)
        }
    }

    override suspend fun doWork(): Result {
        val motore = (applicationContext as LectioApp).motore
        try {
            setForeground(getForegroundInfo())
        } catch (e: IllegalStateException) {
            // Android non lascia partire il primo piano da dietro le quinte: si continua come lavoro normale.
        }
        var senzaRete = 0
        repeat(MASSIMO_GIRI) {
            if (motore.giro()) {
                senzaRete = 0
                if (!motore.inPreparazione) return Result.success()
            } else if (++senzaRete >= 15) {
                return Result.retry()
            }
            delay(LectioApp.OGNI_MS)
        }
        return Result.success()
    }

    companion object {
        private const val NOME = "preparazione"
        private const val MASSIMO_GIRI = 360 // due ore

        fun pianifica(context: Context) {
            val richiesta = OneTimeWorkRequestBuilder<PreparazioneWorker>().setConstraints(conRete)
                .setBackoffCriteria(BackoffPolicy.LINEAR, 1, TimeUnit.MINUTES).build()
            WorkManager.getInstance(context).enqueueUniqueWork(NOME, ExistingWorkPolicy.REPLACE, richiesta)
        }

        fun ferma(context: Context) {
            WorkManager.getInstance(context).cancelUniqueWork(NOME)
        }
    }
}

/** Due volte al giorno: le novità, e se c'è una versione nuova dell'app. */
class ControlloWorker(context: Context, params: WorkerParameters) : CoroutineWorker(context, params) {
    override suspend fun doWork(): Result {
        val app = applicationContext as LectioApp
        app.motore.giro()
        app.aggiornatore.inSottofondo()
        return Result.success()
    }

    companion object {
        fun pianifica(context: Context) {
            val richiesta = PeriodicWorkRequestBuilder<ControlloWorker>(12, TimeUnit.HOURS).setConstraints(conRete).build()
            WorkManager.getInstance(context).enqueueUniquePeriodicWork("controllo", ExistingPeriodicWorkPolicy.KEEP, richiesta)
        }
    }
}

/** Un minuto dopo che hai lasciato l'app: se c'è una versione nuova si installa adesso. */
class AggiornamentoWorker(context: Context, params: WorkerParameters) : CoroutineWorker(context, params) {
    override suspend fun doWork(): Result {
        (applicationContext as LectioApp).aggiornatore.inSottofondo()
        return Result.success()
    }

    companion object {
        fun pianifica(context: Context) {
            val richiesta = OneTimeWorkRequestBuilder<AggiornamentoWorker>().setInitialDelay(1, TimeUnit.MINUTES).setConstraints(conRete).build()
            // REPLACE: conta l'ultima volta che hai lasciato l'app.
            WorkManager.getInstance(context).enqueueUniqueWork("aggiorna-dopo", ExistingWorkPolicy.REPLACE, richiesta)
        }
    }
}

/** Dopo il riavvio del telefono o un aggiornamento: i controlli ripartono. */
class AvvioReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        if (intent.action == Intent.ACTION_BOOT_COMPLETED || intent.action == Intent.ACTION_MY_PACKAGE_REPLACED) ControlloWorker.pianifica(context)
    }
}
