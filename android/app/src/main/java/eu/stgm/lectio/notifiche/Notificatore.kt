package eu.stgm.lectio.notifiche

import android.Manifest
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat
import eu.stgm.lectio.MainActivity
import eu.stgm.lectio.R
import eu.stgm.lectio.motore.Avviso

/** Le notifiche di Lectio: qualcosa è in preparazione, è pronto o non è riuscito; c'è una versione nuova. */
object Notificatore {
    private const val PREPARAZIONE = "preparazione"
    private const val PRONTE = "lezioni_pronte"
    private const val AGGIORNAMENTI = "aggiornamenti"
    const val ID_PREPARAZIONE = 7001
    private const val ID_AGGIORNAMENTO = 7002

    fun creaCanali(context: Context) {
        val m = context.getSystemService(NotificationManager::class.java)
        m.createNotificationChannel(NotificationChannel(PREPARAZIONE, "In preparazione", NotificationManager.IMPORTANCE_LOW).apply { setShowBadge(false) })
        m.createNotificationChannel(NotificationChannel(PRONTE, "Lezioni e schemi pronti", NotificationManager.IMPORTANCE_DEFAULT))
        m.createNotificationChannel(NotificationChannel(AGGIORNAMENTI, "Aggiornamenti dell'app", NotificationManager.IMPORTANCE_DEFAULT))
    }

    fun puoNotificare(context: Context): Boolean = Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU ||
        ContextCompat.checkSelfPermission(context, Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED

    private fun apri(context: Context, codice: Int, frammento: String?): PendingIntent = PendingIntent.getActivity(
        context, codice,
        Intent(context, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP)
            .apply { if (frammento != null) putExtra(MainActivity.FRAMMENTO, frammento) },
        PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
    )

    fun avviso(context: Context, a: Avviso) = mostra(
        context, a.id,
        NotificationCompat.Builder(context, PRONTE).setSmallIcon(R.drawable.ic_notifica)
            .setContentTitle(a.titolo).setContentText(a.testo)
            .setStyle(NotificationCompat.BigTextStyle().bigText(a.testo))
            .setAutoCancel(true).setContentIntent(apri(context, a.id, a.frammento)).build(),
    )

    /** La notifica fissa mentre il server prepara e Lectio è chiusa. */
    fun inPreparazione(context: Context): Notification = NotificationCompat.Builder(context, PREPARAZIONE)
        .setSmallIcon(R.drawable.ic_notifica).setContentTitle("Lectio sta preparando").setContentText("Ti avviso quando è pronto.")
        .setOngoing(true).setSilent(true).setProgress(0, 0, true)
        .setCategory(NotificationCompat.CATEGORY_PROGRESS).setContentIntent(apri(context, 1, null)).build()

    /** Versione nuova pronta, ma Android vuole la conferma: il tocco la apre. */
    fun aggiornamento(context: Context, versione: String?, conferma: Intent) {
        val tocco = PendingIntent.getActivity(context, ID_AGGIORNAMENTO, conferma.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK), PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
        mostra(
            context, ID_AGGIORNAMENTO,
            NotificationCompat.Builder(context, AGGIORNAMENTI).setSmallIcon(R.drawable.ic_notifica)
                .setContentTitle("Versione nuova di Lectio" + (versione?.let { " ($it)" } ?: "")).setContentText("Tocca per installarla.")
                .setAutoCancel(true).setOnlyAlertOnce(true).setContentIntent(tocco).build(),
        )
    }

    private fun mostra(context: Context, id: Int, notifica: Notification) {
        if (!puoNotificare(context)) return
        try {
            NotificationManagerCompat.from(context).notify(id, notifica)
        } catch (e: SecurityException) {
            // Permesso tolto nel frattempo: le novità restano visibili aprendo l'app.
        }
    }
}
